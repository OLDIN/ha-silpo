"""Тести реєстрації Lovelace-ресурсу картки (версія в URL проти кешу браузера)."""
from __future__ import annotations

from types import SimpleNamespace

from custom_components.silpo import _async_register_card_resource
from custom_components.silpo.card_files import LOCAL_URL

BASE = "/silpo_static/silpo-order-card.js"


class FakeResources:
    def __init__(self, items):
        self.loaded = True
        self.items = [dict(i) for i in items]

    def async_items(self):
        return self.items

    async def async_create_item(self, data):
        self.items.append({"id": f"new{len(self.items)}", "type": data["res_type"],
                           "url": data["url"]})

    async def async_update_item(self, item_id, updates):
        for item in self.items:
            if item["id"] == item_id:
                item["url"] = updates["url"]

    async def async_delete_item(self, item_id):
        self.items = [i for i in self.items if i["id"] != item_id]


async def _version(hass):
    from homeassistant.loader import async_get_integration

    return str((await async_get_integration(hass, "silpo")).version)


async def test_creates_versioned_resource(hass):
    res = FakeResources([])
    hass.data["lovelace"] = SimpleNamespace(resources=res)

    await _async_register_card_resource(hass)

    assert [i["url"] for i in res.items] == [f"{BASE}?v={await _version(hass)}"]


async def test_updates_old_unversioned_resource(hass):
    """Старий запис без ?v= (і дубль) замінюється одним із поточною версією."""
    res = FakeResources([
        {"id": "a", "type": "module", "url": BASE},
        {"id": "b", "type": "module", "url": f"{BASE}?v=0.0.1"},
        {"id": "c", "type": "module", "url": "/local/other-card.js"},
    ])
    hass.data["lovelace"] = SimpleNamespace(resources=res)

    await _async_register_card_resource(hass)

    urls = sorted(i["url"] for i in res.items)
    assert urls == sorted([f"{BASE}?v={await _version(hass)}", "/local/other-card.js"])


async def test_keeps_current_resource(hass):
    url = f"{BASE}?v={await _version(hass)}"
    res = FakeResources([{"id": "a", "type": "module", "url": url}])
    hass.data["lovelace"] = SimpleNamespace(resources=res)

    await _async_register_card_resource(hass)

    assert res.items == [{"id": "a", "type": "module", "url": url}]


async def test_moves_resource_to_config_www(hass):
    """Запис зі старим шляхом переходить на /local, а не дублюється."""
    res = FakeResources([{"id": "a", "type": "module", "url": f"{BASE}?v=0.0.1"}])
    hass.data["lovelace"] = SimpleNamespace(resources=res)

    await _async_register_card_resource(hass, LOCAL_URL)

    assert [i["url"] for i in res.items] == [f"{LOCAL_URL}/silpo-order-card.js?v={await _version(hass)}"]
