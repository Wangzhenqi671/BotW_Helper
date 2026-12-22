"""Hierarchical SHA-256 (IVFC) level construction for RomFS NCA sections."""
from __future__ import annotations

import hashlib
import struct

BLOCK = 0x4000
MAGIC_IVFC = 0x43465649


def _hash_blocks(src: bytes) -> bytes:
    out = bytearray()
    for i in range(0, len(src), BLOCK):
        out += hashlib.sha256(src[i : i + BLOCK]).digest()
    return bytes(out)


def _pad_level(data: bytes) -> bytes:
    # hacbrewpack always appends padding_size = BLOCK - (curr % BLOCK) bytes (>=1)
    pad = BLOCK - (len(data) % BLOCK)
    return data + b"\x00" * pad


def _hash_level_bytes(padded_src: bytes) -> bytes:
    return _pad_level(_hash_blocks(padded_src))


class IvfcLevels:
    """Levels 1..5 are small enough to keep in memory; level 6 is the RomFS file."""

    def __init__(self, l6_path: str, l6_file_size: int, l6_logical_size: int, progress=None):
        import time

        self.l6_path = l6_path
        self.l6_file_size = l6_file_size
        self.l6_logical_size = l6_logical_size
        raw = bytearray()
        done = 0
        last_report = 0.0
        with open(l6_path, "rb") as f:
            remaining = l6_file_size
            while remaining > 0:
                chunk = f.read(min(8 << 20, remaining))
                if not chunk:
                    break
                mv = memoryview(chunk)
                for i in range(0, len(chunk), BLOCK):
                    raw += hashlib.sha256(mv[i : i + BLOCK]).digest()
                done += len(chunk)
                remaining -= len(chunk)
                if progress:
                    now = time.time()
                    if now - last_report > 0.25:
                        last_report = now
                        progress(done, max(1, l6_file_size))
        if progress:
            progress(l6_file_size, max(1, l6_file_size))
        l5 = _pad_level(bytes(raw))
        l4 = _hash_level_bytes(l5)
        l3 = _hash_level_bytes(l4)
        l2 = _hash_level_bytes(l3)
        l1 = _hash_level_bytes(l2)
        l1_size, l2_size, l3_size, l4_size, l5_size = len(l1), len(l2), len(l3), len(l4), len(l5)
        self.levels = []  # index 0..5 -> (bytes, size); index 5 -> file
        self.sizes = [l1_size, l2_size, l3_size, l4_size, l5_size, 0]
        self.blobs = [l1, l2, l3, l4, l5]
        self.master_hash = hashlib.sha256(l1).digest()
        self.level_hash_data_sizes = [l1_size, l2_size, l3_size, l4_size, l5_size, l6_logical_size]
        self.logical_offsets = [0] * 6
        for i in range(1, 6):
            self.logical_offsets[i] = self.logical_offsets[i - 1] + self.level_hash_data_sizes[i - 1]

    def build_superblock(self) -> bytes:
        """IVFC superblock (0xE0 bytes) as stored in a RomFS FS header."""
        sb = bytearray(0xE0)
        struct.pack_into("<4sIII", sb, 0, b"IVFC", 0x20000, 0x20, 7)
        off = 0
        for i in range(6):
            struct.pack_into("<QQII", sb, 0x10 + i * 0x18, off, self.level_hash_data_sizes[i], 0xE, 0)
            off += self.level_hash_data_sizes[i]
        sb[0xC0:0xE0] = self.master_hash
        return bytes(sb)

    def total_size(self) -> int:
        return sum(self.sizes[:5]) + self.l6_file_size

    def write_to(self, out_write, chunk_cb) -> None:
        """Write L1..L5 then stream L6 file, through out_write(data)."""
        for b in self.blobs:
            out_write(b)
        with open(self.l6_path, "rb") as f:
            remaining = self.l6_file_size
            while remaining > 0:
                chunk = f.read(min(1 << 24, remaining))
                if not chunk:
                    raise IOError("romfs temp file truncated")
                out_write(chunk)
                remaining -= len(chunk)
                chunk_cb(len(chunk))


def _pad_bytes(data: bytes, total: int) -> bytes:
    if len(data) < total:
        return data + b"\x00" * (total - len(data))
    return data
