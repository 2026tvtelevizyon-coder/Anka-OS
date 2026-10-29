"""Ikili (binary) Android XML ayristirici.

Android, APK icindeki AndroidManifest.xml dosyasini metin XML olarak degil,
AAPT2 tarafindan uretilen ikili bir bicimde saklar.  Bu modul o bicimi okuyup
normal bir XML agacina cevirir.

Bicim ozeti (ResChunk basliklari, kucuk endian):

    RES_XML_TYPE (0x0003)
      RES_STRING_POOL_TYPE (0x0001)   metin havuzu
      RES_XML_RESOURCE_MAP_TYPE (0x0180)  oznitelik adi -> kaynak kimligi
      RES_XML_START_NAMESPACE (0x0100)
      RES_XML_START_ELEMENT (0x0102)
      RES_XML_END_ELEMENT (0x0103)
      RES_XML_END_NAMESPACE (0x0101)
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional

# --- chunk turleri -----------------------------------------------------------
RES_STRING_POOL_TYPE = 0x0001
RES_XML_TYPE = 0x0003
RES_XML_START_NAMESPACE_TYPE = 0x0100
RES_XML_END_NAMESPACE_TYPE = 0x0101
RES_XML_START_ELEMENT_TYPE = 0x0102
RES_XML_END_ELEMENT_TYPE = 0x0103
RES_XML_CDATA_TYPE = 0x0104
RES_XML_RESOURCE_MAP_TYPE = 0x0180

# --- Res_value veri turleri --------------------------------------------------
TYPE_NULL = 0x00
TYPE_REFERENCE = 0x01
TYPE_ATTRIBUTE = 0x02
TYPE_STRING = 0x03
TYPE_FLOAT = 0x04
TYPE_DIMENSION = 0x05
TYPE_FRACTION = 0x06
TYPE_DYNAMIC_REFERENCE = 0x07
TYPE_INT_DEC = 0x10
TYPE_INT_HEX = 0x11
TYPE_INT_BOOLEAN = 0x12
TYPE_INT_COLOR_ARGB8 = 0x1C
TYPE_INT_COLOR_RGB8 = 0x1D
TYPE_INT_COLOR_ARGB4 = 0x1E
TYPE_INT_COLOR_RGB4 = 0x1F

# AAPT bazi manifestlerde oznitelik adlarini bosaltir ve yalnizca kaynak
# kimligini birakir.  Bu tablo, en sik kullanilan android: ozniteliklerini
# kimliklerinden isme cevirmek icindir.
RESOURCE_ID_NAMES: Dict[int, str] = {
    0x01010000: "theme",
    0x01010001: "label",
    0x01010002: "icon",
    0x01010003: "name",
    0x01010004: "manageSpaceActivity",
    0x01010005: "allowClearUserData",
    0x01010006: "permission",
    0x01010007: "readPermission",
    0x01010008: "writePermission",
    0x01010009: "protectionLevel",
    0x0101000A: "permissionGroup",
    0x0101000B: "sharedUserId",
    0x0101000C: "hasCode",
    0x0101000D: "persistent",
    0x0101000E: "enabled",
    0x0101000F: "debuggable",
    0x01010010: "exported",
    0x01010011: "process",
    0x01010012: "taskAffinity",
    0x01010013: "multiprocess",
    0x01010014: "finishOnTaskLaunch",
    0x01010015: "clearTaskOnLaunch",
    0x01010016: "stateNotNeeded",
    0x01010017: "excludeFromRecents",
    0x01010018: "authorities",
    0x01010019: "syncable",
    0x0101001A: "initOrder",
    0x0101001B: "grantUriPermissions",
    0x0101001C: "priority",
    0x0101001D: "launchMode",
    0x0101001E: "screenOrientation",
    0x0101001F: "configChanges",
    0x01010020: "description",
    0x01010021: "targetPackage",
    0x01010022: "handleProfiling",
    0x01010023: "functionalTest",
    0x01010024: "value",
    0x01010025: "resource",
    0x01010026: "mimeType",
    0x01010027: "scheme",
    0x01010028: "host",
    0x01010029: "port",
    0x0101002A: "path",
    0x0101002B: "pathPrefix",
    0x0101002C: "pathPattern",
    0x0101002D: "action",
    0x0101002E: "data",
    0x0101002F: "targetClass",
    0x0101020C: "minSdkVersion",
    0x0101021B: "versionCode",
    0x0101021C: "versionName",
    0x01010270: "targetSdkVersion",
    0x01010271: "maxSdkVersion",
    0x01010272: "installLocation",
    0x0101039B: "versionCodeMajor",
    0x01010544: "extractNativeLibs",
    0x01010572: "usesCleartextTraffic",
    0x01010573: "roundIcon",
    0x0101057A: "requestLegacyExternalStorage",
    0x0101063B: "compileSdkVersion",
    0x0101063C: "compileSdkVersionCodename",
    0x0101064E: "appComponentFactory",
}

ANDROID_NS = "http://schemas.android.com/apk/res/android"


class AxmlError(ValueError):
    """Ikili XML cozulemediginde firlatilir."""


@dataclass
class Attr:
    namespace: Optional[str]
    name: str
    raw_value: Optional[str]
    value_type: int
    data: int

    @property
    def full_name(self) -> str:
        return f"{self.namespace}:{self.name}" if self.namespace else self.name

    @property
    def value(self):
        """Anlamli Python degeri: metin, sayi veya bool."""
        if self.value_type == TYPE_STRING and self.raw_value is not None:
            return self.raw_value
        if self.raw_value is not None and self.value_type != TYPE_REFERENCE:
            return self.raw_value
        if self.value_type in (TYPE_INT_BOOLEAN,):
            return self.data != 0
        if self.value_type in (TYPE_INT_DEC, TYPE_INT_HEX):
            return self.data
        if self.value_type == TYPE_REFERENCE:
            return ResourceRef(self.data)
        if self.value_type == TYPE_FLOAT:
            return struct.unpack("<f", struct.pack("<I", self.data))[0]
        return self.raw_value if self.raw_value is not None else self.data


@dataclass(frozen=True)
class ResourceRef:
    """0x7f...... bicimli kaynak referansi (cozulmemis)."""

    res_id: int

    def __str__(self) -> str:  # pragma: no cover - sadece gosterim
        return f"@0x{self.res_id:08x}"


@dataclass
class Element:
    tag: str
    namespace: Optional[str]
    attrs: List[Attr] = field(default_factory=list)
    children: List["Element"] = field(default_factory=list)
    parent: Optional["Element"] = None

    # --- yardimcilar -------------------------------------------------------
    def get(self, name: str, default=None):
        """Adi verilen ozniteligi dondurur (namespace'ten bagimsiz)."""
        for attr in self.attrs:
            if attr.name == name:
                return attr.value
        return default

    def attr(self, name: str) -> Optional[Attr]:
        for attr in self.attrs:
            if attr.name == name:
                return attr
        return None

    def find_all(self, tag: str) -> Iterator["Element"]:
        for child in self.children:
            if child.tag == tag:
                yield child
            yield from child.find_all(tag)

    def find(self, tag: str) -> Optional["Element"]:
        return next(self.find_all(tag), None)

    def walk(self) -> Iterator["Element"]:
        yield self
        for child in self.children:
            yield from child.walk()

    def to_dict(self) -> dict:
        return {
            "tag": self.tag,
            "attrs": {
                a.name: (a.value if not isinstance(a.value, ResourceRef) else None)
                for a in self.attrs
            },
            "children": [c.to_dict() for c in self.children],
        }


class StringPool:
    """ResStringPool chunk'i: UTF-8 ve UTF-16 varyantlarini okur."""

    def __init__(self, data: bytes, offset: int) -> None:
        header_size, = struct.unpack_from("<H", data, offset + 2)
        self.header_size = header_size
        (
            self.string_count,
            self.style_count,
            self.flags,
            strings_start,
            styles_start,
        ) = struct.unpack_from("<IIIII", data, offset + 8)
        self.utf8 = bool(self.flags & 0x100)
        offsets_at = offset + header_size
        self._offset_table = offsets_at
        self._strings_base = offset + strings_start
        self._data = data

    def get(self, index: int) -> str:
        if index < 0 or index >= self.string_count:
            return ""
        pos = self._strings_base + struct.unpack_from("<I", self._data, self._offset_table + 4 * index)[0]
        if self.utf8:
            # iki varint: karakter sayisi, bayt sayisi
            _, pos = _read_varint8(self._data, pos)
            length, pos = _read_varint8(self._data, pos)
            return self._data[pos: pos + length].decode("utf-8", errors="replace")
        length, = struct.unpack_from("<H", self._data, pos)
        pos += 2
        if length & 0x8000:  # uzun metin: iki kelime
            length = ((length & 0x7FFF) << 16) | struct.unpack_from("<H", self._data, pos)[0]
            pos += 2
        return self._data[pos: pos + length * 2].decode("utf-16-le", errors="replace")


def _read_varint8(data: bytes, pos: int):
    """UTF-8 havuzundaki 1-2 baytlik uzunluk alanini okur. (deger, yeni_pos)"""
    val = data[pos]
    pos += 1
    if val & 0x80:
        val = ((val & 0x7F) << 8) | data[pos]
        pos += 1
    return val, pos


def parse_axml(data: bytes) -> Element:
    """Ikili XML verisini Element agacina cevirir."""
    if len(data) < 8:
        raise AxmlError("Ikili XML cok kisa")
    chunk_type, header_size, total_size = struct.unpack_from("<HHI", data, 0)
    if chunk_type != RES_XML_TYPE:
        raise AxmlError(f"Beklenen ikili XML (0x0003), bulunan: 0x{chunk_type:04x}")
    total_size = min(total_size, len(data))
    pool: Optional[StringPool] = None
    res_map: List[int] = []
    root: Optional[Element] = None
    stack: List[Element] = []
    ns_stack: List[Optional[str]] = []
    pos = header_size

    while pos + 8 <= total_size:
        ctype, chead, csize = struct.unpack_from("<HHI", data, pos)
        if csize < 8:
            break
        try:
            if ctype == RES_STRING_POOL_TYPE and pool is None:
                pool = StringPool(data, pos)
            elif ctype == RES_XML_RESOURCE_MAP_TYPE:
                count = (csize - chead) // 4
                res_map = list(struct.unpack_from(f"<{count}I", data, pos + chead))
            elif ctype == RES_XML_START_NAMESPACE_TYPE:
                prefix_idx, uri_idx = struct.unpack_from("<II", data, pos + chead)
                uri = pool.get(uri_idx) if pool else None
                ns_stack.append(uri)
            elif ctype == RES_XML_END_NAMESPACE_TYPE:
                if ns_stack:
                    ns_stack.pop()
            elif ctype == RES_XML_START_ELEMENT_TYPE:
                elem = _parse_start_element(data, pos + chead, pool, res_map, ns_stack)
                if stack:
                    elem.parent = stack[-1]
                    stack[-1].children.append(elem)
                elif root is None:
                    root = elem
                stack.append(elem)
            elif ctype == RES_XML_END_ELEMENT_TYPE:
                if stack:
                    stack.pop()
            # CDATA ve bilinmeyen chunk'lar sessizce atlanir
        except (struct.error, IndexError) as exc:  # bozuk dosya
            raise AxmlError(f"Bozuk chunk 0x{ctype:04x} @ {pos}: {exc}") from exc
        pos += csize

    if root is None:
        raise AxmlError("Ikili XML icinde kok eleman yok")
    return root


def _parse_start_element(
    data: bytes,
    pos: int,
    pool: Optional[StringPool],
    res_map: List[int],
    ns_stack: List[Optional[str]],
) -> Element:
    ns_idx, name_idx = struct.unpack_from("<II", data, pos)
    attr_start, attr_size, attr_count = struct.unpack_from("<HHH", data, pos + 8)
    attrs: List[Attr] = []
    base = pos + attr_start
    for i in range(attr_count):
        ap = base + i * attr_size
        a_ns, a_name, a_raw = struct.unpack_from("<III", data, ap)
        v_size, v_res0, v_type, v_data = struct.unpack_from("<HBBI", data, ap + 12)
        name = _resolve_attr_name(pool, a_name, res_map)
        raw_value = pool.get(a_raw) if (pool and a_raw != 0xFFFFFFFF) else None
        namespace = pool.get(a_ns) if (pool and a_ns != 0xFFFFFFFF) else None
        attrs.append(Attr(namespace, name, raw_value, v_type, v_data))
    tag = pool.get(name_idx) if pool else ""
    elem_ns = pool.get(ns_idx) if (pool and ns_idx != 0xFFFFFFFF) else None
    if elem_ns is None and ns_stack:
        elem_ns = ns_stack[-1]
    return Element(tag=tag, namespace=elem_ns, attrs=attrs)


def _resolve_attr_name(pool: Optional[StringPool], idx: int, res_map: List[int]) -> str:
    """Oznitelik adini bulur; ad bosaltilmissa kaynak kimligi tablosuna bakar."""
    name = pool.get(idx) if pool else ""
    if name:
        return name
    if 0 <= idx < len(res_map):
        known = RESOURCE_ID_NAMES.get(res_map[idx])
        if known:
            return known
        return f"0x{res_map[idx]:08x}"
    return f"attr_{idx}"
