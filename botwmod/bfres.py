"""Minimal Nintendo Switch BFRES (FRES 5.x, BotW) geometry reader + OBJ export."""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

import numpy as np

from . import formats as F


class BfresError(Exception):
    pass


@dataclass
class Shape:
    name: str
    positions: np.ndarray  # (N, 3) float32
    normals: np.ndarray | None  # (N, 3) float32 or None
    triangles: np.ndarray  # (M, 3) int32
    material: str = ""
    model: str = ""


@dataclass
class Model:
    name: str
    shapes: list[Shape] = field(default_factory=list)

    @property
    def vertex_count(self) -> int:
        return sum(len(s.positions) for s in self.shapes)

    @property
    def triangle_count(self) -> int:
        return sum(len(s.triangles) for s in self.shapes)

    def bounds(self):
        allp = [s.positions for s in self.shapes if len(s.positions)]
        if not allp:
            return None
        p = np.concatenate(allp, axis=0)
        return p.min(axis=0), p.max(axis=0)


def _read_str(d: bytes, o: int) -> str:
    if o <= 0 or o + 2 > len(d):
        return ""
    l = struct.unpack_from("<H", d, o)[0]
    if l == 0 or l > 300 or o + 2 + l > len(d):
        return ""
    try:
        return d[o + 2 : o + 2 + l].decode("utf-8")
    except Exception:
        return ""


_LAYOUTS = {
    0x01: (1, 8),
    0x02: (1, 8),
    0x09: (2, 8),
    0x0A: (2, 8),
    0x0B: (4, 8),
    0x0C: (4, 8),
    0x12: (2, 16),
    0x13: (2, 16),
    0x15: (4, 16),
    0x16: (4, 16),
    0x17: (2, 32),
    0x18: (3, 32),
    0x1A: (4, 32),
}


def _decode_attr(buf: bytes, base: int, stride: int, off: int, fmt: int, count: int) -> np.ndarray | None:
    layout = fmt >> 8
    typ = fmt & 0xFF
    if layout == 0x0E:  # 10_10_10_2 packed
        if base + stride * count > len(buf):
            return None
        raw = np.frombuffer(buf, dtype=np.uint8, count=stride * count, offset=base).reshape(count, stride)
        blob = np.ascontiguousarray(raw[:, off : off + 4]).view("<u4").reshape(count)
        x = (blob & 0x3FF).astype(np.int32)
        y = ((blob >> 10) & 0x3FF).astype(np.int32)
        z = ((blob >> 20) & 0x3FF).astype(np.int32)
        w = ((blob >> 30) & 0x3).astype(np.int32)
        out = np.stack([x, y, z], axis=1).astype(np.float32)
        if typ == 2:  # snorm
            out = np.where(out >= 512, out - 1024, out) / 511.0
        elif typ == 1:
            out = out / 1023.0
        return out
    info = _LAYOUTS.get(layout)
    if info is None:
        return None
    comps, bits = info
    size = comps * bits // 8
    if base + stride * count > len(buf) or off + size > stride:
        return None
    raw = np.frombuffer(buf, dtype=np.uint8, count=stride * count, offset=base).reshape(count, stride)
    chunk = np.ascontiguousarray(raw[:, off : off + size])
    if bits == 8:
        if typ in (1, 3):
            arr = chunk.view(np.uint8).astype(np.float32)
            if typ == 1:
                arr = arr / 255.0
        else:
            arr = chunk.view(np.int8).astype(np.float32)
            if typ == 2:
                arr = np.maximum(arr / 127.0, -1.0)
        return arr.reshape(count, comps)
    if bits == 16:
        if typ == 5:
            arr = chunk.copy().view("<f2").astype(np.float32)
        elif typ in (1, 3):
            arr = chunk.copy().view("<u2").astype(np.float32)
            if typ == 1:
                arr = arr / 65535.0
        else:
            arr = chunk.copy().view("<i2").astype(np.float32)
            if typ == 2:
                arr = np.maximum(arr / 32767.0, -1.0)
        return arr.reshape(count, comps)
    # 32 bits
    if typ == 5:
        arr = chunk.copy().view("<f4").astype(np.float32)
    elif typ in (1, 3):
        arr = chunk.copy().view("<u4").astype(np.float32)
    else:
        arr = chunk.copy().view("<i4").astype(np.float32)
    return arr.reshape(count, comps)


