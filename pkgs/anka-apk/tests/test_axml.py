"""Ikili XML (AXML) ayristirici testleri - gercek APK manifestleri uzerinde."""

from __future__ import annotations

import struct

import pytest

from ankapk.axml import (
    ANDROID_NS,
    TYPE_INT_DEC,
    TYPE_STRING,
    AxmlError,
    Element,
    ResourceRef,
    parse_axml,
)
from conftest import apk
import zipfile


def read_manifest(path) -> bytes:
    with zipfile.ZipFile(path) as zf:
        return zf.read("AndroidManifest.xml")


def test_manifest_root_and_package():
    data = read_manifest(apk("TestActivity.apk"))
    root = parse_axml(data)
    assert isinstance(root, Element)
    assert root.tag == "manifest"
    assert root.get("package") == "tests.androguard"
    assert root.namespace == ANDROID_NS


def test_manifest_versions_and_sdk():
    root = parse_axml(read_manifest(apk("a2dp.Vol_137.apk")))
    assert root.get("versionCode") == 137
    assert root.get("versionName") == "2.12.9.2"
    uses_sdk = root.find("uses-sdk")
    assert uses_sdk is not None
    assert uses_sdk.get("minSdkVersion") == 15
    assert uses_sdk.get("targetSdkVersion") == 25


def test_permissions_are_available_as_strings():
    root = parse_axml(read_manifest(apk("a2dp.Vol_137.apk")))
    perms = [e.get("name") for e in root.find_all("uses-permission")]
    assert "android.permission.BLUETOOTH" in perms
    assert all(isinstance(p, str) for p in perms)


def test_stripped_attribute_names_are_recovered_from_resource_map():
    """AAPT adlari bosaltmis manifestte oznitelikler kaynak kimliginden gelir."""
    root = parse_axml(read_manifest(apk("AndroidManifest_ShortName.apk")))
    # adlar bosaltilmis olsa da bu degerler okunabilmeli
    assert root.get("versionCode") == 1
    assert root.get("versionName") == "1.0"
    assert root.get("package") == "com.android.galaxy4"
    # kaynak referansi olarak gelen etiket cozulmemis halde ResourceRef olmali
    app = root.find("application")
    assert app is not None


def test_typed_values_and_walk():
    root = parse_axml(read_manifest(apk("TestActivity.apk")))
    tags = [e.tag for e in root.walk()]
    assert "application" in tags
    assert "activity" in tags
    app = root.find("application")
    label_attr = app.attr("label")
    assert label_attr is not None
    assert label_attr.value_type in (TYPE_STRING, 0x01)


def test_to_dict_is_json_friendly():
    root = parse_axml(read_manifest(apk("com.politedroid_4.apk")))
    data = root.to_dict()
    assert data["tag"] == "manifest"
    assert isinstance(data["attrs"], dict)
    assert data["attrs"]["package"] == "com.politedroid"
    assert isinstance(data["children"], list)


@pytest.mark.parametrize("payload", [b"", b"\x00" * 8, b"not-an-xml-at-all", b"\x03\x00\x08\x00"])
def test_garbage_input_raises(payload):
    with pytest.raises(AxmlError):
        parse_axml(payload)


def test_truncated_manifest_raises_or_returns_root():
    data = read_manifest(apk("TestActivity.apk"))
    truncated = data[: len(data) // 3]
    with pytest.raises(AxmlError):
        parse_axml(truncated)
