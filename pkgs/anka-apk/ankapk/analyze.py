"""APK analizi: manifest, kaynaklar, ABI'ler ve uyumluluk bilgisi."""

from __future__ import annotations

import hashlib
import io
import re
import struct
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ankapk import arsc as arsc_mod
from ankapk.axml import ANDROID_NS, AxmlError, Element, ResourceRef, parse_axml

KNOWN_ABIS = ("arm64-v8a", "armeabi-v7a", "armeabi", "x86_64", "x86", "mips", "mips64")
PACKAGE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$")

# Izın adlarini kullaniciya sade Turkce aciklamalarla eslestirir.
PERMISSION_INFO: Dict[str, Tuple[str, str]] = {
    "android.permission.INTERNET": ("İnternet erişimi", "info"),
    "android.permission.ACCESS_NETWORK_STATE": ("Ağ durumunu görme", "info"),
    "android.permission.ACCESS_WIFI_STATE": ("Wi-Fi durumunu görme", "info"),
    "android.permission.CHANGE_WIFI_STATE": ("Wi-Fi ayarlarını değiştirme", "warn"),
    "android.permission.CAMERA": ("Kamera", "sensitive"),
    "android.permission.RECORD_AUDIO": ("Mikrofon", "sensitive"),
    "android.permission.READ_CALENDAR": ("Takvimi okuma", "sensitive"),
    "android.permission.WRITE_CALENDAR": ("Takvimi değiştirme", "sensitive"),
    "android.permission.READ_CONTACTS": ("Kişileri okuma", "sensitive"),
    "android.permission.WRITE_CONTACTS": ("Kişileri değiştirme", "sensitive"),
    "android.permission.READ_CALL_LOG": ("Arama kayıtlarını okuma", "sensitive"),
    "android.permission.READ_SMS": ("SMS okuma", "sensitive"),
    "android.permission.SEND_SMS": ("SMS gönderme", "sensitive"),
    "android.permission.RECEIVE_SMS": ("SMS alma", "sensitive"),
    "android.permission.READ_PHONE_STATE": ("Telefon durumu", "sensitive"),
    "android.permission.ACCESS_FINE_LOCATION": ("Hassas konum", "sensitive"),
    "android.permission.ACCESS_COARSE_LOCATION": ("Yaklaşık konum", "sensitive"),
    "android.permission.READ_EXTERNAL_STORAGE": ("Dosyaları okuma", "warn"),
    "android.permission.WRITE_EXTERNAL_STORAGE": ("Dosyaları değiştirme", "warn"),
    "android.permission.MANAGE_EXTERNAL_STORAGE": ("Tüm dosyalara erişim", "sensitive"),
    "android.permission.SYSTEM_ALERT_WINDOW": ("Diğer uygulamaların üzerine çizim", "warn"),
    "android.permission.REQUEST_INSTALL_PACKAGES": ("Uygulama kurma", "sensitive"),
    "android.permission.QUERY_ALL_PACKAGES": ("Kurulu tüm uygulamaları görme", "warn"),
    "android.permission.POST_NOTIFICATIONS": ("Bildirim gösterme", "info"),
    "android.permission.VIBRATE": ("Titreşim", "info"),
    "android.permission.WAKE_LOCK": ("Uyanık kalma", "warn"),
    "android.permission.FOREGROUND_SERVICE": ("Arka planda çalışma", "warn"),
    "android.permission.RECEIVE_BOOT_COMPLETED": ("Açılışta başlama", "warn"),
    "android.permission.BLUETOOTH": ("Bluetooth", "info"),
    "android.permission.BLUETOOTH_CONNECT": ("Bluetooth bağlantıları", "warn"),
    "android.permission.NFC": ("NFC", "info"),
    "android.permission.USE_BIOMETRIC": ("Biyometrik doğrulama", "sensitive"),
    "android.permission.CALL_PHONE": ("Telefon araması", "sensitive"),
    "com.android.vending.BILLING": ("Uygulama içi satın alma", "warn"),
}


class ApkError(ValueError):
    """APK okunamadi veya gecersiz."""


@dataclass
class Icon:
    path: str
    data: bytes
    density: int = 0

    @property
    def size(self) -> int:
        return len(self.data)


@dataclass
class Permission:
    name: str
    label: str
    level: str  # info | warn | sensitive

    @property
    def short(self) -> str:
        return self.name.rsplit(".", 1)[-1]


@dataclass
class ApkInfo:
    path: Optional[Path]
    package: str
    version_name: str
    version_code: int
    min_sdk: Optional[int]
    target_sdk: Optional[int]
    compile_sdk: Optional[int]
    label: str
    label_resource: bool = False
    icon: Optional[Icon] = None
    permissions: List[Permission] = field(default_factory=list)
    features: List[str] = field(default_factory=list)
    activities: List[str] = field(default_factory=list)
    launcher_activity: Optional[str] = None
    native_abis: List[str] = field(default_factory=list)
    dex_files: List[str] = field(default_factory=list)
    size: int = 0
    sha256: str = ""
    signature_schemes: List[str] = field(default_factory=list)
    manifest_xml: Optional[Element] = None
    warnings: List[str] = field(default_factory=list)

    # -- yardimci gorunum ---------------------------------------------------
    @property
    def has_native_code(self) -> bool:
        return bool(self.native_abis)

    def summary(self) -> str:
        return f"{self.label} ({self.package}) {self.version_name}"


