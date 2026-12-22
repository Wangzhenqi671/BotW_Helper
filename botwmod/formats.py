"""BotW resource format helpers (Yaz0, SARC, BYML, AAMP, MSBT, RSTB)."""
from __future__ import annotations

import binascii
import io
import struct

import oead
import rstb


# ---------------------------------------------------------------- Yaz0
def unwrap(data: bytes) -> tuple[bytes, bool]:
    """Return (uncompressed_bytes, was_yaz0)."""
    if data[:4] == b"Yaz0":
        return bytes(oead.yaz0.decompress(data)), True
    return data, False


def wrap_yaz0(data: bytes, alignment: int = 0, level: int = 7) -> bytes:
    return bytes(oead.yaz0.compress(data, alignment, level))


def yaz0_alignment(data: bytes) -> int:
    try:
        return int(oead.yaz0.get_header(data).data_alignment)
    except Exception:
        return 0


# ---------------------------------------------------------------- detection
def detect_kind(inner: bytes, name: str = "") -> str:
    if len(inner) >= 4:
        if inner[:4] == b"SARC":
            return "sarc"
        if inner[:4] == b"AAMP":
            return "aamp"
        if inner[:4] == b"BYML" or inner[:2] in (b"YB", b"BY") and len(inner) >= 6 and inner[:4] != b"Yaz0":
            # BYML header: valid magic + version u16 at 0x02
            if inner[:4] == b"BYML" or inner[:2] == b"YB":
                return "byml"
        if inner[:8] == b"MsgStdBn":
            return "msbt"
        if inner[:4] == b"RSTB":
            return "rstb"
        if inner[:4] == b"FRES":
            return "bfres"
        if inner[:4] in (b"FSTM", b"FSAR", b"BARS", b"FSST"):
            return "audio"
        if inner[:4] == b"NSO0":
            return "nso"
        if inner[:4] == b"META":
            return "npdm"
    return "raw"


KIND_LABELS = {
    "sarc": "SARC 归档 (可编辑)",
    "aamp": "AAMP 参数 (可编辑)",
    "byml": "BYML 数据 (可编辑)",
    "msbt": "MSBT 文本 (可编辑)",
    "rstb": "资源大小表 RSTB (可编辑)",
    "bfres": "BFRES 模型/贴图 (只读/可替换)",
    "audio": "音频 (只读/可替换)",
    "nso": "NSO 可执行模块",
    "npdm": "NPDM 元数据",
    "raw": "原始文件 (可替换)",
}


def describe_file(raw: bytes) -> dict:
    """Return info about a file as stored in RomFS (possibly Yaz0-compressed)."""
    was_yaz0 = raw[:4] == b"Yaz0"
    try:
        inner, _ = unwrap(raw)
    except Exception:
        inner = raw
    kind = detect_kind(inner)
    return {"kind": kind, "was_yaz0": was_yaz0, "inner_size": len(inner), "size": len(raw), "label": KIND_LABELS.get(kind, kind)}


# ---------------------------------------------------------------- SARC
def sarc_parse(container_raw: bytes):
    """Parse a SARC (possibly Yaz0-compressed). Returns (oead.Sarc, was_yaz0, alignment)."""
    inner, was_yaz0 = unwrap(container_raw)
    if inner[:4] != b"SARC":
        raise ValueError("不是 SARC 归档")
    sarc = oead.Sarc(bytes(inner))
    align = yaz0_alignment(container_raw) if was_yaz0 else 0
    return sarc, was_yaz0, align


def sarc_rebuild_with(sarc: oead.Sarc, replace: dict[str, bytes | None], was_yaz0: bool, alignment: int = 0) -> bytes:
    """Return new container bytes with files replaced / added / deleted (None)."""
    w = oead.SarcWriter.from_sarc(sarc)
    files = w.files
    for name, data in replace.items():
        if data is None:
            try:
                del files[name]
            except KeyError:
                pass
        else:
            files[name] = bytes(data)
    _, out = w.write()
    out = bytes(out)
    if was_yaz0:
        out = wrap_yaz0(out, alignment, 7)
    return out


# ---------------------------------------------------------------- BYML
def byml_header_info(inner: bytes) -> tuple[bool, int]:
    """Return (big_endian, version)."""
    if inner[:4] == b"BYML":
        be = True
        ver = struct.unpack_from(">H", inner, 4)[0]
        return be, ver
    if inner[:2] == b"BY":
        return True, struct.unpack_from(">H", inner, 2)[0]
    return False, struct.unpack_from("<H", inner, 2)[0]


def byml_parse(inner: bytes):
    return oead.byml.from_binary(bytes(inner))


def byml_dump(obj, be: bool, version: int) -> bytes:
    return bytes(oead.byml.to_binary(obj, be, version))


def byml_to_text(obj) -> str:
    return oead.byml.to_text(obj)


