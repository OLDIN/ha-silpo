"""Сенсори Silpo: статус замовлення, відстань кур'єра, черга перед нами."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Створити сенсори для config entry."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            SilpoOrderStatusSensor(coordinator, entry),
            SilpoCourierDistanceSensor(coordinator, entry),
            SilpoCourierEtaSensor(coordinator, entry),
            SilpoOrdersAheadSensor(coordinator, entry),
            SilpoPreciseEtaSensor(coordinator, entry),
        ]
    )


class _Base(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator)
        self._entry = entry


class SilpoOrderStatusSensor(_Base, SensorEntity):
    """Статус активного замовлення."""

    _attr_translation_key = "order_status"
    _attr_icon = "mdi:truck-delivery"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_order_status"
        self._attr_name = "Silpo order status"

    @property
    def native_value(self) -> str | None:
        active = (self.coordinator.data or {}).get("active")
        return active.get("status") if active else None

    @property
    def extra_state_attributes(self) -> dict:
        active = (self.coordinator.data or {}).get("active") or {}
        delivery = active.get("delivery") or {}
        slot = delivery.get("timeSlot") or {}
        return {
            "order_number": active.get("number"),
            "order_id": active.get("orderId"),
            "aggregated_status": active.get("aggregatedShipmentStatus"),
            "amount": active.get("amount"),
            "time_slot_from": slot.get("from"),
            "time_slot_to": slot.get("to"),
            "courier_id": delivery.get("courierId"),
        }


class SilpoCourierDistanceSensor(_Base, SensorEntity):
    """Відстань кур'єра до адреси доставки (метри)."""

    _attr_translation_key = "courier_distance"
    _attr_icon = "mdi:map-marker-distance"
    _attr_device_class = SensorDeviceClass.DISTANCE
    _attr_native_unit_of_measurement = UnitOfLength.METERS

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_courier_distance"
        self._attr_name = "Silpo courier distance"

    @property
    def native_value(self) -> int | None:
        dist = (self.coordinator.data or {}).get("distance_m")
        return round(dist) if dist is not None else None

    @property
    def extra_state_attributes(self) -> dict:
        # без latitude/longitude — інакше HA намалює цей сенсор окремим маркером
        # на карті (координати кур'єра показує device_tracker.silpo_courier).
        data = self.coordinator.data or {}
        loc = data.get("location") or {}
        return {
            "distance_km": data.get("distance_km"),
            "courier_updated_at": loc.get("updatedAt"),
        }


class SilpoCourierEtaSensor(_Base, SensorEntity):
    """Орієнтовний час прибуття кур'єра по дорогах (хвилини, з Waze)."""

    _attr_translation_key = "courier_eta"
    _attr_icon = "mdi:clock-outline"
    _attr_native_unit_of_measurement = "min"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_courier_eta"
        self._attr_name = "Silpo courier ETA"

    @property
    def native_value(self) -> int | None:
        return (self.coordinator.data or {}).get("eta_min")

    @property
    def extra_state_attributes(self) -> dict:
        data = self.coordinator.data or {}
        return {"distance_km": data.get("distance_km")}


class SilpoOrdersAheadSensor(_Base, SensorEntity):
    """Скільки замовлень кур'єр ще має доставити перед нашим."""

    _attr_translation_key = "orders_ahead"
    _attr_icon = "mdi:format-list-numbered"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_orders_ahead"
        self._attr_name = "Silpo orders ahead"

    @property
    def native_value(self) -> int | None:
        return (self.coordinator.data or {}).get("orders_ahead")

    @property
    def extra_state_attributes(self) -> dict:
        # лише поля черги; ім'я й телефон кур'єра з віджета не виносимо
        widget = (self.coordinator.data or {}).get("widget") or {}
        return {
            "total_positions": widget.get("totalPositions"),
            "current_position": widget.get("currentPosition"),
            "trigger_show_position": widget.get("triggerShowPosition"),
        }


def _minutes(seconds) -> int | None:
    return round(seconds / 60) if isinstance(seconds, (int, float)) else None


class SilpoPreciseEtaSensor(_Base, SensorEntity):
    """Час прибуття кур'єра за даними самого Сільпо (preciseEta з віджета)."""

    _attr_translation_key = "precise_eta"
    _attr_icon = "mdi:clock-check-outline"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_precise_eta"
        self._attr_name = "Silpo precise ETA"

    def _delivery_time(self) -> dict:
        widget = (self.coordinator.data or {}).get("widget") or {}
        return widget.get("deliveryTime") or {}

    @property
    def native_value(self):
        eta = self._delivery_time().get("preciseEta")
        parsed = dt_util.parse_datetime(eta) if isinstance(eta, str) else None
        # timestamp-сенсор без часового поясу кидає ValueError і зупиняє оновлення
        # решти сутностей; угадувати пояс не беремося
        return parsed if parsed is not None and parsed.tzinfo is not None else None

    @property
    def extra_state_attributes(self) -> dict:
        dt = self._delivery_time()
        return {
            "min_minutes_remaining": _minutes(dt.get("minSecondsRemaining")),
            "max_minutes_remaining": _minutes(dt.get("maxSecondsRemaining")),
            "window_from": dt.get("from"),
            "window_to": dt.get("to"),
        }
