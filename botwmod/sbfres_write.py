"""Write a BotW-compatible .sbfres by transplanting new geometry into an existing template BFRES.

The template's header / material / skeleton / strings / relocation data are kept; the geometry of
the first shape (FMDL#0 / FSHP#0 / FVTX#0) is replaced with the supplied mesh by writing a new GPU
memory pool at the end of the file and patching the pointers, counts, strides and sizes.
"""
from __future__ import annotations

import struct

import numpy as np

from . import formats as F


class SbfresWriteError(Exception):
    pass


def _decode_snorm10(v: np.ndarray) -> np.ndarray:
    q = np.clip(np.round(v * 511.0), -512, 511).astype(np.int64)
    return q & 0x3FF


def _encode_attr(fmt: int, name: str, V: np.ndarray, N: np.ndarray) -> np.ndarray | None:
    """Return (Count, nbytes) uint8 array for the attribute value, or None to leave zeros."""
    layout = fmt >> 8
    typ = fmt & 0xFF
    count = len(V)
    if name == "_p0":
        if layout == 0x15 and typ == 5:  # 4 x fp16
            out = np.zeros((count, 8), dtype=np.uint8)
            h = V.astype(np.float16)
            tmp = np.zeros((count, 4), dtype=np.float16)
            tmp[:, :3] = h
            tmp[:, 3] = 1.0
            return np.ascontiguousarray(tmp).view(np.uint8).reshape(count, 8)
        if layout == 0x18 and typ == 5:  # 3 x f32
            return np.ascontiguousarray(V.astype("<f4")).view(np.uint8).reshape(count, 12)
        if layout == 0x15 and typ == 1:  # unorm16x4
            tmp = np.zeros((count, 4), dtype=np.float32)
            tmp[:, :3] = V
            q = np.clip(np.round(tmp * 65535.0), 0, 65535).astype("<u2")
            return q.view(np.uint8).reshape(count, 8)
        return None
    if name == "_n0":
        if layout == 0x0E:  # 10_10_10_2 packed snorm
            x = _decode_snorm10(N[:, 0])
            y = _decode_snorm10(N[:, 1])
            z = _decode_snorm10(N[:, 2])
            packed = (x | (y << 10) | (z << 20)).astype("<u4")
            return packed.view(np.uint8).reshape(count, 4)
        if layout == 0x15 and typ == 5:
            tmp = np.zeros((count, 4), dtype=np.float16)
            tmp[:, :3] = N.astype(np.float16)
            return np.ascontiguousarray(tmp).view(np.uint8).reshape(count, 8)
        if layout == 0x18 and typ == 5:
            return np.ascontiguousarray(N.astype("<f4")).view(np.uint8).reshape(count, 12)
        return None
    return None


