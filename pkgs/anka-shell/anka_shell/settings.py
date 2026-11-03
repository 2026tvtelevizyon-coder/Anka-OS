"""Anka Ayarlar: sistem ve Android katmani icin sade ayar penceresi (GTK4)."""

from __future__ import annotations

import subprocess
import sys
from typing import List, Tuple

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402


def read_doctor() -> str:
    """Android katmani tanisini metin olarak dondurur."""
    try:
        from ankapk.doctor import diagnose
        return diagnose().render()
    except Exception as exc:  # noqa: BLE001
        return f"Tanı çalıştırılamadı: {exc}"


class SettingsWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="Ayarlar")
        self.set_default_size(760, 620)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.set_child(root)

        header = Gtk.HeaderBar()
        header.set_title_widget(Gtk.Label(label="Anka Ayarlar"))
        self.set_titlebar(header)

        stack_switcher = Gtk.StackSwitcher()
        stack_switcher.set_halign(Gtk.Align.CENTER)
        stack_switcher.set_margin_top(8)
        root.append(stack_switcher)

        stack = Gtk.Stack()
        stack.set_vexpand(True)
        stack_switcher.set_stack(stack)
        root.append(stack)

        stack.add_titled(self._appearance(), "gorunum", "Görünüm")
        stack.add_titled(self._android(), "android", "Android")
        stack.add_titled(self._about(), "hakkinda", "Hakkında")

    # -- sekmeler -----------------------------------------------------------
    def _appearance(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(16)
        box.set_margin_start(18)
        box.set_margin_end(18)

        box.append(self._row("Koyu tema", "Anka koyu teması varsayılan", True))
        box.append(self._row("Duvar kağıdı", "Masaüstüne sağ tıklayıp değiştirebilirsiniz", None))

        scale_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        scale_box.append(Gtk.Label(label="Metin boyutu"))
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 80, 130, 5)
        scale.set_value(100)
        scale.set_hexpand(True)
        scale_box.append(scale)
        box.append(scale_box)
        return box

    def _android(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_margin_top(16)
        box.set_margin_start(18)
        box.set_margin_end(18)

        info = Gtk.Label(
            label="APK dosyaları Android katmanı (Waydroid) üzerinde çalışır. "
                  "Kurulum için bir .apk dosyasına çift tıklayın.")
        info.set_wrap(True)
        info.set_xalign(0)
        box.append(info)

        self.android_status = Gtk.Label(label="")
        self.android_status.set_xalign(0)
        self.android_status.set_wrap(True)
        self.android_status.add_css_class("subtitle")
        box.append(self.android_status)

        prepare = Gtk.Button(label="Android katmanını hazırla (imajı indir)")
        prepare.set_halign(Gtk.Align.START)
        prepare.set_tooltip_text("waydroid init: Android sistem imajını indirir (~1 GB)")
        prepare.connect("clicked", self._prepare_android)
        box.append(prepare)

        openlayer = Gtk.Button(label="Android penceresini aç")
        openlayer.add_css_class("button-primary")
        openlayer.set_halign(Gtk.Align.START)
        openlayer.connect("clicked", lambda *_: self._spawn(["waydroid", "show-full-ui"]))
        box.append(openlayer)

        diag = Gtk.Button(label="Tanı raporunu göster")
        diag.set_halign(Gtk.Align.START)
        diag.connect("clicked", lambda *_: self._show_doctor())
        box.append(diag)
        return box

    def _prepare_android(self, button: Gtk.Button) -> None:
        import threading

        button.set_sensitive(False)
        self.android_status.set_text(
            "Hazirlaniyor: Android sistem imaji indiriliyor "
            "(baglanti hizina gore birkac dakika surer)...")
        threading.Thread(target=self._run_prepare, args=(button,), daemon=True).start()

    def _run_prepare(self, button: Gtk.Button) -> None:
        try:
            proc = subprocess.run(["waydroid", "init"], capture_output=True,
                                  text=True, timeout=3600)
            if proc.returncode == 0:
                msg = "Android katmani hazir. Artik .apk dosyalari kurulabilir."
            else:
                tail = (proc.stderr or proc.stdout or "").strip().splitlines()
                msg = f"Hazirlanamadi: {tail[-1][:140] if tail else 'bilinmeyen hata'}"
        except Exception as exc:  # noqa: BLE001
            msg = f"Hazirlanamadi: {exc}"

        def _done() -> bool:
            self.android_status.set_text(msg)
            button.set_sensitive(True)
            return False

        GLib.idle_add(_done)

    def _about(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_margin_top(16)
        box.set_margin_start(18)
        box.set_margin_end(18)
        title = Gtk.Label(label="Anka OS")
        title.add_css_class("title-1")
        title.set_xalign(0)
        box.append(title)
        subtitle = Gtk.Label(label="Debian 13 tabanlı · alfa sürüm · x86_64")
        subtitle.set_xalign(0)
        subtitle.add_css_class("subtitle")
        box.append(subtitle)
        kernel = Gtk.Label(label=self._kernel())
        kernel.set_xalign(0)
        kernel.set_selectable(True)
        box.append(kernel)
        return box

    # -- yardimcilar --------------------------------------------------------
    def _row(self, title: str, subtitle: str, switch) -> Gtk.Widget:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.add_css_class("card")
        labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        labels.set_hexpand(True)
        head = Gtk.Label(label=title)
        head.set_xalign(0)
        labels.append(head)
        sub = Gtk.Label(label=subtitle)
        sub.set_xalign(0)
        sub.add_css_class("subtitle")
        labels.append(sub)
        row.append(labels)
        if switch is not None:
            toggle = Gtk.Switch()
            toggle.set_active(bool(switch))
            toggle.set_sensitive(False)
            row.append(toggle)
        return row

    def _show_doctor(self) -> None:
        dialog = Gtk.Window(application=self.get_application(), title="Tanı")
        dialog.set_default_size(560, 520)
        scroller = Gtk.ScrolledWindow()
        view = Gtk.Label(label=read_doctor())
        view.set_xalign(0)
        view.set_selectable(True)
        view.add_css_class("card")
        scroller.set_child(view)
        dialog.set_child(scroller)
        dialog.present()

    @staticmethod
    def _kernel() -> str:
        try:
            kernel = open("/proc/sys/kernel/osrelease").read().strip()
        except OSError:
            kernel = "bilinmiyor"
        return f"Çekirdek: {kernel}"

    @staticmethod
    def _spawn(command: List[str]) -> None:
        try:
            subprocess.Popen(command, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass


class SettingsApplication(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id="org.anka.Settings")

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        from anka_shell.theme import css
        provider = Gtk.CssProvider()
        provider.load_from_data(css().encode("utf-8"))
        display = Gdk.Display.get_default()
        if display:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def do_activate(self) -> None:
        SettingsWindow(self).present()


def main() -> int:
    return SettingsApplication().run(sys.argv)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
