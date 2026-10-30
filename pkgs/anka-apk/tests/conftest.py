"""Ortak test yardimcilari.

Gercek APK fixture'lari depoda tutulmaz; ``scripts/fetch_fixtures.py`` indirir.
Ag yoksa ilgili testler atlanir (skip), boylece test paketi her ortamda calisir.
"""

from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent
FIXTURE_DIR = ROOT / "fixtures" / "apk"
sys.path.insert(0, str(ROOT.parent))


def apk(name: str) -> pathlib.Path:
    """Fixture yolunu dondurur; dosya yoksa testi atlar."""
    path = FIXTURE_DIR / name
    if not path.is_file() or path.stat().st_size == 0:
        pytest.skip(f"fixture yok: {name} (python3 scripts/fetch_fixtures.py)")
    return path


@pytest.fixture
def fixture_apk():
    return apk
