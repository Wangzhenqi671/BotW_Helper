"""Map tile (.smubin) editing helpers: spawn points for items / weapons / chests / enemies."""
from __future__ import annotations

import binascii
import struct

import oead

from . import formats as F
from .project import ModProject

MAINFIELD = "Map/MainField"


def list_tiles(project: ModProject) -> list[str]:
    import re

    tiles: list[str] = []
    base = project.romfs_dir / "Map" / "MainField" if project.romfs_dir else None
    if base and base.is_dir():
        for d in base.iterdir():
            if d.is_dir() and re.fullmatch(r"[A-Z]-\d+", d.name) and (d / f"{d.name}_Dynamic.smubin").is_file():
                tiles.append(d.name)

    def _key(t: str):
        row, col = t.split("-")
        return (row, int(col))

    return sorted(tiles, key=_key)


def tile_rel(tile: str) -> str:
    return f"{MAINFIELD}/{tile}/{tile}_Dynamic.smubin"


def _f32(v: float):
    return oead.F32(float(v))


def _s32(v: int):
    v = int(v) & 0xFFFFFFFF
    if v >= 0x80000000:
        v -= 0x100000000
    return oead.S32(v)


def _u32(v: int):
    return oead.U32(int(v) & 0xFFFFFFFF)


def mk_hash(d: dict):
    h = oead.byml.Hash()
    for k, v in d.items():
        if isinstance(v, bool):
            h[k] = v
        elif isinstance(v, int):
            h[k] = _s32(v)
        elif isinstance(v, float):
            h[k] = _f32(v)
        elif isinstance(v, str):
            h[k] = v
        elif isinstance(v, dict):
            h[k] = mk_hash(v)
        else:
            h[k] = v
    return h


def obj_name(o) -> str:
    try:
        return str(o["UnitConfigName"])
    except Exception:
        return ""


def obj_pos(o) -> tuple[float, float, float]:
    t = o.get("Translate")
    if t is None:
        return (0.0, 0.0, 0.0)
    try:
        if isinstance(t, (int, float)) or not hasattr(t, "__len__"):
            return (float(t), 0.0, 0.0)
        vals = [float(x) for x in t]
        while len(vals) < 3:
            vals.append(0.0)
        return (vals[0], vals[1], vals[2])
    except Exception:
        return (0.0, 0.0, 0.0)


def set_obj_pos(o, x: float, y: float, z: float):
    arr = oead.byml.Array()
    arr.append(_f32(x))
    arr.append(_f32(y))
    arr.append(_f32(z))
    o["Translate"] = arr


def obj_hashid(o) -> int:
    try:
        return int(o["HashId"]) & 0xFFFFFFFF
    except Exception:
        return 0


def obj_category(name: str) -> str:
    if name.startswith("TBox"):
        return "chest"
    if name.startswith("Item_"):
        return "item"
    if name.startswith("Weapon_"):
        return "weapon"
    if name.startswith("Enemy_"):
        return "enemy"
    if name.startswith("Obj_Mineral"):
        return "mineral"
    return "other"


CATEGORY_LABELS = {
    "chest": "宝箱",
    "item": "可采集物品",
    "weapon": "武器",
    "enemy": "敌人",
    "mineral": "矿石",
    "other": "其他",
}


def _fnv1a(data: bytes) -> int:
    h = 0x811C9DC5
    for b in data:
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def make_srthash(x: float, y: float, z: float, name: str, salt: int = 0) -> int:
    data = struct.pack("<3f", float(x), float(y), float(z)) + name.encode("utf-8") + struct.pack("<I", salt & 0xFFFFFFFF)
    v = _fnv1a(data) or 0x1234567
    if v >= 0x80000000:
        v -= 0x100000000
    return v


def make_hashid(tag: str, existing: set[int]) -> int:
    n = 0
    while True:
        h = binascii.crc32(f"BotWMod_{tag}_{n}".encode("utf-8")) & 0xFFFFFFFF
        if h not in existing and h != 0xFFFFFFFF:
            return h
        n += 1


def default_params(name: str):
    """Default !Parameters hash for a spawn type."""
    if name.startswith("Item_"):
        return mk_hash({
            "DropTable": "Normal", "InitMotionStatus": 0, "IsEnemyLiftable": True,
            "IsPlayerPut": False, "SharpWeaponJudgeType": 0,
        })
    if name.startswith("Weapon_"):
        return mk_hash({
            "AddParam": 0, "AddSpecialFlag": 0, "DropTable": "Normal", "EnemyOwnItem": False,
            "IsCreateSharpWeapon": False, "IsEmitLandNoise": False, "IsFixedPlace": False,
            "IsPlayerPut": False, "IsWeaponCreateByRawLife": False, "LevelSensorMode": 0,
            "Life": -1, "SharpWeaponJudgeType": 0,
        })
    if name.startswith("TBox"):
        return mk_hash({
            "DropActor": "Item_Ore_B", "EnableRevival": False, "IsInGround": True,
            "SharpWeaponJudgeType": 0,
        })
    if name.startswith("Obj_Mineral"):
        return mk_hash({"DropTable": "Normal", "SharpWeaponJudgeType": 0})
    if name.startswith("Enemy_"):
        return mk_hash({"DropTable": "Normal", "LevelSensorMode": 0, "SharpWeaponJudgeType": 0})
    return oead.byml.Hash()


