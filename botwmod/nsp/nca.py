"""NCA3 builder (Program / Control / Meta NCAs) modelled on hacBrewPack."""
from __future__ import annotations

import hashlib
import os
import struct
import tempfile
from pathlib import Path
from typing import Callable

from Crypto.Cipher import AES

from .ivfc import IvfcLevels
from .pfs0 import write_pfs0
from .romfs import build_romfs

PAGE = 0x200
NCA_HEADER_SIZE = 0xC00
DEFAULT_SDK_VERSION = 0x000C1100


class _CtrWriter:
    def __init__(self, f, key: bytes, media_start: int):
        self.f = f
        ctr = bytearray(16)
        struct.pack_into(">Q", ctr, 8, media_start >> 4)
        self.cipher = AES.new(key, AES.MODE_CTR, nonce=b"", initial_value=bytes(ctr))
        self.total = 0

    def write(self, data: bytes):
        enc = self.cipher.encrypt(data)
        self.f.write(enc)
        self.total += len(data)


def _gf_alpha(t: bytes) -> bytes:
    # multiply tweak by alpha in GF(2^128), little-endian convention
    out = bytearray(16)
    carry = 0
    for i in range(16):
        v = t[i]
        out[i] = ((v << 1) & 0xFF) | carry
        carry = (v >> 7) & 1
    if carry:
        out[0] ^= 0x87
    return bytes(out)


def xts_encrypt(key32: bytes, data: bytes, sector_size: int = PAGE, start_sector: int = 0) -> bytes:
    if len(data) % sector_size != 0:
        raise ValueError("XTS data must be sector aligned")
    k1, k2 = key32[:16], key32[16:32]
    ecb1 = AES.new(k1, AES.MODE_ECB)
    ecb2 = AES.new(k2, AES.MODE_ECB)
    out = bytearray()
    sector = start_sector
    for i in range(0, len(data), sector_size):
        chunk = data[i : i + sector_size]
        tweak = ecb2.encrypt(sector.to_bytes(16, "big"))
        res = bytearray()
        t = tweak
        for j in range(0, len(chunk), 16):
            blk = chunk[j : j + 16]
            x = bytes(a ^ b for a, b in zip(blk, t))
            y = ecb1.encrypt(x)
            res += bytes(a ^ b for a, b in zip(y, t))
            t = _gf_alpha(t)
        out += res
        sector += 1
    return bytes(out)


class Pfs0Section:
    """ExeFS / Meta / Logo style section: [hash table][PFS0]."""

    fs_type = 1
    hash_type = 2
    crypt_type = 3

    def __init__(self, files: list[tuple[str, object]], block_size: int, tmpdir: str, tag: str):
        self.files = files
        self.block_size = block_size
        self.tmpdir = tmpdir
        self.tag = tag
        self.path = os.path.join(tmpdir, f"{tag}.pfs0")
        self.hash_table = b""
        self.master_hash = b""
        self.pfs0_size = 0
        self.pfs0_offset = 0

    def build(self, progress=None, frac=None):
        with open(self.path, "wb") as f:
            self.pfs0_size = write_pfs0(f, self.files, progress=(lambda d, t: frac(0.5 * d / t) if frac else None))
        ht = bytearray()
        with open(self.path, "rb") as f:
            pos = 0
            for _ in range(0, self.pfs0_size, self.block_size):
                ht += hashlib.sha256(f.read(self.block_size)).digest()
                pos += self.block_size
                if frac:
                    frac(0.5 + 0.5 * min(1.0, pos / max(1, self.pfs0_size)))
        self.hash_table = bytes(ht)
        self.master_hash = hashlib.sha256(self.hash_table).digest()
        # hacbrewpack pads the hash table with padding_size = 0x200 - (curr % 0x200)
        self.pfs0_offset = len(self.hash_table) + PAGE - (len(self.hash_table) % PAGE)
        if progress:
            progress(f"{self.tag}: 已构建 PFS0 ({self.pfs0_size} 字节)")

    def total_size(self) -> int:
        return self.pfs0_offset + self.pfs0_size

    def superblock(self) -> bytes:
        sb = bytearray(0x138)
        struct.pack_into(
            "<32sIIQQQQ",
            sb,
            0,
            self.master_hash,
            self.block_size,
            2,
            0,
            len(self.hash_table),
            self.pfs0_offset,
            self.pfs0_size,
        )
        return bytes(sb)

    def write(self, write: Callable[[bytes], None], progress=None, frac=None):
        write(self.hash_table)
        write(b"\x00" * (self.pfs0_offset - len(self.hash_table)))
        done = 0
        with open(self.path, "rb") as f:
            remaining = self.pfs0_size
            while remaining > 0:
                chunk = f.read(min(1 << 24, remaining))
                if not chunk:
                    raise IOError("pfs0 temp truncated")
                write(chunk)
                remaining -= len(chunk)
                done += len(chunk)
                if frac:
                    frac(min(1.0, done / max(1, self.pfs0_size)))
        try:
            os.remove(self.path)
        except OSError:
            pass


