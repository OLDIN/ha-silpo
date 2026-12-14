"""Константи інтеграції Silpo."""
from __future__ import annotations

import os
from urllib.parse import quote

DOMAIN = "silpo"

# API endpoints
AUTH_BASE = os.getenv("SILPO_AUTH_BASE", "https://auth.silpo.ua")
ECOM_BASE = os.getenv("SILPO_ECOM_BASE", "https://ecom-api.silpo.ua")
CITYRYDER_BASE = os.getenv("SILPO_CITYRYDER_BASE", "https://cityryder-public-api.silpo.ua")
ORDERS_PATH = "/v3/store-front/orders"
COURIER_LOCATION_PATH = "/v1/couriers/{courier_id}/location"
# Віджет замовлення (черга кур'єра); order_id — orderId з ecom-замовлення
ORDER_WIDGET_PATH = "/v1/widget/business/ecom/orders/by-external-id/{order_id}"

# OpenID
CLIENT_ID = "profile--profile--cabinet"
REDIRECT_URI = "https://id.silpo.ua/signin-oidc"
SCOPE = (
    "openid offline_access public-my "
    "profile--security--identity-service:internal-api--call "
    "core--core--media-service:media--upload "
    "payments--payments--wallet-service:cards--read-my"
)

# Статуси замовлення (PublicOrderStatus)
STATUS_NEW = "new"
STATUS_COLLECTING = "collecting"
STATUS_COLLECTED = "collected"
STATUS_DELIVERY_IN_PROGRESS = "delivery_in_progress"
STATUS_RECEIVED = "received"
STATUS_RETURNED = "returned"
STATUS_CANCELED = "canceled"

# Активні статуси (замовлення ще в процесі)
ACTIVE_STATUSES = frozenset(
    {STATUS_NEW, STATUS_COLLECTING, STATUS_COLLECTED, STATUS_DELIVERY_IN_PROGRESS}
)

# Події на шині HA
EVENT_STATUS_CHANGED = "silpo_order_status_changed"
EVENT_COURIER_PROXIMITY = "silpo_courier_proximity"
EVENT_HEADING_TO_YOU = "silpo_courier_heading_to_you"
# маршрут кур'єра в атрибуті трекера: не більше стількох точок (кожна зміна йде по websocket)
ROUTE_MAX_POINTS = 100
# віджет необов'язковий: довго не чекаємо, щоб не гальмувати опитування
WIDGET_TIMEOUT = 10

# Пороги наближення кур'єра (метри, спадання)
PROXIMITY_THRESHOLDS = (1000, 500, 200)

# Опції
CONF_SCAN_INTERVAL = "scan_interval"
DEFAULT_SCAN_INTERVAL = 30

# Іконка кур'єра для маркера на карті (mdi:truck-delivery, self-contained)
COURIER_PICTURE = "data:image/svg+xml;utf8,%3Csvg%20xmlns%3D%22http%3A//www.w3.org/2000/svg%22%20viewBox%3D%220%200%2048%2048%22%3E%3Ccircle%20cx%3D%2224%22%20cy%3D%2224%22%20r%3D%2223%22%20fill%3D%22%23e6007e%22/%3E%3Cg%20transform%3D%22translate%2812%2C12%29%22%3E%3Cpath%20fill%3D%22%23fff%22%20d%3D%22M3%2C4A2%2C2%200%200%2C0%201%2C6V17H3A3%2C3%200%200%2C0%206%2C20A3%2C3%200%200%2C0%209%2C17H15A3%2C3%200%200%2C0%2018%2C20A3%2C3%200%200%2C0%2021%2C17H23V12L20%2C8H17V4M10%2C6L14%2C10L10%2C14V11H4V9H10M17%2C9.5H19.5L21.47%2C12H17M6%2C15.5A1.5%2C1.5%200%200%2C1%207.5%2C17A1.5%2C1.5%200%200%2C1%206%2C18.5A1.5%2C1.5%200%200%2C1%204.5%2C17A1.5%2C1.5%200%200%2C1%206%2C15.5M18%2C15.5A1.5%2C1.5%200%200%2C1%2019.5%2C17A1.5%2C1.5%200%200%2C1%2018%2C18.5A1.5%2C1.5%200%200%2C1%2016.5%2C17A1.5%2C1.5%200%200%2C1%2018%2C15.5Z%22/%3E%3C/g%3E%3C/svg%3E"

# Картинки маркера за типом транспорту кур'єра (transportType віджета).
# Контури — Material Design Icons 7.4.47 (Apache-2.0), у тому ж колі, що й вантажівка.
def _courier_picture(svg_path: str) -> str:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">'
        '<circle cx="24" cy="24" r="23" fill="#e6007e"/>'
        f'<g transform="translate(12,12)"><path fill="#fff" d="{svg_path}"/></g></svg>'
    )
    return "data:image/svg+xml;utf8," + quote(svg, safe="/")


