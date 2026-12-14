"""Тести чистої логіки роботи із замовленнями."""
from __future__ import annotations

from custom_components.silpo.orders import pick_active


def test_pick_active_returns_order_in_active_status(order_collected):
    """pick_active повертає замовлення, що ще в процесі (collected)."""
    orders = [order_collected]

    active = pick_active(orders)

    assert active is not None
    assert active["status"] == "collected"


def test_pick_active_ignores_received_orders(order_received):
    """Доставлене замовлення (received) не вважається активним."""
    active = pick_active([order_received])

    assert active is None


from custom_components.silpo.orders import detect_status_change, haversine_m


def test_detect_status_change_courier_departed(order_collected, order_delivery):
    """Перехід collected -> delivery_in_progress = 'кур'єр виїхав'."""
    change = detect_status_change(order_collected, order_delivery)

    assert change is not None
    assert change["old_status"] == "collected"
    assert change["new_status"] == "delivery_in_progress"
    assert change["order_number"] == order_delivery["number"]


def test_detect_status_change_none_when_same(order_delivery):
    """Немає зміни -> None (жодної події)."""
    assert detect_status_change(order_delivery, order_delivery) is None


def test_detect_status_change_from_no_previous(order_collected):
    """Перша поява замовлення (prev=None) не рахується зміною статусу."""
    assert detect_status_change(None, order_collected) is None


def test_haversine_known_distance():
    """~900 м між домом (49.5, 34.5) і точкою на північ (49.508092, 34.5)."""
    d = haversine_m(49.508092, 34.5, 49.5, 34.5)

    assert 850 <= d <= 950


from custom_components.silpo.orders import crossed_thresholds


def test_crossed_thresholds_going_closer():
    """Кур'єр перетнув 1000 м (був 1270, став 900) -> поріг 1000 спрацював."""
    crossed = crossed_thresholds(1270, 900, (1000, 500, 200))

    assert crossed == [1000]


def test_crossed_thresholds_multiple_at_once():
    """Різкий стрибок 1270 -> 150 перетинає одразу всі три пороги."""
    crossed = crossed_thresholds(1270, 150, (1000, 500, 200))

    assert crossed == [1000, 500, 200]


def test_crossed_thresholds_moving_away_none():
    """Кур'єр віддаляється (900 -> 1270) -> жодного порогу."""
    assert crossed_thresholds(900, 1270, (1000, 500, 200)) == []


def test_crossed_thresholds_no_previous():
    """Перший замір (prev=None) не тригерить пороги."""
    assert crossed_thresholds(None, 150, (1000, 500, 200)) == []


from custom_components.silpo.orders import select_tracked


def test_select_tracked_prefers_active(order_collected, order_received):
    """Є активне -> відстежуємо його."""
    tracked = select_tracked([order_received, order_collected], prev_id=None)
    assert tracked["status"] == "collected"


def test_select_tracked_keeps_finished_order_by_id(order_received):
    """Активного нема, але відстежуване щойно стало received -> тримаємо його,
    щоб спіймати фінальний перехід (подію 'доставлено')."""
    tracked = select_tracked([order_received], prev_id=order_received["orderId"])
    assert tracked is not None
    assert tracked["status"] == "received"


def test_select_tracked_none_when_no_active_and_unknown_prev(order_received):
    """Активного нема і prev невідомий -> None (нічого не відстежуємо)."""
    assert select_tracked([order_received], prev_id="some-other-id") is None


from custom_components.silpo.orders import orders_ahead


def test_orders_ahead_from_widget(order_widget):
    """totalPositions=2, currentPosition=1 -> ще 1 замовлення попереду
    (звірено з карткою застосунку 2026-12-14)."""
    assert orders_ahead(order_widget) == 1


def test_orders_ahead_longer_route():
    """Кур'єр везе 1-ше з 4 -> попереду 3."""
    assert orders_ahead({"totalPositions": 4, "currentPosition": 1}) == 3


def test_orders_ahead_courier_heading_to_us():
    """current == total -> кур'єр їде до нас, попереду 0."""
    assert orders_ahead({"totalPositions": 2, "currentPosition": 2}) == 0


def test_orders_ahead_never_negative():
    """current > total (дивні дані) -> 0, а не від'ємне."""
    assert orders_ahead({"totalPositions": 1, "currentPosition": 3}) == 0


def test_orders_ahead_none_without_widget():
    """Немає віджета або полів -> None (сенсор unknown)."""
    assert orders_ahead(None) is None
    assert orders_ahead({}) is None
    assert orders_ahead({"totalPositions": 2}) is None
    assert orders_ahead({"totalPositions": "2", "currentPosition": 1}) is None


from custom_components.silpo.orders import decode_polyline, heading_to_you

# класичний приклад Google Encoded Polyline
_GOOGLE_EXAMPLE = "_p~iF~ps|U_ulLnnqC_mqNvxq`@"


def test_decode_polyline_precision5():
    pts = decode_polyline(_GOOGLE_EXAMPLE, precision=5)
    assert pts == [[38.5, -120.2], [40.7, -120.95], [43.252, -126.453]]


def test_decode_polyline_default_precision6():
    """Сільпо (cityryder) віддає polyline з точністю 6."""
    pts = decode_polyline(_GOOGLE_EXAMPLE)
    assert pts == [[3.85, -12.02], [4.07, -12.095], [4.3252, -12.6453]]


def test_decode_polyline_bad_input():
    assert decode_polyline(None) is None
    assert decode_polyline("") is None
    assert decode_polyline("_p~iF~ps|U_") is None  # обірваний рядок


def test_heading_to_you_only_on_drop_to_zero():
    assert heading_to_you(1, 0) is True
    assert heading_to_you(3, 0) is True
    assert heading_to_you(2, 1) is False
    assert heading_to_you(0, 0) is False
    assert heading_to_you(None, 0) is False
    assert heading_to_you(1, None) is False
