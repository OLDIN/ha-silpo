"""Тести координатора: polling, детекція переходів, події на шині HA."""
from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.common import async_capture_events

from custom_components.silpo.const import (
    EVENT_COURIER_PROXIMITY,
    EVENT_STATUS_CHANGED,
)
from custom_components.silpo.coordinator import SilpoCoordinator


class FakeClient:
    """Підставний клієнт, що віддає задану послідовність замовлень."""

    def __init__(self, order_sequence, location=None, widget=None):
        self._seq = list(order_sequence)
        self._i = 0
        self._location = location
        self._widget = widget
        self.widget_calls = []

    async def async_get_orders(self):
        orders = self._seq[min(self._i, len(self._seq) - 1)]
        self._i += 1
        return orders

    async def async_get_courier_location(self, courier_id):
        return self._location

    async def async_get_order_widget(self, order_id):
        self.widget_calls.append(order_id)
        return self._widget


async def test_courier_departed_fires_status_event(
    hass, order_collected, order_delivery
):
    """collected -> delivery_in_progress кидає silpo_order_status_changed."""
    client = FakeClient([[order_collected], [order_delivery]])
    coordinator = SilpoCoordinator(hass, client, options={})
    events = async_capture_events(hass, EVENT_STATUS_CHANGED)

    await coordinator._async_update_data()  # collected — перша поява
    await coordinator._async_update_data()  # delivery — перехід

    assert len(events) == 1
    assert events[0].data["new_status"] == "delivery_in_progress"
    assert events[0].data["old_status"] == "collected"


async def test_no_event_when_status_unchanged(hass, order_delivery):
    """Однаковий статус двічі -> жодної події."""
    client = FakeClient([[order_delivery], [order_delivery]])
    coordinator = SilpoCoordinator(hass, client, options={})
    events = async_capture_events(hass, EVENT_STATUS_CHANGED)

    await coordinator._async_update_data()
    await coordinator._async_update_data()

    assert len(events) == 0


async def test_proximity_event_on_threshold_cross(
    hass, order_delivery, courier_location
):
    """Кур'єр перетинає поріг наближення -> silpo_courier_proximity."""
    # координати кур'єра відносно адреси замовлення (стійко до зміни фікстур):
    # ~0.02° ≈ 2.2 км (далеко), ~0.008° ≈ 900 м (близько)
    addr = order_delivery["address"]
    far = {**courier_location, "latitude": addr["latitude"] + 0.02,
           "longitude": addr["longitude"]}
    near = {**courier_location, "latitude": addr["latitude"] + 0.008,
            "longitude": addr["longitude"]}
    client = FakeClient([[order_delivery], [order_delivery]], location=far)
    coordinator = SilpoCoordinator(hass, client, options={})
    events = async_capture_events(hass, EVENT_COURIER_PROXIMITY)

    await coordinator._async_update_data()          # далеко
    client._location = near
    await coordinator._async_update_data()          # перетнув 1000

    assert any(e.data["threshold_m"] == 1000 for e in events)


from custom_components.silpo.api import SilpoAuthError


class FakeAuth:
    """Підставний auth: рефреш повертає нові токени."""

    def __init__(self):
        self.refresh_calls = 0

    async def async_refresh(self, refresh_token):
        self.refresh_calls += 1
        return {"access_token": "new-acc", "refresh_token": "new-ref", "expires_in": 10800}


class FlakyClient:
    """Перший get_orders кидає 401, після set_token — віддає замовлення."""

    def __init__(self, order):
        self._order = order
        self._token_ok = False
        self.tokens_set = []

    def set_token(self, token):
        self._token_ok = True
        self.tokens_set.append(token)

    async def async_get_orders(self):
        if not self._token_ok:
            raise SilpoAuthError("401")
        return [self._order]

    async def async_get_courier_location(self, courier_id):
        return None


async def test_coordinator_refreshes_token_on_auth_error(hass, order_collected):
    """При 401 координатор рефрешить токен і повторює запит успішно."""
    client = FlakyClient(order_collected)
    auth = FakeAuth()
    coordinator = SilpoCoordinator(
        hass, client, options={}, auth=auth, refresh_token="ref"
    )

    data = await coordinator._async_update_data()

    assert auth.refresh_calls == 1
    assert client.tokens_set == ["new-acc"]
    assert data["active"]["status"] == "collected"


