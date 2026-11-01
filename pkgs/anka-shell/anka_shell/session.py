"""Anka oturumu: panel, baslatici, dock ve APK kurulum penceresi.

GTK4 uzerine kuruludur.  Wayland'de paneli ekrana sabitlemek icin varsa
gtk4-layer-shell kullanilir; yoksa normal pencere olarak acilir (labwc gibi
kompozitorlerde ust kenara yerlestirilir).
"""

from __future__ import annotations

import os
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402  # noqa: E402

from anka_shell import apps, theme  # noqa: E402
from anka_shell.desktop import DesktopWindow  # noqa: E402
from anka_shell.taskbar import Taskbar  # noqa: E402

APP_ID = "org.anka.Shell"
LAYER_SHELL = False
try:  # opsiyonel: paneli gercek bir panel gibi sabitler
    gi.require_version("Gtk4LayerShell", "1.0")
    from gi.repository import Gtk4LayerShell as LayerShell  # type: ignore

    LAYER_SHELL = True
except (ValueError, ImportError):  # pragma: no cover - ortama bagli
    LayerShell = None  # type: ignore


def _log(message: str) -> None:
    """Hata/olay mesajlarini stderr'e ve kalici gunluge yazar."""
    line = f"anka-shell: {message}"
    try:
        print(line, file=sys.stderr, flush=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        with open("/var/log/anka-shell.log", "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def _console(message: str) -> None:
    """Seri konsola isaret yazar (CI ekran testi bunu okur)."""
    try:
        with open("/dev/console", "w", encoding="utf-8") as fh:
            fh.write(message + "\n")
    except OSError:
        _log(message)


def load_css() -> None:
    try:
        provider = Gtk.CssProvider()
        css = theme.css()
        try:  # GTK4 imzasi: (data, length)
            provider.load_from_data(css.encode("utf-8"), -1)
        except TypeError:  # eski baglayicilar: tek arguman
            provider.load_from_data(css.encode("utf-8"))
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )
    except Exception as exc:  # noqa: BLE001 - tema hatasi oturumu dusurmesin
        _log(f"CSS yuklenemedi: {exc!r}")


def _image_for(entry: apps.AppEntry, size: int = 48) -> Gtk.Widget:
    path = apps.icon_path_for(entry)
    if path:
        image = Gtk.Image.new_from_file(path)
        image.set_pixel_size(size)
        return image
    if entry.icon and not entry.icon.startswith("/"):
        image = Gtk.Image.new_from_icon_name(entry.icon)
        image.set_pixel_size(size)
        return image
    image = Gtk.Image.new_from_icon_name("application-x-executable")
    image.set_pixel_size(size)
    return image


class AppTile(Gtk.FlowBoxChild):
    def __init__(self, entry: apps.AppEntry, on_activate) -> None:
        super().__init__()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.add_css_class("app-tile")
        box.append(_image_for(entry, 48))
        label = Gtk.Label(label=entry.name)
        label.set_ellipsize(Pango.EllipsizeMode.END)
        label.set_max_width_chars(14)
        label.set_justify(Gtk.Justification.CENTER)
        label.add_css_class("app-tile-label")
        box.append(label)
        self.entry = entry
        self.set_child(box)
        self.set_tooltip_text(entry.comment or entry.name)
        gesture = Gtk.GestureClick()
        gesture.connect("released", lambda *_: on_activate(entry))
        self.add_controller(gesture)


class Launcher(Gtk.ApplicationWindow):
    """Tam ekran uygulama izgarasi + arama."""

    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="anka-launcher")
        self.set_decorated(False)
        self.set_default_size(1100, 720)
        self.maximize()  # GTK4: set_maximized yok, pencere yontemi maximize()
        self.entries: List[apps.AppEntry] = []
        self._on_launch = None

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        root.add_css_class("launcher")
        root.set_margin_top(40)
        root.set_margin_bottom(40)
        root.set_margin_start(64)
        root.set_margin_end(64)
        self.set_child(root)

        title = Gtk.Label(label="Uygulamalar")
        title.add_css_class("title-1")
        title.set_halign(Gtk.Align.START)
        root.append(title)

        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text("Uygulama ara… (Android uygulamaları dahil)")
        self.search_entry.connect("search-changed", self._on_search)
        root.append(self.search_entry)

        scroller = Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.flow = Gtk.FlowBox()
        self.flow.set_valign(Gtk.Align.START)
        self.flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.flow.set_max_children_per_line(8)
        self.flow.set_row_spacing(8)
        self.flow.set_column_spacing(8)
        scroller.set_child(self.flow)
        root.append(scroller)

        self.empty_label = Gtk.Label(label="Sonuç yok")
        self.empty_label.add_css_class("subtitle")
        root.append(self.empty_label)

    # -- davranis -----------------------------------------------------------
    def set_entries(self, entries: List[apps.AppEntry]) -> None:
        self.entries = entries
        self._render(entries)

    def _render(self, entries: List[apps.AppEntry]) -> None:
        child = self.flow.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.flow.remove(child)
            child = nxt
        for entry in entries:
            self.flow.append(AppTile(entry, self._activate))
        self.empty_label.set_visible(not entries)

    def _on_search(self, entry: Gtk.SearchEntry) -> None:
        self._render(apps.search(self.entries, entry.get_text()))

    def _activate(self, entry: apps.AppEntry) -> None:
        apps.launch(entry)
        self.set_visible(False)

    def open(self) -> None:
        self._render(self.entries)
        self.search_entry.set_text("")
        self.set_visible(True)
        self.present()
        self.search_entry.grab_focus()


