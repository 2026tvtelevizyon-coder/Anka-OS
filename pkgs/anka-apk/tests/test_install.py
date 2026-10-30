"""Kurulum akisi testleri - sahte Waydroid arka ucu ile."""

from __future__ import annotations

from dataclasses import replace

import pytest

from ankapk.analyze import ApkError, analyze_path
from ankapk.install import (
    ApkInstaller,
    CommandResult,
    InstalledApp,
    MockRunner,
    SubprocessRunner,
    WaydroidError,
)
from conftest import apk


def info(**overrides):
    base = analyze_path(apk("TestActivity.apk"))
    return replace(base, **overrides) if overrides else base


def test_install_runs_waydroid_with_file_path():
    runner = MockRunner()
    installer = ApkInstaller(runner)
    path = apk("TestActivity.apk")
    result = installer.install(info(), apk_path=path)
    assert result.ok
    assert result.message == "TestsAndroguardApplication kuruldu."
    assert any(cmd[:2] == ["app", "install"] for cmd in runner.calls)
    install_cmd = next(c for c in runner.calls if c[:2] == ["app", "install"])
    assert install_cmd[2] == str(path)


def test_install_reports_progress_monotonically():
    installer = ApkInstaller(MockRunner())
    seen = []
    installer.install(info(), apk_path=apk("TestActivity.apk"),
                      progress=lambda msg, pct: seen.append((msg, pct)))
    percentages = [p for _, p in seen]
    assert percentages == sorted(percentages)
    assert percentages[-1] == 1.0


def test_blocked_apk_never_calls_waydroid():
    runner = MockRunner()
    installer = ApkInstaller(runner)
    result = installer.install(info(min_sdk=40), apk_path=apk("TestActivity.apk"))
    assert not result.ok
    assert runner.calls == []
    assert "Kurulamadı" in result.message


def test_missing_file_is_reported():
    installer = ApkInstaller(MockRunner())
    result = installer.install(info(path=None), apk_path=None)
    assert not result.ok
    assert "bulunamadı" in result.message


def test_plan_marks_update_when_package_installed():
    runner = MockRunner(installed=["tests.androguard"])
    plan = ApkInstaller(runner).plan(info())
    assert any("güncelle" in a for a in plan.actions)


def test_waydroid_failure_is_surfaced():
    runner = MockRunner(failing="app install")
    result = ApkInstaller(runner).install(info(), apk_path=apk("TestActivity.apk"))
    assert not result.ok
    assert "başarısız" in result.message
    assert "sahte hata" in result.message


def test_list_parses_json_and_strings():
    class MixedRunner(MockRunner):
        def run(self, args, timeout=120):
            if args[:2] == ["app", "list"]:
                return CommandResult(args, 0, '[{"packageName":"a.b","label":"A","versionName":"1"}]')
            return super().run(args, timeout)

    apps = ApkInstaller(MixedRunner()).installed()
    assert apps == [InstalledApp(package="a.b", label="A", version="1")]


def test_list_handles_garbage_output():
    class BadRunner(MockRunner):
        def run(self, args, timeout=120):
            return CommandResult(args, 0, "bu json degil")

    assert ApkInstaller(BadRunner()).installed() == []


def test_uninstall_and_launch():
    runner = MockRunner(installed=["tests.androguard"])
    installer = ApkInstaller(runner)
    assert installer.launch("tests.androguard")
    result = installer.uninstall("tests.androguard")
    assert result.ok
    assert "tests.androguard" not in runner.installed


def test_subprocess_runner_reports_missing_waydroid():
    runner = SubprocessRunner(waydroid_path="/nonexistent/waydroid")
    with pytest.raises(WaydroidError):
        runner.run(["app", "list"])


def test_analyze_errors_are_not_swallowed():
    with pytest.raises(ApkError):
        analyze_path(apk("multidex.apk"))
