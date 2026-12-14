"""Іконка інтеграції: HA 2026.3+ бере її з custom_components/silpo/brand/."""
from __future__ import annotations

import struct
from pathlib import Path

import pytest

BRAND = Path(__file__).parent.parent / "custom_components" / "silpo" / "brand"


@pytest.mark.parametrize(("name", "size"), [("icon.png", 256), ("icon@2x.png", 512)])
def test_brand_icon(name, size):
    """PNG потрібного розміру з альфа-каналом (прозорий фон), як вимагає brands."""
    data = (BRAND / name).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height, _depth, color_type = struct.unpack(">IIBB", data[16:26])
    assert (width, height) == (size, size)
    assert color_type == 6  # RGBA
