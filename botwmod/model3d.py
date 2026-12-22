"""Simple built-in 3D models (procedural primitives), OBJ import/export, part-based editing."""
from __future__ import annotations

import math
import os
from dataclasses import dataclass, field

import numpy as np


@dataclass
class Part:
    name: str
    positions: np.ndarray  # (N,3) local
    normals: np.ndarray | None  # (N,3) local or None
    triangles: np.ndarray  # (M,3) int
    color: tuple = (0.65, 0.62, 0.58)
    translate: tuple = (0.0, 0.0, 0.0)
    rotate: tuple = (0.0, 0.0, 0.0)  # degrees, XYZ euler
    scale: tuple = (1.0, 1.0, 1.0)
    face_tex: dict = field(default_factory=dict)  # local triangle index -> texture image (QImage)

    @staticmethod
    def _rot_matrix(rx, ry, rz):
        rx, ry, rz = math.radians(rx), math.radians(ry), math.radians(rz)
        cx, sx = math.cos(rx), math.sin(rx)
        cy, sy = math.cos(ry), math.sin(ry)
        cz, sz = math.cos(rz), math.sin(rz)
        Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
        Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
        Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
        return Rz @ Ry @ Rx

    def matrix(self):
        R = self._rot_matrix(*self.rotate)
        S = np.diag([float(self.scale[0]), float(self.scale[1]), float(self.scale[2])])
        M = R @ S
        t = np.array(self.translate, dtype=np.float64)
        return M, t

    def world_positions(self):
        M, t = self.matrix()
        return np.asarray(self.positions, dtype=np.float64) @ M.T + t

    def world_normals(self):
        if self.normals is None:
            return None
        M, _ = self.matrix()
        try:
            Nmat = np.linalg.inv(M).T
        except np.linalg.LinAlgError:
            Nmat = M
        n = np.asarray(self.normals, dtype=np.float64) @ Nmat.T
        ln = np.linalg.norm(n, axis=1, keepdims=True)
        ln[ln == 0] = 1.0
        return n / ln


@dataclass
class EditableModel:
    name: str
    parts: list[Part] = field(default_factory=list)

    def add_part(self, p: Part):
        self.parts.append(p)

    def merged(self):
        """Return merged world-space arrays: (V, N or None, F, face_colors)."""
        vs, ns, fs, cs = [], [], [], []
        off = 0
        for p in self.parts:
            v = p.world_positions()
            n = p.world_normals()
            t = np.asarray(p.triangles, dtype=np.int64)
            if len(v) == 0 or len(t) == 0:
                continue
            vs.append(v)
            ns.append(n if n is not None else np.zeros_like(v))
            fs.append(t + off)
            cs.append(np.tile(np.array(p.color, dtype=np.float64), (len(t), 1)))
            off += len(v)
        if not vs:
            return np.zeros((0, 3)), None, np.zeros((0, 3), dtype=np.int64), np.zeros((0, 3))
        V = np.concatenate(vs, axis=0)
        N = np.concatenate(ns, axis=0)
        F = np.concatenate(fs, axis=0)
        C = np.concatenate(cs, axis=0)
        return V, N, F, C

    @property
    def vertex_count(self) -> int:
        return sum(len(p.positions) for p in self.parts)

    @property
    def triangle_count(self) -> int:
        return sum(len(p.triangles) for p in self.parts)


# ---------------------------------------------------------------- primitives
def _arr(v):
    return np.asarray(v, dtype=np.float64)


def _box(sx: float, sy: float, sz: float, taper: float = 1.0):
    """Box centered at origin; taper scales top (x,z) dimensions."""
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    tx, tz = hx * taper, hz * taper
    verts = [
        (-hx, -hy, hz), (hx, -hy, hz), (hx, -hy, -hz), (-hx, -hy, -hz),  # bottom
        (-tx, hy, tz), (tx, hy, tz), (tx, hy, -tz), (-tx, hy, -tz),  # top
    ]
    faces = [
        (0, 1, 2), (0, 2, 3),  # bottom (-Y)
        (4, 6, 5), (4, 7, 6),  # top (+Y)
        (0, 4, 5), (0, 5, 1),  # +Z
        (2, 6, 7), (2, 7, 3),  # -Z
        (3, 7, 4), (3, 4, 0),  # -X
        (1, 5, 6), (1, 6, 2),  # +X
    ]
    return _arr(verts), None, _arr(faces)


