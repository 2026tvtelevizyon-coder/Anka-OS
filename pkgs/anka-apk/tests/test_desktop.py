"""Masaustu kisayolu ve simge uretimi testleri."""

from __future__ import annotations

from ankapk.analyze import analyze_path
from ankapk.desktop import (
    app_id,
    desktop_file_name,
    install_entry,
    remove_entry,
    render_desktop_entry,
)
from conftest import apk


def test_app_id_is_filesystem_safe():
    assert app_id("com.example.app") == "anka-apk-com-example-app"
    assert "/" not in app_id("a/b")
    assert desktop_file_name("a.b").endswith(".desktop")


def test_rendered_entry_has_required_keys():
    info = analyze_path(apk("TestActivity.apk"))
    text = render_desktop_entry(info, "/tmp/icon.png")
    assert text.startswith("[Desktop Entry]")
    assert "Type=Application" in text
    assert "Name=TestsAndroguardApplication" in text
    assert "Exec=anka-android run tests.androguard" in text
    assert "Icon=/tmp/icon.png" in text
    assert "X-Anka-Package=tests.androguard" in text
    assert "Categories=Android;" in text
    # kaldirma eylemi
    assert "[Desktop Action uninstall]" in text
    assert "remove tests.androguard" in text


def test_install_and_remove_roundtrip(tmp_path):
    info = analyze_path(apk("a2dp.Vol_137.apk"))
    apps = tmp_path / "applications"
    icons = tmp_path / "icons"
    desktop, icon = install_entry(info, apps, icons)

    assert desktop.is_file() and icon is not None and icon.is_file()
    assert icon.read_bytes().startswith(b"\x89PNG")
    assert "Exec=anka-android run a2dp.Vol" in desktop.read_text()
    assert desktop.stat().st_mode & 0o111, "desktop dosyasi calistirilabilir olmali"

    removed = remove_entry("a2dp.Vol", apps, icons)
    assert desktop in removed and icon in removed
    assert not desktop.exists() and not icon.exists()


def test_remove_entry_is_idempotent(tmp_path):
    assert remove_entry("yok.paket", tmp_path / "a", tmp_path / "i") == []


def test_missing_icon_still_produces_entry(tmp_path):
    info = analyze_path(apk("golden-aligned-v1-out.apk"))  # simgesi yok
    assert info.icon is None
    desktop, icon = install_entry(info, tmp_path / "a", tmp_path / "i")
    assert icon is None
    assert desktop.is_file()
    assert "Icon=android-android.appsecurity.cts.tinyapp" in desktop.read_text()


def test_newlines_in_label_are_sanitised(tmp_path):
    info = analyze_path(apk("TestActivity.apk"))
    info.label = "kötü\nad"
    text = render_desktop_entry(info, "/tmp/x.png")
    assert "Name=kötü ad" in text
