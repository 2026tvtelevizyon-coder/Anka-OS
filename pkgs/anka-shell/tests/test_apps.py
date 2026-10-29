"""Masaustu kabugu mantik testleri (GTK gerekmez)."""

from __future__ import annotations

from pathlib import Path

import pytest

from anka_shell import apps, theme

DESKTOP = """[Desktop Entry]
Type=Application
Name={name}
Comment={comment}
Exec={exec_line}
Icon={icon}
Categories={categories}
Keywords={keywords}
Terminal={terminal}
NoDisplay={nodisplay}
{extra}
"""


def write(path: Path, **kwargs) -> Path:
    defaults = dict(name="Uygulama", comment="", exec_line="/usr/bin/app %U", icon="app",
                    categories="Utility;", keywords="", terminal="false", nodisplay="false",
                    extra="")
    defaults.update(kwargs)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(DESKTOP.format(**defaults), encoding="utf-8")
    return path


@pytest.fixture
def dirs(tmp_path):
    system = tmp_path / "system"
    user = tmp_path / "user"
    system.mkdir()
    user.mkdir()
    return system, user


def test_scan_reads_basic_fields(dirs):
    system, user = dirs
    write(system / "edit.desktop", name="Metin Düzenleyici", comment="Yazı yaz",
          categories="Utility;TextEditor;", icon="accessories-text-editor")
    result = apps.scan([str(system)])
    assert len(result) == 1
    entry = result[0]
    assert entry.name == "Metin Düzenleyici"
    assert entry.icon == "accessories-text-editor"
    assert "TextEditor" in entry.categories
    assert not entry.no_display


def test_nodisplay_entries_are_skipped(dirs):
    system, _ = dirs
    write(system / "hidden.desktop", nodisplay="true")
    write(system / "shown.desktop", name="Görünür")
    names = [e.name for e in apps.scan([str(system)])]
    assert names == ["Görünür"]


def test_non_application_types_are_skipped(dirs):
    system, _ = dirs
    (system / "link.desktop").write_text("[Desktop Entry]\nType=Link\nName=Bağlantı\n")
    (system / "noheader.desktop").write_text("[Other]\nName=X\n")
    assert apps.scan([str(system)]) == []


def test_turkish_localisation_wins(dirs):
    system, _ = dirs
    write(system / "a.desktop", extra="Name[tr]=Dosya Yöneticisi\nComment[tr]=Dosyalara bak")
    entry = apps.scan([str(system)])[0]
    assert entry.name == "Dosya Yöneticisi"
    assert entry.comment == "Dosyalara bak"


def test_user_directory_overrides_system(dirs):
    system, user = dirs
    write(system / "same.desktop", name="Sistem Sürümü")
    write(user / "same.desktop", name="Kullanıcı Sürümü")
    result = apps.scan([str(user), str(system)])
    assert [e.name for e in result] == ["Kullanıcı Sürümü"]


def test_android_entries_are_marked(dirs):
    system, _ = dirs
    write(system / "anka-apk-com-example-app.desktop",
          name="Örnek", exec_line="/usr/bin/anka-android run com.example.app",
          extra="X-Anka-Source=apk")
    entry = apps.scan([str(system)])[0]
    assert entry.is_android
    assert apps.grouped([entry]).keys() == {"Android"}


def test_search_ranking_prefers_prefix():
    mk = lambda name: apps.AppEntry(desktop_id=name, name=name)  # noqa: E731
    entries = [mk("Metin"), mk("Gelişmiş Metin"), mk("Tema")]
    assert [e.name for e in apps.search(entries, "met")] == ["Metin", "Gelişmiş Metin"]
    assert apps.search(entries, "") == entries
    assert apps.search(entries, "zzz") == []


def test_search_checks_keywords_and_categories():
    entry = apps.AppEntry(desktop_id="x", name="Uygulama", keywords=["tarayıcı"],
                          categories=["Network"])
    assert apps.search([entry], "tarayıcı")
    assert apps.search([entry], "network")


def test_launch_command_strips_field_codes():
    entry = apps.AppEntry(desktop_id="x", name="X",
                          exec_line="/usr/bin/app --flag %U %f")
    assert apps.launch_command(entry) == ["/usr/bin/app", "--flag"]


def test_launch_command_handles_quotes():
    entry = apps.AppEntry(desktop_id="x", name="X",
                          exec_line='/usr/bin/app "iki kelime" --x')
    assert apps.launch_command(entry) == ["/usr/bin/app", "iki kelime", "--x"]


def test_icon_path_resolution(tmp_path):
    icon_dir = tmp_path / "hicolor" / "256x256" / "apps"
    icon_dir.mkdir(parents=True)
    (icon_dir / "uygulama.png").write_bytes(b"\x89PNG")
    entry = apps.AppEntry(desktop_id="x", name="X", icon="uygulama")
    assert apps.icon_path_for(entry, [str(tmp_path / "hicolor")]).endswith("uygulama.png")
    assert apps.icon_path_for(apps.AppEntry("x", "X", icon="yok"), [str(tmp_path)]) is None


def test_grouped_by_category():
    entries = [apps.AppEntry("a", "A", categories=["Graphics"]),
               apps.AppEntry("b", "B", categories=["Graphics", "GTK"])]
    groups = apps.grouped(entries)
    assert set(groups) == {"Graphics"}


def test_theme_css_is_complete():
    css = theme.css()
    assert "background-color: #11131a" in css
    assert "{text}" not in css and "{{" not in css
    for key in ("accent", "surface", "radius"):
        assert theme.TOKENS[key]