def analyze_path(path: str | Path) -> ApkInfo:
    path = Path(path)
    if not path.is_file():
        raise ApkError(f"Dosya bulunamadı: {path}")
    try:
        return analyze_apk(path.read_bytes(), path=path)
    except zipfile.BadZipFile as exc:
        raise ApkError("Dosya geçerli bir APK/ZIP arşivi değil") from exc


def analyze_apk(data: bytes, path: Optional[Path] = None) -> ApkInfo:
    """Bellekteki APK verisini ayristirir."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ApkError("Dosya geçerli bir APK/ZIP arşivi değil") from exc

    names = zf.namelist()
    if "AndroidManifest.xml" not in names:
        raise ApkError("AndroidManifest.xml bulunamadı: bu dosya bir APK değil")

    raw_manifest = zf.read("AndroidManifest.xml")
    try:
        root = parse_axml(raw_manifest)
    except AxmlError as exc:
        raise ApkError(f"AndroidManifest.xml okunamadı: {exc}") from exc
    if root.tag != "manifest":
        raise ApkError(f"Manifest kökü 'manifest' değil: {root.tag!r}")

    table: Optional[arsc_mod.ArscTable] = None
    if "resources.arsc" in names:
        try:
            table = arsc_mod.ArscTable(zf.read("resources.arsc"))
        except (arsc_mod.ArscError, struct.error, IndexError):
            table = None

    package = str(root.get("package") or "")
    version_name = str(root.get("versionName") or "")
    version_code = _as_int(root.get("versionCode")) or 0
    major = _as_int(root.get("versionCodeMajor")) or 0
    if major:
        version_code = (major << 32) | version_code

    uses_sdk = root.find("uses-sdk")
    min_sdk = _as_int(uses_sdk.get("minSdkVersion")) if uses_sdk else None
    target_sdk = _as_int(uses_sdk.get("targetSdkVersion")) if uses_sdk else None
    compile_sdk = _as_int(root.get("compileSdkVersion"))

    app = root.find("application")
    label, label_is_res = _resolve_text(app.get("label") if app else None, table)
    if not label:
        label = package.rsplit(".", 1)[-1] if package else "Bilinmeyen uygulama"
    icon = _extract_icon(zf, app, table) if app is not None else None

    perms: List[Permission] = []
    for elem in root.find_all("uses-permission"):
        name = elem.get("name")
        if not isinstance(name, str) or not name:
            continue
        label_tr, level = PERMISSION_INFO.get(name, (name.rsplit(".", 1)[-1], "info"))
        perms.append(Permission(name=name, label=label_tr, level=level))

    features = [str(e.get("name")) for e in root.find_all("uses-feature") if e.get("name")]

    activities: List[str] = []
    launcher: Optional[str] = None
    if app is not None:
        for act in app.find_all("activity"):
            act_name = act.get("name")
            if not isinstance(act_name, str):
                continue
            activities.append(act_name)
            if launcher is None and _is_launcher(act):
                launcher = act_name
        # alias (ornek: bazi uygulamalar launcher'i activity-alias ile verir)
        if launcher is None:
            for alias in app.find_all("activity-alias"):
                if _is_launcher(alias) and alias.get("targetActivity"):
                    launcher = str(alias.get("targetActivity"))
                    break

    abis = sorted({m.group(1) for n in names if (m := re.match(r"^lib/([^/]+)/.+\.so$", n))})
    abis = [a for a in KNOWN_ABIS if a in abis] + [a for a in abis if a not in KNOWN_ABIS]
    dex = [n for n in names if re.match(r"^classes\d*\.dex$", n)]

    info = ApkInfo(
        path=path,
        package=package,
        version_name=version_name,
        version_code=version_code,
        min_sdk=min_sdk,
        target_sdk=target_sdk,
        compile_sdk=compile_sdk,
        label=label,
        label_resource=label_is_res,
        icon=icon,
        permissions=perms,
        features=features,
        activities=activities,
        launcher_activity=launcher,
        native_abis=abis,
        dex_files=dex,
        size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        signature_schemes=_signature_schemes(zf, data),
        manifest_xml=root,
    )
    _add_warnings(info)
    return info


# ---------------------------------------------------------------------------
# yardimcilar
# ---------------------------------------------------------------------------


def _as_int(value) -> Optional[int]:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value, 0)
        except ValueError:
            return None
    return None


def _resolve_text(value, table: Optional[arsc_mod.ArscTable]) -> Tuple[Optional[str], bool]:
    """Oznitelik degerini metne cevirir. (metin, kaynaktan_mi)"""
    if value is None:
        return None, False
    if isinstance(value, ResourceRef):
        if table is None:
            return None, True
        entry = table.resolve(value.res_id)
        if entry is None or not isinstance(entry.value, str):
            return None, True
        return entry.value, True
    if isinstance(value, str):
        return value, False
    return None, False


def _is_launcher(activity: Element) -> bool:
    for filt in activity.children:
        if filt.tag != "intent-filter":
            continue
        actions = {e.get("name") for e in filt.find_all("action")}
        categories = {e.get("name") for e in filt.find_all("category")}
        if "android.intent.action.MAIN" in actions and "android.intent.category.LAUNCHER" in categories:
            return True
    return False


def _extract_icon(zf: zipfile.ZipFile, app: Element,
                  table: Optional[arsc_mod.ArscTable]) -> Optional[Icon]:
    """Simgeyi ZIP'ten cikarir; uyarlanabilir (adaptive) ikonlarda PNG'ye iner."""
    raw = app.get("icon")
    candidates: List[str] = []
    if isinstance(raw, ResourceRef) and table is not None:
        for entry in table.entries.get(raw.res_id, []):
            val = entry.value
            if isinstance(val, str):
                candidates.append(val)
        best = table.resolve(raw.res_id, prefer_density=True)
        if best is not None and isinstance(best.value, str) and best.value not in candidates:
            candidates.append(best.value)
    elif isinstance(raw, str) and raw.startswith("res/"):
        candidates.append(raw)

    names = zf.namelist()
    # 1) dogrudan gorsel dosyalari
    images = [c for c in candidates if c.lower().endswith((".png", ".webp", ".jpg", ".jpeg"))]
    for cand in _sort_by_density(images):
        if cand in names:
            return Icon(path=cand, data=zf.read(cand), density=_density_of(cand))

    # 2) adaptive icon (xml) -> icindeki gorsel referanslarini dene, olmazsa ada gore ara
    keys = [Path(c).stem for c in candidates if c.lower().endswith(".xml")]
    for key in keys:
        for name in _sort_by_density([n for n in names
                                      if n.lower().endswith(".png") and key in Path(n).stem]):
            return Icon(path=name, data=zf.read(name), density=_density_of(name))

    # 3) son care: mipmap/drawable klasorlerindeki ic_launcher / icon dosyalari
    fallback = [n for n in names
                if re.search(r"res/(mipmap|drawable)[^/]*/(ic_launcher|launcher|icon|app_icon)[^/]*\.(png|webp)$", n)]
    for name in _sort_by_density(fallback):
        return Icon(path=name, data=zf.read(name), density=_density_of(name))
    return None


def _density_of(path: str) -> int:
    m = re.search(r"-(ldpi|mdpi|hdpi|xhdpi|xxhdpi|xxxhdpi|nodpi|anydpi)", path)
    return {"ldpi": 120, "mdpi": 160, "hdpi": 240, "xhdpi": 320,
            "xxhdpi": 480, "xxxhdpi": 640, "nodpi": 0, "anydpi": 0}.get(
                m.group(1) if m else "", 0)


def _sort_by_density(paths: List[str]) -> List[str]:
    return sorted(set(paths), key=lambda p: -_density_of(p))


def _signature_schemes(zf: zipfile.ZipFile, data: bytes) -> List[str]:
    schemes: List[str] = []
    names = zf.namelist()
    if any(re.match(r"^META-INF/.*\.(RSA|DSA|EC)$", n, re.I) for n in names):
        schemes.append("v1")
    # APK Signing Block: dosya sonundaki "APK Sig Block 42" imzasi
    if data.rfind(b"APK Sig Block 42") != -1:
        schemes.append("v2+")
    return schemes


def _add_warnings(info: ApkInfo) -> None:
    if not PACKAGE_RE.match(info.package or ""):
        info.warnings.append("Paket adı geçersiz veya okunamadı; kurulum reddedilebilir.")
    if not info.dex_files:
        info.warnings.append("Uygulama kodu (classes.dex) yok; yalnızca kaynak paketi olabilir.")
    if info.min_sdk is not None and info.min_sdk >= 34:
        info.warnings.append(
            f"Uygulama Android {info.min_sdk}+ istiyor; Waydroid imajı daha eskiyse açılmaz.")
    if info.has_native_code and not {"x86_64", "x86"} & set(info.native_abis):
        info.warnings.append(
            "APK'da x86_64 kütüphanesi yok. ARM çeviri katmanı (libndk/houdini) etkin değilse "
            "uygulama açılmaz.")
    if not info.signature_schemes:
        info.warnings.append("APK imzasız görünüyor; Waydroid kurulumu reddedebilir.")
    if not info.launcher_activity:
        info.warnings.append(
            "Başlatıcı (LAUNCHER) etkinliği bulunamadı; uygulama kurulsa da menüde görünmeyebilir.")
    if info.target_sdk is not None and info.target_sdk < 23:
        info.warnings.append("Hedef SDK çok eski (<23); izinler otomatik verilir, uyumsuzluk olabilir.")
