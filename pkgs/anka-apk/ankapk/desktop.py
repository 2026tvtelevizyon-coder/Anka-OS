"""Masaustu entegrasyonu: .desktop dosyasi ve simge uretimi.

APK kurulduktan sonra uygulamanin launcher'da (ve uygulama menusunde)
gorunmesini saglar.  Waydroid'in kendi menusu yoktur; bu katman bizim isimiz.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Tuple

from ankapk.analyze import ApkInfo

DESKTOP_TEMPLATE = """[Desktop Entry]
Type=Application
Version=1.5
Name={name}
Comment={comment}
Exec=anka-android run {package}
TryExec=anka-android
Icon={icon}
Terminal=false
Categories={categories}
Keywords=Android;APK;{name};
StartupNotify=true
StartupWMClass={package}
X-Anka-Package={package}
X-Anka-Version={version}
X-Anka-Source=apk
Actions=uninstall;

[Desktop Action uninstall]
Name=Kaldır
Exec=anka-android remove {package}
"""


def app_id(package: str) -> str:
    """Paket adini dosya adi olarak guvenli hale getirir."""
    return "anka-apk-" + package.replace(".", "-").replace("/", "-")


def desktop_file_name(package: str) -> str:
    return f"{app_id(package)}.desktop"


def render_desktop_entry(info: ApkInfo, icon_path: str) -> str:
    comment = "Android uygulaması" + (f" · sürüm {info.version_name}" if info.version_name else "")
    return DESKTOP_TEMPLATE.format(
        name=_escape(info.label or info.package),
        comment=_escape(comment),
        package=info.package,
        icon=icon_path,
        categories="Android;",
        version=_escape(info.version_name or ""),
    )


def install_entry(
    info: ApkInfo,
    applications_dir: Path,
    icons_dir: Path,
    icon_dir_name: Optional[str] = None,
) -> Tuple[Path, Optional[Path]]:
    """Simgeyi ve .desktop dosyasini yazar. (desktop_yolu, simge_yolu)"""
    applications_dir.mkdir(parents=True, exist_ok=True)
    icons_dir.mkdir(parents=True, exist_ok=True)
    base = icon_dir_name or app_id(info.package)

    icon_path: Optional[Path] = None
    if info.icon is not None:
        ext = Path(info.icon.path).suffix or ".png"
        icon_path = icons_dir / f"{base}{ext}"
        icon_path.write_bytes(info.icon.data)

    desktop_path = applications_dir / desktop_file_name(info.package)
    desktop_path.write_text(
        render_desktop_entry(info, str(icon_path or f"android-{info.package}")), encoding="utf-8"
    )
    desktop_path.chmod(0o755)
    return desktop_path, icon_path


def remove_entry(package: str, applications_dir: Path, icons_dir: Path) -> List[Path]:
    removed: List[Path] = []
    desktop = applications_dir / desktop_file_name(package)
    if desktop.exists():
        desktop.unlink()
        removed.append(desktop)
    for icon in icons_dir.glob(app_id(package) + ".*"):
        icon.unlink()
        removed.append(icon)
    return removed


def _escape(text: str) -> str:
    return text.replace("\n", " ").strip()
