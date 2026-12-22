"""CNMT (PackagedContentMeta) builder."""
from __future__ import annotations

import struct

META_TYPE_APPLICATION = 0x80
META_TYPE_PATCH = 0x81

CONTENT_TYPE_META = 0
CONTENT_TYPE_PROGRAM = 1
CONTENT_TYPE_CONTROL = 3


def build_cnmt(
    title_id: int,
    version: int,
    meta_type: int,
    contents: list[tuple[bytes, bytes, int, int]],
    *,
    required_system_version: int = 0,
) -> bytes:
    """contents: list of (sha256 bytes, ncaid bytes16, nca_size, content_type)."""
    out = bytearray()
    if meta_type == META_TYPE_PATCH:
        ext = struct.pack("<QIIQ", title_id & ~0x800, required_system_version, 0, 0)
    else:
        ext = struct.pack("<QII", (title_id + 0x800) & 0xFFFFFFFFFFFFFFFF, required_system_version, 0)
    header = struct.pack(
        "<QIBBH HH B3sII",
        title_id,
        version,
        meta_type,
        0,
        len(ext),
        len(contents),
        0,
        0,
        b"\x00\x00\x00",
        0,
        0,
    )
    assert len(header) == 0x20, len(header)
    out += header
    out += ext
    for sha, ncaid, size, ctype in contents:
        rec = bytearray(0x38)
        rec[0:0x20] = sha
        rec[0x20:0x30] = ncaid
        rec[0x30:0x36] = size.to_bytes(6, "little")
        rec[0x36] = ctype
        rec[0x37] = 0
        out += rec
    out += b"\x00" * 0x20
    return bytes(out)


def cnmt_filename(title_id: int, meta_type: int) -> str:
    kind = "Patch" if meta_type == META_TYPE_PATCH else "Application"
    return f"{kind}_{title_id:016x}.cnmt"
