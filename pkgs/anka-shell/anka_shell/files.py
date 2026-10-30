"""Anka Dosyalar: sade dosya yoneticisi (GTK4)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

PLACES = [
    ("Ev", "user-home"),
    ("Masaüstü", "user-desktop"),
    ("Belgeler", "folder-documents"),
    ("İndirilenler", "folder-downloads"),
    ("Resimler", "folder-pictures"),
    ("Android (APK)", "package-x-generic"),
]


def _icon_for(path: Path) -> str:
    if path.is_dir():
        return "folder"
    suffix = path.suffix.lower()
    return {
        ".apk": "package-x-generic",
        ".png": "image-x-generic",
        ".jpg": "image-x-generic",
        ".pdf": "x-office-document",
        ".txt": "text-x-generic",
        ".mp4": "video-x-generic",
        ".mp3": "audio-x-generic",
        ".zip": "package-x-generic",
    }.get(suffix, "text-x-generic")


def _place_path(label: str) -> Path:
    home = Path.home()
    android = home / "Android"
    return {
        "Ev": home,
        "Masaüstü": home / "Desktop",
        "Belgeler": home / "Documents",
        "İndirilenler": home / "Downloads",
        "Resimler": home / "Pictures",
        "Android (APK)": android / "apk" if android.is_dir() else android,
    }.get(label, home)


class FilesWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application, start: Optional[Path] = None) -> None:
        super().__init__(application=app, title="Dosyalar")
        self.set_default_size(900, 600)
        self.current = Path(start or Path.home())

        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.set_child(root)

        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        sidebar.add_css_class("sidebar")
        sidebar.set_size_request(190, -1)
        root.append(sidebar)
        for label, icon in PLACES:
            button = Gtk.Button(label=label)
            button.add_css_class("sidebar-item")
            button.set_halign(Gtk.Align.FILL)
            button.connect("clicked", lambda _b, p=_place_path(label): self.open_path(p))
            sidebar.append(button)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        right.set_hexpand(True)
        root.append(right)

        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        bar.add_css_class("toolbar")
        right.append(bar)
        up = Gtk.Button(label="↑")
        up.set_tooltip_text("Üst klasör")
        up.connect("clicked", lambda *_: self.open_path(self.current.parent))
        bar.append(up)
        self.path_label = Gtk.Label(label=str(self.current))
        self.path_label.set_hexpand(True)
        self.path_label.set_xalign(0)
        bar.append(self.path_label)

        scroller = Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        self.listbox = Gtk.ListBox()
        self.listbox.add_css_class("file-list")
        self.listbox.connect("row-activated", self._row_activated)
        scroller.set_child(self.listbox)
        right.append(scroller)

        self.open_path(self.current)

    def open_path(self, path: Path) -> None:
        try:
            path = path.expanduser()
            entries = sorted(path.iterdir(),
                             key=lambda p: (not p.is_dir(), p.name.casefold()))
        except (OSError, PermissionError):
            return
        self.current = path
        self.path_label.set_text(str(path))
        child = self.listbox.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.listbox.remove(child)
            child = nxt
        for entry in entries:
            row = Gtk.ListBoxRow()
            row.path = entry  # type: ignore[attr-defined]
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            image = Gtk.Image.new_from_icon_name(_icon_for(entry))
            image.set_pixel_size(24)
            box.append(image)
            label = Gtk.Label(label=entry.name)
            label.set_xalign(0)
            label.set_hexpand(True)
            box.append(label)
            if entry.is_dir():
                try:
                    count = len(list(entry.iterdir()))
                    badge = Gtk.Label(label=str(count))
                    badge.add_css_class("badge-info")
                    box.append(badge)
                except OSError:
                    pass
            row.set_child(box)
            if entry.name.startswith("."):
                row.set_visible(False)
            self.listbox.append(row)

    def _row_activated(self, _list, row: Gtk.ListBoxRow) -> None:
        path = getattr(row, "path", None)
        if path is None:
            return
        if path.is_dir():
            self.open_path(path)
        elif path.suffix.lower() == ".apk":
            try:
                subprocess.Popen(["anka-shell", str(path)], start_new_session=True)
            except OSError:
                pass
        else:
            try:
                subprocess.Popen(["xdg-open", str(path)], start_new_session=True,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                pass


class FilesApplication(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id="org.anka.Files")

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        from anka_shell.theme import css
        provider = Gtk.CssProvider()
        provider.load_from_data(css().encode("utf-8"))
        from gi.repository import Gdk
        display = Gdk.Display.get_default()
        if display:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def do_activate(self) -> None:
        start = None
        if len(sys.argv) > 1:
            candidate = Path(sys.argv[1]).expanduser()
            start = candidate if candidate.exists() else None
        window = FilesWindow(self, start)
        window.present()


def main() -> int:
    return FilesApplication().run(sys.argv)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