def _cylinder(r: float, h: float, seg: int = 14, axis: str = "y", caps: bool = True):
    verts = []
    faces = []
    hy = h / 2
    for i in range(seg):
        a = 2 * math.pi * i / seg
        c, s = math.cos(a), math.sin(a)
        verts.append((r * c, -hy, r * s))
        verts.append((r * c, hy, r * s))
    for i in range(seg):
        j = (i + 1) % seg
        a0, a1, b0, b1 = i * 2, j * 2, i * 2 + 1, j * 2 + 1
        faces.append((a0, b0, b1))
        faces.append((a0, b1, a1))
    if caps:
        cb, ct = len(verts), len(verts) + 1
        verts.append((0, -hy, 0))
        verts.append((0, hy, 0))
        for i in range(seg):
            j = (i + 1) % seg
            faces.append((cb, i * 2, j * 2))
            faces.append((ct, j * 2 + 1, i * 2 + 1))
    V = _arr(verts)
    F = _arr(faces)
    if axis == "x":  # rotate y -> x (90 deg about Z)
        R = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], dtype=np.float64)
        V = V @ R.T
    elif axis == "z":
        R = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], dtype=np.float64)
        V = V @ R.T
    return V, None, F


def _cone(r: float, h: float, seg: int = 14):
    verts = []
    faces = []
    hy = h / 2
    for i in range(seg):
        a = 2 * math.pi * i / seg
        verts.append((r * math.cos(a), -hy, r * math.sin(a)))
    apex = len(verts)
    verts.append((0, hy, 0))
    center = len(verts)
    verts.append((0, -hy, 0))
    for i in range(seg):
        j = (i + 1) % seg
        faces.append((i, apex, j))
        faces.append((center, j, i))
    return _arr(verts), None, _arr(faces)


def _sphere(r: float, seg: int = 14, rings: int = 8):
    verts = []
    faces = []
    for j in range(rings + 1):
        v = math.pi * j / rings
        y = r * math.cos(v)
        rr = r * math.sin(v)
        for i in range(seg):
            u = 2 * math.pi * i / seg
            verts.append((rr * math.cos(u), y, rr * math.sin(u)))
    for j in range(rings):
        for i in range(seg):
            a = j * seg + i
            b = j * seg + (i + 1) % seg
            c = (j + 1) * seg + i
            d = (j + 1) * seg + (i + 1) % seg
            if j > 0:
                faces.append((a, c, b))
            if j < rings - 1:
                faces.append((b, c, d))
    return _arr(verts), None, _arr(faces)


def _normalize_normals(V, F):
    F = np.asarray(F, dtype=np.int64)
    V = np.asarray(V, dtype=np.float64)
    n = np.zeros_like(V)
    tri = V[F]
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    for k in range(3):
        np.add.at(n, F[:, k], fn)
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    ln[ln == 0] = 1.0
    return n / ln


def _part(name, geom, color, translate=(0, 0, 0), rotate=(0, 0, 0), scale=(1, 1, 1)):
    V, N, F = geom
    V = np.asarray(V, dtype=np.float64)
    F = np.asarray(F, dtype=np.int64)
    if N is None:
        N = _normalize_normals(V, F)
    return Part(name, V, N, F, tuple(color), tuple(translate), tuple(rotate), tuple(scale))


# ---------------------------------------------------------------- built-in models
BUILTIN_MODELS = [
    ("sword", "单手剑（剑身+护手+剑柄）"),
    ("greatsword", "双手剑（大剑）"),
    ("bow", "弓（弓臂+弓弦）"),
    ("shield", "盾（盾面+盾徽）"),
    ("cloth", "衣物（上衣+袖子）"),
    ("enemy_small", "敌人·小型（波克布林型）"),
    ("enemy_large", "敌人·大型（莫力布林型）"),
    ("enemy_guardian", "敌人·守护者型"),
    ("enemy_boss", "敌人·Boss 型"),
]