async def test_coordinator_uses_waze_route(hass, order_delivery, courier_location):
    """Коли Waze доступний — distance по дорогах + ETA у даних координатора."""
    from unittest.mock import AsyncMock, patch

    client = FakeClient([[order_delivery]], location=courier_location)
    coordinator = SilpoCoordinator(hass, client, options={})
    with patch(
        "custom_components.silpo.coordinator.async_get_route",
        new=AsyncMock(return_value={"distance_km": 3.4, "distance_m": 3400, "duration_min": 13}),
    ):
        data = await coordinator._async_update_data()

    assert data["distance_m"] == 3400
    assert data["eta_min"] == 13
    assert data["distance_km"] == 3.4


async def test_coordinator_triggers_reauth_on_invalid_refresh(hass, order_collected):
    """Коли refresh_token остаточно протух (invalid_grant) -> ConfigEntryAuthFailed
    (HA покаже reauth і припинить спам помилками)."""
    from homeassistant.exceptions import ConfigEntryAuthFailed

    class DeadAuth:
        async def async_refresh(self, rt):
            raise SilpoAuthError("Refresh не вдався: invalid_grant")

    client = FlakyClient(order_collected)  # перший get_orders -> 401
    coordinator = SilpoCoordinator(
        hass, client, options={}, auth=DeadAuth(), refresh_token="dead"
    )

    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()


async def test_auth_fail_creates_notification(hass, order_collected):
    """При протуханні — створюється сповіщення для користувача (дзвіночок HA)."""
    from unittest.mock import patch
    from homeassistant.exceptions import ConfigEntryAuthFailed

    class DeadAuth:
        async def async_refresh(self, rt):
            raise SilpoAuthError("invalid_grant")

    client = FlakyClient(order_collected)
    coordinator = SilpoCoordinator(
        hass, client, options={}, auth=DeadAuth(), refresh_token="dead"
    )

    with patch(
        "custom_components.silpo.coordinator.persistent_notification.async_create"
    ) as mock_pn, pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()

    mock_pn.assert_called_once()


async def test_orders_ahead_during_delivery(hass, order_delivery, order_widget):
    """Під час доставки координатор бере віджет за orderId і рахує чергу."""
    client = FakeClient([[order_delivery]], widget=order_widget)
    coordinator = SilpoCoordinator(hass, client, options={})

    data = await coordinator._async_update_data()

    assert client.widget_calls == [order_delivery["orderId"]]
    assert data["orders_ahead"] == 1
    assert data["widget"]["totalPositions"] == 2


async def test_no_widget_request_before_delivery(hass, order_collected, order_widget):
    """До виїзду кур'єра (collected) віджет не запитуємо, черга None."""
    client = FakeClient([[order_collected]], widget=order_widget)
    coordinator = SilpoCoordinator(hass, client, options={})

    data = await coordinator._async_update_data()

    assert client.widget_calls == []
    assert data["orders_ahead"] is None
    assert data["widget"] is None


async def test_orders_ahead_none_when_widget_unavailable(hass, order_delivery):
    """Віджет недоступний (None від клієнта) -> orders_ahead None, решта працює."""
    client = FakeClient([[order_delivery]], widget=None)
    coordinator = SilpoCoordinator(hass, client, options={})

    data = await coordinator._async_update_data()

    assert data["orders_ahead"] is None
    assert data["active"]["status"] == "delivery_in_progress"


async def test_heading_to_you_event(hass, order_delivery, order_widget):
    """Черга впала до 0 -> подія silpo_courier_heading_to_you (один раз)."""
    from custom_components.silpo.const import EVENT_HEADING_TO_YOU

    client = FakeClient([[order_delivery]], widget=order_widget)
    coordinator = SilpoCoordinator(hass, client, options={})
    events = async_capture_events(hass, EVENT_HEADING_TO_YOU)

    await coordinator._async_update_data()              # 2/1 -> попереду 1
    client._widget = {**order_widget, "currentPosition": 2}
    await coordinator._async_update_data()              # 2/2 -> 0, подія
    await coordinator._async_update_data()              # далі 0 -> без нової події
    await hass.async_block_till_done()

    assert len(events) == 1
    assert events[0].data["order_number"] == order_delivery["number"]


async def test_route_and_transport_from_widget(hass, order_delivery, order_widget):
    """shapeToOrderDelivery (polyline6) -> data['route'], transportType -> data['transport_type']."""
    widget = {**order_widget, "shapeToOrderDelivery": "_p~iF~ps|U_ulLnnqC_mqNvxq`@"}
    client = FakeClient([[order_delivery]], widget=widget)
    coordinator = SilpoCoordinator(hass, client, options={})

    data = await coordinator._async_update_data()

    assert data["route"] == [[3.85, -12.02], [4.07, -12.095], [4.3252, -12.6453]]
    assert data["transport_type"] == "car"


