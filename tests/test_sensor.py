"""Тести сенсорів через повний setup інтеграції."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.silpo.const import DOMAIN

ENTRY_DATA = {
    "phone": "+380500000000",
    "access_token": "acc",
    "refresh_token": "ref",
    "expires_in": 10800,
}


async def _setup(hass, orders, location=None, widget=None):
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


async def test_status_sensor_reflects_active_order(hass, order_delivery, courier_location):
    """sensor.silpo_order_status = статус активного замовлення."""
    await _setup(hass, [order_delivery], courier_location)

    state = hass.states.get("sensor.silpo_order_status")
    assert state is not None
    assert state.state == "delivery_in_progress"
    assert state.attributes["order_number"] == order_delivery["number"]


async def test_distance_sensor_has_value_during_delivery(
    hass, order_delivery, courier_location
):
    """sensor.silpo_courier_distance має числову відстань під час доставки."""
    await _setup(hass, [order_delivery], courier_location)

    state = hass.states.get("sensor.silpo_courier_distance")
    assert state is not None
    assert float(state.state) > 0


async def test_distance_sensor_not_on_map(hass, order_delivery, courier_location):
    """Сенсор відстані не має lat/lon в атрибутах (щоб не дублювати маркер на карті)."""
    await _setup(hass, [order_delivery], courier_location)

    state = hass.states.get("sensor.silpo_courier_distance")
    assert "latitude" not in state.attributes
    assert "longitude" not in state.attributes


async def test_eta_sensor_shows_minutes(hass, order_delivery, courier_location):
    """sensor.silpo_courier_eta = хвилини до прибуття (з Waze), атрибут — км по дорогах."""
    from unittest.mock import AsyncMock, patch
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, title="Silpo")
    entry.add_to_hass(hass)
    with patch(
        "custom_components.silpo.SilpoClient.async_get_orders",
        new=AsyncMock(return_value=[order_delivery]),
    ), patch(
        "custom_components.silpo.SilpoClient.async_get_courier_location",
        new=AsyncMock(return_value=courier_location),
    ), patch(
        "custom_components.silpo.SilpoClient.async_get_order_widget",
        new=AsyncMock(return_value=None),
    ), patch(
        "custom_components.silpo.coordinator.async_get_route",
        new=AsyncMock(return_value={"distance_km": 3.4, "distance_m": 3400, "duration_min": 13}),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    eta = hass.states.get("sensor.silpo_courier_eta")
    assert eta is not None
    assert eta.state == "13"
    dist = hass.states.get("sensor.silpo_courier_distance")
    assert dist.state == "3400"  # по дорогах, не по прямій


async def test_orders_ahead_sensor(hass, order_delivery, courier_location, order_widget):
    """sensor.silpo_orders_ahead = скільки замовлень кур'єр ще везе до нашого."""
    await _setup(hass, [order_delivery], courier_location, widget=order_widget)

    state = hass.states.get("sensor.silpo_orders_ahead")
    assert state is not None
    assert state.state == "1"
    assert state.attributes["total_positions"] == 2
    assert state.attributes["current_position"] == 1
    # без персональних даних кур'єра
    assert "phone" not in str(state.attributes)


async def test_orders_ahead_sensor_unknown_without_widget(
    hass, order_delivery, courier_location
):
    """Віджета немає -> стан unknown."""
    await _setup(hass, [order_delivery], courier_location, widget=None)

    state = hass.states.get("sensor.silpo_orders_ahead")
    assert state is not None
    assert state.state == "unknown"


async def test_precise_eta_sensor(hass, order_delivery, courier_location, order_widget):
    """sensor.silpo_precise_eta = preciseEta Сільпо (timestamp) + хвилини в атрибутах."""
    await _setup(hass, [order_delivery], courier_location, widget=order_widget)

    state = hass.states.get("sensor.silpo_precise_eta")
    assert state is not None
    assert state.state == "2026-01-01T10:40:00+00:00"
    assert state.attributes["device_class"] == "timestamp"
    assert state.attributes["min_minutes_remaining"] == 0
    assert state.attributes["max_minutes_remaining"] == 30


async def test_precise_eta_sensor_unknown_without_widget(hass, order_delivery, courier_location):
    await _setup(hass, [order_delivery], courier_location, widget=None)

    assert hass.states.get("sensor.silpo_precise_eta").state == "unknown"


async def test_precise_eta_without_timezone_is_unknown(
    hass, order_delivery, courier_location, order_widget
):
    """preciseEta без часового поясу -> unknown, а не ValueError, що зупиняє
    оновлення решти сутностей."""
    widget = {**order_widget, "deliveryTime": {
        **order_widget["deliveryTime"], "preciseEta": "2026-01-01T12:40:00"}}
    await _setup(hass, [order_delivery], courier_location, widget=widget)

    assert hass.states.get("sensor.silpo_precise_eta").state == "unknown"
    assert hass.states.get("sensor.silpo_orders_ahead").state == "1"
