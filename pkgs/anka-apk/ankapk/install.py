"""Waydroid arka ucu + kurulum akisi.

Bu modul, Anka Paketcisi'nin (GUI) kullandigi motorun kalbidir.  Waydroid
komutlarini soyut bir ``Runner`` uzerinden cagirir; boylece testler gercek
Waydroid olmadan, sahte bir arka uc ile tum akisi dogrulayabilir.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Protocol

from ankapk.analyze import ApkInfo
from ankapk.compat import CompatibilityReport, assess

Progress = Callable[[str, float], None]


class WaydroidError(RuntimeError):
    """Waydroid cagrisi basarisiz oldu."""


class Runner(Protocol):  # pragma: no cover - protokol
    def run(self, args: List[str], timeout: int = 120) -> "CommandResult": ...


@dataclass
class CommandResult:
    args: List[str]
    returncode: int
    stdout: str = ""
    stderr: str = ""

    @property
    def ok(self) -> bool:
        return self.returncode == 0


@dataclass
class InstalledApp:
    package: str
    label: str = ""
    version: str = ""


class SubprocessRunner:
    """Gercek sistemde komut calistirir."""

    def __init__(self, waydroid_path: Optional[str] = None) -> None:
        self.waydroid = waydroid_path or shutil.which("waydroid") or "waydroid"

    def run(self, args: List[str], timeout: int = 120) -> CommandResult:
        cmd = [self.waydroid] + args
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except FileNotFoundError as exc:
            raise WaydroidError("Waydroid kurulu değil (waydroid komutu bulunamadı).") from exc
        except subprocess.TimeoutExpired as exc:
            raise WaydroidError(f"Komut zaman aşımına uğradı: {' '.join(cmd)}") from exc
        return CommandResult(cmd, proc.returncode, proc.stdout, proc.stderr)


class MockRunner:
    """Testler icin sahte Waydroid: senaryolari programlanabilir."""

    def __init__(self, installed: Optional[List[str]] = None,
                 failing: Optional[str] = None) -> None:
        self.installed: Dict[str, str] = {p: p for p in (installed or [])}
        self.failing = failing
        self.calls: List[List[str]] = []
        self._next_install: Optional[str] = None

    def run(self, args: List[str], timeout: int = 120) -> CommandResult:
        self.calls.append(list(args))
        if self.failing and self.failing in " ".join(args):
            return CommandResult(args, 1, "", "sahte hata: " + self.failing)
        if args[:2] == ["app", "install"]:
            pkg = self._next_install or "com.example.mock"
            self.installed[pkg] = args[2] if len(args) > 2 else pkg
            return CommandResult(args, 0, "installed " + pkg)
        if args[:2] == ["app", "list"]:
            data = [{"packageName": p, "label": p, "versionName": "1.0"} for p in self.installed]
            return CommandResult(args, 0, json.dumps(data))
        if args[:2] == ["app", "launch"]:
            return CommandResult(args, 0, "launched")
        if args[:2] == ["app", "remove"]:
            self.installed.pop(args[2] if len(args) > 2 else "", None)
            return CommandResult(args, 0, "removed")
        if args[:2] == ["app", "list"]:
            return CommandResult(args, 0, "[]")
        return CommandResult(args, 0, "")

    def expect_install_package(self, package: str) -> None:
        self._next_install = package


@dataclass
class InstallPlan:
    info: ApkInfo
    report: CompatibilityReport
    actions: List[str] = field(default_factory=list)

    @property
    def can_install(self) -> bool:
        return self.report.ok


@dataclass
class InstallResult:
    ok: bool
    package: str
    message: str
    actions_done: List[str] = field(default_factory=list)


class ApkInstaller:
    """Kurulum, kaldirma, guncelleme ve listeleme akislarini yonetir."""

    def __init__(self, runner: Optional[Runner] = None, image_sdk: int = 33) -> None:
        self.runner: Runner = runner or SubprocessRunner()
        self.image_sdk = image_sdk

    # -- planlama -----------------------------------------------------------
    def plan(self, info: ApkInfo, arm_translation: bool = False) -> InstallPlan:
        report = assess(info, image_sdk=self.image_sdk, arm_translation=arm_translation)
        actions: List[str] = []
        if info.package in {a.package for a in self.installed()}:
            actions.append("güncelle")
        else:
            actions.append("kur")
        if not info.launcher_activity:
            actions.append("menüye eklenmeyecek")
        for f in report.warnings:
            actions.append(f"uyarı: {f.message}")
        return InstallPlan(info=info, report=report, actions=actions)

    # -- islemler -----------------------------------------------------------
    def install(self, info: ApkInfo, apk_path: Optional[Path] = None,
                progress: Optional[Progress] = None, arm_translation: bool = False) -> InstallResult:
        report = assess(info, image_sdk=self.image_sdk, arm_translation=arm_translation)
        if not report.ok:
            return InstallResult(False, info.package, "Kurulamadı: " + report.summary_tr())
        src = Path(apk_path or info.path or "")
        if not src.is_file():
            return InstallResult(False, info.package, f"APK bulunamadı: {src}")
        emitted: List[str] = []

        def step(label: str, pct: float) -> None:
            emitted.append(label)
            if progress:
                progress(label, pct)

        step("Waydroid oturumu denetleniyor", 0.05)
        result = self.runner.run(["app", "install", str(src)], timeout=600)
        if not result.ok:
            return InstallResult(False, info.package,
                                 "Waydroid kurulumu başarısız: " + (result.stderr.strip() or "bilinmeyen hata"),
                                 emitted)
        step("Kurulum tamamlandı", 0.9)
        step(f"{info.label} hazır", 1.0)
        return InstallResult(True, info.package, f"{info.label} kuruldu.", emitted)

    def uninstall(self, package: str) -> InstallResult:
        result = self.runner.run(["app", "remove", package], timeout=120)
        if result.ok:
            return InstallResult(True, package, f"{package} kaldırıldı.")
        return InstallResult(False, package, "Kaldırma başarısız: " + (result.stderr.strip() or "hata"))

    def launch(self, package: str) -> bool:
        return self.runner.run(["app", "launch", package], timeout=60).ok

    def installed(self) -> List[InstalledApp]:
        result = self.runner.run(["app", "list"])
        if not result.ok:
            return []
        try:
            data = json.loads(result.stdout or "[]")
        except json.JSONDecodeError:
            return []
        apps: List[InstalledApp] = []
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    apps.append(InstalledApp(
                        package=item.get("packageName") or item.get("package") or "",
                        label=item.get("label") or "",
                        version=item.get("versionName") or "",
                    ))
                elif isinstance(item, str):
                    apps.append(InstalledApp(package=item))
        return apps
