"""Device tracker Silpo — кур'єр на карті Home Assistant."""
from __future__ import annotations

from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import COURIER_PICTURE, DOMAIN, TRANSPORT_PICTURES


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Створити трекер кур'єра."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SilpoCourierTracker(coordinator, entry)])


class SilpoCourierTracker(CoordinatorEntity, TrackerEntity):
    """Позиція кур'єра на карті (з GPS Сільпо)."""

    _attr_has_entity_name = True
    _attr_translation_key = "courier"
    _attr_icon = "mdi:truck-delivery"
    # маршрут великий і швидко застаріває — в історію (recorder) не пишемо
    _unrecorded_attributes = frozenset({"route"})

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_courier_tracker"
        self._attr_name = "Silpo courier"

    def _loc(self) -> dict:
        return (self.coordinator.data or {}).get("location") or {}

    def _data(self) -> dict:
        return self.coordinator.data or {}

    @property
    def entity_picture(self) -> str:
        kind = self._data().get("transport_type")
        if isinstance(kind, str):
            return TRANSPORT_PICTURES.get(kind.lower(), COURIER_PICTURE)
        return COURIER_PICTURE

    @property
    def source_type(self) -> SourceType:
        return SourceType.GPS

    @property
    def latitude(self) -> float | None:
        return self._loc().get("latitude")

    @property
    def longitude(self) -> float | None:
        return self._loc().get("longitude")

    @property
    def extra_state_attributes(self) -> dict:
        loc = self._loc()
        data = self._data()
        attrs = {
            "courier_updated_at": loc.get("updatedAt"),
            "transport_type": data.get("transport_type"),
        }
        if data.get("route"):
            attrs["route"] = data["route"]
        return attrs