def build_sbfres_from_template(template_raw: bytes, V, N, F_tris) -> bytes:
    """Return a new .sbfres (Yaz0-wrapped if the template was) with shape #0 geometry replaced."""
    d, was = F.unwrap(template_raw)
    align = F.yaz0_alignment(template_raw) if was else 0
    if len(d) < 0x100 or d[:4] != b"FRES":
        raise SbfresWriteError("模板不是 BFRES(.sbfres) 文件")
    U32 = lambda o: struct.unpack_from("<I", d, o)[0]
    U16 = lambda o: struct.unpack_from("<H", d, o)[0]
    I64 = lambda o: struct.unpack_from("<q", d, o)[0]
    try:
        fmdl_arr = I64(0x28)
        fmdl_cnt = U16(0xBC)
        pool_info = I64(0x90)
        if fmdl_cnt < 1 or d[fmdl_arr : fmdl_arr + 4] != b"FMDL":
            raise SbfresWriteError("模板中没有 FMDL 模型")
        m = fmdl_arr
        fvtx_arr = I64(m + 0x28)
        fshp_arr = I64(m + 0x30)
        fvtx_cnt = U16(m + 0x68)
        fshp_cnt = U16(m + 0x6A)
        if fshp_cnt < 1 or fvtx_cnt < 1:
            raise SbfresWriteError("模板模型没有几何形状")
        s = fshp_arr
        if d[s : s + 4] != b"FSHP":
            raise SbfresWriteError("模板 FSHP 结构异常")
        vidx = U16(s + 0x62)
        lods = I64(s + 0x20)
        if not (0 < lods < len(d)):
            raise SbfresWriteError("模板 LOD 结构异常")
        L = lods
        sub_arr = I64(L)
        idx_fmt = U32(L + 0x28)
        idx_info = I64(L + 0x18)
        fv = fvtx_arr + vidx * 0x60
        if d[fv : fv + 4] != b"FVTX":
            raise SbfresWriteError("模板 FVTX 结构异常")
        ac = d[fv + 0x54]
        aoff = I64(fv + 0x10)
        info_arr = I64(fv + 0x38)
        state_arr = I64(fv + 0x40)
        bc = d[fv + 0x55]
        attrs = []
        for a in range(ac):
            e = aoff + a * 0x10
            o = I64(e)
            nm = ""
            if 0 < o < len(d) - 2:
                l = U16(o)
                if 0 < l < 200:
                    nm = d[o + 2 : o + 2 + l].decode("utf-8", errors="replace")
            attrs.append((nm, U32(e + 8), U16(e + 0xC), d[e + 0xE]))
        strides = [U32(state_arr + b * 0x10) for b in range(bc)]
    except SbfresWriteError:
        raise
    except Exception as e:
        raise SbfresWriteError(f"模板解析失败: {e}")

    V = np.asarray(V, dtype=np.float64).reshape(-1, 3)
    count = len(V)
    if count == 0 or len(F_tris) == 0:
        raise SbfresWriteError("网格为空")
    F_tris = np.asarray(F_tris, dtype=np.int64).reshape(-1, 3)
    if N is None or len(N) != count:
        N = np.zeros_like(V)
        tri = V[F_tris]
        fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        for k in range(3):
            np.add.at(N, F_tris[:, k], fn)
        ln = np.linalg.norm(N, axis=1, keepdims=True)
        ln[ln == 0] = 1.0
        N = N / ln
    N = np.asarray(N, dtype=np.float64)
    ln = np.linalg.norm(N, axis=1, keepdims=True)
    ln[ln == 0] = 1.0
    N = N / ln

    if idx_fmt == 1 and count > 65535:
        raise SbfresWriteError("模板使用 16 位索引，顶点数超过 65535；请选择更大模型的模板（或减少网格顶点）")
    if idx_fmt not in (0, 1, 2):
        raise SbfresWriteError("不支持的索引格式")

    # ---- build vertex buffers using template layout
    bufs = [np.zeros((count, strides[b]), dtype=np.uint8) for b in range(bc)]
    for (nm, fmt, off, buf) in attrs:
        if buf >= bc:
            continue
        enc = _encode_attr(fmt, nm, V, N)
        if enc is None:
            continue
        if off + enc.shape[1] > strides[buf]:
            raise SbfresWriteError(f"属性 {nm} 超出模板步长")
        bufs[buf][:, off : off + enc.shape[1]] = enc
    vertex_data = b"".join(b.tobytes() for b in bufs)

    # ---- index buffer
    idx = F_tris.reshape(-1)
    if idx_fmt == 1:
        idx_bytes = idx.astype("<u2").tobytes()
    elif idx_fmt == 2:
        idx_bytes = idx.astype("<u4").tobytes()
    else:
        if count > 256:
            raise SbfresWriteError("模板为 8 位索引，顶点数超限")
        idx_bytes = idx.astype(np.uint8).tobytes()
    idx_size = len(idx_bytes)
    poolofs = (idx_size + 15) // 16 * 16
    pool = bytearray(idx_bytes) + b"\x00" * (poolofs - idx_size) + vertex_data
    pool_size = len(pool)
    new_pool_offset = (len(d) + 0xFFF) // 0x1000 * 0x1000
    out = bytearray(d) + b"\x00" * (new_pool_offset - len(d)) + pool

    def setu32(o, v):
        struct.pack_into("<I", out, o, int(v) & 0xFFFFFFFF)

    def setu16(o, v):
        struct.pack_into("<H", out, o, int(v) & 0xFFFF)

    def seti64(o, v):
        struct.pack_into("<q", out, o, int(v))

    def setf32x3(o, arr):
        struct.pack_into("<3f", out, o, float(arr[0]), float(arr[1]), float(arr[2]))

    # header: file size, pool info (size @+4 u32, offset @+8 i64)
    setu32(0x1C, len(out))
    if not (0 < pool_info < len(d) - 16):
        raise SbfresWriteError("模板缺少 buffer memory pool 信息")
    setu32(pool_info + 4, pool_size)
    seti64(pool_info + 8, new_pool_offset)
    # FMDL/FSHP/FVTX counts -> keep only first shape/material
    setu16(0xBC, 1)  # FMDL count
    setu16(m + 0x68, 1)  # FVTX count
    setu16(m + 0x6A, 1)  # FSHP count
    setu16(m + 0x6C, 1)  # FMAT count
    setu32(m + 0x70, count)  # total vertices
    # FVTX
    seti64(fv + 0x20, new_pool_offset + pool_size)
    setu32(fv + 0x58, count)
    setu32(fv + 0x50, poolofs)
    for b in range(bc):
        setu32(info_arr + b * 0x10, strides[b] * count)
    # FSHP: single LOD
    out[s + 0x67] = 1
    # LOD0: single submesh, index at pool offset 0
    setu16(L + 0x34, 1)
    setu32(sub_arr + 0, 0)
    setu32(sub_arr + 4, len(idx))
    setu32(L + 0x20, 0)
    setu32(L + 0x2C, len(idx))
    setu32(idx_info + 0, idx_size)
    # bounding & radius
    bmin, bmax = V.min(axis=0), V.max(axis=0)
    center = (bmin + bmax) / 2.0
    extent = (bmax - bmin) / 2.0
    try:
        bounding = I64(s + 0x40)
        radius = I64(s + 0x48)
        if 0 < bounding < len(out) - 24:
            setf32x3(bounding, center)
            setf32x3(bounding + 12, extent)
        if 0 < radius < len(out) - 4:
            struct.pack_into("<f", out, radius, float(np.linalg.norm(extent)))
    except Exception:
        pass
    raw = bytes(out)
    if was:
        raw = F.wrap_yaz0(raw, align, 7)
    return raw
