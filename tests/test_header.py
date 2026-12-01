"""Tests for ``.sbu`` header parsing."""

from __future__ import annotations

import pytest
from conftest import build_header

from sksbufe.header import parse_header


def test_parse_header_fields() -> None:
    data = build_header([("com.whatsapp-1.apk", "WhatsApp", 6900000)])
    info = parse_header(data)
    assert info.version == 2
    assert info.imei == "353163058481168"
    assert info.model.startswith("GT-I9300")
    assert len(info.apps) == 1
    app = info.apps[0]
    assert app.package == "com.whatsapp"
    assert app.label == "WhatsApp"
    assert app.size == 6900000
    assert app.kind == "app"


def test_parse_header_rejects_non_sbu() -> None:
    with pytest.raises(ValueError, match="SBU_"):
        parse_header(b"NOPE" + b"\x00" * 100)


def test_parse_header_multiple_apps() -> None:
    data = build_header([("a-1.apk", "A", 10), ("b-2.apk", "B", 20)])
    info = parse_header(data)
    assert [a.package for a in info.apps] == ["a", "b"]
