"""Anka gorev cubugu: altta Windows benzeri serit.

Solda Anka dugmesi ve sabitlenmis uygulamalar, ortada acik pencereler,
sagda durum gostergesi ve saat.
"""

from __future__ import annotations

import subprocess
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

try:  # SVG simgeler icin (yoksa etiketlere dusulur)
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf  # noqa: E402
except (ValueError, ImportError):  # pragma: no cover
    GdkPixbuf = None  # type: ignore

from anka_shell import desktop_model  # noqa: E402

ICON_DIR = Path("/usr/share/anka/icons")


def _svg_image(name: str, size: int = 20) -> Optional[Gtk.Image]:
    """SVG simgeyi yukler; basarisizsa None (kabuk etiketle devam eder)."""
    if not name or GdkPixbuf is None:
        return None
    path = ICON_DIR / name
    if not path.exists():
        return None
    try:
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_size(str(path), size, size)
    except Exception:  # noqa: BLE001 - bozuk/eksik simge
        return None
    return Gtk.Image.new_from_pixbuf(pixbuf)


def _spawn(command: List[str]) -> None:
    try:
        subprocess.Popen(command, start_new_session=True)
    except OSError:
        pass


class Taskbar(Gtk.Window):
    def __init__(self, app: Gtk.Application, on_launcher: Callable[[], None]) -> None:
        super().__init__(application=app, title="anka-taskbar")
        self.set_decorated(False)
        self.set_resizable(False)
        try:
            display = Gdk.Display.get_default()
            monitor = display.get_monitors().get_item(0) if display else None
            width = monitor.get_geometry().width if monitor else 1280
        except Exception:  # noqa: BLE001
            width = 1280
        self.set_default_size(width, 48)

        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        bar.add_css_class("taskbar")
        self.set_child(bar)

        start = Gtk.Button()
        start.add_css_class("taskbar-start")
        start_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        logo = _svg_image("anka-start.svg", 20)
        if logo is not None:
            start_box.append(logo)
        start_box.append(Gtk.Label(label="Anka"))
        start.set_child(start_box)
        start.set_tooltip_text("Uygulamalar (Başlat)")
        start.connect("clicked", lambda *_: on_launcher())
        bar.append(start)

        sep = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        sep.add_css_class("taskbar-sep")
        bar.append(sep)

        self.pinned_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        bar.append(self.pinned_box)
        for item in desktop_model.taskbar_pinned():
            button = Gtk.Button()
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            img = _svg_image(item.get("svg", ""), 20)
            if img is not None:
                box.append(img)
            box.append(Gtk.Label(label=item["name"]))
            button.set_child(box)
            button.add_css_class("taskbar-app")
            button.set_tooltip_text(item["name"])
            button.connect("clicked", lambda _b, cmd=item["command"]: _spawn(cmd))
            self.pinned_box.append(button)

        self.window_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        bar.append(self.window_box)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        bar.append(spacer)

        show_desktop = Gtk.Button(label="▾")
        show_desktop.add_css_class("taskbar-app")
        show_desktop.set_tooltip_text("Masaüstünü göster")
        bar.append(show_desktop)

        tray = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        tray.add_css_class("taskbar-tray")
        for svg, tip in (("volume.svg", "Ses"),
                         ("network.svg", "Ağ"),
                         ("power.svg", "Güç")):
            tray_button = Gtk.Button()
            tray_icon = _svg_image(svg, 18)
            if tray_icon is not None:
                tray_button.set_child(tray_icon)
            tray_button.add_css_class("taskbar-tray-btn")
            tray_button.set_tooltip_text(tip)
            tray.append(tray_button)
        bar.append(tray)

        self.clock = Gtk.Label(label="")
        self.clock.add_css_class("taskbar-clock")
        bar.append(self.clock)
        self._tick()
        GLib.timeout_add_seconds(1, self._tick)

        # acik pencereleri izle (labwc/wlroots varsa)
        self._windows: List[str] = []
        GLib.timeout_add_seconds(5, self._refresh_windows)

    def _tick(self) -> bool:
        now = datetime.now()
        self.clock.set_text(desktop_model.clock_text(now))
        self.clock.set_tooltip_text(desktop_model.clock_tooltip(now))
        return True

    def _refresh_windows(self) -> bool:
        """labwc'de pencere listesi: wlrctl varsa basliklari gosterir."""
        titles = self._toplevel_titles()
        if titles != self._windows:
            self._windows = titles
            child = self.window_box.get_first_child()
            while child is not None:
                nxt = child.get_next_sibling()
                self.window_box.remove(child)
                child = nxt
            for title in titles:
                button = Gtk.Button(label=title[:22])
                button.add_css_class("taskbar-window")
                button.set_tooltip_text(title)
                self.window_box.append(button)
        return True

    @staticmethod
    def _toplevel_titles() -> List[str]:
        try:
            out = subprocess.run(["wlrctl", "toplevel", "list"], capture_output=True,
                                 text=True, timeout=3)
            if out.returncode == 0:
                return [line.strip() for line in out.stdout.splitlines() if line.strip()]
        except (OSError, subprocess.SubprocessError):
            pass
        return []
