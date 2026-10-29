"""``anka doctor`` kontrol testleri - sahte sistem bilgisiyle."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from ankapk.doctor import DoctorReport, Facts, Status, diagnose, run_checks


class FakeFacts(Facts):
    """Senaryo tabanli sahte sistem."""

    def __init__(self, paths=(), texts=None, binaries=(), env=None,
                 free_mb=20000, mem_mb=8000, outputs=None, home="/home/anka"):
        self._paths = set(paths)
        self._texts = texts or {}
        self._binaries = set(binaries)
        self._env = env or {}
        self._free = free_mb
        self._mem = mem_mb
        self._outputs = outputs or {}
        self._home = Path(home)

    def path_exists(self, path: str) -> bool:
        return path in self._paths

    def read_text(self, path: str) -> str:
        return self._texts.get(path, "")

    def which(self, name: str) -> Optional[str]:
        return f"/usr/bin/{name}" if name in self._binaries else None

    def env(self, key: str) -> str:
        return self._env.get(key, "")

    def disk_free_mb(self, path: str) -> int:
        return self._free

    def mem_total_mb(self) -> int:
        return self._mem

    def run(self, args: List[str]) -> Optional[str]:
        key = " ".join(args)
        return self._outputs.get(key)

    def home(self) -> Path:
        return self._home


def healthy_facts() -> FakeFacts:
    home = "/home/anka"
    return FakeFacts(
        paths={"/dev/binder", "/sys/fs/binderfs", "/proc/pressure/cpu", "/proc/pressure/memory",
               "/proc/sys/net/ipv6/conf/all/disable_ipv6", "/dev/loop-control",
               "/sys/class/drm/card0/device/vendor"},
        texts={"/proc/sys/net/ipv6/conf/all/disable_ipv6": "0",
               "/sys/class/drm/card0/device/vendor": "0x8086",
               "/proc/modules": "binder_linux 12345 0 - Live 0x0",
               f"{home}/.local/share/waydroid/images/system.img": "",
               f"{home}/.local/share/waydroid/waydroid.cfg": "multi_windows = true\n"},
        binaries={"waydroid", "nft", "lxc-start"},
        env={"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0"},
        outputs={"systemctl is-active waydroid-container": "active"},
    )


def by_code(checks, code):
    return next(c for c in checks if c.code == code)


def test_healthy_system_passes():
    report = diagnose(healthy_facts())
    assert report.ok, [c for c in report.checks if c.status is Status.FAIL]
    counts = report.counts()
    assert counts["fail"] == 0
    assert counts["ok"] >= 12


def test_missing_waydroid_binary_fails():
    facts = healthy_facts()
    facts._binaries = {"nft", "lxc-start"}
    checks = run_checks(facts)
    assert by_code(checks, "waydroid-binary").status is Status.FAIL


def test_missing_binder_device_fails_with_hint():
    facts = healthy_facts()
    facts._paths.discard("/dev/binder")
    check = by_code(run_checks(facts), "binder-device")
    assert check.status is Status.FAIL
    assert "linux-image-anka" in check.fix


def test_x11_session_fails():
    facts = healthy_facts()
    facts._env = {"XDG_SESSION_TYPE": "x11"}
    check = by_code(run_checks(facts), "wayland")
    assert check.status is Status.FAIL


def test_nvidia_warns_about_performance():
    facts = healthy_facts()
    facts._texts["/sys/class/drm/card0/device/vendor"] = "0x10de"
    check = by_code(run_checks(facts), "gpu")
    assert check.status is Status.WARN
    assert "NVIDIA" in check.detail


def test_low_disk_and_memory_fail():
    facts = healthy_facts()
    facts._free = 500
    facts._mem = 1024
    checks = run_checks(facts)
    assert by_code(checks, "disk").status is Status.FAIL
    assert by_code(checks, "memory").status is Status.FAIL


def test_lxc_missing_fails():
    facts = healthy_facts()
    facts._binaries = {"waydroid", "nft"}
    assert by_code(run_checks(facts), "lxc").status is Status.FAIL


def test_arm_translation_optional_is_skip():
    check = by_code(run_checks(healthy_facts()), "arm-translation")
    assert check.status is Status.SKIP


def test_report_render_contains_fixes_and_summary():
    facts = healthy_facts()
    facts._paths.discard("/dev/binder")
    report = diagnose(facts)
    text = report.render()
    assert "Anka Android Katmanı Tanı Raporu" in text
    assert "✗" in text
    assert "linux-image-anka" in text
    assert "Sonuç:" in text


def test_ok_property_only_fails_on_fail_status():
    report = DoctorReport(checks=[])
    assert report.ok
