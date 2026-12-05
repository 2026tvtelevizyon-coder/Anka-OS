"""Masaustu modeli (simgeler, yerlesim, gorev cubugu) testleri - GTK gerekmez."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from anka_shell import desktop_model


def test_pinned_items_exist_with_icons():
    items = desktop_model.build_items(directory=Path("/nonexistent"))
    names = [i.name for i in items]
    assert "Uygulamalar" in names
    assert "APK Kur" in names
    assert all(i.icon for i in items)
    launcher = desktop_model.find_item(items, "Uygulamalar")
    assert launcher is not None and launcher.action == "launcher"
    assert launcher.launchable()


def test_desktop_folder_scan(tmp_path):
    (tmp_path / "notlar.txt").write_text("x")
    (tmp_path / "Klasör").mkdir()
    (tmp_path / "uygulama.apk").write_bytes(b"PK\x03\x04")
    (tmp_path / "Kısayol.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=Kısayol\nExec=/bin/true\nIcon=folder\n")
    items = desktop_model.scan_desktop_folder(tmp_path)
    names = {i.name for i in items}
    assert "Klasör" in names
    assert "uygulama" in names          # .apk simgeye donusur
    assert "Kısayol" in names
    assert not any(i.name == "notlar.txt" for i in items)


def test_apk_item_opens_installer(tmp_path):
    (tmp_path / "test.apk").write_bytes(b"PK")
    item = desktop_model.scan_desktop_folder(tmp_path)[0]
    assert item.command[0] == "anka-shell"
    assert item.command[1].endswith("test.apk")
    assert item.icon == "package-x-generic"


def test_broken_desktop_file_is_ignored(tmp_path):
    (tmp_path / "bozuk.desktop").write_text("bu gecerli degil\n")
    assert desktop_model.scan_desktop_folder(tmp_path) == []


def test_missing_folder_returns_empty():
    assert desktop_model.scan_desktop_folder(Path("/yok/boyle/bir/yer")) == []


def test_grid_positions_fill_column_first():
    # 3 satir: simgeler once asagi, sonra yandaki sutuna (Windows davranisi)
    assert desktop_model.grid_positions(5, 3) == [
        (0, 0), (0, 1), (0, 2), (1, 0), (1, 1)
    ]


def test_pixel_position_uses_margins():
    assert desktop_model.pixel_position(0, 0) == (desktop_model.MARGIN_X, desktop_model.MARGIN_Y)
    x, y = desktop_model.pixel_position(2, 1)
    assert x > desktop_model.MARGIN_X and y > desktop_model.MARGIN_Y


def test_rows_for_height():
    assert desktop_model.rows_for_height(800) >= 6
    assert desktop_model.rows_for_height(100) == 1


def test_context_menu_has_expected_actions():
    actions = [a for _label, a in desktop_model.context_menu_items()]
    for expected in ("launcher", "new-folder", "wallpaper", "refresh", "settings"):
        assert expected in actions


def test_taskbar_pinned_copies_are_independent():
    first = desktop_model.taskbar_pinned()
    first[0]["name"] = "degisti"
    assert desktop_model.taskbar_pinned()[0]["name"] != "degisti"
    assert all(item["command"] for item in desktop_model.taskbar_pinned())


def test_clock_text_and_tooltip_turkish():
    moment = datetime(2026, 10, 30, 18, 5)
    assert desktop_model.clock_text(moment) == "18:05"
    tooltip = desktop_model.clock_tooltip(moment)
    assert "Ekim" in tooltip and "Cuma" in tooltip


def test_find_item():
    items = desktop_model.build_items(directory=Path("/nonexistent"))
    assert desktop_model.find_item(items, "Ayarlar") is not None
    assert desktop_model.find_item(items, "yok") is None