async def test_no_route_when_shape_missing(hass, order_delivery, order_widget):
    client = FakeClient([[order_delivery]], widget=order_widget)  # shapeToOrderDelivery=null
    coordinator = SilpoCoordinator(hass, client, options={})

    data = await coordinator._async_update_data()

    assert data["route"] is None


async def _poll(coordinator, client, widget):
    client._widget = widget
    await coordinator._async_update_data()


async def test_heading_survives_widget_gap(hass, order_delivery, order_widget):
    """1 -> віджет недоступний -> 0: подія однаково спрацьовує."""
    from custom_components.silpo.const import EVENT_HEADING_TO_YOU

    client = FakeClient([[order_delivery]], widget=order_widget)
    coordinator = SilpoCoordinator(hass, client, options={})
    events = async_capture_events(hass, EVENT_HEADING_TO_YOU)

    await _poll(coordinator, client, order_widget)                       # 1
    await _poll(coordinator, client, None)                               # збій
    await _poll(coordinator, client, {**order_widget, "currentPosition": 2})  # 0
    await hass.async_block_till_done()

    assert len(events) == 1


async def test_heading_fires_once_per_order(hass, order_delivery, order_widget):
    """1 -> 0 -> 1 -> 0 (кур'єру додали замовлення) -> одна подія на замовлення."""
    from custom_components.silpo.const import EVENT_HEADING_TO_YOU

    client = FakeClient([[order_delivery]], widget=order_widget)
    coordinator = SilpoCoordinator(hass, client, options={})
    events = async_capture_events(hass, EVENT_HEADING_TO_YOU)

    for current in (1, 2, 1, 2):
        await _poll(coordinator, client, {**order_widget, "currentPosition": current})
    await hass.async_block_till_done()

    assert len(events) == 1


async def test_heading_single_drop_after_collected(
    hass, order_collected, order_delivery, order_widget
):
    """Кур'єр везе лише наше замовлення: collected -> доставка одразу з чергою 0
    -> подія (бачили замовлення до виїзду)."""
    from custom_components.silpo.const import EVENT_HEADING_TO_YOU

    solo = {**order_widget, "totalPositions": 1, "currentPosition": 1}
    client = FakeClient([[order_collected], [order_delivery], [order_delivery]], widget=solo)
    coordinator = SilpoCoordinator(hass, client, options={})
    events = async_capture_events(hass, EVENT_HEADING_TO_YOU)

    for _ in range(3):
        await coordinator._async_update_data()
    await hass.async_block_till_done()

    assert len(events) == 1


async def test_no_heading_after_restart_mid_delivery(hass, order_delivery, order_widget):
    """Рестарт HA, коли кур'єр уже їде до нас (перше опитування = 0) -> без події."""
    from custom_components.silpo.const import EVENT_HEADING_TO_YOU

    client = FakeClient([[order_delivery]], widget={**order_widget, "currentPosition": 2})
    coordinator = SilpoCoordinator(hass, client, options={})
    events = async_capture_events(hass, EVENT_HEADING_TO_YOU)

    await coordinator._async_update_data()
    await coordinator._async_update_data()
    await hass.async_block_till_done()

    assert events == []


async def test_route_is_thinned(hass, order_delivery, order_widget):
    """Довгий маршрут проріджується до ROUTE_MAX_POINTS, кінці зберігаються."""
    from custom_components.silpo.const import ROUTE_MAX_POINTS
    from custom_components.silpo.orders import decode_polyline

    def enc(v):
        v = ~(v << 1) if v < 0 else v << 1
        out = ""
        while v >= 0x20:
            out += chr((0x20 | (v & 0x1F)) + 63)
            v >>= 5
        return out + chr(v + 63)

    shape = enc(49_500_000) + enc(34_500_000) + (enc(100) + enc(100)) * 499
    full = decode_polyline(shape)
    assert len(full) == 500

    client = FakeClient([[order_delivery]], widget={**order_widget, "shapeToOrderDelivery": shape})
    coordinator = SilpoCoordinator(hass, client, options={})
    data = await coordinator._async_update_data()

    assert len(data["route"]) == ROUTE_MAX_POINTS
    assert data["route"][0] == full[0]
    assert data["route"][-1] == full[-1]