def build_builtin(kind: str) -> EditableModel:
    if kind == "sword":
        m = EditableModel("SingleSword")
        m.add_part(_part("Blade", _box(0.055, 0.74, 0.014, taper=0.55), (0.78, 0.80, 0.84), translate=(0, 0.42, 0)))
        m.add_part(_part("Tip", _cone(0.016, 0.12, 6), (0.82, 0.84, 0.88), translate=(0, 0.85, 0), scale=(1.0, 1.0, 0.35)))
        m.add_part(_part("Guard", _box(0.20, 0.035, 0.05), (0.55, 0.42, 0.22), translate=(0, 0.03, 0)))
        m.add_part(_part("Grip", _cylinder(0.022, 0.22, 10), (0.35, 0.24, 0.16), translate=(0, -0.09, 0)))
        m.add_part(_part("Pommel", _sphere(0.032, 10, 6), (0.62, 0.50, 0.24), translate=(0, -0.22, 0)))
        return m
    if kind == "greatsword":
        m = EditableModel("Greatsword")
        m.add_part(_part("Blade", _box(0.11, 1.35, 0.022, taper=0.6), (0.68, 0.71, 0.76), translate=(0, 0.76, 0)))
        m.add_part(_part("Tip", _cone(0.035, 0.20, 6), (0.72, 0.75, 0.80), translate=(0, 1.53, 0), scale=(1.0, 1.0, 0.4)))
        m.add_part(_part("Guard", _box(0.40, 0.06, 0.08), (0.42, 0.32, 0.20), translate=(0, 0.08, 0)))
        m.add_part(_part("Grip", _cylinder(0.032, 0.42, 10), (0.30, 0.20, 0.14), translate=(0, -0.16, 0)))
        m.add_part(_part("Pommel", _sphere(0.045, 10, 6), (0.50, 0.40, 0.20), translate=(0, -0.38, 0)))
        return m
    if kind == "bow":
        m = EditableModel("Bow")
        segs = 9
        pts = []
        for i in range(segs + 1):
            t = i / segs
            ang = math.radians(-70 + 140 * t)
            pts.append((0.34 * math.cos(ang) - 0.12, 0.78 * math.sin(ang)))
        for i in range(segs):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            length = math.hypot(x1 - x0, y1 - y0) + 0.03
            rot = math.degrees(math.atan2(y1 - y0, x1 - x0)) - 90
            m.add_part(_part(f"Limb{i}", _cylinder(0.022, length, 8), (0.55, 0.38, 0.20), translate=(mx, my, 0), rotate=(0, 0, rot)))
        m.add_part(_part("Grip", _cylinder(0.032, 0.26, 10), (0.30, 0.22, 0.15), translate=(0.22, 0, 0)))
        m.add_part(_part("String", _cylinder(0.006, 1.46, 6), (0.85, 0.85, 0.85), translate=(pts[0][0] + 0.01, 0, 0)))
        return m
    if kind == "shield":
        m = EditableModel("Shield")
        m.add_part(_part("Face", _cylinder(0.36, 0.045, 20, axis="z"), (0.42, 0.45, 0.52), scale=(1.0, 1.0, 1.0)))
        m.add_part(_part("Rim", _cylinder(0.40, 0.03, 20, axis="z"), (0.62, 0.55, 0.32), translate=(0, 0, -0.008)))
        m.add_part(_part("Boss", _sphere(0.10, 12, 6), (0.72, 0.68, 0.50), translate=(0, 0, 0.035), scale=(1.0, 1.0, 0.45)))
        return m
    if kind == "cloth":
        m = EditableModel("Cloth/Tunic")
        m.add_part(_part("Torso", _box(0.42, 0.62, 0.24, taper=1.08), (0.28, 0.42, 0.30), translate=(0, 0.05, 0)))
        m.add_part(_part("Skirt", _box(0.46, 0.22, 0.27, taper=0.88), (0.26, 0.40, 0.28), translate=(0, -0.34, 0)))
        m.add_part(_part("SleeveL", _cylinder(0.075, 0.40, 10), (0.30, 0.44, 0.32), translate=(-0.30, 0.16, 0), rotate=(0, 0, 28)))
        m.add_part(_part("SleeveR", _cylinder(0.075, 0.40, 10), (0.30, 0.44, 0.32), translate=(0.30, 0.16, 0), rotate=(0, 0, -28)))
        m.add_part(_part("Collar", _cylinder(0.11, 0.06, 12), (0.72, 0.68, 0.52), translate=(0, 0.40, 0)))
        return m
    if kind in ("enemy_small", "enemy_large"):
        big = kind == "enemy_large"
        s = 1.7 if big else 1.0
        m = EditableModel("EnemyLarge" if big else "EnemySmall")
        sk = (0.42, 0.55, 0.32) if not big else (0.52, 0.34, 0.28)
        m.add_part(_part("Body", _sphere(0.26, 14, 8), sk, translate=(0, 0.62 * s, 0), scale=(1.0, 1.25 * s, 0.85)))
        m.add_part(_part("Head", _sphere(0.20, 14, 8), (0.50, 0.60, 0.38), translate=(0, 1.02 * s, 0.03)))
        m.add_part(_part("EarL", _cone(0.06, 0.26, 8), (0.55, 0.42, 0.30), translate=(-0.22, 1.12 * s, 0), rotate=(0, 0, 55)))
        m.add_part(_part("EarR", _cone(0.06, 0.26, 8), (0.55, 0.42, 0.30), translate=(0.22, 1.12 * s, 0), rotate=(0, 0, -55)))
        m.add_part(_part("ArmL", _cylinder(0.055, 0.42 * s, 8), sk, translate=(-0.30, 0.60 * s, 0), rotate=(0, 0, 18)))
        m.add_part(_part("ArmR", _cylinder(0.055, 0.42 * s, 8), sk, translate=(0.30, 0.60 * s, 0), rotate=(0, 0, -18)))
        m.add_part(_part("LegL", _cylinder(0.07, 0.40 * s, 8), (0.35, 0.30, 0.22), translate=(-0.12, 0.20 * s, 0)))
        m.add_part(_part("LegR", _cylinder(0.07, 0.40 * s, 8), (0.35, 0.30, 0.22), translate=(0.12, 0.20 * s, 0)))
        return m
    if kind == "enemy_guardian":
        m = EditableModel("EnemyGuardian")
        m.add_part(_part("Shell", _sphere(0.55, 18, 8), (0.52, 0.46, 0.36), translate=(0, 0.65, 0), scale=(1.0, 0.55, 1.0)))
        m.add_part(_part("Eye", _cylinder(0.15, 0.18, 14, axis="z"), (0.35, 0.60, 0.72), translate=(0, 0.68, 0.44)))
        m.add_part(_part("Iris", _sphere(0.09, 10, 6), (0.75, 0.25, 0.20), translate=(0, 0.68, 0.53)))
        for i, ang in enumerate((0, 60, 120, 180, 240, 300)):
            a = math.radians(ang)
            m.add_part(_part(f"Leg{i}", _cylinder(0.055, 0.72, 8), (0.44, 0.40, 0.32),
                             translate=(0.38 * math.sin(a), 0.30, 0.38 * math.cos(a)), rotate=(18 * math.cos(a), 0, -18 * math.sin(a))))
        return m
    if kind == "enemy_boss":
        m = EditableModel("EnemyBoss")
        m.add_part(_part("Body", _sphere(0.55, 16, 9), (0.36, 0.24, 0.30), translate=(0, 0.95, 0), scale=(1.25, 1.25, 1.0)))
        m.add_part(_part("Head", _sphere(0.30, 14, 8), (0.45, 0.30, 0.34), translate=(0, 1.70, 0.06)))
        m.add_part(_part("HornL", _cone(0.10, 0.55, 8), (0.82, 0.78, 0.62), translate=(-0.26, 2.02, 0), rotate=(0, 0, 28)))
        m.add_part(_part("HornR", _cone(0.10, 0.55, 8), (0.82, 0.78, 0.62), translate=(0.26, 2.02, 0), rotate=(0, 0, -28)))
        m.add_part(_part("ArmL", _cylinder(0.14, 1.05, 10), (0.36, 0.24, 0.30), translate=(-0.78, 1.05, 0.1), rotate=(0, 0, 62)))
        m.add_part(_part("ArmR", _cylinder(0.14, 1.05, 10), (0.36, 0.24, 0.30), translate=(0.78, 1.05, 0.1), rotate=(0, 0, -62)))
        m.add_part(_part("LegL", _cylinder(0.15, 0.65, 10), (0.30, 0.20, 0.24), translate=(-0.26, 0.33, 0)))
        m.add_part(_part("LegR", _cylinder(0.15, 0.65, 10), (0.30, 0.20, 0.24), translate=(0.26, 0.33, 0)))
        return m
    raise ValueError(f"未知内置模型: {kind}")