class Panel(Gtk.Window):
    """Ust panel: menü, saat, durum gostergeleri."""

    def __init__(self, app: Gtk.Application, on_launcher) -> None:
        super().__init__(application=app, title="anka-panel")
        self.set_decorated(False)
        self.set_resizable(False)
        # ekran genisligi kadar ince bir serit (layer-shell yoksa labwc kurali konumlandirir)
        try:
            display = Gdk.Display.get_default()
            monitor = display.get_monitors().get_item(0) if display else None
            width = monitor.get_geometry().width if monitor else 1280
        except Exception:  # noqa: BLE001
            width = 1280
        self.set_default_size(width, 44)
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        box.add_css_class("panel")
        self.set_child(box)

        start_button = Gtk.Button(label="Anka")
        start_button.connect("clicked", lambda *_: on_launcher())
        box.append(start_button)

        for label in ("Dosyalar", "Ayarlar"):
            btn = Gtk.Button(label=label)
            btn.connect("clicked", lambda _b, name=label: self._open_named(name))
            box.append(btn)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        box.append(spacer)

        self.status = Gtk.Label(label="Wayland")
        self.status.add_css_class("pill")
        box.append(self.status)

        self.clock_label = Gtk.Label(label="")
        self.clock_label.add_css_class("clock")
        box.append(self.clock_label)

        self._tick()
        GLib.timeout_add_seconds(1, self._tick)

        if LAYER_SHELL:
            try:  # pragma: no cover - ortama bagli
                LayerShell.init_for_window(self)
                LayerShell.set_namespace(self, "anka-panel")
                LayerShell.set_anchor(self, LayerShell.Edge.TOP, True)
                LayerShell.set_anchor(self, LayerShell.Edge.LEFT, True)
                LayerShell.set_anchor(self, LayerShell.Edge.RIGHT, True)
                LayerShell.set_exclusive_zone(self, 42)
            except Exception:  # noqa: BLE001 - eski surumlerde sessizce gec
                pass

    def _tick(self) -> bool:
        now = datetime.now()
        self.clock_label.set_text(now.strftime("%H:%M"))
        self.set_tooltip_text(now.strftime("%d.%m.%Y, %A"))
        return True

    def _open_named(self, name: str) -> None:
        target = {"Dosyalar": "anka-files", "Ayarlar": "anka-settings"}.get(name)
        if target:
            for entry in apps.scan():
                if entry.exec_line.split(" ")[0].endswith(target):
                    apps.launch(entry)
                    return


