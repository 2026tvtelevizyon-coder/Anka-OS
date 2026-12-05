"""``anka doctor``: Android/APK katmaninin sistem gereksinimlerini denetler.

Gerceklesen her kontrol, ``Facts`` nesnesinden okuma yapar; testler sahte
``Facts`` ile tum senaryolari (binder yok, Wayland yok, disk dolu...) calistirir.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, List, Optional


class Status(str, Enum):
    OK = "ok"
    WARN = "warn"
    FAIL = "fail"
    SKIP = "skip"


@dataclass
class Check:
    code: str
    title: str
    status: Status
    detail: str
    fix: str = ""

    @property
    def icon(self) -> str:
        return {"ok": "✓", "warn": "!", "fail": "✗", "skip": "-"}[self.status.value]


class Facts:
    """Sistemden gercek bilgi toplar. Testler bunu alt siniflandirir."""

    def path_exists(self, path: str) -> bool:
        return Path(path).exists()

    def read_text(self, path: str) -> str:
        try:
            return Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def which(self, name: str) -> Optional[str]:
        return shutil.which(name)

    def env(self, key: str) -> str:
        return os.environ.get(key, "")

    def disk_free_mb(self, path: str) -> int:
        try:
            usage = shutil.disk_usage(path)
            return int(usage.free / (1024 * 1024))
        except OSError:
            return -1

    def mem_total_mb(self) -> int:
        for line in self.read_text("/proc/meminfo").splitlines():
            if line.startswith("MemTotal:"):
                parts = line.split()
                if len(parts) >= 2:
                    return int(int(parts[1]) / 1024)
        return -1

    def run(self, args: List[str]) -> Optional[str]:
        try:
            out = subprocess.run(args, capture_output=True, text=True, timeout=15)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return out.stdout.strip() if out.returncode == 0 else None

    def home(self) -> Path:
        return Path.home()


def run_checks(facts: Optional[Facts] = None, image_sdk_hint: int = 33) -> List[Check]:
    f = facts or Facts()
    checks: List[Check] = []

    # 1) Waydroid kurulu mu
    waydroid = f.which("waydroid")
    checks.append(Check(
        "waydroid-binary", "Waydroid kurulu", Status.OK if waydroid else Status.FAIL,
        waydroid or "waydroid komutu bulunamadı",
        "Anka Ayarlar → Android → Bileşenleri kur" if not waydroid else "",
    ))

    # 2) binder aygiti
    binder_paths = ["/dev/binder", "/dev/binderfs/binder", "/dev/anbox-binder"]
    found = next((p for p in binder_paths if f.path_exists(p)), None)
    checks.append(Check(
        "binder-device", "Binder aygıtı", Status.OK if found else Status.FAIL,
        found or "binder aygıtı yok (/dev/binder)",
        "Çekirdek binder desteği olmadan Android katmanı çalışmaz. linux-image-anka paketini kurun.",
    ))

    # 3) binderfs / modül
    has_mod = "binder" in f.read_text("/proc/modules") or f.path_exists("/sys/module/binder_linux")
    has_binderfs = f.path_exists("/sys/fs/binderfs") or f.path_exists("/dev/binderfs")
    status = Status.OK if (has_mod or has_binderfs or found) else Status.WARN
    checks.append(Check(
        "binder-kernel", "Çekirdek binder desteği", status,
        "modül/binderfs bulundu" if status is Status.OK else "binder modülü veya binderfs bulunamadı",
        "Çekirdeği CONFIG_ANDROID_BINDER_IPC=y ile derleyin (Anka çekirdeği yerleşik gelir).",
    ))

    # 4) PSI (Android bellek baskısı takibi)
    psi = f.path_exists("/proc/pressure/cpu") and f.path_exists("/proc/pressure/memory")
    checks.append(Check(
        "psi", "Bellek baskısı (PSI)", Status.OK if psi else Status.WARN,
        "etkin" if psi else "/proc/pressure yok",
        "Çekirdek CONFIG_PSI=y olmalı; Android arka plan yönetimi bunu bekler.",
    ))

    # 5) IPv6
    ipv6 = f.path_exists("/proc/sys/net/ipv6/conf/all/disable_ipv6")
    disabled = f.read_text("/proc/sys/net/ipv6/conf/all/disable_ipv6").strip() == "1"
    checks.append(Check(
        "ipv6", "IPv6 desteği",
        Status.OK if (ipv6 and not disabled) else Status.WARN,
        "etkin" if (ipv6 and not disabled) else ("kapalı" if ipv6 else "IPv6 yok"),
        "Android ağ yığını IPv6 bekler: sysctl net.ipv6.conf.all.disable_ipv6=0",
    ))

    # 6) loop aygıtları (imaj bağlama)
    loop = len(list(Path("/dev").glob("loop-control"))) > 0 or f.path_exists("/dev/loop0")
    checks.append(Check(
        "loop", "Döngü aygıtları (loop)", Status.OK if loop else Status.WARN,
        "hazır" if loop else "loop aygıtı görünmüyor",
        "Waydroid sistem imajını bağlamak için gerekir: modprobe loop",
    ))

    # 7) Wayland oturumu
    session = f.env("XDG_SESSION_TYPE").lower()
    wayland_ok = session == "wayland" or bool(f.env("WAYLAND_DISPLAY"))
    checks.append(Check(
        "wayland", "Wayland oturumu", Status.OK if wayland_ok else Status.FAIL,
        f"XDG_SESSION_TYPE={session or 'tanımsız'}",
        "Android pencereleri Wayland üzerinden çizilir. Anka oturumunda otomatik açılır.",
    ))

    # 8) Waydroid imajı
    images = f.home() / ".local/share/waydroid/images"
    initialized = (images / "system.img").exists() or (images / "system.img" ).exists()
    checks.append(Check(
        "waydroid-image", "Android imajı", Status.OK if initialized else Status.WARN,
        "kurulu" if initialized else "indirilmemiş",
        "İlk açılışta Anka Kurulum Sihirbazı indirir, ya da: sudo waydroid init",
    ))

    # 9) Disk alanı
    free = f.disk_free_mb(str(f.home()))
    checks.append(Check(
        "disk", "Boş disk alanı",
        Status.OK if free >= 6144 else (Status.WARN if free >= 2048 else Status.FAIL),
        f"{free} MB boş" if free >= 0 else "ölçülemedi",
        "Android imajı ve uygulamalar için en az 6 GB önerilir.",
    ))

    # 10) RAM
    mem = f.mem_total_mb()
    checks.append(Check(
        "memory", "Bellek (RAM)",
        Status.OK if mem >= 3800 else (Status.WARN if mem >= 1900 else Status.FAIL),
        f"{mem} MB" if mem > 0 else "ölçülemedi",
        "Android katmanı için 4 GB ve üzeri önerilir.",
    ))

    # 11) GPU
    vendor = f.read_text("/sys/class/drm/card0/device/vendor").strip().lower()
    renderer = f.run(["glxinfo", "-B"]) or ""
    nvidia = vendor == "0x10de" or "nvidia" in renderer.lower()
    checks.append(Check(
        "gpu", "Ekran kartı",
        Status.WARN if nvidia else Status.OK,
        "NVIDIA algılandı" if nvidia else (vendor or "bilinmiyor"),
        "NVIDIA'da Android katmanı yazılım çizimine düşebilir; performans düşük olur.",
    ))

    # 12) Servis durumu
    service = f.run(["systemctl", "is-active", "waydroid-container"])
    checks.append(Check(
        "waydroid-service", "waydroid-container servisi",
        Status.OK if service == "active" else Status.WARN,
        service or "durum okunamadı",
        "sudo systemctl enable --now waydroid-container",
    ))

    # 13) Çoklu pencere modu
    props = f.read_text(str(f.home() / ".local/share/waydroid/waydroid.cfg"))
    multi = "multi_windows = true" in props or "multi_windows=true" in props
    checks.append(Check(
        "multi-window", "Çoklu pencere modu", Status.OK if multi else Status.WARN,
        "açık" if multi else "kapalı",
        "waydroid prop set persist.waydroid.multi_windows true — Anka bunu otomatik yapar.",
    ))

    # 14) ARM çeviri katmanı
    libndk = f.path_exists(str(f.home() / ".local/share/waydroid/data/libndk"))
    libhoudini = f.path_exists(str(f.home() / ".local/share/waydroid/data/libhoudini"))
    checks.append(Check(
        "arm-translation", "ARM çeviri katmanı",
        Status.OK if (libndk or libhoudini) else Status.SKIP,
        "etkin" if (libndk or libhoudini) else "etkin değil (isteğe bağlı)",
        "Yalnızca ARM için derlenmiş APK'lar gerekir. Anka Ayarlar → Android → Gelişmiş.",
    ))

    # 15) nftables
    nft = f.which("nft")
    checks.append(Check(
        "nftables", "nftables (ağ yönlendirme)", Status.OK if nft else Status.WARN,
        nft or "nft bulunamadı",
        "Waydroid ağ paylaşımı için nftables gerekir: apt install nftables",
    ))

    # 16) LXC
    lxc = f.which("lxc-start") or f.path_exists("/usr/bin/lxc-start")
    checks.append(Check(
        "lxc", "LXC konteyner altyapısı", Status.OK if lxc else Status.FAIL,
        "kurulu" if lxc else "lxc bulunamadı",
        "sudo apt install lxc — Android katmanı bunun üzerinde çalışır.",
    ))

    return checks


@dataclass
class DoctorReport:
    checks: List[Check] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(c.status is Status.FAIL for c in self.checks)

    def counts(self) -> dict:
        out = {s.value: 0 for s in Status}
        for c in self.checks:
            out[c.status.value] += 1
        return out

    def render(self) -> str:
        lines = ["Anka Android Katmanı Tanı Raporu", "=" * 34]
        for c in self.checks:
            lines.append(f"[{c.icon}] {c.title}: {c.detail}")
            if c.status in (Status.WARN, Status.FAIL) and c.fix:
                lines.append(f"    → {c.fix}")
        counts = self.counts()
        lines.append("")
        lines.append(f"Sonuç: {counts['ok']} tamam, {counts['warn']} uyarı, {counts['fail']} hata, {counts['skip']} atlandı")
        return "\n".join(lines)


def diagnose(facts: Optional[Facts] = None) -> DoctorReport:
    return DoctorReport(run_checks(facts))
