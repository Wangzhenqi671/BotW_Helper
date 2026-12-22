"""ExeFS helpers: NSO0 header parsing and IPS/IPS32 patch application."""
from __future__ import annotations

import struct


def parse_nso(data: bytes) -> dict | None:
    if len(data) < 0x100 or data[:4] != b"NSO0":
        return None
    u = lambda o: struct.unpack_from("<I", data, o)[0]

    flags = u(0x0C)
    mod_name = b""
    mno, mns = u(0x1C), u(0x2C)
    if 0 <= mno < len(data) and mns and mno + mns <= len(data):
        mod_name = data[mno : mno + mns].split(b"\x00")[0]
    return {
        "magic": "NSO0",
        "version": u(0x04),
        "flags": flags,
        "text_file_offset": u(0x10),
        "text_memory_offset": u(0x14),
        "text_size": u(0x18),
        "rodata_file_offset": u(0x20),
        "rodata_memory_offset": u(0x24),
        "rodata_size": u(0x28),
        "data_file_offset": u(0x30),
        "data_memory_offset": u(0x34),
        "data_size": u(0x38),
        "bss_size": u(0x3C),
        "module_id": data[0x40:0x60].hex(),
        "text_file_size": u(0x60),
        "rodata_file_size": u(0x64),
        "data_file_size": u(0x68),
        "module_name": mod_name.decode("utf-8", errors="replace"),
        "text_compressed": bool(flags & 1),
        "rodata_compressed": bool(flags & 2),
        "data_compressed": bool(flags & 4),
        "size": len(data),
    }


def apply_ips(data: bytes, patch: bytes) -> bytes:
    """Apply an IPS (PATCH) or IPS32 patch to data and return the patched bytes."""
    out = bytearray(data)
    if patch[:5] == b"PATCH":
        pos = 5
        wide = False
    elif patch[:5] == b"IPS32":
        pos = 5
        wide = True
    else:
        raise ValueError("不是 IPS / IPS32 补丁文件")
    truncated = False
    while pos < len(patch):
        if patch[pos : pos + 3] == b"EOF":
            pos += 3
            if pos + 3 <= len(patch):
                new_size = int.from_bytes(patch[pos : pos + 3], "big")
                if new_size < len(out):
                    del out[new_size:]
            truncated = True
            break
        if wide:
            if pos + 4 > len(patch):
                raise ValueError("IPS32 补丁数据损坏")
            offset = int.from_bytes(patch[pos : pos + 4], "big")
            pos += 4
        else:
            if pos + 3 > len(patch):
                raise ValueError("IPS 补丁数据损坏")
            offset = int.from_bytes(patch[pos : pos + 3], "big")
            pos += 3
        if pos + 2 > len(patch):
            raise ValueError("IPS 补丁数据损坏")
        size = int.from_bytes(patch[pos : pos + 2], "big")
        pos += 2
        if size == 0:
            if pos + 3 > len(patch):
                raise ValueError("IPS RLE 记录损坏")
            rle_len = int.from_bytes(patch[pos : pos + 2], "big")
            rle_val = patch[pos + 2]
            pos += 3
            if offset + rle_len > len(out):
                out.extend(b"\x00" * (offset + rle_len - len(out)))
            out[offset : offset + rle_len] = bytes([rle_val]) * rle_len
        else:
            if pos + size > len(patch):
                raise ValueError("IPS 补丁数据损坏")
            chunk = patch[pos : pos + size]
            pos += size
            if offset + size > len(out):
                out.extend(b"\x00" * (offset + size - len(out)))
            out[offset : offset + size] = chunk
    if not truncated:
        raise ValueError("IPS 补丁缺少 EOF 结束标记")
    return bytes(out)