class ApkInstallerWindow(Gtk.ApplicationWindow):
    """.apk dosyasini inceleyip kuran sihirbaz."""

    def __init__(self, app: Gtk.Application, path: Path) -> None:
        super().__init__(application=app, title="Anka Paketçisi")
        self.set_default_size(560, 620)
        self.path = Path(path)
        self.info = None
        self.report = None

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        root.set_margin_top(22)
        root.set_margin_bottom(22)
        root.set_margin_start(22)
        root.set_margin_end(22)
        self.set_child(root)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        root.append(header)

        self.icon_image = Gtk.Image.new_from_icon_name("package-x-generic")
        self.icon_image.set_pixel_size(72)
        header.append(self.icon_image)

        text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        text_box.set_hexpand(True)
        self.title_label = Gtk.Label(label=self.path.name)
        self.title_label.add_css_class("title-1")
        self.title_label.set_halign(Gtk.Align.START)
        self.title_label.set_wrap(True)
        text_box.append(self.title_label)
        self.subtitle = Gtk.Label(label="İnceleniyor…")
        self.subtitle.add_css_class("subtitle")
        self.subtitle.set_halign(Gtk.Align.START)
        self.subtitle.set_wrap(True)
        text_box.append(self.subtitle)
        header.append(text_box)

        self.details = Gtk.Label(label="")
        self.details.add_css_class("card")
        self.details.set_wrap(True)
        self.details.set_xalign(0)
        self.details.set_selectable(True)
        root.append(self.details)

        self.permissions_label = Gtk.Label(label="")
        self.permissions_label.set_xalign(0)
        self.permissions_label.set_wrap(True)
        root.append(self.permissions_label)

        self.progress = Gtk.ProgressBar()
        self.progress.set_visible(False)
        root.append(self.progress)

        self.status = Gtk.Label(label="")
        self.status.add_css_class("progress-label")
        self.status.set_xalign(0)
        self.status.set_wrap(True)
        root.append(self.status)

        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        buttons.set_halign(Gtk.Align.END)
        self.cancel = Gtk.Button(label="Vazgeç")
        self.cancel.connect("clicked", lambda *_: self.close())
        buttons.append(self.cancel)
        self.install = Gtk.Button(label="Kur")
        self.install.add_css_class("button-primary")
        self.install.set_sensitive(False)
        self.install.connect("clicked", self._install_clicked)
        buttons.append(self.install)
        root.append(buttons)

        threading.Thread(target=self._analyze, daemon=True).start()

    # -- analiz (arka plan) -------------------------------------------------
    def _analyze(self) -> None:
        try:
            from ankapk.analyze import analyze_path
            from ankapk.compat import assess

            info = analyze_path(self.path)
            report = assess(info)
            GLib.idle_add(self._show_info, info, report)
        except Exception as exc:  # noqa: BLE001 - kullaniciya gosterilir
            GLib.idle_add(self._show_error, str(exc))

    def _show_info(self, info, report) -> bool:
        self.info, self.report = info, report
        self.title_label.set_text(info.label)
        self.subtitle.set_text(f"{info.package} · sürüm {info.version_name} · "
                               f"{info.size / 1048576:.1f} MB")
        if info.icon is not None:
            try:
                loader = Gdk.Texture.new_from_bytes(GLib.Bytes.new(info.icon.data))
                self.icon_image.set_from_paintable(loader)
                self.icon_image.set_pixel_size(72)
            except Exception:  # noqa: BLE001 - bozuk simge
                pass
        sdk = f"Android API {info.min_sdk or '?'}+"
        abis = ", ".join(info.native_abis) or "saf Java/Kotlin"
        self.details.set_text(
            f"Paket: {info.package}\n"
            f"Sürüm: {info.version_name} ({info.version_code})\n"
            f"Gereksinim: {sdk} · {abis}\n"
            f"İmza: {', '.join(info.signature_schemes) or 'imzasız'}\n"
            f"Başlatıcı: {info.launcher_activity or 'yok'}"
        )
        if info.permissions:
            lines = [("▲" if p.level == "sensitive" else "•") + " " + p.label
                     for p in info.permissions[:12]]
            self.permissions_label.set_text("İzinler:\n" + "\n".join(lines))
        else:
            self.permissions_label.set_text("Özel izin istemiyor.")

        problems = [f.message for f in report.blockers]
        if problems:
            self.status.set_text("Kurulamaz: " + "; ".join(problems))
            self.install.set_sensitive(False)
        else:
            warnings = [f.message for f in report.warnings]
            self.status.set_text("\n".join(warnings) if warnings else "Kuruluma hazır.")
            self.install.set_sensitive(True)
        return False

    def _show_error(self, message: str) -> bool:
        self.subtitle.set_text("Bu dosya kurulamıyor")
        self.details.set_text(message)
        self.status.set_text("Geçerli bir APK seçin.")
        return False

    # -- kurulum ------------------------------------------------------------
    def _install_clicked(self, _button) -> None:
        self.install.set_sensitive(False)
        self.progress.set_visible(True)
        threading.Thread(target=self._run_install, daemon=True).start()

    def _run_install(self) -> None:
        from ankapk.install import ApkInstaller
        from ankapk.install import WaydroidError

        def progress(message: str, pct: float) -> None:
            GLib.idle_add(self._progress, message, pct)

        try:
            result = ApkInstaller().install(self.info, apk_path=self.path, progress=progress)
        except WaydroidError as exc:
            GLib.idle_add(self._finish, False, str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            GLib.idle_add(self._finish, False, f"Beklenmeyen hata: {exc}")
            return
        GLib.idle_add(self._finish, result.ok, result.message)

    def _progress(self, message: str, pct: float) -> bool:
        self.progress.set_fraction(max(0.0, min(1.0, pct)))
        self.status.set_text(message)
        return False

    def _finish(self, ok: bool, message: str) -> bool:
        self.status.set_text(message)
        self.progress.set_fraction(1.0 if ok else 0.0)
        if ok:
            self.install.set_label("Kapat")
            self.install.set_sensitive(True)
            try:
                self.install.disconnect_by_func(self._install_clicked)
            except TypeError:
                pass
            self.install.connect("clicked", lambda *_: self.close())
        else:
            self.install.set_sensitive(True)
        return False


class AnkaApplication(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id=APP_ID,
                         flags=Gio.ApplicationFlags.HANDLES_OPEN)
        self.launcher: Optional[Launcher] = None
        self.panel: Optional[Panel] = None
        self.desktop: Optional[DesktopWindow] = None
        self.taskbar: Optional[Taskbar] = None
        self.entries: List[apps.AppEntry] = []
        self._installer_windows: List[ApkInstallerWindow] = []

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        load_css()

    def do_activate(self) -> None:
        try:
            self.entries = apps.scan()
        except Exception as exc:  # noqa: BLE001 - menus bos kalabilir
            _log(f"uygulama taramasi hatasi: {exc!r}")
            self.entries = []

        opener = self.launcher.open if self.launcher is not None else (lambda *_: None)
        if self.launcher is None:
            try:
                self.launcher = Launcher(self)
                self.launcher.connect("close-request", self._hide_instead)
                self.launcher.set_entries(self.entries)
                opener = self.launcher.open
            except Exception as exc:  # noqa: BLE001
                _log(f"baslatici hatasi: {exc!r}")
                _console(f"ANKA_SHELL_UI: launcher ERROR {exc!r}")
                self.launcher = None

        if self.desktop is None:
            try:
                self.desktop = DesktopWindow(self, opener)
                self.desktop.connect("close-request", self._hide_desktop)
                self.desktop.connect("map", lambda *_: _console("ANKA_SHELL_UI: desktop mapped"))
                self.desktop.present()
            except Exception as exc:  # noqa: BLE001
                _log(f"masaustu penceresi hatasi: {exc!r}")
                _console(f"ANKA_SHELL_UI: desktop ERROR {exc!r}")
                self.desktop = None

        if self.taskbar is None:
            try:
                self.taskbar = Taskbar(self, opener)
                self.taskbar.connect("map", lambda *_: _console("ANKA_SHELL_UI: taskbar mapped"))
                self.taskbar.present()
            except Exception as exc:  # noqa: BLE001
                _log(f"gorev cubugu hatasi: {exc!r}")
                self.taskbar = None

        if self.panel is None:
            try:
                self.panel = Panel(self, opener)
                # gorev cubugu varken ust panel varsayilan olarak gizli
                self.panel.set_visible(False)
            except Exception as exc:  # noqa: BLE001
                _log(f"ust panel hatasi: {exc!r}")
                self.panel = None

        GLib.timeout_add_seconds(6, self._announce_alive)

    def _announce_alive(self) -> bool:
        state = (f"ANKA_SHELL_UI: ready desktop={int(self.desktop is not None)} "
                 f"taskbar={int(self.taskbar is not None)} "
                 f"launcher={int(self.launcher is not None)}")
        _console(state)
        return False

    def _hide_desktop(self, *_args) -> bool:
        return True  # masaustu penceresi kapanmaz

    def _hide_instead(self, *_args) -> bool:
        if self.launcher is not None:
            self.launcher.set_visible(False)
        return True  # pencereyi yok etme, gizle

    def do_open(self, files, n_files: int, hint: str) -> None:
        """Dosya yoneticisinden .apk acildiginda devreye girer."""
        for gfile in files:
            path = gfile.get_path()
            if path and path.lower().endswith(".apk"):
                window = ApkInstallerWindow(self, Path(path))
                window.present()
                self._installer_windows.append(window)
        if self.desktop is None:
            self.activate()


def main(argv: Optional[List[str]] = None) -> int:
    """Oturumu baslatir. Arguman olarak .apk verilirse kurulum penceresi acilir."""

    def _crash(kind, exc, tb) -> None:  # noqa: ANN001
        import traceback
        _console("ANKA_SHELL_CRASH: " + "".join(traceback.format_exception(kind, exc, tb))[-800:])

    sys.excepthook = _crash
    app = AnkaApplication()
    args = list(argv if argv is not None else sys.argv)
    return app.run(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
