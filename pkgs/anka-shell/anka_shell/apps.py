"""Uygulama kayitlari: .desktop dosyalarini tarama, arama ve siralama.

GTK'dan bagimsiz saf mantik; bu yuzden masaustu olmadan test edilebilir.
"""

from __future__ import annotations

import configparser
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Optional, Sequence

SYSTEM_DIRS = [
    "/usr/share/applications",
    "/usr/local/share/applications",
    "/var/lib/flatpak/exports/share/applications",
]
USER_DIR = Path.home() / ".local/share/applications"
SKIP_CATEGORIES = {"Settings", "System", "Screensaver"}
SKIP_IDS = {"anka-session.desktop", "anka-panel.desktop"}


@dataclass
class AppEntry:
    desktop_id: str
    name: str
    comment: str = ""
    exec_line: str = ""
    icon: str = ""
    categories: List[str] = field(default_factory=list)
    keywords: List[str] = field(default_factory=list)
    terminal: bool = False
    no_display: bool = False
    path: Optional[Path] = None
    source: str = "native"  # native | android

    @property
    def is_android(self) -> bool:
        return self.source == "android" or self.desktop_id.startswith("anka-apk-")

    def haystack(self) -> str:
        return " ".join([self.name, self.comment, self.desktop_id, " ".join(self.categories),
                         " ".join(self.keywords)]).lower()


def parse_desktop_file(path: Path) -> Optional[AppEntry]:
    """Tek bir .desktop dosyasini okur; gecersizse None."""
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str  # buyuk/kucuk harf korunur
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            parser.read_file(fh)
    except (OSError, configparser.Error):
        return None
    if not parser.has_section("Desktop Entry"):
        return None
    sec = parser["Desktop Entry"]
    if sec.get("Type", "Application") != "Application":
        return None
    name = _localised(sec, "Name") or path.stem
    if _as_bool(sec.get("NoDisplay", "")):
        return None
    return AppEntry(
        desktop_id=path.name,
        name=name,
        comment=_localised(sec, "Comment") or "",
        exec_line=sec.get("Exec", ""),
        icon=sec.get("Icon", ""),
        categories=[c for c in sec.get("Categories", "").split(";") if c],
        keywords=[k for k in sec.get("Keywords", "").split(";") if k],
        terminal=_as_bool(sec.get("Terminal", "")),
        no_display=False,
        path=path,
        source="android" if sec.get("X-Anka-Source") == "apk" else "native",
    )


def scan(dirs: Optional[Sequence[str]] = None) -> List[AppEntry]:
    """Uygulama dizinlerini tarar, ayni kimlikte kullanici dosyasi oncelikli."""
    if dirs is None:
        dirs = [str(USER_DIR)] + SYSTEM_DIRS
    seen: dict[str, AppEntry] = {}
    for directory in dirs:
        base = Path(directory)
        if not base.is_dir():
            continue
        for path in sorted(base.glob("*.desktop")):
            if path.name in SKIP_IDS or path.name in seen:
                continue
            entry = parse_desktop_file(path)
            if entry is not None:
                seen[path.name] = entry
    return sorted(seen.values(), key=lambda e: e.name.casefold())


def search(entries: Iterable[AppEntry], query: str) -> List[AppEntry]:
    """Basit ama ongorulebilir arama: onek > kelime basi > icinde."""
    q = query.strip().lower()
    if not q:
        return list(entries)
    scored = []
    for entry in entries:
        hay = entry.haystack()
        name = entry.name.lower()
        if name.startswith(q):
            score = 100
        elif q in [w for w in name.split()]:
            score = 80
        elif any(w.startswith(q) for w in name.split()):
            score = 70
        elif q in name:
            score = 60
        elif q in hay:
            score = 40
        else:
            continue
        scored.append((score, entry.name.casefold(), entry))
    return [e for _, _, e in sorted(scored, key=lambda t: (-t[0], t[1]))]


def launch_command(entry: AppEntry) -> List[str]:
    """.desktop Exec satirini argv listesine cevirir (alan kodlarini temizler)."""
    import shlex

    parts = shlex.split(entry.exec_line or "")
    cleaned: List[str] = []
    for part in parts:
        if part.startswith("%"):
            continue
        cleaned.append(part)
    return cleaned


def icon_path_for(entry: AppEntry, theme_dirs: Optional[Sequence[str]] = None) -> Optional[str]:
    """Simge adini dosya yoluna cevirir (tam yol verilmisse dogrudan dondurur)."""
    if not entry.icon:
        return None
    if entry.icon.startswith("/"):
        return entry.icon if Path(entry.icon).is_file() else None
    dirs = list(theme_dirs or ["/usr/share/icons/hicolor", "/usr/share/pixmaps"])
    sizes = ["256x256", "128x128", "64x64", "48x48", "scalable"]
    for base in dirs:
        for size in sizes:
            for ext in ("png", "svg", "xpm"):
                candidate = Path(base) / size / "apps" / f"{entry.icon}.{ext}"
                if candidate.is_file():
                    return str(candidate)
        direct = Path(base) / f"{entry.icon}.png"
        if direct.is_file():
            return str(direct)
    found = shutil.which(entry.icon)
    return found


def grouped(entries: Iterable[AppEntry]) -> dict:
    """Kategorilere gore gruplama (launcher sekmeleri icin)."""
    groups: dict[str, List[AppEntry]] = {}
    for entry in entries:
        key = "Android" if entry.is_android else _primary_category(entry.categories)
        groups.setdefault(key, []).append(entry)
    return dict(sorted(groups.items()))


def _primary_category(categories: Sequence[str]) -> str:
    for cat in categories:
        if cat not in ("GTK", "Qt", "KDE", "GNOME"):
            return cat
    return "Diğer"


def _localised(section, key: str) -> Optional[str]:
    """Once Turkce (_tr / tr), sonra varsayilan degeri dondurur."""
    for candidate in (f"{key}[tr]", f"{key}[tr_TR]", key):
        if candidate in section and section[candidate].strip():
            return section[candidate].strip()
    return None


def _as_bool(value: str) -> bool:
    return value.strip().lower() in ("true", "1", "yes")


def launch(entry: AppEntry) -> bool:
    """Uygulamayi baslatir; Android uygulamalari Waydroid uzerinden acilir."""
    import subprocess

    argv = launch_command(entry)
    if not argv:
        return False
    try:
        subprocess.Popen(argv, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         env={**os.environ})
    except OSError:
        return False
    return True