def load_bfres(data: bytes) -> Model:
    """Parse a .sbfres (raw or Yaz0-compressed) and return LOD0 geometry."""
    d, _ = F.unwrap(data)
    if len(d) < 0x100 or d[:4] != b"FRES":
        raise BfresError("不是 FRES/BFRES 文件")
    U32 = lambda o: struct.unpack_from("<I", d, o)[0]
    U16 = lambda o: struct.unpack_from("<H", d, o)[0]
    I64 = lambda o: struct.unpack_from("<q", d, o)[0]
    try:
        fmdl_arr = I64(0x28)
        fmdl_cnt = U16(0xBC)
        pool_info = I64(0x90)
        pool_base = I64(pool_info + 8) if 0 < pool_info < len(d) - 16 else 0
    except Exception as e:
        raise BfresError(f"文件头解析失败: {e}")
    if fmdl_cnt <= 0 or not (0 < fmdl_arr < len(d)):
        raise BfresError("未找到 FMDL 模型")
    model = Model(name="")
    try:
        for mi in range(fmdl_cnt):
            m = fmdl_arr + mi * 0x78
            if d[m : m + 4] != b"FMDL":
                continue
            if mi == 0:
                model.name = _read_str(d, I64(m + 0x10))
            fm_name = _read_str(d, I64(m + 0x10))
            fvtx_arr = I64(m + 0x28)
            fshp_arr = I64(m + 0x30)
            fmat_arr = I64(m + 0x40)
            fvtx_cnt = U16(m + 0x68)
            fshp_cnt = U16(m + 0x6A)
            fmat_cnt = U16(m + 0x6C)
            model.name = model.name or _read_str(d, I64(m + 0x10))
            fvtxs = []
            for j in range(fvtx_cnt):
                v = fvtx_arr + j * 0x60
                if d[v : v + 4] != b"FVTX":
                    fvtxs.append(None)
                    continue
                ac = d[v + 0x54]
                aoff = I64(v + 0x10)
                attrs = []
                for a in range(ac):
                    e = aoff + a * 0x10
                    attrs.append((_read_str(d, I64(e)), U32(e + 8), U16(e + 0xC), d[e + 0xE]))
                info_arr = I64(v + 0x38)
                state_arr = I64(v + 0x40)
                bc = d[v + 0x55]
                sizes = [U32(info_arr + b * 0x10) for b in range(bc)]
                strides = [U32(state_arr + b * 0x10) for b in range(bc)]
                fvtxs.append({
                    "v": v, "attrs": attrs, "sizes": sizes, "strides": strides,
                    "poolofs": U32(v + 0x50), "vcount": U32(v + 0x58),
                })
            for j in range(fshp_cnt):
                s = fshp_arr + j * 0x70
                if d[s : s + 4] != b"FSHP":
                    continue
                sname = _read_str(d, I64(s + 0x10)) or f"shape{j}"
                vidx = U16(s + 0x62)
                matidx = U16(s + 0x5E)
                matname = ""
                if fmat_arr and matidx < fmat_cnt:
                    fm = fmat_arr + matidx * 0xB8
                    if d[fm : fm + 4] == b"FMAT":
                        matname = _read_str(d, I64(fm + 0x10))
                if not fvtxs or vidx >= len(fvtxs) or fvtxs[vidx] is None:
                    continue
                fv = fvtxs[vidx]
                lods = I64(s + 0x20)
                lc = d[s + 0x67]
                if lc == 0 or not (0 < lods < len(d)):
                    continue
                L = lods  # LOD0
                sub_arr = I64(L)
                sub_cnt = U16(L + 0x34)
                idx_pool = U32(L + 0x20)
                prim = U32(L + 0x24)
                idx_fmt = U32(L + 0x28)
                idx_info = I64(L + 0x18)
                idx_size = U32(idx_info) if 0 < idx_info < len(d) - 4 else 0
                if prim != 3 or idx_fmt not in (0, 1, 2):
                    continue
                ioff = pool_base + idx_pool
                if idx_fmt == 1:
                    dtype = "<u2"
                elif idx_fmt == 2:
                    dtype = "<u4"
                else:
                    dtype = "u1"
                submeshes = []
                for k in range(sub_cnt):
                    so = U32(sub_arr + k * 8)
                    sc = U32(sub_arr + k * 8 + 4)
                    submeshes.append((so, sc))
                if not submeshes and idx_size:
                    submeshes = [(0, idx_size // np.dtype(dtype).itemsize)]
                count = fv["vcount"]
                # vertex buffers are sequential after FVTX poolofs
                vb_off = {}
                cur = pool_base + fv["poolofs"]
                for b, sz in enumerate(fv["sizes"]):
                    vb_off[b] = cur
                    cur += sz
                pos_attr = next((a for a in fv["attrs"] if a[0] == "_p0"), None)
                nrm_attr = next((a for a in fv["attrs"] if a[0] == "_n0"), None)
                if pos_attr is None:
                    continue
                _, pfmt, poff, pbuf = pos_attr
                if pbuf >= len(fv["sizes"]):
                    continue
                pos = _decode_attr(d, vb_off[pbuf], fv["strides"][pbuf], poff, pfmt, count)
                if pos is None or pos.shape[1] < 3:
                    continue
                pos = pos[:, :3].astype(np.float32)
                valid = np.isfinite(pos).all(axis=1)
                if not valid.all():
                    pos = np.nan_to_num(pos)
                nrm = None
                if nrm_attr is not None:
                    _, nfmt, noff, nbuf = nrm_attr
                    if nbuf < len(fv["sizes"]):
                        nn = _decode_attr(d, vb_off[nbuf], fv["strides"][nbuf], noff, nfmt, count)
                        if nn is not None and nn.shape[1] >= 3:
                            nrm = nn[:, :3].astype(np.float32)
                all_idx = []
                for so, sc in submeshes:
                    if idx_fmt == 1:
                        n_elems = min(sc, max(0, (idx_size - so) // 2))
                    elif idx_fmt == 2:
                        n_elems = min(sc, max(0, (idx_size - so) // 4))
                    else:
                        n_elems = min(sc, max(0, idx_size - so))
                    n_elems -= n_elems % 3
                    if n_elems <= 0:
                        continue
                    start = ioff + so
                    arr = np.frombuffer(d, dtype=dtype, count=n_elems, offset=start).astype(np.int64)
                    all_idx.append(arr.reshape(-1, 3))
                if not all_idx:
                    continue
                tris = np.concatenate(all_idx, axis=0)
                tris = tris[(tris >= 0).all(axis=1) & (tris < count).all(axis=1)]
                if not len(tris):
                    continue
                model.shapes.append(Shape(sname, pos, nrm, tris.astype(np.int32), matname, fm_name))
    except BfresError:
        raise
    except Exception as e:
        raise BfresError(f"BFRES 解析失败: {type(e).__name__}: {e}")
    if not model.shapes:
        raise BfresError("未解析出任何模型几何（可能是不支持的 BFRES 版本或纯贴图文件）")
    return model


def export_obj(model: Model, path: str):
    """Export model geometry to Wavefront OBJ (v / vn / f, named groups)."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# Exported by BOTW MOD EDITOR from BFRES: {model.name}\n")
        offset = 1
        for si, sh in enumerate(model.shapes):
            f.write(f"o {sh.name or ('shape' + str(si))}\n")
            pos = sh.positions
            for p in pos:
                f.write(f"v {p[0]:.6f} {p[1]:.6f} {p[2]:.6f}\n")
            if sh.normals is not None and len(sh.normals) == len(pos):
                for n in sh.normals:
                    f.write(f"vn {n[0]:.6f} {n[1]:.6f} {n[2]:.6f}\n")
                for t in sh.triangles:
                    a, b, c = int(t[0]) + offset, int(t[1]) + offset, int(t[2]) + offset
                    f.write(f"f {a}//{a} {b}//{b} {c}//{c}\n")
            else:
                for t in sh.triangles:
                    f.write(f"f {int(t[0]) + offset} {int(t[1]) + offset} {int(t[2]) + offset}\n")
            offset += len(pos)
