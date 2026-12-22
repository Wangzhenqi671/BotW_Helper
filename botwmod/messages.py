"""Load localized actor names / descriptions from MSBT message archives."""
from __future__ import annotations

import oead

from . import formats as F
from .project import ModProject

LANG_LABELS = {"USen": "English", "CNzh": "简体中文"}


class MessageDB:
    def __init__(self, project: ModProject, langs: tuple[str, ...] = ("USen", "CNzh")):
        self.project = project
        self.langs = langs
        self._data: dict[str, dict[str, str]] = {}
        self._errors: dict[str, str] = {}
        self._actorinfo: dict[str, dict] | None = None

    def _load_actorinfo(self):
        if self._actorinfo is not None:
            return self._actorinfo
        info: dict[str, dict] = {}
        try:
            raw = self.project.read_romfs("Actor/ActorInfo.product.sbyml")
            inner, _ = F.unwrap(raw)
            ai = F.byml_parse(inner)
            for a in ai.get("Actors", []):
                n = str(a.get("name", ""))
                if not n:
                    continue
                info[n] = {
                    "bfres": str(a.get("bfres", "") or ""),
                    "mainModel": str(a.get("mainModel", "") or ""),
                    "itemUseIconActorName": str(a.get("itemUseIconActorName", "") or ""),
                    "profile": str(a.get("profile", "") or ""),
                }
        except Exception as e:
            self._errors["actorinfo"] = str(e)
        self._actorinfo = info
        return info

    def actorinfo(self, actor: str) -> dict:
        return self._load_actorinfo().get(actor, {})

    def bfres_of(self, actor: str) -> str:
        info = self.actorinfo(actor)
        b = info.get("bfres") or ""
        return b

    def _load_lang(self, lang: str):
        if lang in self._data:
            return self._data[lang]
        table: dict[str, str] = {}
        try:
            boot_rel = f"Pack/Bootup_{lang}.pack"
            raw = self.project.read_romfs(boot_rel)
            inner, _ = F.unwrap(raw)
            boot = oead.Sarc(bytes(inner))
            msg_name = None
            for f in boot.get_files():
                if f.name.startswith("Message/"):
                    msg_name = f.name
                    break
            if msg_name is None:
                raise ValueError("未找到 Message 归档")
            msg_raw = bytes(boot.get_file(msg_name).data)
            msg_inner, _ = F.unwrap(msg_raw)
            msarc = oead.Sarc(bytes(msg_inner))
            for f in msarc.get_files():
                if not f.name.startswith("ActorType/") or not f.name.endswith(".msbt"):
                    continue
                b = bytes(f.data)
                if b[:8] != b"MsgStdBn":
                    continue
                try:
                    m = F.Msbt(b)
                except Exception:
                    continue
                for lab, idx in m.labels.items():
                    if lab.endswith("_Name") or lab.endswith("_Desc"):
                        if 0 <= idx < len(m.strings):
                            table[lab] = m.strings[idx]
        except Exception as e:
            self._errors[lang] = str(e)
        self._data[lang] = table
        return table

    def get(self, label: str, lang: str | None = None) -> str:
        if lang is not None:
            return self._load_lang(lang).get(label, "")
        for l in self.langs:
            v = self._load_lang(l).get(label)
            if v:
                return v
        return ""

    def name_of(self, lang: str, actor: str) -> str:
        return self._load_lang(lang).get(f"{actor}_Name", "")

    def desc_of(self, lang: str, actor: str) -> str:
        return self._load_lang(lang).get(f"{actor}_Desc", "")

    def display_name(self, actor: str) -> str:
        """Prefer the active UI language's name, fallback the other language, fallback actor id."""
        from . import i18n

        order = ("USen", "CNzh") if i18n.get_lang() == "en" else ("CNzh", "USen")
        for l in order:
            if l in self.langs:
                v = self.name_of(l, actor)
                if v:
                    return v
        # items (e.g. Item_Plant_O) use the icon actor name (Item_PlantGet_O) for their message label
        info = self.actorinfo(actor)
        icon = info.get("itemUseIconActorName") if info else ""
        if icon and icon != actor:
            for l in order:
                if l in self.langs:
                    v = self.name_of(l, icon)
                    if v:
                        return v
        return actor
