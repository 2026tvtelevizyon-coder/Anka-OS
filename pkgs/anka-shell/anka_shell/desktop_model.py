"""Masaustu modeli: simgeler, yerlesim ve sag tik menusu.

GTK'dan bagimsiz saf mantik; boylece ekransiz ortamda test edilebilir.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Optional, Sequence

from anka_shell import apps

# Masaustunde her zaman duran kisayollar (Windows'taki "Bu Bilgisayar" gibi)
# svg alanlari /usr/share/anka/icons altindaki Anka paketinden gelir
# (design/icons/paket -> Drive: ANKA-OS-Tum-Ikonlar-SVG.zip). Masaustu
# "Neon Cam", gorev cubugu "Duz" stilini kullanir.
PINNED: List[dict] = [
    {"name": "Uygulamalar", "icon": "view-app-grid-symbolic", "action": "launcher",
     "svg": "desktop-uygulamalar.svg"},
    {"name": "APK Kur", "icon": "package-x-generic", "command": ["anka-shell"],
     "svg": "desktop-apk.svg"},
    {"name": "Dosyalar", "icon": "system-file-manager", "command": ["anka-files"],
     "svg": "desktop-dosyalar.svg"},
    {"name": "Ayarlar", "icon": "preferences-system", "command": ["anka-settings"],
     "svg": "desktop-ayarlar.svg"},
    {"name": "Terminal", "icon": "utilities-terminal", "command": ["foot"],
     "svg": "desktop-terminal.svg"},
]

# Gorev cubuguna sabitlenen uygulamalar
TASKBAR_PINNED: List[dict] = [
    {"name": "Dosyalar", "command": ["anka-files"], "icon": "system-file-manager",
     "svg": "files.svg"},
    {"name": "Firefox", "command": ["firefox-esr"], "icon": "firefox-esr",
     "svg": "browser.svg"},
    {"name": "Terminal", "command": ["foot"], "icon": "utilities-terminal",
     "svg": "terminal.svg"},
    {"name": "APK Kur", "command": ["anka-shell"], "icon": "package-x-generic",
     "svg": "apk.svg"},
]

CONTEXT_MENU = [
    ("Uygulamalar", "launcher"),
    ("Yeni klasör", "new-folder"),
    ("Duvar kağıdını değiştir", "wallpaper"),
    ("Masaüstünü yenile", "refresh"),
    ("Ayarlar", "settings"),
]

DESKTOP_DIR = Path.home() / "Desktop"
ICON_CELL_W = 104
ICON_CELL_H = 100
MARGIN_X = 24
MARGIN_Y = 24


@dataclass
class DesktopItem:
    """Masaustunde tek bir simge."""

    name: str
    icon: str = "application-x-executable"
    command: List[str] = field(default_factory=list)
    action: str = ""          # launcher | settings | wallpaper ...
    path: Optional[Path] = None
    is_app: bool = False
    svg: str = ""             # /usr/share/anka/icons altindaki Anka simgesi

    def launchable(self) -> bool:
        return bool(self.command) or bool(self.action)


def from_app_entry(entry: apps.AppEntry) -> DesktopItem:
    return DesktopItem(
        name=entry.name,
        icon=entry.icon or "application-x-executable",
        command=apps.launch_command(entry),
        path=entry.path,
        is_app=True,
    )


def scan_desktop_folder(directory: Optional[Path] = None) -> List[DesktopItem]:
    """~/Desktop icindeki .desktop, .apk ve klasorleri simgeye cevirir."""
    directory = directory or DESKTOP_DIR
    items: List[DesktopItem] = []
    if not directory.is_dir():
        return items
    for path in sorted(directory.iterdir(), key=lambda p: p.name.casefold()):
        if path.suffix.lower() == ".desktop":
            entry = apps.parse_desktop_file(path)
            if entry is not None:
                items.append(from_app_entry(entry))
        elif path.suffix.lower() == ".apk":
            items.append(DesktopItem(
                name=path.stem,
                icon="package-x-generic",
                command=["anka-shell", str(path)],
                path=path,
            ))
        elif path.is_dir():
            items.append(DesktopItem(name=path.name, icon="folder", path=path))
    return items


def build_items(directory: Optional[Path] = None,
                include_pinned: bool = True) -> List[DesktopItem]:
    """Masaustu icerigi: sabit kisayollar + kullanici masaustu klasoru."""
    items: List[DesktopItem] = []
    if include_pinned:
        for pinned in PINNED:
            items.append(DesktopItem(
                name=pinned["name"],
                icon=pinned["icon"],
                command=list(pinned.get("command", [])),
                action=pinned.get("action", ""),
                svg=pinned.get("svg", ""),
            ))
    items.extend(scan_desktop_folder(directory))
    return items


def grid_positions(count: int, rows: int) -> List[tuple]:
    """Simgeleri Windows gibi once asagi, sonra sagdaki sutuna dizer."""
    rows = max(1, rows)
    return [(index // rows, index % rows) for index in range(count)]


def pixel_position(col: int, row: int) -> tuple:
    return (MARGIN_X + col * ICON_CELL_W, MARGIN_Y + row * ICON_CELL_H)


def rows_for_height(height: int) -> int:
    return max(1, (height - 2 * MARGIN_Y) // ICON_CELL_H)


def context_menu_items() -> List[tuple]:
    return list(CONTEXT_MENU)


def taskbar_pinned() -> List[dict]:
    return [dict(item) for item in TASKBAR_PINNED]


def clock_text(moment) -> str:
    """Gorev cubugu saati: 24 saat + Turkce kisa tarih."""
    return moment.strftime("%H:%M")


def clock_tooltip(moment) -> str:
    days = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
    months = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
              "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
    return f"{moment.day} {months[moment.month - 1]} {moment.year}, {days[moment.weekday()]}"


def find_item(items: Sequence[DesktopItem], name: str) -> Optional[DesktopItem]:
    return next((i for i in items if i.name == name), None)
