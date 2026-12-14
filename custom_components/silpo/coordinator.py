"""Координатор Silpo: опитування API, детекція переходів, події HA."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api import SilpoAuthError
from .const import (
    CONF_REAUTH_NOTIFY,
    CONF_SCAN_INTERVAL,
    DEFAULT_REAUTH_NOTIFY,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_COURIER_PROXIMITY,
    EVENT_HEADING_TO_YOU,
    EVENT_STATUS_CHANGED,
    PROXIMITY_THRESHOLDS,
    ROUTE_MAX_POINTS,
    STATUS_DELIVERY_IN_PROGRESS,
)
from .waze import async_get_route
from .orders import (
    crossed_thresholds,
    decode_polyline,
    detect_status_change,
    haversine_m,
    heading_to_you,
    orders_ahead,
    select_tracked,
    thin_points,
)

_LOGGER = logging.getLogger(__name__)


class SilpoCoordinator(DataUpdateCoordinator):
    """Опитує замовлення Сільпо і кидає події на зміну статусу/наближення."""

    def __init__(
        self, hass: HomeAssistant, client, options: dict,
        auth=None, refresh_token: str | None = None, entry=None,
    ) -> None:
        interval = options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=interval),
        )
        self._client = client
        self._auth = auth
        self._refresh_token = refresh_token
        self._entry = entry
        self._options = options
        self._prev_active: dict | None = None
        self._prev_distance: float | None = None
        self._prev_ahead: int | None = None
        self._ahead_order: str | None = None          # замовлення, до якого належить _prev_ahead
        self._seen_before_delivery: set[str] = set()  # бачили до виїзду кур'єра
        self._heading_fired: set[str] = set()         # подію вже кинуто (раз на замовлення)

    async def _fetch_orders_with_refresh(self) -> list[dict]:
        """Отримати замовлення; при протуханні токена — рефреш і повтор."""
        try:
            return await self._client.async_get_orders()
        except SilpoAuthError as err:
            if not self._auth or not self._refresh_token:
                raise ConfigEntryAuthFailed(str(err)) from err
            try:
                tokens = await self._auth.async_refresh(self._refresh_token)
            except SilpoAuthError as refresh_err:
                # refresh_token остаточно протух — потрібен новий OTP-логін.
                # ConfigEntryAuthFailed зупиняє спам і вмикає reauth flow в HA.
                self._notify_reauth()
                raise ConfigEntryAuthFailed(str(refresh_err)) from refresh_err
            self._client.set_token(tokens["access_token"])
            self._refresh_token = tokens.get("refresh_token", self._refresh_token)
            self._persist_tokens(tokens)
            return await self._client.async_get_orders()

    def _notify_reauth(self) -> None:
        """Сповістити користувача, що потрібен повторний вхід (якщо не вимкнено)."""
        if not self._options.get(CONF_REAUTH_NOTIFY, DEFAULT_REAUTH_NOTIFY):
            return
        persistent_notification.async_create(
            self.hass,
            "Сесія Сільпо завершилась (токен доступу протух). Відкрийте "
            "Налаштування → Пристрої та служби → Silpo і натисніть «Налаштувати», "
            "щоб увійти знову за кодом з SMS.\n\n"
            "Вимкнути ці сповіщення: Silpo → Налаштувати → Параметри.",
            title="Silpo: потрібен повторний вхід",
            notification_id="silpo_reauth",
        )

    def _persist_tokens(self, tokens: dict) -> None:
        """Зберегти оновлені токени у config entry (щоб пережити рестарт HA)."""
        if self._entry is None:
            return
        new_data = {
            **self._entry.data,
            "access_token": tokens["access_token"],
            "refresh_token": tokens.get("refresh_token", self._refresh_token),
            "expires_in": tokens.get("expires_in"),
        }
        self.hass.config_entries.async_update_entry(self._entry, data=new_data)

    async def _async_update_data(self) -> dict:
        orders = await self._fetch_orders_with_refresh()
        prev_id = self._prev_active.get("orderId") if self._prev_active else None
        active = select_tracked(orders, prev_id)

        # відстань/ETA до кур'єра (лише під час доставки)
        distance = None
        distance_km = None
        eta_min = None
        location = None
        widget = None
        if active and active.get("status") == STATUS_DELIVERY_IN_PROGRESS:
            courier_id = (active.get("delivery") or {}).get("courierId")
            address = active.get("address") or {}
            # черга кур'єра: скільки замовлень він ще везе до нашого
            if courier_id and active.get("orderId"):
                widget = await self._client.async_get_order_widget(active["orderId"])
            if courier_id and address.get("latitude"):
                location = await self._client.async_get_courier_location(courier_id)
                if location and location.get("latitude"):
                    # основне джерело — Waze (по дорогах + ETA)
                    route = await async_get_route(
                        location["latitude"], location["longitude"],
                        address["latitude"], address["longitude"],
                    )
                    if route:
                        distance = route["distance_m"]
                        distance_km = route["distance_km"]
                        eta_min = route["duration_min"]
                    else:
                        # fallback: пряма відстань, якщо Waze недоступний
                        distance = haversine_m(
                            location["latitude"], location["longitude"],
                            address["latitude"], address["longitude"],
                        )

        # подія зміни статусу
        change = detect_status_change(self._prev_active, active)
        if change:
            self.hass.bus.async_fire(EVENT_STATUS_CHANGED, change)
            _LOGGER.info("Silpo статус: %s -> %s", change["old_status"], change["new_status"])

        # події наближення
        for threshold in crossed_thresholds(
            self._prev_distance, distance, PROXIMITY_THRESHOLDS
        ):
            self.hass.bus.async_fire(
                EVENT_COURIER_PROXIMITY,
                {
                    "order_number": active.get("number") if active else None,
                    "distance_m": round(distance) if distance else None,
                    "threshold_m": threshold,
                },
            )

        # черга впала до 0 -> кур'єр їде до нас (раз на замовлення)
        ahead = orders_ahead(widget)
        order_id = active.get("orderId") if active else None
        if order_id != self._ahead_order:
            self._ahead_order, self._prev_ahead = order_id, None
        if order_id and active.get("status") != STATUS_DELIVERY_IN_PROGRESS:
            self._seen_before_delivery.add(order_id)
        if (
            order_id
            and order_id not in self._heading_fired
            and heading_to_you(
                self._prev_ahead, ahead, order_id in self._seen_before_delivery
            )
        ):
            self._heading_fired.add(order_id)
            self.hass.bus.async_fire(
                EVENT_HEADING_TO_YOU,
                {"order_number": active.get("number"), "order_id": order_id},
            )
            _LOGGER.info("Silpo: кур'єр їде до вас")
        if ahead is not None:
            # разовий збій віджета (None) не стирає відоме значення черги
            self._prev_ahead = ahead

        self._prev_active = active
        self._prev_distance = distance
        route = decode_polyline((widget or {}).get("shapeToOrderDelivery"))
        transport = (widget or {}).get("transportType")
        return {
            "active": active,
            "distance_m": distance,
            "distance_km": distance_km,
            "eta_min": eta_min,
            "location": location,
            "widget": widget,
            "orders_ahead": ahead,
            # маршрут кур'єра до нашої адреси (є, коли він уже їде до нас)
            "route": thin_points(route, ROUTE_MAX_POINTS) if route else None,
            "transport_type": transport if isinstance(transport, str) else None,
        }
