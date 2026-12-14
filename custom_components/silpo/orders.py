"""Чиста логіка роботи із замовленнями Сільпо (без залежності від HA)."""
from __future__ import annotations

from .const import ACTIVE_STATUSES


def pick_active(orders: list[dict]) -> dict | None:
    """Повернути перше активне замовлення (ще в процесі) або None."""
    for order in orders:
        if order.get("status") in ACTIVE_STATUSES:
            return order
    return None


import math


def detect_status_change(prev: dict | None, curr: dict | None) -> dict | None:
    """Повернути опис зміни статусу або None, якщо зміни немає.

    prev=None (перша поява) не вважається зміною — щоб не спамити подіями
    одразу після старту HA.
    """
    if prev is None or curr is None:
        return None
    old, new = prev.get("status"), curr.get("status")
    if old == new:
        return None
    return {
        "order_id": curr.get("orderId"),
        "order_number": curr.get("number"),
        "old_status": old,
        "new_status": new,
        "aggregated_old": prev.get("aggregatedShipmentStatus"),
        "aggregated_new": curr.get("aggregatedShipmentStatus"),
    }


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Відстань між двома точками (метри) за формулою гаверсинуса."""
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def crossed_thresholds(
    prev_dist: float | None, curr_dist: float | None, thresholds
) -> list[int]:
    """Пороги (метри), які кур'єр перетнув НАБЛИЖАЮЧИСЬ (prev > поріг >= curr).

    Повертає у порядку спадання порогів. prev=None або curr=None -> [].
    """
    if prev_dist is None or curr_dist is None:
        return []
    return [t for t in sorted(thresholds, reverse=True) if prev_dist > t >= curr_dist]


def select_tracked(orders: list[dict], prev_id: str | None) -> dict | None:
    """Замовлення для відстеження.

    Пріоритет — активне замовлення. Якщо активних немає, але серед замовлень
    є те, що ми відстежували (prev_id) і воно щойно завершилось (received/
    returned/canceled) — повертаємо його, щоб спіймати фінальний перехід
    (подію «доставлено»). Інакше None.
    """
    active = pick_active(orders)
    if active is not None:
        return active
    if prev_id is not None:
        for order in orders:
            if order.get("orderId") == prev_id:
                return order
    return None


def orders_ahead(widget: dict | None) -> int | None:
    """Скільки замовлень кур'єр ще має доставити перед нашим.

    Береться з cityryder-віджета замовлення: кур'єр зараз везе
    `currentPosition`-те з `totalPositions` замовлень маршруту, наше — останнє.
    Звірено з карткою застосунку («має доставити ще 1 замовлення» при 2/1).
    Немає віджета чи полів -> None.
    """
    if not widget:
        return None
    total = widget.get("totalPositions")
    current = widget.get("currentPosition")
    if not isinstance(total, int) or not isinstance(current, int):
        return None
    return max(total - current, 0)


def heading_to_you(
    prev_ahead: int | None, curr_ahead: int | None, seen_before_delivery: bool = False
) -> bool:
    """Черга впала до 0: кур'єр завіз попередні замовлення і їде до нас.

    Перехід з відомого >0 у 0. Якщо попереднього значення ще немає, 0 рахується
    лише для замовлення, яке ми бачили до виїзду кур'єра (кур'єр везе тільки
    наше): так подія не спрацьовує після рестарту HA посеред доставки.
    У застосунку в цей момент з'являється «прямує до вас» (звірено 2026-12-14).
    """
    if curr_ahead != 0:
        return False
    if isinstance(prev_ahead, int):
        return prev_ahead > 0
    return seen_before_delivery


def thin_points(points: list, max_points: int) -> list:
    """Рівномірно проріджений список точок; перша й остання зберігаються."""
    if len(points) <= max_points or max_points < 2:
        return points
    step = (len(points) - 1) / (max_points - 1)
    return [points[round(i * step)] for i in range(max_points)]


def decode_polyline(encoded: str | None, precision: int = 6) -> list[list[float]] | None:
    """Розкодувати Google Encoded Polyline у список [lat, lon].

    cityryder віддає маршрути з точністю 6 (як Valhalla/OSRM). Порожній чи
    зіпсований рядок -> None.
    """
    if not encoded or not isinstance(encoded, str):
        return None
    factor = 10 ** precision
    index = lat = lon = 0
    points: list[list[float]] = []
    try:
        while index < len(encoded):
            deltas = []
            for _ in range(2):
                shift = result = 0
                while True:
                    byte = ord(encoded[index]) - 63
                    index += 1
                    result |= (byte & 0x1F) << shift
                    shift += 5
                    if byte < 0x20:
                        break
                deltas.append(~(result >> 1) if result & 1 else result >> 1)
            lat += deltas[0]
            lon += deltas[1]
            points.append([round(lat / factor, precision), round(lon / factor, precision)])
    except IndexError:
        return None
    return points or None
