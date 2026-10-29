"""Uctan uca APK analizi testleri (gercek APK dosyalari)."""

from __future__ import annotations

import hashlib

import pytest

from ankapk.analyze import ApkError, analyze_apk, analyze_path
from conftest import apk

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def test_simple_apk_metadata():
    info = analyze_path(apk("TestActivity.apk"))
    assert info.package == "tests.androguard"
    assert info.label == "TestsAndroguardApplication"
    assert info.version_name == "1.0"
    assert info.version_code == 1
    assert info.min_sdk == 9
    assert info.launcher_activity == "TestActivity"
    assert info.dex_files == ["classes.dex"]
    assert info.native_abis == []
    assert "v1" in info.signature_schemes
    assert info.size > 0 and len(info.sha256) == 64


def test_icon_bytes_are_real_png():
    info = analyze_path(apk("TestActivity.apk"))
    assert info.icon is not None
    assert info.icon.data.startswith(PNG_MAGIC)
    assert info.icon.path.endswith(".png")


def test_icon_matches_manifest_resource():
    """Manifest'teki ic_launcher kaynagi cozulmeli ve gercek PNG olmali."""
    import zipfile
    info = analyze_path(apk("a2dp.Vol_137.apk"))
    assert info.icon is not None
    assert info.icon.path == "res/drawable-xhdpi-v4/ic_launcher.png"
    assert info.icon.data.startswith(PNG_MAGIC)
    with zipfile.ZipFile(apk("a2dp.Vol_137.apk")) as zf:
        assert info.icon.data == zf.read(info.icon.path)


def test_real_app_permissions_and_label():
    info = analyze_path(apk("a2dp.Vol_137.apk"))
    assert info.package == "a2dp.Vol"
    assert info.label == "A2DP Volume"
    assert info.version_code == 137
    names = [p.name for p in info.permissions]
    assert "android.permission.BLUETOOTH" in names
    bluetooth = next(p for p in info.permissions if p.name == "android.permission.BLUETOOTH")
    assert bluetooth.level == "info"
    assert bluetooth.label  # Turkce aciklama bos degil


def test_sensitive_permission_is_flagged():
    info = analyze_path(apk("com.politedroid_4.apk"))
    labels = {p.label: p.level for p in info.permissions}
    assert labels["Takvimi okuma"] == "sensitive"


def test_stripped_manifest_label_comes_from_resources():
    info = analyze_path(apk("AndroidManifest_ShortName.apk"))
    assert info.package == "com.android.galaxy4"
    assert info.label == "galaxy4"
    assert info.label_resource is True


def test_native_abis_are_detected_and_warned():
    info = analyze_path(apk("golden-aligned-v2v3-out.apk"))
    assert info.native_abis == ["armeabi"]
    assert any("x86_64" in w for w in info.warnings)


def test_signature_schemes():
    v1 = analyze_path(apk("golden-aligned-v1-out.apk"))
    assert v1.signature_schemes == ["v1"]
    v2 = analyze_path(apk("golden-aligned-v2v3-out.apk"))
    assert v2.signature_schemes == ["v2+"]


def test_debuggable_app_is_detected():
    info = analyze_path(apk("debuggable-boolean.apk"))
    app = info.manifest_xml.find("application")
    assert app.get("debuggable") in (True, 1)


def test_sha256_matches_file():
    path = apk("com.politedroid_4.apk")
    info = analyze_path(path)
    assert info.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()


def test_duplicate_permissions_are_kept_as_written():
    info = analyze_path(apk("duplicate.permisssions_9999999.apk"))
    assert len(info.permissions) >= 4
    assert info.version_code == 9999999


@pytest.mark.parametrize("name", ["empty-unsigned.apk", "multidex.apk"])
def test_files_without_manifest_are_rejected(name):
    with pytest.raises(ApkError):
        analyze_path(apk(name))


def test_not_a_zip_is_rejected():
    with pytest.raises(ApkError):
        analyze_apk(b"bu bir apk degil")


def test_missing_file_is_rejected(tmp_path):
    with pytest.raises(ApkError):
        analyze_path(tmp_path / "yok.apk")


def test_zip_without_manifest_is_rejected(tmp_path):
    import zipfile

    target = tmp_path / "bos.apk"
    with zipfile.ZipFile(target, "w") as zf:
        zf.writestr("classes.dex", b"dex\n035\x00")
    with pytest.raises(ApkError):
        analyze_path(target)


def test_analyze_from_bytes_matches_path():
    path = apk("TestActivity.apk")
    from_bytes = analyze_apk(path.read_bytes())
    from_path = analyze_path(path)
    assert from_bytes.package == from_path.package
    assert from_bytes.sha256 == from_path.sha256
