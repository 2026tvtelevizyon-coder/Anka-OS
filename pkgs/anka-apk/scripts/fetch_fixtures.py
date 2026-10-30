#!/usr/bin/env python3
"""Test fixture'larini indirir (gercek APK dosyalari).

APK dosyalarini depoya koymuyoruz (boyut + lisans); bunun yerine kucuk
ornekler GitHub API uzerinden indirilip onbelleğe alinir.  Ag yoksa testler
ilgili bolumleri atlar.

Kullanim:
    python3 scripts/fetch_fixtures.py [--dir tests/fixtures/apk]
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import urllib.request
from pathlib import Path

REPO = "androguard/androguard"
REF = "master"
BASE = f"https://api.github.com/repos/{REPO}/contents/tests/data/APK"

# (alt_dizin, dosya) - kucuk ve farkli ozellikleri kapsayan ornekler.
# 1 MB ustu dosyalar GitHub API ile indirilemedigi icin secilmedi.
FIXTURES = [
    ("", "TestActivity.apk"),                    # basit APK, v1 imza, ikon
    ("", "AndroidManifest_ShortName.apk"),       # bosaltilmis oznitelik adlari
    ("", "TestActivity_signed_both.apk"),        # v1 + v2 imza
    ("", "a2dp.Vol_137.apk"),                    # gercek uygulama, izinler, mipmap
    ("", "com.politedroid_4.apk"),               # kucuk gercek uygulama
    ("", "duplicate.permisssions_9999999.apk"),  # yinelenen izinler
    ("apksig", "golden-aligned-v2v3-out.apk"),   # yalnizca v2/v3, native lib
    ("apksig", "golden-aligned-v1-out.apk"),     # yalnizca v1
    ("apksig", "debuggable-boolean.apk"),        # debuggable=true
    ("apksig", "empty-unsigned.apk"),            # bozuk APK (hata testi)
    ("", "Invalid.apk"),                         # bozuk arşiv (hata testi)
    ("", "multidex.apk"),                        # manifest yok (hata testi)
]


def fetch(name: str, out_dir: Path, subdir: str = "") -> Path:
    target = out_dir / name
    if target.exists() and target.stat().st_size > 0:
        print(f"  mevcut  {name}")
        return target
    url = f"{BASE}/{subdir or ''}{'/' if subdir else ''}{name}?ref={REF}"
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                               "User-Agent": "anka-os-fixtures"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.load(resp)
    if "content" not in payload:
        raise RuntimeError(f"{name}: API yanitinda icerik yok")
    data = base64.b64decode(payload["content"])
    target.write_bytes(data)
    print(f"  indirildi {name} ({len(data)} bayt)")
    return target


def main() -> int:
    here = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", default=str(here / "tests/fixtures/apk"))
    args = parser.parse_args()
    out = Path(args.dir)
    out.mkdir(parents=True, exist_ok=True)
    print(f"Fixture dizini: {out}")
    failures = 0
    for subdir, name in FIXTURES:
        try:
            fetch(name, out, subdir)
        except Exception as exc:  # ag yoksa testler atlar
            failures += 1
            print(f"  HATA {name}: {exc}", file=sys.stderr)
    if failures:
        print(f"{failures} fixture indirilemedi; ilgili testler atlanacak.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