def add_primitive(model: EditableModel, kind: str, name: str | None = None) -> Part:
    if kind == "cube":
        p = _part(name or "Cube", _box(0.4, 0.4, 0.4), (0.7, 0.7, 0.72))
    elif kind == "cylinder":
        p = _part(name or "Cylinder", _cylinder(0.16, 0.6, 14), (0.7, 0.66, 0.6))
    elif kind == "sphere":
        p = _part(name or "Sphere", _sphere(0.24, 14, 8), (0.66, 0.7, 0.76))
    elif kind == "cone":
        p = _part(name or "Cone", _cone(0.2, 0.5, 14), (0.74, 0.66, 0.56))
    else:
        raise ValueError(kind)
    model.add_part(p)
    return p


# ---------------------------------------------------------------- mesh editing
def recompute_normals(part: Part):
    part.normals = _normalize_normals(part.positions, part.triangles)


def subdivide_faces(part: Part, face_indices) -> int:
    """Insert a new grid point at each selected face's centroid and split the face into 3 faces."""
    fs = set(int(i) for i in face_indices)
    if not fs:
        return 0
    F = np.asarray(part.triangles, dtype=np.int64)
    verts = [np.asarray(p, dtype=np.float64) for p in part.positions]
    out = []
    added = 0
    for i, t in enumerate(F):
        if i in fs:
            v0, v1, v2 = int(t[0]), int(t[1]), int(t[2])
            c = (verts[v0] + verts[v1] + verts[v2]) / 3.0
            ci = len(verts)
            verts.append(c)
            out.extend([(v0, v1, ci), (v1, v2, ci), (v2, v0, ci)])
            added += 1
        else:
            out.append((int(t[0]), int(t[1]), int(t[2])))
    part.positions = np.asarray(verts, dtype=np.float64)
    part.triangles = np.asarray(out, dtype=np.int64).reshape(-1, 3)
    part.face_tex = {}
    recompute_normals(part)
    return added