class MapTile:
    def __init__(self, project: ModProject, tile: str):
        self.project = project
        self.tile = tile
        self.rel = tile_rel(tile)
        raw = project.read_romfs(self.rel)
        inner, was_yaz0 = F.unwrap(raw)
        self.be, self.ver = F.byml_header_info(inner)
        self.was_yaz0 = was_yaz0
        self.align = F.yaz0_alignment(raw) if was_yaz0 else 0
        self.obj = F.byml_parse(inner)
        self.objs = self.obj.get("Objs")
        self.modified = project.is_overlay(self.rel)

    def find_template(self, name: str):
        """Find an existing !Parameters hash for name in this tile."""
        for o in self.objs:
            if obj_name(o) == name:
                p = o.get("!Parameters")
                if p is not None:
                    return F.byml_parse(F.byml_dump(p, self.be, self.ver))
        return None

    def existing_hashids(self) -> set[int]:
        return {obj_hashid(o) for o in self.objs}

    def add_object(self, name: str, x: float, y: float, z: float, drop_actor: str | None = None):
        params = self.find_template(name)
        if params is None:
            params = default_params(name)
        if drop_actor and obj_category(name) == "chest":
            params["DropActor"] = drop_actor
        o = oead.byml.Hash()
        o["!Parameters"] = params
        h = make_hashid(self.tile, self.existing_hashids())
        o["HashId"] = _u32(h)
        rot = oead.byml.Array()
        for _ in range(3):
            rot.append(_f32(0.0))
        o["Rotate"] = rot
        o["SRTHash"] = _s32(make_srthash(x, y, z, name, h & 0xFFFF))
        o["Translate"] = None
        set_obj_pos(o, x, y, z)
        o["UnitConfigName"] = name
        self.objs.append(o)
        self._sort()
        return o

    def _sort(self):
        old = self.objs
        lst = sorted(list(old), key=lambda o: obj_hashid(o))
        new = oead.byml.Array()
        for x in lst:
            new.append(x)
        self.obj["Objs"] = new
        self.objs = new

    def update_object(self, o, name: str | None = None, x: float | None = None, y: float | None = None,
                      z: float | None = None, drop_actor: str | None = None, params=None):
        if name is not None and name != obj_name(o):
            o["UnitConfigName"] = name
        if x is not None and y is not None and z is not None:
            set_obj_pos(o, x, y, z)
        if drop_actor is not None and obj_category(obj_name(o)) == "chest":
            p = o.get("!Parameters")
            if p is None:
                p = default_params("TBox")
                o["!Parameters"] = p
            p["DropActor"] = drop_actor
        if params is not None:
            o["!Parameters"] = params
        self._sort()

    def remove_object(self, o):
        for i, x in enumerate(self.objs):
            if x is o:
                self.objs.pop(i)
                return
        # fallback: match by hash id
        hid = obj_hashid(o)
        for i, x in enumerate(self.objs):
            if obj_hashid(x) == hid:
                self.objs.pop(i)
                return

    def save(self):
        inner = F.byml_dump(self.obj, self.be, self.ver)
        if self.was_yaz0:
            inner = F.wrap_yaz0(inner, self.align, 7)
        self.project.set_romfs(self.rel, inner)
        self.modified = True

    def revert(self):
        self.project.remove_overlay(self.rel)
        self.modified = False


def list_actor_names(project: ModProject, prefix: str) -> list[str]:
    names: set[str] = set()
    pdir = project.romfs_dir / "Actor" / "Pack" if project.romfs_dir else None
    if pdir and pdir.is_dir():
        for p in pdir.iterdir():
            if p.is_file() and p.name.startswith(prefix) and p.name.endswith(".sbactorpack"):
                names.add(p.name[: -len(".sbactorpack")])
    return sorted(names)


def drop_actor_candidates(project: ModProject) -> list[str]:
    items = list_actor_names(project, "Item_")
    weapons = list_actor_names(project, "Weapon_")
    extra = ["PutRupee_Gold", "PutRupee_Silver", "PutRupee_Blue", "PutRupee_Copper", "PutRupee_Purple",
             "Obj_BombArrow_A_02", "Item_Ore_B", "Item_Ore_J", "Obj_TBox_Field_Iron"]
    seen = set()
    out = []
    for n in extra + weapons + items:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out