def byml_from_text(text: str):
    return oead.byml.from_text(text)


# ---------------------------------------------------------------- AAMP
def aamp_parse(inner: bytes):
    return oead.aamp.ParameterIO.from_binary(bytes(inner))


def aamp_to_text(io_obj) -> str:
    return io_obj.to_text()


def aamp_from_text(text: str):
    return oead.aamp.ParameterIO.from_text(text)


# ---------------------------------------------------------------- MSBT
class MsbtError(Exception):
    pass


class Msbt:
    """Minimal MSBT (v3/TXT2) parser & writer: edits string contents only."""

    def __init__(self, data: bytes):
        if len(data) < 0x20 or data[:8] != b"MsgStdBn":
            raise MsbtError("不是有效的 MSBT 文件")
        self.header = bytearray(data[:0x20])
        bom = data[8:10]
        self.big_endian = bom == b"\xfe\xff"
        self.encoding = data[12]
        self.version = data[13]
        if self.big_endian:
            self.codec = "utf-16-be" if self.encoding == 1 else "utf-8"
        else:
            self.codec = "utf-16-le" if self.encoding == 1 else "utf-8"
        self.sections: list[tuple[bytes, bytes]] = []
        off = 0x20
        count = struct.unpack_from("<H", data, 14)[0]
        for _ in range(count):
            magic = data[off : off + 4]
            size = struct.unpack_from("<I", data, off + 4)[0]
            body = bytes(data[off + 16 : off + 16 + size])
            self.sections.append((magic, body))
            off += 16 + size
            pad = (-off) % 16
            off += pad
        self.labels: dict[str, int] = {}
        self.label_groups: list[list[tuple[str, int]]] = []
        self._label_pairs: list[tuple[str, int]] = []
        self.group_count = 101
        self.strings: list[str] = []
        self._dirty_attrs = False
        self._parse_lbl1()
        self._parse_txt2()

    def _section(self, magic: bytes) -> bytes | None:
        for m, b in self.sections:
            if m == magic:
                return b
        return None

    def _parse_lbl1(self):
        data = self._section(b"LBL1")
        if not data or len(data) < 4:
            return
        group_count = struct.unpack_from("<I", data, 0)[0]
        self.group_count = group_count or 101
        groups = []
        p = 4
        for _ in range(group_count):
            cnt, ofs = struct.unpack_from("<II", data, p)
            groups.append((cnt, ofs))
            p += 8
        for cnt, ofs in groups:
            entries = []
            q = ofs
            for _ in range(cnt):
                if q >= len(data):
                    break
                l = data[q]
                name = data[q + 1 : q + 1 + l].decode("utf-8", errors="replace")
                idx = struct.unpack_from("<I", data, q + 1 + l)[0]
                entries.append((name, idx))
                self.labels[name] = idx
                self._label_pairs.append((name, idx))
                q += 1 + l + 4
            self.label_groups.append(entries)

    @staticmethod
    def _label_hash(name: str) -> int:
        h = 0
        for c in name.encode("utf-8"):
            h = (h * 0x492 + c) & 0xFFFFFFFF
        return h

    def _build_lbl1(self) -> bytes:
        gc = self.group_count or 101
        groups: list[list[tuple[str, int]]] = [[] for _ in range(gc)]
        for name, idx in self._label_pairs:
            groups[self._label_hash(name) % gc].append((name, idx))
        head = 4 + 8 * gc
        offsets = []
        body = bytearray()
        cur = head
        for g in groups:
            offsets.append(cur)
            for name, idx in g:
                nb = name.encode("utf-8")
                entry = bytes([len(nb) & 0xFF]) + nb + struct.pack("<I", idx)
                body += entry
                cur += len(entry)
        out = bytearray(struct.pack("<I", gc))
        for g, o in zip(groups, offsets):
            out += struct.pack("<II", len(g), o)
        out += body
        return bytes(out)

    def add_label(self, label: str, text: str):
        """Add a new label (or update existing) with its text."""
        if label in self.labels:
            self.set_label_text(label, text)
            return
        idx = len(self.strings)
        self.strings.append(text)
        self.labels[label] = idx
        self._label_pairs.append((label, idx))
        self._dirty_attrs = True
        self.label_groups = []  # no longer needed for rebuild

    def remove_label(self, label: str):
        if label not in self.labels:
            return
        idx = self.labels.pop(label)
        self._label_pairs = [(n, i) for (n, i) in self._label_pairs if n != label]
        self._dirty_attrs = True

    @classmethod
    def from_template(cls, template_bytes: bytes) -> "Msbt":
        """Create an empty MSBT object keeping header/encoding/group-count of a template."""
        m = cls(template_bytes)
        m.labels = {}
        m._label_pairs = []
        m.label_groups = []
        m.strings = []
        m._dirty_attrs = True
        return m

    def _parse_txt2(self):
        data = self._section(b"TXT2") or self._section(b"TXT1")
        if not data:
            return
        count = struct.unpack_from("<I", data, 0)[0]
        raw_strings = []
        for i in range(count):
            o = struct.unpack_from("<I", data, 4 + 4 * i)[0]
            start = o
            raw = data[start:]
            if self.encoding == 1:
                # find 0x0000 code unit
                end = len(raw)
                for j in range(0, len(raw) - 1, 2):
                    if raw[j] == 0 and raw[j + 1] == 0:
                        end = j
                        break
                s = raw[:end].decode(self.codec, errors="replace")
            else:
                end = raw.find(b"\x00")
                if end < 0:
                    end = len(raw)
                s = raw[:end].decode(self.codec, errors="replace")
            raw_strings.append(s)
        self.strings = raw_strings

    def label_pairs(self) -> list[tuple[str, str]]:
        """List of (label, text) in label order (duplicates by index are kept)."""
        out = []
        for entries in self.label_groups:
            for name, idx in entries:
                txt = self.strings[idx] if 0 <= idx < len(self.strings) else ""
                out.append((name, txt))
        return out

    def set_label_text(self, name: str, text: str):
        if name not in self.labels:
            raise MsbtError(f"标签不存在: {name}")
        idx = self.labels[name]
        while len(self.strings) <= idx:
            self.strings.append("")
        self.strings[idx] = text

    def to_bytes(self) -> bytes:
        new_sections = []
        for magic, body in self.sections:
            if magic == b"LBL1" and self._label_pairs:
                body = self._build_lbl1()
            elif magic == b"ATR1" and self._dirty_attrs:
                n = len(self.strings)
                body = struct.pack("<I", n) + b"\x00" * n
                while len(body) % 4:
                    body += b"\x00"
            elif magic in (b"TXT2", b"TXT1"):
                body = self._build_txt(body)
            new_sections.append((magic, body))
        out = bytearray(self.header)
        out[14:16] = struct.pack("<H", len(new_sections))
        for magic, body in new_sections:
            out += magic + struct.pack("<III", len(body), 0, 0)
            out += body
            pad = (-len(out)) % 16
            out += b"\xAB" * pad
        struct.pack_into("<I", out, 0x12, len(out))
        return bytes(out)

    def _encode_string(self, s: str) -> bytes:
        b = s.encode(self.codec, errors="strict")
        if self.encoding == 1:
            return b + b"\x00\x00"
        return b + b"\x00"

    def _build_txt(self, old_body: bytes) -> bytes:
        strings = self.strings
        count = len(strings)
        base = 4 + 4 * count
        offsets = []
        data = bytearray()
        for s in strings:
            offsets.append(base + len(data))
            data += self._encode_string(s)
        out = bytearray()
        out += struct.pack("<I", count)
        for o in offsets:
            out += struct.pack("<I", o)
        out += data
        return bytes(out)


