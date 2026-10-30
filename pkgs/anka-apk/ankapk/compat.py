"""APK uyumluluk degerlendirmesi (Waydroid / x86_64 Anka hedefi)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

from ankapk.analyze import ApkInfo

# Waydroid imajinin varsayilan Android API seviyesi (1.6.x -> LineageOS 20 / API 33)
DEFAULT_IMAGE_SDK = 33
HOST_ABI = "x86_64"
ARM_TRANSLATORS = ("libndk", "libhoudini")


class Severity(str, Enum):
    BLOCKER = "blocker"   # kurulum yapilmamali
    WARNING = "warning"   # kurulabilir, kullanici bilgilendirilmeli
    INFO = "info"


@dataclass
class Finding:
    code: str
    severity: Severity
    message: str
    hint: str = ""

    @property
    def blocks(self) -> bool:
        return self.severity is Severity.BLOCKER


@dataclass
class CompatibilityReport:
    findings: List[Finding] = field(default_factory=list)

    @property
    def blockers(self) -> List[Finding]:
        return [f for f in self.findings if f.blocks]

    @property
    def warnings(self) -> List[Finding]:
        return [f for f in self.findings if f.severity is Severity.WARNING]

    @property
    def ok(self) -> bool:
        return not self.blockers

    def summary_tr(self) -> str:
        if not self.ok:
            return "Kurulamaz: " + "; ".join(f.message for f in self.blockers)
        if self.warnings:
            return "Kurulabilir, dikkat: " + "; ".join(f.message for f in self.warnings)
        return "Kurulabilir."


def assess(
    info: ApkInfo,
    image_sdk: int = DEFAULT_IMAGE_SDK,
    arm_translation: bool = False,
    min_disk_free_mb: Optional[int] = None,
    apk_size_mb: Optional[float] = None,
) -> CompatibilityReport:
    """APK'nin bu sistemde calisip calisamayacagini degerlendirir."""
    report = CompatibilityReport()
    add = report.findings.append

    if not info.package:
        add(Finding("no-package", Severity.BLOCKER,
                    "Paket adı okunamadı.", "Dosya bozuk olabilir; yeniden indirin."))

    if info.min_sdk is not None and info.min_sdk > image_sdk:
        add(Finding("sdk-too-new", Severity.BLOCKER,
                    f"Uygulama Android API {info.min_sdk} istiyor, sistem imajı API {image_sdk}.",
                    "Daha yeni Waydroid imajı kurun veya uygulamanın eski sürümünü deneyin."))

    if info.has_native_code and HOST_ABI not in info.native_abis:
        abis = ", ".join(info.native_abis)
        if arm_translation:
            add(Finding("arm-translated", Severity.INFO,
                        f"Uygulamada {HOST_ABI} kütüphanesi yok ({abis}); ARM çeviri katmanı kullanılacak."))
        else:
            add(Finding("arm-only", Severity.BLOCKER,
                        f"Uygulama yalnızca {abis} için derlenmiş; bu makinede {HOST_ABI} desteği yok.",
                        "Ayarlar → Android → ARM çeviri katmanını etkinleştirin "
                        "(libndk/libhoudini lisans koşulları size aittir)."))

    if not info.signature_schemes:
        add(Finding("unsigned", Severity.WARNING,
                    "APK imzasız: kaynağına güvenmiyorsanız kurmayın.",
                    "Yalnızca tanıdığınız kaynaklardan indirilen APK'ları kurun."))

    if "debuggable" in _manifest_flags(info):
        add(Finding("debuggable", Severity.WARNING,
                    "Uygulama hata ayıklama (debug) derlemesi.", ""))

    if not info.launcher_activity:
        add(Finding("no-launcher", Severity.WARNING,
                    "Başlatıcı etkinliği yok; uygulama menüde görünmeyebilir.",
                    "Bazı servis/eklenti paketleri böyledir."))

    sensitive = [p.label for p in info.permissions if p.level == "sensitive"]
    if sensitive:
        add(Finding("sensitive-permissions", Severity.WARNING,
                    "Hassas izinler: " + ", ".join(sensitive[:5]) +
                    ("…" if len(sensitive) > 5 else ""),
                    "İzinleri kurulumdan sonra Anka Ayarlar → Android → Uygulamalar'dan yönetebilirsiniz."))

    if apk_size_mb is not None and min_disk_free_mb is not None:
        needed = apk_size_mb * 3 + 200  # kurulum sonrası açılmış boyut payı
        if min_disk_free_mb < needed:
            add(Finding("low-disk", Severity.WARNING,
                        f"Disk alanı az: yaklaşık {needed:.0f} MB gerekli, "
                        f"{min_disk_free_mb} MB boş.",
                        "Yer açın veya daha küçük bir APK sürümü deneyin."))
    return report


def _manifest_flags(info: ApkInfo) -> set:
    flags = set()
    app = info.manifest_xml.find("application") if info.manifest_xml else None
    if app is not None:
        dbg = app.get("debuggable")
        if dbg is True or dbg == 1:
            flags.add("debuggable")
    return flags
