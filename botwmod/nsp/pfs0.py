"""PFS0 (Partition File System) builder used by NSP / ExeFS / Meta NCA."""
from __future__ import annotations

import struct
from pathlib import Path
from typing import BinaryIO, Iterable

MAGIC_PFS0 = 0x30534650


def _write_all(f, data: bytes):
    f.write(data)


def build_pfs0_bytes(files: Iterable[tuple[str, bytes]]) -> bytes:
    """Build a complete PFS0 archive in memory from (name, data) pairs."""
    import io

    files = list(files)
    buf = io.BytesIO()
    write_pfs0(buf, files, base_offset=0)
    return buf.getvalue()


def write_pfs0(f: BinaryIO, files: Iterable[tuple[str, bytes | str | Path]], base_offset: int = 0, progress=None) -> int:
    """Write a PFS0 archive to f (starting at current position).

    files: list of (name, data_bytes_or_path)
    progress: optional callback(done_bytes, total_bytes)
    Returns total size written.
    """
    entries: list[tuple[str, int, object]] = []
    name_table = bytearray()
    data_rel = 0
    for name, src in files:
        size = len(src) if isinstance(src, (bytes, bytearray, memoryview)) else Path(src).stat().st_size
        off_str = len(name_table)
        name_table += name.encode("utf-8") + b"\x00"
        entries.append((name, size, src))
        data_rel += size

    # align string table to 0x20
    while len(name_table) % 0x20 != 0:
        name_table += b"\x00"

    start = f.tell() if hasattr(f, "tell") else 0
    header = struct.pack("<4sIII", b"PFS0", len(entries), len(name_table), 0)
    entry_tbl = bytearray()
    data_off = 0
    str_off = 0
    for name, size, src in entries:
        entry_tbl += struct.pack("<QQII", data_off, size, str_off, 0)
        data_off += size
        str_off += len(name.encode("utf-8")) + 1
    f.write(header)
    f.write(entry_tbl)
    f.write(name_table)

    done = 0
    last_report = 0.0
    import time

    for name, size, src in entries:
        if isinstance(src, (bytes, bytearray, memoryview)):
            f.write(bytes(src))
            done += size
        else:
            with open(src, "rb") as fin:
                remaining = size
                while remaining:
                    chunk = fin.read(min(1 << 24, remaining))
                    if not chunk:
                        raise IOError(f"文件读取不完整: {src}")
                    f.write(chunk)
                    remaining -= len(chunk)
                    done += len(chunk)
                    if progress:
                        now = time.time()
                        if now - last_report > 0.2:
                            last_report = now
                            progress(done, max(1, data_rel))
        if progress:
            progress(done, max(1, data_rel))
    total = 0x10 + len(entries) * 0x18 + len(name_table) + data_rel
    return total
