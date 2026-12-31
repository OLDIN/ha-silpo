"""Тримає картку в config/www: цю теку Home Assistant роздає з першої секунди запуску.

Шлях, який реєструє інтеграція, до її завантаження відповідає 404. Дашборд, відкритий раніше,
показує «Помилка конфігурації» замість картки, доки не перезавантажити сторінку.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

LOCAL_URL = f"/local/{DOMAIN}"


def _www_dir(hass: HomeAssistant) -> Path:
    return Path(hass.config.path("www"))


def _copy(source: Path, target: Path) -> None:
    """Копіює те, що змінилось; файл підміняється цілим, запит ніколи не бачить половини."""
    for file in sorted(source.rglob("*")):
        if not file.is_file():
            continue
        data = file.read_bytes()
        copy = target / file.relative_to(source)
        if copy.is_file() and copy.read_bytes() == data:
            continue
        copy.parent.mkdir(parents=True, exist_ok=True)
        part = copy.with_name(f"{copy.name}.part")
        part.write_bytes(data)
        os.replace(part, copy)


def _local_is_served(hass: HomeAssistant) -> bool:
    """HA додає /local лише коли config/www є на старті: щойно створена тека запрацює після перезапуску."""
    return any(resource.canonical == "/local" for resource in hass.http.app.router.resources())


async def async_publish_card(hass: HomeAssistant, source: Path) -> str | None:
    """Копіює файли картки в config/www/<domain>. Повертає базовий URL або None, якщо він ще не працює."""
    try:
        await hass.async_add_executor_job(_copy, source, _www_dir(hass) / DOMAIN)
    except OSError as err:
        _LOGGER.warning("Не вдалося скопіювати картку в config/www (%s): під час запуску HA її не буде", err)
        return None
    return LOCAL_URL if _local_is_served(hass) else None
