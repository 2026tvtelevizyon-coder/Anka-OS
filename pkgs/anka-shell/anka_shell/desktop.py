"""Anka masaustu: duvar kagidi, simgeler ve sag tik menusu (GTK4)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Callable, List, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

from anka_shell import apps, desktop_model  # noqa: E402

WALLPAPER_CANDIDATES = [
    "/usr/share/anka/branding/anka-wallpaper.png",
    "/usr/share/backgrounds/anka.png",
]


class DesktopIcon(Gtk.Widget):
    """Tek bir masaustu simgesi: gorsel + etiket, cift tikla calisir."""

    def __init__(self, item: desktop_model.DesktopItem, on_activate, on_context) -> None:
        super().__init__()
        self.item = item
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.add_css_class("desktop-icon")
        box.set_size_request(desktop_model.ICON_CELL_W - 8, desktop_model.ICON_CELL_H - 8)

        image = Gtk.Image()
        # Once Anka paketinin kendi simgesi (Neon Cam stili); yoksa tema.
        path = None
        if getattr(item, "svg", ""):
            cand = Path("/usr/share/anka/icons") / item.svg
            if cand.is_file():
                path = str(cand)
        if not path:
            path = apps.icon_path_for(apps.AppEntry(desktop_id="x", name=item.name, icon=item.icon))
        if path:
            image.set_from_file(path)
        else:
            image.set_from_icon_name(item.icon if item.icon else "application-x-executable")
        image.set_pixel_size(48)
        box.append(image)

        label = Gtk.Label(label=item.name)
        label.set_ellipsize(Pango.EllipsizeMode.END)
        label.set_max_width_chars(12)
        label.set_justify(Gtk.Justification.CENTER)
        label.add_css_class("desktop-icon-label")
        box.append(label)

        self.set_layout_manager(Gtk.BinLayout())
        box.set_parent(self)  # Gtk.Widget'te set_child yok; ebeveynleme boyle
        self.set_tooltip_text(item.name)

        click = Gtk.GestureClick()
        click.set_button(1)
        click.connect("released", self._on_click, on_activate)
        self.add_controller(click)

        right = Gtk.GestureClick()
        right.set_button(3)
        right.connect("pressed", lambda _g, _n, x, y, cb=on_context: cb(self.item, x, y))
        self.add_controller(right)

    def _on_click(self, gesture, _n_press: int, _x: float, _y: float, on_activate) -> None:
        # cift tiklama (Windows davranisi); tek tik sadece secer
        if gesture.get_current_event() is not None and _n_press >= 2:
            on_activate(self.item)


class DesktopWindow(Gtk.ApplicationWindow):
    """Tam ekran masaustu penceresi: duvar kagidi + simgeler + sag tik menu."""

    def __init__(self, app: Gtk.Application, on_launcher: Callable[[], None]) -> None:
        super().__init__(application=app, title="anka-desktop")
        self.set_decorated(False)
        self.on_launcher = on_launcher
        self.items: List[desktop_model.DesktopItem] = []
        self._popover: Optional[Gtk.Popover] = None

        self.root = Gtk.Overlay()
        self.set_child(self.root)

        self.background = Gtk.Box()
        self.background.add_css_class("desktop")
        self.background.set_hexpand(True)
        self.background.set_vexpand(True)
        self.root.set_child(self.background)

        wallpaper = self._wallpaper_path()
        if wallpaper:
            from gi.repository import GdkPixbuf  # noqa: F401  (GTK4 icinde gdk-pixbuf)
            try:
                texture = Gdk.Texture.new_from_filename(str(wallpaper))
                picture = Gtk.Picture.new_for_paintable(texture)
                picture.set_content_fit(Gtk.ContentFit.COVER)
                picture.set_hexpand(True)
                picture.set_vexpand(True)
                inner = Gtk.Overlay()
                inner.set_child(picture)
                self.background.append(inner)
            except Exception:  # noqa: BLE001 - duvar kagidi okunamazsa CSS arka plan kalir
                pass

        # simge katmani
        self.icon_layer = Gtk.Fixed()
        self.icon_layer.set_can_target(True)
        self.icon_layer.set_hexpand(True)
        self.icon_layer.set_vexpand(True)
        self.root.add_overlay(self.icon_layer)

        # bos alana sag tik
        right = Gtk.GestureClick()
        right.set_button(3)
        right.connect("pressed", self._on_background_right_click)
        self.icon_layer.add_controller(right)

        self.refresh()
        GLib.timeout_add_seconds(30, self._periodic_refresh)

    # -- icerik -------------------------------------------------------------
    def _wallpaper_path(self) -> Optional[Path]:
        for candidate in WALLPAPER_CANDIDATES:
            if Path(candidate).is_file():
                return Path(candidate)
        return None

    def refresh(self) -> None:
        child = self.icon_layer.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.icon_layer.remove(child)
            child = nxt
        self.items = desktop_model.build_items()
        height = self.get_height() or 800
        rows = desktop_model.rows_for_height(height)
        for item, (col, row) in zip(
            self.items, desktop_model.grid_positions(len(self.items), rows)
        ):
            widget = DesktopIcon(item, self.launch, self._item_context)
            x, y = desktop_model.pixel_position(col, row)
            self.icon_layer.put(widget, x, y)

    def _periodic_refresh(self) -> bool:
        # masaustu klasoru degistiyse (APK kopyalandi vb.) yenile
        current = [i.name for i in desktop_model.build_items()]
        if current != [i.name for i in self.items]:
            self.refresh()
        return True

    # -- eylemler -----------------------------------------------------------
    def launch(self, item: desktop_model.DesktopItem) -> None:
        if item.action == "launcher":
            self.on_launcher()
            return
        if item.action == "settings":
            subprocess.Popen(["anka-settings"], start_new_session=True)
            return
        if item.action == "wallpaper":
            self._change_wallpaper()
            return
        if item.command:
            try:
                subprocess.Popen(item.command, start_new_session=True)
            except OSError:
                pass

    def _change_wallpaper(self) -> None:
        candidates = [p for p in Path("/usr/share/anka/branding").glob("*.png")] \
            if Path("/usr/share/anka/branding").is_dir() else []
        if not candidates:
            return
        current = self._wallpaper_path()
        index = (candidates.index(current) + 1) % len(candidates) if current in candidates else 0
        try:
            subprocess.Popen(["swaybg", "-i", str(candidates[index])], start_new_session=True)
        except OSError:
            pass

    # -- sag tik ------------------------------------------------------------
    def _on_background_right_click(self, _gesture, _n_press: int, x: float, y: float) -> None:
        menu = Gtk.Popover()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.add_css_class("context-menu")
        for label, action in desktop_model.context_menu_items():
            button = Gtk.Button(label=label)
            button.add_css_class("context-item")
            button.set_halign(Gtk.Align.FILL)
            button.connect("clicked", self._context_action, action, menu)
            box.append(button)
        menu.set_child(box)
        menu.set_parent(self.icon_layer)
        menu.set_pointing_to(Gdk.Rectangle(x=int(x), y=int(y), width=1, height=1))
        menu.popup()
        self._popover = menu

    def _context_action(self, _button, action: str, popover: Gtk.Popover) -> None:
        popover.popdown()
        if action == "launcher":
            self.on_launcher()
        elif action == "new-folder":
            target = desktop_model.DESKTOP_DIR / "Yeni Klasör"
            index = 2
            while target.exists():
                target = desktop_model.DESKTOP_DIR / f"Yeni Klasör {index}"
                index += 1
            try:
                target.mkdir(parents=True, exist_ok=True)
                self.refresh()
            except OSError:
                pass
        elif action == "wallpaper":
            self._change_wallpaper()
        elif action == "refresh":
            self.refresh()
        elif action == "settings":
            subprocess.Popen(["anka-settings"], start_new_session=True)

    def _item_context(self, item: desktop_model.DesktopItem, x: float, y: float) -> None:
        menu = Gtk.Popover()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.add_css_class("context-menu")
        open_btn = Gtk.Button(label="Aç")
        open_btn.connect("clicked", lambda *_: (menu.popdown(), self.launch(item)))
        box.append(open_btn)
        if item.path is not None:
            reveal = Gtk.Button(label="Dosya konumunu aç")
            reveal.connect("clicked", lambda *_: self._reveal(item.path, menu))
            box.append(reveal)
        menu.set_child(box)
        menu.set_parent(self.icon_layer)
        menu.set_pointing_to(Gdk.Rectangle(x=int(x), y=int(y), width=1, height=1))
        menu.popup()

    def _reveal(self, path: Path, menu: Gtk.Popover) -> None:
        menu.popdown()
        try:
            subprocess.Popen(["anka-files", str(path.parent)], start_new_session=True)
        except OSError:
            pass
