"""Тест device_tracker — кур'єр на карті HA."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.silpo.const import DOMAIN

ENTRY_DATA = {
    "phone": "+380500000000", "access_token": "acc",
    "refresh_token": "ref", "expires_in": 10800,
}


async def _setup(hass, orders, location):
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, title="Silpo")
    entry.add_to_hass(hass)
    with patch(
        "custom_components.silpo.SilpoClient.async_get_orders",
        new=AsyncMock(return_value=orders),
    ), patch(
        "custom_components.silpo.SilpoClient.async_get_courier_location",
        new=AsyncMock(return_value=location),
    ), patch(
        "custom_components.silpo.SilpoClient.async_get_order_widget",
        new=AsyncMock(return_value=None),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


async def test_courier_tracker_shows_coordinates(hass, order_delivery, courier_location):
    """device_tracker.silpo_courier має координати кур'єра (для карти HA)."""
    await _setup(hass, [order_delivery], courier_location)

    state = hass.states.get("device_tracker.silpo_courier")
    assert state is not None
    assert state.attributes["latitude"] == courier_location["latitude"]
    assert state.attributes["longitude"] == courier_location["longitude"]
    assert state.attributes["source_type"] == "gps"


async def test_courier_tracker_no_coords_without_delivery(
    hass, order_collected, courier_location
):
    """До виїзду кур'єра (collected) координат немає."""
    await _setup(hass, [order_collected], None)

    state = hass.states.get("device_tracker.silpo_courier")
    assert state is not None
    assert state.attributes.get("latitude") is None


async def test_courier_tracker_has_truck_picture(hass, order_delivery, courier_location):
    """Маркер кур'єра на карті — картинка вантажівки (entity_picture), не текст."""
    await _setup(hass, [order_delivery], courier_location)

    state = hass.states.get("device_tracker.silpo_courier")
    pic = state.attributes.get("entity_picture", "")
    assert pic.startswith("data:image/svg+xml"), f"очікували SVG-картинку, маємо: {pic[:40]}"


async def _setup_with_widget(hass, orders, location, widget):
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, title="Silpo")
    entry.add_to_hass(hass)
    with patch(
        "custom_components.silpo.SilpoClient.async_get_orders",
        new=AsyncMock(return_value=orders),
    ), patch(
        "custom_components.silpo.SilpoClient.async_get_courier_location",
        new=AsyncMock(return_value=location),
    ), patch(
        "custom_components.silpo.SilpoClient.async_get_order_widget",
        new=AsyncMock(return_value=widget),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


async def test_courier_tracker_transport_and_route(
    hass, order_delivery, courier_location, order_widget
):
    """Тип транспорту -> атрибут і картинка; маршрут до нас -> атрибут route."""
    from custom_components.silpo.const import COURIER_PICTURE, TRANSPORT_PICTURES

    widget = {**order_widget, "shapeToOrderDelivery": "_p~iF~ps|U_ulLnnqC_mqNvxq`@"}
    await _setup_with_widget(hass, [order_delivery], courier_location, widget)

    state = hass.states.get("device_tracker.silpo_courier")
    assert state.attributes["transport_type"] == "car"
    assert state.attributes["entity_picture"] == TRANSPORT_PICTURES["car"]
    assert state.attributes["entity_picture"] != COURIER_PICTURE
    assert state.attributes["route"][0] == [3.85, -12.02]


async def test_courier_tracker_unknown_transport_keeps_truck(
    hass, order_delivery, courier_location, order_widget
):
    from custom_components.silpo.const import COURIER_PICTURE

    widget = {**order_widget, "transportType": "hovercraft"}
    await _setup_with_widget(hass, [order_delivery], courier_location, widget)

    state = hass.states.get("device_tracker.silpo_courier")
    assert state.attributes["entity_picture"] == COURIER_PICTURE
    assert "route" not in state.attributes


def test_route_not_recorded():
    """Маршрут не пишемо в історію (recorder) — він великий і швидко застаріває."""
    from custom_components.silpo.device_tracker import SilpoCourierTracker

    assert "route" in SilpoCourierTracker._unrecorded_attributes


async def test_transport_type_odd_values(hass, order_delivery, courier_location, order_widget):
    """Великі літери -> той самий значок; не рядок -> вантажівка, без TypeError."""
    from custom_components.silpo.const import COURIER_PICTURE, TRANSPORT_PICTURES

    await _setup_with_widget(hass, [order_delivery], courier_location,
                             {**order_widget, "transportType": "CAR"})
    state = hass.states.get("device_tracker.silpo_courier")
    assert state.attributes["entity_picture"] == TRANSPORT_PICTURES["car"]

    coordinator = next(iter(hass.data["silpo"].values()))
    coordinator.async_set_updated_data({**coordinator.data, "transport_type": {"kind": "car"}})
    await hass.async_block_till_done()
    state = hass.states.get("device_tracker.silpo_courier")
    assert state.attributes["entity_picture"] == COURIER_PICTURE
