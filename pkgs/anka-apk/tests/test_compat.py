"""Uyumluluk degerlendirmesi testleri."""

from __future__ import annotations

from dataclasses import replace

from ankapk.compat import Severity, assess
from ankapk.analyze import Permission, analyze_path
from conftest import apk


def base_info(**overrides):
    info = analyze_path(apk("TestActivity.apk"))
    return replace(info, **overrides) if overrides else info


def codes(report):
    return {f.code for f in report.findings}


def test_normal_apk_is_installable():
    report = assess(base_info(min_sdk=21, target_sdk=30))
    assert report.ok
    assert "arm-only" not in codes(report)


def test_too_new_sdk_blocks():
    report = assess(base_info(min_sdk=35))
    assert not report.ok
    assert "sdk-too-new" in codes(report)
    assert "API 35" in report.summary_tr()


def test_arm_only_blocks_without_translation():
    report = assess(base_info(native_abis=["armeabi-v7a", "arm64-v8a"]))
    assert not report.ok
    assert "arm-only" in codes(report)
    blocker = next(f for f in report.blockers if f.code == "arm-only")
    assert "libndk" in blocker.hint


def test_arm_only_is_allowed_with_translation():
    report = assess(base_info(native_abis=["arm64-v8a"]), arm_translation=True)
    assert report.ok
    assert "arm-translated" in codes(report)


def test_x86_64_native_is_fine():
    report = assess(base_info(native_abis=["x86_64", "arm64-v8a"]))
    assert report.ok


def test_unsigned_apk_warns_but_does_not_block():
    report = assess(base_info(signature_schemes=[]))
    assert report.ok
    assert "unsigned" in codes(report)
    assert report.warnings[0].severity is Severity.WARNING


def test_no_launcher_warns():
    report = assess(base_info(launcher_activity=None))
    assert "no-launcher" in codes(report)


def test_sensitive_permissions_are_listed():
    perms = [
        Permission("android.permission.CAMERA", "Kamera", "sensitive"),
        Permission("android.permission.INTERNET", "İnternet erişimi", "info"),
    ]
    report = assess(base_info(permissions=perms))
    finding = next(f for f in report.findings if f.code == "sensitive-permissions")
    assert "Kamera" in finding.message
    assert "İnternet" not in finding.message


def test_low_disk_warns():
    report = assess(base_info(), apk_size_mb=500, min_disk_free_mb=800)
    assert "low-disk" in codes(report)


def test_enough_disk_is_quiet():
    report = assess(base_info(), apk_size_mb=50, min_disk_free_mb=8000)
    assert "low-disk" not in codes(report)


def test_missing_package_blocks():
    report = assess(base_info(package=""))
    assert not report.ok
    assert "no-package" in codes(report)


def test_summary_is_turkish_and_complete():
    clean = base_info(min_sdk=21, target_sdk=30, manifest_xml=None)
    assert assess(clean).summary_tr() == "Kurulabilir."
    bad = assess(base_info(min_sdk=40))
    assert bad.summary_tr().startswith("Kurulamaz:")
