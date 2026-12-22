"""Armor (服装) library: browse clothes, edit defence/effect values, 3D model lookup."""
from __future__ import annotations

from . import formats as F
from .messages import MessageDB
from .project import ModProject
from .weapons import _load_bg_text, field_get, field_set, _literal

ARMOR_FIELDS = [
    ("DefenceAddLevel", "Armor", "int", "防御力"),
    ("StarNum", "Armor", "int", "星级 (StarNum)"),
    ("EffectType", "ArmorEffect", "str", "特殊效果"),
    ("EffectLevel", "ArmorEffect", "int", "效果等级"),
    ("BuyingPrice", "Item", "int", "购买价格"),
    ("SellingPrice", "Item", "int", "出售价格"),
]

EFFECT_TYPES = [
    "None", "AttackUp", "DefenseUp", "ColdResist", "FireResist", "ElectricResist",
    "SwimSpeedUp", "ClimbSpeedUp", "Quietness", "SandSpeedUp", "SnowSpeedUp",
    "AncientWeaponAttackUp", "ChargeAttackStamina", "GuardParry", "LifeRegeneration",
]


def pack_rel(actor: str) -> str:
    return f"Actor/Pack/{actor}.sbactorpack"


def armor_slot(actor: str) -> str:
    if "_Head" in actor:
        return "头部"
    if "_Upper" in actor:
        return "上身"
    if "_Lower" in actor:
        return "下身"
    return "其他"


def list_armor_actors(project: ModProject) -> list[str]:
    names: set[str] = set()
    if project.romfs_dir:
        pdir = project.romfs_dir / "Actor" / "Pack"
        if pdir.is_dir():
            for p in pdir.iterdir():
                if p.is_file() and p.name.startswith("Armor_") and p.name.endswith(".sbactorpack"):
                    names.add(p.name[: -len(".sbactorpack")])
    for rel in project.romfs_overlay:
        if rel.startswith("Actor/Pack/Armor_") and rel.endswith(".sbactorpack"):
            names.add(rel[len("Actor/Pack/") : -len(".sbactorpack")])
    return sorted(names)


def _parse_str(raw: str | None) -> str:
    if raw is None:
        return ""
    s = raw.strip()
    if s.startswith("!str"):
        parts = s.split(" ", 1)
        s = parts[1] if len(parts) > 1 else ""
    s = s.strip()
    if s in ("''", '""'):
        return ""
    return s.strip("'\"")


def _str_literal(raw_old: str | None, value: str) -> str:
    prefix = "!str32"
    if raw_old:
        s = raw_old.strip()
        if s.startswith("!str"):
            prefix = s.split(" ", 1)[0]
    v = value.strip()
    if not v:
        return f"{prefix} ''"
    return f"{prefix} {v}"


class Armor:
    def __init__(self, actor: str, bg_text: str, name_en: str, name_zh: str, modified: bool, project: ModProject, msgs: MessageDB):
        self.actor = actor
        self.slot = armor_slot(actor)
        self.bg_text = bg_text
        self.name_en = name_en
        self.name_zh = name_zh
        self.modified = modified
        info = msgs.actorinfo(actor)
        self.bfres = info.get("bfres") or ""
        self.main_model = info.get("mainModel") or ""
        self.fields: dict[str, object] = {}
        for key, obj, kind, _ in ARMOR_FIELDS:
            raw = field_get(bg_text, obj, key)
            if raw is None:
                continue
            if kind == "str":
                self.fields[key] = _parse_str(raw)
            elif kind == "int":
                try:
                    self.fields[key] = int(float(raw.strip()))
                except ValueError:
                    pass

    @property
    def display_name(self) -> str:
        from . import i18n

        if i18n.get_lang() == "en":
            if self.name_en:
                return self.name_en + (f"  ·  {self.name_zh}" if self.name_zh and self.name_zh != self.name_en else "")
            return self.name_zh or self.actor
        if self.name_zh and self.name_en and self.name_zh != self.name_en:
            return f"{self.name_zh}  ·  {self.name_en}"
        return self.name_zh or self.name_en or self.actor

    @property
    def model_rel(self) -> str | None:
        return f"Model/{self.bfres}.sbfres" if self.bfres else None


class ArmorLibrary:
    def __init__(self, project: ModProject, msgs: MessageDB | None = None):
        self.project = project
        self.msgs = msgs or MessageDB(project)
        self.armors: dict[str, Armor] = {}
        self.reload()

    def reload(self):
        self.armors = {}
        for actor in list_armor_actors(self.project):
            try:
                text, _, _, _, _ = _load_bg_text(self.project.read_romfs(pack_rel(actor)))
            except Exception:
                continue
            modified = self.project.is_overlay(pack_rel(actor))
            self.armors[actor] = Armor(actor, text, self.msgs.name_of("USen", actor), self.msgs.name_of("CNzh", actor), modified, self.project, self.msgs)

    def _write_bg(self, actor: str, new_bg: bytes):
        raw = self.project.read_romfs(pack_rel(actor))
        _, sarc, was, align, member = _load_bg_text(raw)
        new_pack = F.sarc_rebuild_with(sarc, {member: new_bg}, was, align)
        self.project.set_romfs(pack_rel(actor), new_pack)

    def _refresh_one(self, actor: str):
        old = self.armors.get(actor)
        try:
            text, _, _, _, _ = _load_bg_text(self.project.read_romfs(pack_rel(actor)))
        except Exception:
            return
        self.armors[actor] = Armor(
            actor, text, old.name_en if old else "", old.name_zh if old else "",
            self.project.is_overlay(pack_rel(actor)), self.project, self.msgs,
        )

    def update_fields(self, actor: str, values: dict[str, object]):
        a = self.armors.get(actor)
        if a is None:
            raise ValueError("服装不存在")
        text = a.bg_text
        for key, value in values.items():
            spec = next((s for s in ARMOR_FIELDS if s[0] == key), None)
            if spec is None:
                continue
            _, obj, kind, _ = spec
            raw_old = field_get(text, obj, key)
            if raw_old is None:
                continue
            if kind == "str":
                text = field_set(text, obj, key, _str_literal(raw_old, str(value)))
            else:
                text = field_set(text, obj, key, _literal(kind, value))
        new_bg = bytes(F.aamp_from_text(text).to_binary())
        self._write_bg(actor, new_bg)
        self._refresh_one(actor)

    def save_custom_text(self, actor: str, new_text: str):
        new_bg = bytes(F.aamp_from_text(new_text).to_binary())
        self._write_bg(actor, new_bg)
        self._refresh_one(actor)

    def revert(self, actor: str):
        self.project.remove_overlay(pack_rel(actor))
        self._refresh_one(actor)
