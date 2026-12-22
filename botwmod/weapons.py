"""Weapon library: browse/edit weapon stats stored in actor packs, clone new weapons."""
from __future__ import annotations

import binascii
import re
from bisect import bisect_left

import oead

from . import formats as F
from .messages import MessageDB
from .project import ModProject

CATEGORIES = {
    "Sword": "单手剑",
    "Lsword": "双手剑",
    "Spear": "长枪",
    "Bow": "弓",
    "Shield": "盾牌",
    "Arrow": "箭矢",
}

# (key, aamp object, type, label)
FIELD_SPECS = [
    ("Power", "Attack", "int", "攻击力"),
    ("Life", "General", "int", "耐久"),
    ("IsLifeInfinite", "General", "bool", "无限耐久"),
    ("Speed", "General", "float", "挥动/攻速"),
    ("Range", "Attack", "float", "攻击范围"),
    ("GuardBreakPower", "Attack", "int", "破防值"),
    ("GuardPower", "WeaponCommon", "int", "盾牌防御"),
    ("Rank", "WeaponCommon", "int", "等级(Rank)"),
]

ACTORINFO_REL = "Actor/ActorInfo.product.sbyml"


def weapon_token(actor: str) -> str | None:
    parts = actor.split("_")
    if len(parts) >= 3 and parts[0] == "Weapon":
        return parts[1]
    return None


def is_weapon_actor(actor: str) -> bool:
    return weapon_token(actor) in CATEGORIES


def pack_rel(actor: str) -> str:
    return f"Actor/Pack/{actor}.sbactorpack"


def list_weapon_actors(project: ModProject) -> list[str]:
    names: set[str] = set()
    if project.romfs_dir:
        pdir = project.romfs_dir / "Actor" / "Pack"
        if pdir.is_dir():
            for p in pdir.iterdir():
                if p.is_file() and p.name.endswith(".sbactorpack"):
                    n = p.name[: -len(".sbactorpack")]
                    if is_weapon_actor(n):
                        names.add(n)
    for rel in project.romfs_overlay:
        if rel.startswith("Actor/Pack/") and rel.endswith(".sbactorpack"):
            n = rel[len("Actor/Pack/") : -len(".sbactorpack")]
            if is_weapon_actor(n):
                names.add(n)
    return sorted(names)


# ---------------------------------------------------------------- AAMP text helpers
def _block_span(text: str, obj: str):
    m = re.search(rf"(?m)^([ \t]+){re.escape(obj)}: !obj[ \t]*\r?\n", text)
    if not m:
        return None
    base_indent = len(m.group(1))
    start = m.end()
    end = len(text)
    for lm in re.finditer(r"(?m)^([ \t]*)(\S)", text[start:]):
        if len(lm.group(1)) <= base_indent:
            end = start + lm.start()
            break
    return start, end


def field_get(text: str, obj: str, key: str) -> str | None:
    span = _block_span(text, obj)
    if span is None:
        return None
    sub = text[span[0] : span[1]]
    mm = re.search(rf"(?m)^([ \t]+){re.escape(key)}:[ \t]*(.*?)[ \t]*\r?$", sub)
    return mm.group(2) if mm else None


def field_set(text: str, obj: str, key: str, literal: str) -> str:
    span = _block_span(text, obj)
    if span is None:
        raise ValueError(f"参数对象不存在: {obj}")
    sub = text[span[0] : span[1]]
    pat = re.compile(rf"(?m)^([ \t]+)({re.escape(key)}:[ \t]*)(.*?)[ \t]*\r?$")
    mm = pat.search(sub)
    if not mm:
        raise ValueError(f"参数不存在: {obj}.{key}")
    new_sub = sub[: mm.start()] + mm.group(1) + mm.group(2) + literal + sub[mm.end() :]
    return text[: span[0]] + new_sub + text[span[1] :]


def _literal(kind: str, value) -> str:
    if kind == "bool":
        return "true" if bool(value) else "false"
    if kind == "int":
        return str(int(value))
    v = float(value)
    s = repr(v)
    if "e" not in s and "E" not in s and "." not in s:
        s += ".0"
    return s


def _parse_text(text: str, obj: str, key: str, kind: str):
    raw = field_get(text, obj, key)
    if raw is None:
        return None
    raw = raw.strip()
    try:
        if kind == "bool":
            return raw.lower() == "true"
        if kind == "int":
            return int(float(raw))
        return float(raw)
    except ValueError:
        return None


class Weapon:
    def __init__(self, actor: str, bg_text: str, name_en: str, name_zh: str, modified: bool, custom: bool):
        self.actor = actor
        self.token = weapon_token(actor) or ""
        self.category = CATEGORIES.get(self.token, self.token)
        self.bg_text = bg_text
        self.name_en = name_en
        self.name_zh = name_zh
        self.modified = modified
        self.custom = custom
        self.fields: dict[str, object] = {}
        for key, obj, kind, _ in FIELD_SPECS:
            v = _parse_text(bg_text, obj, key, kind)
            if v is not None:
                self.fields[key] = v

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