# ---------------------------------------------------------------- RSTB
def rstb_parse(inner: bytes):
    return rstb.ResourceSizeTable(bytes(inner), False)


def rstb_dump(table) -> bytes:
    buf = io.BytesIO()
    table.write(buf, False)
    return buf.getvalue()


def rstdb_key(romfs_rel_path: str) -> str:
    """Convert a RomFS path (e.g. Actor/Pack/X.sbactorpack) to its RSTB resource path."""
    rel = romfs_rel_path.replace("\\", "/").lstrip("/")
    slash = rel.rfind("/")
    dot = rel.rfind(".")
    if dot > slash:
        ext = rel[dot:]
        if len(ext) > 2 and ext[1] == "s":
            return rel[:dot] + "." + ext[2:]
    return rel


def rstdb_calc_size(file_path: str, force: bool = False) -> int:
    """Estimate RSTB buffer size for a (possibly Yaz0-compressed) resource file."""
    calc = rstb.SizeCalculator()
    try:
        size = calc.calculate_file_size(file_path, False, force)
    except Exception:
        size = 0
    if not size:
        # fallback heuristic
        try:
            with open(file_path, "rb") as f:
                data = f.read()
            size = rstdb_calc_size_bytes(data, "")
        except Exception:
            size = 0
    return size


def rstdb_calc_size_bytes(data: bytes, ext: str = "", force: bool = False) -> int:
    """Estimate RSTB buffer size from raw stored bytes (Yaz0 aware)."""
    calc = rstb.SizeCalculator()
    ext = ext or ".bin"
    try:
        size = calc.calculate_file_size_with_ext(bytes(data), False, ext, force)
    except Exception:
        size = 0
    if size:
        return size
    if data[:4] == b"Yaz0":
        size = struct.unpack_from(">I", data, 4)[0]
    else:
        size = len(data)
    return ((size + 31) & -32) + 0x168
