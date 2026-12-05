#!/usr/bin/env python3
"""Anka duvar kagidi uretici (harici bagimlilik yok).

1920x1080 PNG: koyu kirmizi-lacivert gradyan + Anka motifi (kanat cizgileri)
+ ince grid dokusu.  PNG yazimi saf Python (zlib + struct) ile yapilir.
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

W, H = 1920, 1080

TOP = (11, 13, 20)
MID = (30, 22, 36)
BOTTOM = (60, 18, 22)
ACCENT = (226, 69, 47)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def base_color(x: int, y: int) -> tuple:
    ty = y / H
    if ty < 0.55:
        return lerp(TOP, MID, ty / 0.55)
    return lerp(MID, BOTTOM, (ty - 0.55) / 0.45)


def in_feather(x: int, y: int) -> bool:
    """Anka kusunun basitlestirilmis kanat motifi (merkez sag-alt)."""
    cx, cy = W * 0.72, H * 0.42
    dx, dy = x - cx, y - cy
    if dx < 0:
        return False
    # egik kanat: y = 0.55*x uzerinde ince bant + uc noktalari
    band = abs(dy - dx * 0.42 + 40)
    if band < 6 + max(0, 90 - dx * 0.12):
        return True
    band2 = abs(dy - dx * 0.62 + 150)
    if band2 < 4 + max(0, 60 - dx * 0.15):
        return True
    return False


def build_rows():
    rows = []
    for y in range(H):
        row = bytearray()
        row.append(0)  # filtre: 0 (None)
        for x in range(W):
            r, g, b = base_color(x, y)
            # ince doku (her 48 pikselde 1 birim aydinlatma)
            if x % 48 == 0 or y % 48 == 0:
                r, g, b = min(255, r + 6), min(255, g + 7), min(255, b + 10)
            if in_feather(x, y):
                r, g, b = lerp((r, g, b), ACCENT, 0.75)
            # hafif vinyet
            vx = abs(x - W / 2) / (W / 2)
            vy = abs(y - H / 2) / (H / 2)
            v = min(1.0, (vx * vx + vy * vy) * 0.28)
            r, g, b = int(r * (1 - v)), int(g * (1 - v)), int(b * (1 - v))
            row += bytes((r, g, b))
        rows.append(bytes(row))
    return b"".join(rows)


def write_png(path: Path) -> None:
    raw = build_rows()

    def chunk(tag: bytes, payload: bytes) -> bytes:
        return (struct.pack(">I", len(payload)) + tag + payload
                + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    data = (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    print(f"yazildi: {path} ({len(data) / 1024:.0f} KB)")


if __name__ == "__main__":
    write_png(Path(__file__).resolve().parent / "branding" / "anka-wallpaper.png")
