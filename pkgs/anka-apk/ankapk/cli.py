"""Komut satiri arayuzu: ``anka-apk``.

Ornekler:
    anka-apk info uygulama.apk
    anka-apk install uygulama.apk
    anka-apk list
    anka-apk doctor
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from ankapk.analyze import ApkError, ApkInfo, analyze_path
from ankapk.compat import Severity, assess
from ankapk.desktop import install_entry, remove_entry
from ankapk.doctor import diagnose
from ankapk.install import ApkInstaller, InstallResult, WaydroidError

DEFAULT_APPS = Path.home() / ".local/share/applications"
DEFAULT_ICONS = Path.home() / ".local/share/icons/hicolor/256x256/apps"


def _print_info(info: ApkInfo, report=None) -> None:
    print(f"Ad           : {info.label}")
    print(f"Paket        : {info.package}")
    print(f"Sürüm        : {info.version_name} (kod {info.version_code})")
    print(f"SDK          : min {info.min_sdk} · hedef {info.target_sdk}")
    print(f"Boyut        : {info.size/1024/1024:.1f} MB")
    print(f"ABI          : {', '.join(info.native_abis) or 'saf Java/Kotlin (native kod yok)'}")
    print(f"İmza         : {', '.join(info.signature_schemes) or 'imzasız'}")
    print(f"Başlatıcı    : {info.launcher_activity or 'yok'}")
    print(f"Simge        : {info.icon.path if info.icon else 'bulunamadı'}")
    if info.permissions:
        print("İzinler      :")
        for p in info.permissions:
            flag = {"info": " ", "warn": "!", "sensitive": "▲"}[p.level]
            print(f"  {flag} {p.label} ({p.name})")
    if info.warnings:
        print("Uyarılar     :")
        for w in info.warnings:
            print(f"  - {w}")
    if report is not None:
        print(f"Uyumluluk    : {report.summary_tr()}")


def info_json(info: ApkInfo) -> dict:
    return {
        "package": info.package,
        "label": info.label,
        "versionName": info.version_name,
        "versionCode": info.version_code,
        "minSdk": info.min_sdk,
        "targetSdk": info.target_sdk,
        "abis": info.native_abis,
        "signatures": info.signature_schemes,
        "launcher": info.launcher_activity,
        "icon": info.icon.path if info.icon else None,
        "permissions": [{"name": p.name, "label": p.label, "level": p.level} for p in info.permissions],
        "warnings": info.warnings,
        "sha256": info.sha256,
        "size": info.size,
    }


def cmd_info(args: argparse.Namespace) -> int:
    try:
        info = analyze_path(args.apk)
    except ApkError as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(info_json(info), ensure_ascii=False, indent=2))
        return 0
    report = assess(info) if args.check else None
    _print_info(info, report)
    return 0


def cmd_install(args: argparse.Namespace) -> int:
    try:
        info = analyze_path(args.apk)
    except ApkError as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 2
    installer = ApkInstaller()
    if args.dry_run:
        plan = installer.plan(info, arm_translation=args.arm_translation)
        print(f"Plan: {', '.join(plan.actions)}")
        print(plan.report.summary_tr())
        return 0 if plan.can_install else 1
    try:
        result: InstallResult = installer.install(
            info, progress=lambda msg, pct: print(f"  [{int(pct*100):3d}%] {msg}"),
            arm_translation=args.arm_translation)
    except WaydroidError as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 3
    print(result.message)
    if result.ok and not args.no_desktop:
        entry, icon = install_entry(info, DEFAULT_APPS, DEFAULT_ICONS)
        print(f"Masaüstü kısayolu: {entry}")
    return 0 if result.ok else 1


def cmd_uninstall(args: argparse.Namespace) -> int:
    result = ApkInstaller().uninstall(args.package)
    removed = remove_entry(args.package, DEFAULT_APPS, DEFAULT_ICONS)
    print(result.message)
    for path in removed:
        print(f"Silindi: {path}")
    return 0 if result.ok else 1


def cmd_list(args: argparse.Namespace) -> int:
    apps = ApkInstaller().installed()
    if args.json:
        print(json.dumps([a.__dict__ for a in apps], ensure_ascii=False, indent=2))
        return 0
    if not apps:
        print("Kurulu Android uygulaması yok.")
        return 0
    for app in apps:
        print(f"{app.label or app.package:<32} {app.package} {app.version}")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    report = diagnose()
    print(report.render())
    return 0 if report.ok else 1


def cmd_launch(args: argparse.Namespace) -> int:
    ok = ApkInstaller().launch(args.package)
    print("Başlatıldı." if ok else "Başlatılamadı.", file=sys.stdout if ok else sys.stderr)
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="anka-apk", description="Anka OS APK motoru")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("info", help="APK hakkında bilgi göster")
    p.add_argument("apk")
    p.add_argument("--json", action="store_true")
    p.add_argument("--check", action="store_true", help="uyumluluk denetimi de yap")
    p.set_defaults(func=cmd_info)

    p = sub.add_parser("install", help="APK'yı Waydroid'e kur")
    p.add_argument("apk")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--arm-translation", action="store_true")
    p.add_argument("--no-desktop", action="store_true")
    p.set_defaults(func=cmd_install)

    p = sub.add_parser("uninstall", help="Uygulamayı kaldır")
    p.add_argument("package")
    p.set_defaults(func=cmd_uninstall)

    p = sub.add_parser("list", help="Kurulu Android uygulamalarını listele")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("launch", help="Uygulamayı pencere olarak aç")
    p.add_argument("package")
    p.set_defaults(func=cmd_launch)

    p = sub.add_parser("doctor", help="Android katmanı tanı raporu")
    p.set_defaults(func=cmd_doctor)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
