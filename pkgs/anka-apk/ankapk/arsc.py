"""resources.arsc ayristirici.

APK icindeki metin/kaynak tablosunu okur.  Bizim icin onemli olan iki sey:
uygulama etiketi (app label) ve simge (icon) kaynaginin cozulmesi.

Bicim:
    RES_TABLE_TYPE (0x0002)
      global string pool
      RES_TABLE_PACKAGE_TYPE (0x0200)
        type string pool
        key string pool
        RES_TABLE_TYPE_SPEC_TYPE (0x0201)
        RES_TABLE_TYPE_TYPE (0x0202)  -> girdiler (ResTable_entry)
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from ankapk.axml import (
    TYPE_INT_BOOLEAN,
    TYPE_REFERENCE,
    TYPE_STRING,
    StringPool,
)

RES_TABLE_TYPE = 0x0002
RES_TABLE_PACKAGE_TYPE = 0x0200
RES_TABLE_TYPE_TYPE = 0x0201
RES_TABLE_TYPE_SPEC_TYPE = 0x0202

FLAG_COMPLEX = 0x0001
FLAG_SPARSE = 0x01
FLAG_OFFSET16 = 0x02
NO_ENTRY = 0xFFFFFFFF

# Yogunluk (density) bayraklari - simge seciminde kullanilir
DENSITY_ANY = 0xFFFE
DENSITY_NONE = 0xFFFF


class ArscError(ValueError):
    """Kaynak tablosu cozulemediginde firlatilir."""


@dataclass(frozen=True)
class Config:
    density: int = 0
    language: str = ""
    region: str = ""
    sdk: int = 0
    raw: bytes = b""

    @property
    def is_default(self) -> bool:
        return self.density in (0, DENSITY_NONE, DENSITY_ANY) and not self.language


@dataclass
class Entry:
    type_name: str
    key_name: str
    data_type: int
    data: int
    string_value: Optional[str]
    config: Config
    res_id: int

    @property
    def value(self):
        if self.data_type == TYPE_STRING:
            return self.string_value
        if self.data_type == TYPE_REFERENCE:
            return Reference(self.data)
        if self.data_type == TYPE_INT_BOOLEAN:
            return self.data != 0
        return self.data


@dataclass(frozen=True)
class Reference:
    res_id: int

    def __str__(self) -> str:  # pragma: no cover - gosterim
        return f"@0x{self.res_id:08x}"


@dataclass
class TypeChunk:
    type_id: int
    type_name: str
    entries: Dict[int, Entry] = field(default_factory=dict)


def _decode_string_pool_string(data: bytes, pos: int, utf8: bool) -> str:  # pragma: no cover
    raise NotImplementedError("StringPool kullanin")


def _pool_at(data: bytes, offset: int) -> StringPool:
    ctype, = struct.unpack_from("<H", data, offset)
    if ctype != 0x0001:
        raise ArscError(f"Beklenen string pool, bulunan 0x{ctype:04x} @ {offset}")
    return StringPool(data, offset)


def _config_from(data: bytes, offset: int, end: int) -> Config:
    """ResTable_config: dil/bolge/dpi alanlarini okur."""
    size, = struct.unpack_from("<I", data, offset)
    size = min(size, max(0, end - offset))
    raw = data[offset: offset + size]
    density = 0
    language = ""
    region = ""
    sdk = 0
    if size >= 16:
        # imsi(4) + locale(4) + screenType(4) + input(4)
        lang = raw[8:10]
        reg = raw[10:12]
        language = lang.decode("ascii", "ignore").rstrip("\x00")
        region = reg.decode("ascii", "ignore").rstrip("\x00")
    if size >= 16:
        density, = struct.unpack_from("<H", raw, 14)
    if size >= 26:
        sdk, = struct.unpack_from("<H", raw, 24)
    return Config(density=density, language=language, region=region, sdk=sdk, raw=raw)


class ArscTable:
    """resources.arsc dosyasinin sorgulanabilir hali."""

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.strings: Optional[StringPool] = None
        self.entries: Dict[int, List[Entry]] = {}
        self._parse()

    # -- genel API ----------------------------------------------------------
    def resolve(self, res_id: int, prefer_density: bool = False):
        """Kaynak kimligini en uygun yapilandirmadan cozer."""
        candidates = self.entries.get(res_id)
        if not candidates:
            return None
        default = [e for e in candidates if e.config.is_default]
        if default:
            return _with_follow(default[0], self)
        if prefer_density:
            with_path = [e for e in candidates if isinstance(e.value, str) and _looks_like_file(e.value)]
            if with_path:
                best = max(with_path, key=lambda e: e.config.density if e.config.density not in (DENSITY_NONE,) else 0)
                return _with_follow(best, self)
        return _with_follow(candidates[0], self)

    # -- ayristirma ---------------------------------------------------------
    def _parse(self) -> None:
        data = self.data
        if len(data) < 12:
            raise ArscError("resources.arsc cok kisa")
        ctype, header_size, total = struct.unpack_from("<HHI", data, 0)
        if ctype != RES_TABLE_TYPE:
            raise ArscError(f"Beklenen tablo (0x0002), bulunan 0x{ctype:04x}")
        total = min(total, len(data))
        pos = header_size
        while pos + 8 <= total:
            chunk_type, chunk_header, chunk_size = struct.unpack_from("<HHI", data, pos)
            if chunk_size < 8:
                break
            if chunk_type == 0x0001 and self.strings is None:
                self.strings = StringPool(data, pos)
            elif chunk_type == RES_TABLE_PACKAGE_TYPE:
                self._parse_package(pos, chunk_size, chunk_header)
            pos += chunk_size

    def _parse_package(self, pos: int, size: int, header_size: int) -> None:
        data = self.data
        pkg_id, = struct.unpack_from("<I", data, pos + 8)
        type_strings_off, _, key_strings_off, _ = struct.unpack_from("<IIII", data, pos + 268)
        type_pool = _pool_at(data, pos + type_strings_off)
        key_pool = _pool_at(data, pos + key_strings_off)
        end = pos + size
        p = pos + header_size
        while p + 8 <= end:
            ctype, chead, csize = struct.unpack_from("<HHI", data, p)
            if csize < 8:
                break
            if ctype == RES_TABLE_TYPE_TYPE:
                self._parse_type(p, chead, csize, pkg_id, type_pool, key_pool)
            p += csize

    def _parse_type(self, pos: int, header_size: int, size: int, pkg_id: int,
                    type_pool: StringPool, key_pool: StringPool) -> None:
        data = self.data
        type_id = data[pos + 8]
        flags = data[pos + 9]
        entry_count, entries_start = struct.unpack_from("<II", data, pos + 12)
        config = _config_from(data, pos + 20, pos + header_size)
        type_name = type_pool.get(type_id - 1)

        offsets: List[int] = []
        idx_at = pos + header_size
        if flags & FLAG_SPARSE:
            pairs = entry_count
            for i in range(pairs):
                e_idx = struct.unpack_from("<H", data, idx_at + 4 * i)[0]
                e_off = struct.unpack_from("<H", data, idx_at + 4 * i + 2)[0] * 4
                offsets.append((e_idx, e_off))
        elif flags & FLAG_OFFSET16:
            for i in range(entry_count):
                o = struct.unpack_from("<H", data, idx_at + 2 * i)[0]
                offsets.append((i, o * 4 if o != 0xFFFF else NO_ENTRY))
        else:
            for i in range(entry_count):
                o = struct.unpack_from("<I", data, idx_at + 4 * i)[0]
                offsets.append((i, o))

        entries_base = pos + entries_start
        for entry_index, entry_offset in offsets:
            if entry_offset == NO_ENTRY or entry_offset == 0xFFFF:
                continue
            ep = entries_base + entry_offset
            if ep + 8 > pos + size:
                continue
            e_size, e_flags, key_idx = struct.unpack_from("<HHI", data, ep)
            if e_flags & FLAG_COMPLEX:
                continue  # harita/bag olusumlari simdilik gerekli degil
            value_at = ep + e_size
            if value_at + 8 > pos + size:
                continue
            v_size, _, v_type, v_data = struct.unpack_from("<HBBI", data, value_at)
            string_value = None
            if v_type == TYPE_STRING and self.strings is not None:
                string_value = self.strings.get(v_data)
            res_id = (pkg_id << 24) | (type_id << 16) | entry_index
            self.entries.setdefault(res_id, []).append(
                Entry(
                    type_name=type_name,
                    key_name=key_pool.get(key_idx),
                    data_type=v_type,
                    data=v_data,
                    string_value=string_value,
                    config=config,
                    res_id=res_id,
                )
            )


def _with_follow(entry: Entry, table: "ArscTable", depth: int = 0) -> Entry:
    """Referanslari (ornek: label -> @string/app_name) takip eder."""
    if isinstance(entry.value, Reference) and depth < 5:
        target = table.resolve(entry.value.res_id)
        if target is not None:
            return _with_follow(target, table, depth + 1)
    return entry


def _looks_like_file(value: str) -> bool:
    return value.startswith("res/") or value.endswith((".png", ".webp", ".jpg", ".xml"))