def extrude_faces(part: Part, face_indices, distance: float = 0.1, vector=None) -> int:
    """Extrude each selected face along its normal (or a custom vector): creates top face + side quads."""
    fs = set(int(i) for i in face_indices)
    if not fs:
        return 0
    F = np.asarray(part.triangles, dtype=np.int64)
    P = np.asarray(part.positions, dtype=np.float64)
    verts = [p.copy() for p in P]
    out = []
    cnt = 0
    for i, t in enumerate(F):
        if i not in fs:
            out.append((int(t[0]), int(t[1]), int(t[2])))
            continue
        a, b, c = int(t[0]), int(t[1]), int(t[2])
        va, vb, vc = P[a], P[b], P[c]
        if vector is not None:
            off = np.asarray(vector, dtype=np.float64)
        else:
            n = np.cross(vb - va, vc - va)
            ln = float(np.linalg.norm(n))
            n = n / ln if ln > 1e-12 else np.array([0.0, 1.0, 0.0])
            off = n * float(distance)
        ia = len(verts); verts.append(va + off)
        ib = len(verts); verts.append(vb + off)
        ic = len(verts); verts.append(vc + off)
        out.append((ia, ib, ic))  # top face
        for (u, v, u2, v2) in ((a, b, ia, ib), (b, c, ib, ic), (c, a, ic, ia)):
            out.append((u, v, v2))
            out.append((u, v2, u2))
        cnt += 1
    part.positions = np.asarray(verts, dtype=np.float64)
    part.triangles = np.asarray(out, dtype=np.int64).reshape(-1, 3)
    part.face_tex = {}
    recompute_normals(part)
    return cnt


def delete_faces(part: Part, face_indices) -> int:
    fs = set(int(i) for i in face_indices)
    if not fs:
        return 0
    F = np.asarray(part.triangles, dtype=np.int64)
    keep = [tuple(int(x) for x in t) for i, t in enumerate(F) if i not in fs]
    n = len(F) - len(keep)
    part.triangles = np.asarray(keep, dtype=np.int64).reshape(-1, 3) if keep else np.zeros((0, 3), dtype=np.int64)
    part.face_tex = {}
    recompute_normals(part)
    return n


