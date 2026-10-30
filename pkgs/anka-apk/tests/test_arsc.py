"""resources.arsc testleri."""

from __future__ import annotations

import zipfile

import pytest

from ankapk.arsc import ArscTable, Reference
from ankapk.axml import ResourceRef, parse_axml
from conftest import apk


def load(name: str) -> ArscTable:
    with zipfile.ZipFile(apk(name)) as zf:
        return ArscTable(zf.read("resources.arsc"))


def test_table_has_entries():
    table = load("TestActivity.apk")
    assert table.entries, "kaynak tablosu bos olmamali"
    assert table.strings is not None and table.strings.string_count > 0


def test_label_resource_resolves():
    with zipfile.ZipFile(apk("TestActivity.apk")) as zf:
        root = parse_axml(zf.read("AndroidManifest.xml"))
        table = ArscTable(zf.read("resources.arsc"))
    app = root.find("application")
    label = app.get("label")
    assert isinstance(label, ResourceRef)
    entry = table.resolve(label.res_id)
    assert entry is not None
    assert entry.value == "TestsAndroguardApplication"
    assert entry.type_name == "string"


def test_icon_resource_points_to_file():
    with zipfile.ZipFile(apk("a2dp.Vol_137.apk")) as zf:
        root = parse_axml(zf.read("AndroidManifest.xml"))
        table = ArscTable(zf.read("resources.arsc"))
        names = zf.namelist()
    icon_id = root.find("application").get("icon")
    assert isinstance(icon_id, ResourceRef)
    best = table.resolve(icon_id.res_id, prefer_density=True)
    assert best is not None and isinstance(best.value, str)
    assert best.value in names


def test_unknown_resource_returns_none():
    table = load("TestActivity.apk")
    assert table.resolve(0x7F999999) is None


def test_broken_table_raises():
    from ankapk.arsc import ArscError

    with pytest.raises(ArscError):
        ArscTable(b"\x02\x00\x0c\x00\xff\xff\xff\xff")