_MDI_PATHS = {
    "car": "M5,11L6.5,6.5H17.5L19,11M17.5,16A1.5,1.5 0 0,1 16,14.5A1.5,1.5 0 0,1 17.5,13A1.5,1.5 0 0,1 19,14.5A1.5,1.5 0 0,1 17.5,16M6.5,16A1.5,1.5 0 0,1 5,14.5A1.5,1.5 0 0,1 6.5,13A1.5,1.5 0 0,1 8,14.5A1.5,1.5 0 0,1 6.5,16M18.92,6C18.72,5.42 18.16,5 17.5,5H6.5C5.84,5 5.28,5.42 5.08,6L3,12V20A1,1 0 0,0 4,21H5A1,1 0 0,0 6,20V19H18V20A1,1 0 0,0 19,21H20A1,1 0 0,0 21,20V12L18.92,6Z",  # mdiCar
    "bicycle": "M19 10C18.44 10 17.91 10.11 17.41 10.28L14.46 4.5H11V6H13.54L14.42 7.72L12 13.13L10.23 8.95C10.5 8.85 10.74 8.58 10.74 8.25C10.74 7.84 10.41 7.5 10 7.5H8C7.58 7.5 7.24 7.84 7.24 8.25S7.58 9 8 9H8.61L10.86 14.25H9.92C9.56 11.85 7.5 10 5 10C2.24 10 0 12.24 0 15S2.24 20 5 20C7.5 20 9.56 18.15 9.92 15.75H12.5L15.29 9.43L16.08 10.96C14.82 11.87 14 13.34 14 15C14 17.76 16.24 20 19 20S24 17.76 24 15 21.76 10 19 10M5 18.5C3.07 18.5 1.5 16.93 1.5 15S3.07 11.5 5 11.5C6.67 11.5 8.07 12.68 8.41 14.25H4V15.75H8.41C8.07 17.32 6.67 18.5 5 18.5M19 18.5C17.07 18.5 15.5 16.93 15.5 15C15.5 13.92 16 12.97 16.77 12.33L18.57 15.85L19.89 15.13L18.1 11.63C18.39 11.56 18.69 11.5 19 11.5C20.93 11.5 22.5 13.07 22.5 15S20.93 18.5 19 18.5Z",  # mdiBicycle
    "foot": "M14.12,10H19V8.2H15.38L13.38,4.87C13.08,4.37 12.54,4.03 11.92,4.03C11.74,4.03 11.58,4.06 11.42,4.11L6,5.8V11H7.8V7.33L9.91,6.67L6,22H7.8L10.67,13.89L13,17V22H14.8V15.59L12.31,11.05L13.04,8.18M14,3.8C15,3.8 15.8,3 15.8,2C15.8,1 15,0.2 14,0.2C13,0.2 12.2,1 12.2,2C12.2,3 13,3.8 14,3.8Z",  # mdiWalk
    "moped": "M19 15C19.55 15 20 15.45 20 16C20 16.55 19.55 17 19 17S18 16.55 18 16C18 15.45 18.45 15 19 15M19 13C17.34 13 16 14.34 16 16S17.34 19 19 19 22 17.66 22 16 20.66 13 19 13M10 6H5V8H10V6M17 5H14V7H17V9.65L13.5 14H10V9H6C3.79 9 2 10.79 2 13V16H4C4 17.66 5.34 19 7 19S10 17.66 10 16H14.5L19 10.35V7C19 5.9 18.11 5 17 5M7 17C6.45 17 6 16.55 6 16H8C8 16.55 7.55 17 7 17Z",  # mdiMoped
    "scooter": "M7.82 19H15V18C15 15.79 16.79 14 19 14H19.74L17.84 5.56C17.63 4.65 16.82 4 15.89 4H12V6H15.89L17.29 12.25H17.28C15.12 12.9 13.47 14.73 13.09 17H7.82C7.34 15.66 5.96 14.76 4.4 15.06C3.22 15.29 2.27 16.26 2.05 17.44C1.7 19.34 3.16 21 5 21C6.3 21 7.4 20.16 7.82 19M5 19C4.45 19 4 18.55 4 18S4.45 17 5 17 6 17.45 6 18 5.55 19 5 19M19 15C17.34 15 16 16.34 16 18S17.34 21 19 21 22 19.66 22 18 20.66 15 19 15M19 19C18.45 19 18 18.55 18 18S18.45 17 19 17 20 17.45 20 18 19.55 19 19 19Z",  # mdiScooter
    "motorcycle": "M17.42,10L13.41,6H9V8H12.59L14.59,10H6.5C4,10 2,12 2,14.5C2,17 4,19 6.5,19C8.72,19 10.56,17.38 10.92,15.27L13.04,14C13,14.17 13,14.33 13,14.5C13,17 15,19 17.5,19C20,19 22,17 22,14.5C22,12 20,10 17.5,10M8.84,15.26C8.5,16.27 7.58,17 6.47,17C5.09,17 3.97,15.88 3.97,14.5C3.97,13.12 5.09,12 6.47,12C7.59,12 8.5,12.74 8.84,13.75H6V15.25L8.84,15.26M17.47,17C16.09,17 14.97,15.88 14.97,14.5C14.97,13.12 16.09,12 17.47,12A2.5,2.5 0 0,1 19.97,14.5A2.5,2.5 0 0,1 17.47,17Z",  # mdiMotorbike
}
TRANSPORT_PICTURES = {kind: _courier_picture(p) for kind, p in _MDI_PATHS.items()}
# синоніми, які може віддати Сільпо (бачили лише "car")
for _alias, _kind in (("bike", "bicycle"), ("pedestrian", "foot"), ("walk", "foot"),
                      ("motorbike", "motorcycle")):
    TRANSPORT_PICTURES[_alias] = TRANSPORT_PICTURES[_kind]

# Сповіщення про потребу повторного входу
CONF_REAUTH_NOTIFY = "reauth_notify"
DEFAULT_REAUTH_NOTIFY = True