def _load_bg_text(raw_pack: bytes) -> tuple[str, oead.Sarc, bool, int, str]:
    inner, was_yaz0 = F.unwrap(raw_pack)
    sarc = oead.Sarc(bytes(inner))
    member = None
    for f in sarc.get_files():
        if f.name.endswith(".bgparamlist"):
            member = f.name
            break
    if member is None:
        raise ValueError("actor pack 中没有 .bgparamlist")
    text = F.aamp_to_text(F.aamp_parse(bytes(sarc.get_file(member).data)))
    align = F.yaz0_alignment(raw_pack) if was_yaz0 else 0
    return text, sarc, was_yaz0, align, member


class WeaponLibrary:
    def __init__(self, project: ModProject, msgs: MessageDB | None = None):
        self.project = project
        self.msgs = msgs or MessageDB(project)
        self.weapons: dict[str, Weapon] = {}
        self.reload()

    def reload(self):
        self.weapons = {}
        for actor in list_weapon_actors(self.project):
            try:
                raw = self.project.read_romfs(pack_rel(actor))
                text, _, _, _, _ = _load_bg_text(raw)
            except Exception:
                continue
            modified = self.project.is_overlay(pack_rel(actor))
            custom = modified and not (self.project.romfs_dir / pack_rel(actor)).is_file()
            ne = self.msgs.name_of("USen", actor)
            nz = self.msgs.name_of("CNzh", actor)
            self.weapons[actor] = Weapon(actor, text, ne, nz, modified, custom)

    def get(self, actor: str) -> Weapon | None:
        return self.weapons.get(actor)

    # ------------------------------------------------------------ editing
    def _write_bg(self, actor: str, new_bg_bytes: bytes):
        raw = self.project.read_romfs(pack_rel(actor))
        _, sarc, was, align, member = _load_bg_text(raw)
        new_pack = F.sarc_rebuild_with(sarc, {member: new_bg_bytes}, was, align)
        self.project.set_romfs(pack_rel(actor), new_pack)

    def _refresh_one(self, actor: str):
        w = self.weapons.get(actor)
        try:
            raw = self.project.read_romfs(pack_rel(actor))
            text, _, _, _, _ = _load_bg_text(raw)
        except Exception:
            return
        modified = self.project.is_overlay(pack_rel(actor))
        custom = modified and not (self.project.romfs_dir / pack_rel(actor)).is_file()
        nw = Weapon(actor, text, w.name_en if w else "", w.name_zh if w else "", modified, custom)
        self.weapons[actor] = nw

    def update_fields(self, actor: str, values: dict[str, object]):
        w = self.weapons.get(actor)
        if w is None:
            raise ValueError("武器不存在")
        text = w.bg_text
        for key, value in values.items():
            spec = next((s for s in FIELD_SPECS if s[0] == key), None)
            if spec is None:
                raise ValueError(f"未知字段: {key}")
            _, obj, kind, _ = spec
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

    # ------------------------------------------------------------ clone / delete
    def clone(self, base_actor: str, new_actor: str, name_en: str, name_zh: str,
              overrides: dict[str, object] | None = None, desc_en: str = "", desc_zh: str = "") -> None:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{3,31}", new_actor):
            raise ValueError("新武器 ID 只能包含字母、数字、下划线，以字母开头，长度 4–32")
        if weapon_token(new_actor) != weapon_token(base_actor):
            raise ValueError(f"新武器 ID 必须以 {weapon_token(base_actor)}_ 类别前缀开头（如 Weapon_{weapon_token(base_actor)}_9xx）")
        base_pack = self.project.romfs_dir / pack_rel(base_actor)
        if not base_pack.is_file() or self.project.is_overlay(pack_rel(new_actor)):
            raise ValueError("新武器 ID 已存在或原型武器不存在")
        if (self.project.romfs_dir / pack_rel(new_actor)).is_file():
            raise ValueError("新武器 ID 与游戏内置武器冲突，请换一个编号（如 9xx）")
        raw = base_pack.read_bytes()
        inner, was = F.unwrap(raw)
        sarc = oead.Sarc(bytes(inner))
        substitute: dict[str, bytes | None] = {}
        for f in sarc.get_files():
            old_name = f.name
            data = bytes(f.data)
            new_name = old_name.replace(base_actor, new_actor) if base_actor in old_name else old_name
            if old_name.endswith(".bgparamlist"):
                text = F.aamp_to_text(F.aamp_parse(data))
                for key, value in (overrides or {}).items():
                    spec = next((s for s in FIELD_SPECS if s[0] == key), None)
                    if spec is None:
                        continue
                    text = field_set(text, spec[1], key, _literal(spec[2], value))
                data = bytes(F.aamp_from_text(text).to_binary())
            elif old_name.endswith(".bxml"):  # ActorLink: point internal user files to the new actor
                text = F.aamp_to_text(F.aamp_parse(data))
                for field in ("ActorCaptureUser", "GParamUser", "ModelUser", "PhysicsUser"):
                    cur = field_get(text, "LinkTarget", field)
                    if cur is not None and cur.strip() == base_actor:
                        text = field_set(text, "LinkTarget", field, new_actor)
                data = bytes(F.aamp_from_text(text).to_binary())
            if new_name != old_name:
                substitute[old_name] = None
                substitute[new_name] = data
            elif data != bytes(f.data):
                substitute[old_name] = data
        new_pack = F.sarc_rebuild_with(sarc, substitute, was, F.yaz0_alignment(raw) if was else 0)
        self.project.set_romfs(pack_rel(new_actor), new_pack)

        customs = self.project.extra.setdefault("custom_weapons", [])
        customs[:] = [c for c in customs if c.get("actor") != new_actor]
        customs.append({
            "actor": new_actor, "base_actor": base_actor,
            "name_en": name_en, "name_zh": name_zh,
        })
        self._rebuild_actorinfo()
        warnings = self._add_messages(new_actor, base_actor, name_en, name_zh, desc_en, desc_zh)
        self.reload()
        if warnings:
            self.project.extra["last_clone_warnings"] = warnings

    def delete_custom(self, actor: str):
        customs = self.project.extra.get("custom_weapons", [])
        if not any(c.get("actor") == actor for c in customs):
            raise ValueError("只能删除由本工具新增的自定义武器")
        self.project.extra["custom_weapons"] = [c for c in customs if c.get("actor") != actor]
        self.project.remove_overlay(pack_rel(actor))
        self._rebuild_actorinfo()
        self.reload()

    def _rebuild_actorinfo(self):
        if not self.project.romfs_dir:
            return
        base_path = self.project.romfs_dir / ACTORINFO_REL
        if not base_path.is_file():
            return
        customs = [c for c in self.project.extra.get("custom_weapons", []) if self.project.is_overlay(pack_rel(c["actor"]))]
        if not customs:
            self.project.remove_overlay(ACTORINFO_REL)
            return
        raw = base_path.read_bytes()
        inner, was = F.unwrap(raw)
        be, ver = F.byml_header_info(inner)
        ai = F.byml_parse(inner)
        actors = ai["Actors"]
        hashes = ai["Hashes"]
        base_entries = {str(a.get("name")): a for a in actors}
        cur_hashes = [int(x) for x in hashes]
        for c in customs:
            actor = c["actor"]
            base_actor = c["base_actor"]
            src = base_entries.get(base_actor)
            if src is None:
                continue
            h = binascii.crc32(actor.encode()) & 0xFFFFFFFF
            if h in cur_hashes:
                continue
            entry = F.byml_parse(F.byml_dump(src, be, ver))
            entry["name"] = actor
            pos = bisect_left(cur_hashes, h)
            cur_hashes.insert(pos, h)
            actors.insert(pos, entry)
            hashes.insert(pos, oead.U32(h) if hasattr(oead, "U32") else h)
        out_inner = F.byml_dump(ai, be, ver)
        out = F.wrap_yaz0(out_inner, F.yaz0_alignment(raw) if was else 0, 7) if was else out_inner
        self.project.set_romfs(ACTORINFO_REL, out)

    def _add_messages(self, actor: str, base_actor: str, name_en: str, name_zh: str, desc_en: str, desc_zh: str) -> list[str]:
        from .vfs import ContainerRef

        warnings: list[str] = []
        for lang, name, desc in (("USen", name_en, desc_en), ("CNzh", name_zh, desc_zh)):
            if not name:
                continue
            try:
                boot_rel = f"Pack/Bootup_{lang}.pack"
                if not (self.project.romfs_dir / boot_rel).is_file():
                    warnings.append(f"{lang}: 缺少 {boot_rel}")
                    continue
                boot_ref = ContainerRef(self.project, boot_rel)
                pack = boot_ref._as_container()[0]
                msg_name = next((f.name for f in pack.get_files() if f.name.startswith("Message/")), None)
                if msg_name is None:
                    warnings.append(f"{lang}: 未找到 Message 归档")
                    continue
                msg_ref = boot_ref.resolve(msg_name)
                msg_sarc = msg_ref._as_container()[0]
                done = False
                for f in msg_sarc.get_files():
                    if not (f.name.startswith("ActorType/") and f.name.endswith(".msbt")):
                        continue
                    b = bytes(f.data)
                    if b[:8] != b"MsgStdBn":
                        continue
                    m = F.Msbt(b)
                    if f"{base_actor}_Name" not in m.labels:
                        continue
                    m.add_label(f"{actor}_Name", name)
                    base_desc = m.labels.get(f"{base_actor}_Desc")
                    dtxt = desc or (m.strings[base_desc] if base_desc is not None and base_desc < len(m.strings) else "")
                    m.add_label(f"{actor}_Desc", dtxt)
                    msg_ref.write_member(f.name, m.to_bytes())
                    done = True
                    break
                if not done:
                    warnings.append(f"{lang}: 未找到 {base_actor} 的名称文本")
            except Exception as e:
                warnings.append(f"{lang}: {type(e).__name__}: {e}")
        return warnings
