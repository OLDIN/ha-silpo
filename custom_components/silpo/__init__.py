"""Silpo — інтеграція стеження за замовленнями Сільпо."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SilpoAuth, SilpoClient
from .card_files import LOCAL_URL, async_publish_card
from .const import DOMAIN
from .coordinator import SilpoCoordinator

STATIC_URL = "/silpo_static"
CARD_FILE = "silpo-order-card.js"

PLATFORMS = [Platform.SENSOR, Platform.DEVICE_TRACKER]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Зареєструвати статику й авто-підключити Lovelace-картку."""
    from pathlib import Path

    from homeassistant.components.http import StaticPathConfig

    www = Path(__file__).parent / "www"
    try:
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(www), False)]
        )
        base = await async_publish_card(hass, www) or STATIC_URL
        await _async_register_card_resource(hass, base)
    except Exception:  # noqa: BLE001 — http/frontend недоступні (напр. у тестах)
        pass
    return True


async def _async_register_card_resource(hass: HomeAssistant, base: str = STATIC_URL) -> None:
    """Надійно зареєструвати картку як lovelace-ресурс (storage-режим).

    Один канал завантаження замість add_extra_js_url — уникає race при рендері.
    У URL версія інтеграції (`?v=`): без неї браузер і service worker HA
    ще довго віддають стару картку після оновлення.
    """
    from homeassistant.loader import async_get_integration

    version = (await async_get_integration(hass, DOMAIN)).version
    url = f"{base}/{CARD_FILE}?v={version}"
    known = [f"{prefix}/{CARD_FILE}" for prefix in (STATIC_URL, LOCAL_URL)]
    lovelace = hass.data.get("lovelace")
    resources = getattr(lovelace, "resources", None) if lovelace else None
    if resources is None:
        return
    if not resources.loaded:
        await resources.async_load()
        resources.loaded = True
    ours = [
        r for r in resources.async_items()
        if str(r.get("url", "")).split("?")[0] in known
    ]
    if any(r.get("url") == url for r in ours) and len(ours) == 1:
        return
    if not ours:
        await resources.async_create_item({"res_type": "module", "url": url})
        return
    # старий запис (без версії чи з іншою) оновлюємо, дублі прибираємо
    await resources.async_update_item(ours[0]["id"], {"res_type": "module", "url": url})
    for extra in ours[1:]:
        await resources.async_delete_item(extra["id"])


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Підняти інтеграцію: клієнт, координатор, платформи."""
    session = async_get_clientsession(hass)
    client = SilpoClient(session, token=entry.data["access_token"])
    auth = SilpoAuth(session)
    coordinator = SilpoCoordinator(
        hass, client, options=dict(entry.options),
        auth=auth, refresh_token=entry.data.get("refresh_token"), entry=entry,
    )
    await coordinator.async_config_entry_first_refresh()
    from homeassistant.components import persistent_notification
    persistent_notification.async_dismiss(hass, "silpo_reauth")

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Перезавантажити інтеграцію при зміні опцій."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Вивантажити інтеграцію."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unloaded
