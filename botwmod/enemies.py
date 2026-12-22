"""Enemy (敌人) library: browse enemies and edit their battle parameters."""
from __future__ import annotations

from . import formats as F
from .messages import MessageDB
from .project import ModProject
from .weapons import _load_bg_text, field_get, field_set, _literal

ENEMY_FIELDS = [
    ("Life", "General", "int", "生命值 (HP)"),
    ("Speed", "General", "float", "移动速度"),
    ("Power", "Enemy", "int", "攻击力 (Power)"),
    ("Rank", "Enemy", "int", "等级 (Rank)"),
    ("DropLife", "Enemy", "int", "掉落生命 (DropLife)"),
    ("LostDist", "Enemy", "float", "发现距离"),
    ("LODLostDist", "Enemy", "float", "LOD 距离"),
    ("IntelligenceLevel", "Enemy", "float", "智力等级"),
    ("EmotionalLevel", "Enemy", "float", "情绪等级"),
    ("HeroismLevel", "Enemy", "float", "勇气等级"),
    ("GuardPer", "EnemyLevel", "int", "防御率 (GuardPer)"),
    ("IsSwiftAttack", "EnemyLevel", "bool", "迅捷攻击"),
    ("IsJustGuard", "EnemyLevel", "bool", "完美防御"),
]


def pack_rel(actor: str) -> str:
    return f"Actor/Pack/{actor}.sbactorpack"


def list_enemy_actors(project: ModProject) -> list[str]:
    names: set[str] = set()
    if project.romfs_dir:
        pdir = project.romfs_dir / "Actor" / "Pack"
        if pdir.is_dir():
            for p in pdir.iterdir():
                if p.is_file() and p.name.startswith("Enemy_") and p.name.endswith(".sbactorpack"):
                    names.add(p.name[: -len(".sbactorpack")])
    for rel in project.romfs_overlay:
        if rel.startswith("Actor/Pack/Enemy_") and rel.endswith(".sbactorpack"):
            names.add(rel[len("Actor/Pack/") : -len(".sbactorpack")])
    return sorted(names)


def enemy_group(actor: str) -> str:
    parts = actor.split("_")
    return parts[1] if len(parts) > 1 else "其他"


class Enemy:
    def __init__(self, actor: str, bg_text: str, name_en: str, name_zh: str, modified: bool):
        self.actor = actor
        self.group = enemy_group(actor)
        self.bg_text = bg_text
        self.name_en = name_en
        self.name_zh = name_zh
        self.modified = modified
        self.fields: dict[str, object] = {}
        for key, obj, kind, _ in ENEMY_FIELDS:
            raw = field_get(bg_text, obj, key)
            if raw is None:
                continue
            s = raw.strip()
            try:
                if kind == "bool":
                    self.fields[key] = s.lower() == "true"
                elif kind == "int":
                    self.fields[key] = int(float(s))
                else:
                    self.fields[key] = float(s)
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


class EnemyLibrary:
    def __init__(self, project: ModProject, msgs: MessageDB | None = None):
        self.project = project
        self.msgs = msgs or MessageDB(project)
        self.enemies: dict[str, Enemy] = {}
        self.reload()

    def reload(self):
        self.enemies = {}
        for actor in list_enemy_actors(self.project):
            try:
                text, _, _, _, _ = _load_bg_text(self.project.read_romfs(pack_rel(actor)))
            except Exception:
                continue
            self.enemies[actor] = Enemy(actor, text, self.msgs.name_of("USen", actor), self.msgs.name_of("CNzh", actor), self.project.is_overlay(pack_rel(actor)))

    def _write_bg(self, actor: str, new_bg: bytes):
        raw = self.project.read_romfs(pack_rel(actor))
        _, sarc, was, align, member = _load_bg_text(raw)
        new_pack = F.sarc_rebuild_with(sarc, {member: new_bg}, was, align)
        self.project.set_romfs(pack_rel(actor), new_pack)

    def _refresh_one(self, actor: str):
        old = self.enemies.get(actor)
        try:
            text, _, _, _, _ = _load_bg_text(self.project.read_romfs(pack_rel(actor)))
        except Exception:
            return
        self.enemies[actor] = Enemy(actor, text, old.name_en if old else "", old.name_zh if old else "", self.project.is_overlay(pack_rel(actor)))

    def update_fields(self, actor: str, values: dict[str, object]):
        e = self.enemies.get(actor)
        if e is None:
            raise ValueError("敌人不存在")
        text = e.bg_text
        for key, value in values.items():
            spec = next((s for s in ENEMY_FIELDS if s[0] == key), None)
            if spec is None:
                continue
            _, obj, kind, _ = spec
            if field_get(text, obj, key) is None:
                continue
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