class RomFsSection:
    """RomFS section: IVFC levels over a RomFS image."""

    fs_type = 0
    hash_type = 3
    crypt_type = 3

    def __init__(self, tmpdir: str, tag: str, files: list[tuple[str, int, object]] | None = None, l6_path: str | None = None, l6_logical_size: int = 0):
        self.tmpdir = tmpdir
        self.tag = tag
        self.files = files
        self.l6_path = l6_path
        self.l6_logical_size = l6_logical_size
        self.l6_file_size = 0
        self.ivfc: IvfcLevels | None = None
        self._own_l6 = l6_path is None

    def build(self, progress=None, frac=None):
        if self.files is not None:
            self.l6_path = os.path.join(self.tmpdir, f"{self.tag}.romfs")
            with open(self.l6_path, "wb") as f:
                self.l6_logical_size = build_romfs(f, 0, self.files, progress=(lambda d, t: frac(0.30 * d / t) if frac else None))
            self.l6_file_size = os.path.getsize(self.l6_path)
        else:
            self.l6_file_size = os.path.getsize(self.l6_path)
        if progress:
            progress(f"{self.tag}: 计算 IVFC 哈希层级...")
        self.ivfc = IvfcLevels(self.l6_path, self.l6_file_size, self.l6_logical_size,
                               progress=(lambda d, t: frac(0.30 + 0.70 * d / t) if frac else None))

    def total_size(self) -> int:
        assert self.ivfc is not None
        return self.ivfc.total_size()

    def superblock(self) -> bytes:
        assert self.ivfc is not None
        sb = bytearray(0x138)
        sb[0:0xE0] = self.ivfc.build_superblock()
        return bytes(sb)

    def write(self, write: Callable[[bytes], None], progress=None, frac=None):
        assert self.ivfc is not None
        done = 0
        total = max(1, self.ivfc.l6_file_size)

        def cb(n):
            nonlocal done
            done += n
            if frac:
                frac(min(1.0, done / total))

        self.ivfc.write_to(write, cb)
        if self._own_l6:
            try:
                os.remove(self.l6_path)
            except OSError:
                pass


def _fs_header(section) -> bytes:
    h = bytearray(0x200)
    struct.pack_into("<HBBB", h, 0, 2, section.fs_type, section.hash_type, section.crypt_type)
    h[0x8 : 0x8 + 0x138] = section.superblock()
    return bytes(h)


def build_nca(
    out_path: str,
    sections: list,
    *,
    content_type: int,
    title_id: int,
    keys,
    keygen: int,
    titlekey: bytes,
    sdk_version: int = DEFAULT_SDK_VERSION,
    progress: Callable[[str], None] | None = None,
    progress_frac: Callable[[float], None] | None = None,
) -> tuple[str, bytes, int]:
    """Build an NCA file. Returns (ncaid_hex, sha256, size)."""
    tmpdir = tempfile.mkdtemp(prefix="botw_nca_")

    def _pf(v: float):
        if progress_frac:
            progress_frac(max(0.0, min(1.0, v)))

    try:
        with open(out_path, "wb") as out:
            out.write(b"\x00" * NCA_HEADER_SIZE)
            media_off = NCA_HEADER_SIZE
            section_entries = []
            section_hashes = []
            fs_headers = []
            n_sec = max(1, len(sections))
            for idx, sec in enumerate(sections):
                span = 0.95 / n_sec
                base = idx * span
                sec.build(progress, frac=(lambda f, b=base, sp=span: _pf(b + sp * 0.30 * f)) if progress_frac else None)
                start_page = media_off // PAGE
                total = sec.total_size()
                if progress:
                    progress(f"写入 NCA 段 {idx} ({total} 字节)...")
                writer = _CtrWriter(out, titlekey, media_off)
                sec.write(writer.write, progress, frac=(lambda f, b=base, sp=span: _pf(b + sp * (0.30 + 0.70 * f))) if progress_frac else None)
                # pad to page; hacbrewpack: padding_size = 0x200 - (curr % 0x200)
                pad = PAGE - (total % PAGE)
                writer.write(b"\x00" * pad)
                end_page = (media_off + total + pad) // PAGE
                media_off = end_page * PAGE
                fsh = _fs_header(sec)
                section_entries.append((start_page, end_page))
                section_hashes.append(hashlib.sha256(fsh).digest())
                fs_headers.append(fsh)
            nca_size = out.tell()
            header = bytearray(NCA_HEADER_SIZE)
            # NCA header fields
            header[0x200:0x204] = b"NCA3"
            header[0x204] = 0  # distribution: download
            header[0x205] = content_type
            if keygen == 1:
                header[0x206] = 0
                header[0x220] = 0
            elif keygen == 2:
                header[0x206] = 2
                header[0x220] = 0
            else:
                header[0x206] = 2
                header[0x220] = keygen & 0xFF
            header[0x207] = 0
            struct.pack_into("<Q", header, 0x208, nca_size)
            struct.pack_into("<Q", header, 0x210, title_id)
            struct.pack_into("<I", header, 0x21C, sdk_version)
            # rights id stays zero (key area used)
            for i, (s, e) in enumerate(section_entries):
                struct.pack_into("<II", header, 0x240 + i * 0x10, s, e)
                header[0x280 + i * 0x20 : 0x2A0 + i * 0x20] = section_hashes[i]
            # key area: slot 2 = titlekey, encrypted with key_area_key_application
            header[0x320:0x330] = titlekey
            kaek = keys.key_area_key_application(keygen)
            enc_ka = AES.new(kaek, AES.MODE_ECB).encrypt(bytes(header[0x300:0x340]))
            header[0x300:0x340] = enc_ka
            for i, fsh in enumerate(fs_headers):
                header[0x400 + i * 0x200 : 0x600 + i * 0x200] = fsh
            # XTS encrypt header
            hk = keys.header_key()
            enc_header = xts_encrypt(hk, bytes(header), PAGE, 0)
            out.seek(0)
            out.write(enc_header)

        # hash final NCA
        h = hashlib.sha256()
        _pf(0.95)
        done = 0
        total_nca = max(1, os.path.getsize(out_path))
        with open(out_path, "rb") as f:
            while True:
                chunk = f.read(1 << 24)
                if not chunk:
                    break
                h.update(chunk)
                done += len(chunk)
                _pf(0.95 + 0.05 * done / total_nca)
        digest = h.digest()
        return digest[:16].hex(), digest, os.path.getsize(out_path)
    finally:
        pass