# ---------------------------------------------------------------- OBJ import / export
def load_obj(path: str) -> EditableModel:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    return parse_obj(text, os.path.splitext(os.path.basename(path))[0])


def parse_obj(text: str, name: str = "Imported") -> EditableModel:
    verts: list[tuple] = []
    normals: list[tuple] = []
    groups: dict[str, list[tuple]] = {}
    cur = "Imported"
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        sp = line.split()
        if sp[0] == "v" and len(sp) >= 4:
            try:
                verts.append((float(sp[1]), float(sp[2]), float(sp[3])))
            except ValueError:
                pass
        elif sp[0] == "vn" and len(sp) >= 4:
            try:
                normals.append((float(sp[1]), float(sp[2]), float(sp[3])))
            except ValueError:
                pass
        elif sp[0] in ("o", "g") and len(sp) >= 2:
            cur = " ".join(sp[1:])[:60] or cur
        elif sp[0] == "f" and len(sp) >= 4:
            poly = []
            for tok in sp[1:]:
                parts = tok.split("/")
                vi = int(parts[0])
                ni = int(parts[2]) if len(parts) > 2 and parts[2] else None
                poly.append((vi, ni))
            for k in range(1, len(poly) - 1):
                groups.setdefault(cur, []).append((poly[0], poly[k], poly[k + 1]))
    if not verts:
        raise ValueError("OBJ 文件中没有顶点 (v)")
    model = EditableModel(name or "Imported")
    colors = [(0.62, 0.55, 0.48), (0.45, 0.56, 0.68), (0.66, 0.50, 0.42), (0.50, 0.62, 0.52), (0.55, 0.48, 0.66)]
    ci = 0
    for gname, tris in groups.items():
        if not tris:
            continue
        remap: dict[tuple, int] = {}
        outV, outN, outF = [], [], []
        for tri in tris:
            idxs = []
            for (vi, ni) in tri:
                vi0 = vi - 1 if vi > 0 else len(verts) + vi
                if not (0 <= vi0 < len(verts)):
                    raise ValueError(f"OBJ 面引用了不存在的顶点 {vi}")
                nk = None
                if ni is not None:
                    ni0 = ni - 1 if ni > 0 else len(normals) + ni
                    if 0 <= ni0 < len(normals):
                        nk = ni0
                key = (vi0, nk)
                if key not in remap:
                    remap[key] = len(outV)
                    outV.append(verts[vi0])
                    outN.append(normals[nk] if nk is not None else (0.0, 0.0, 0.0))
                idxs.append(remap[key])
            outF.append(tuple(idxs))
        V = _arr(outV)
        F = _arr(outF)
        has_n = any(x[1] is not None for tri in tris for x in tri)
        N = _arr(outN) if has_n else _normalize_normals(V, F)
        if not has_n:
            # some vertices may have zero normals
            bad = np.linalg.norm(N, axis=1) < 1e-6
            if bad.any():
                N[bad] = _normalize_normals(V, F)[bad]
        model.add_part(Part(gname, V, N, F, colors[ci % len(colors)]))
        ci += 1
    if not model.parts:
        raise ValueError("OBJ 文件中没有面 (f)")
    return model


def export_obj(model: EditableModel, path: str):
    V, N, F, C = model.merged()
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# Exported by BOTW MOD EDITOR 3D Editor: {model.name}\n")
        off = 1
        for p in model.parts:
            v = p.world_positions()
            n = p.world_normals()
            t = p.triangles
            if len(v) == 0 or len(t) == 0:
                continue
            f.write(f"o {p.name}\n")
            for x in v:
                f.write(f"v {x[0]:.6f} {x[1]:.6f} {x[2]:.6f}\n")
            if n is not None:
                for x in n:
                    f.write(f"vn {x[0]:.6f} {x[1]:.6f} {x[2]:.6f}\n")
                for tri in t:
                    a, b, c = int(tri[0]) + off, int(tri[1]) + off, int(tri[2]) + off
                    f.write(f"f {a}//{a} {b}//{b} {c}//{c}\n")
            else:
                for tri in t:
                    f.write(f"f {int(tri[0]) + off} {int(tri[1]) + off} {int(tri[2]) + off}\n")
            off += len(v)
