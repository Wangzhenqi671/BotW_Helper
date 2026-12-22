"""Quest editor core: read/write QuestProduct.sbquestpack (in Pack/TitleBG.pack) and QuestMsg MSBT."""
from __future__ import annotations

import io
import re

import oead

from . import formats as F
from .project import ModProject
from .vfs import ContainerRef

QUESTPACK_PACK = "Pack/TitleBG.pack"
QUESTPACK_MEMBER = "Quest/QuestProduct.sbquestpack"
LANG_BOOT = {"USen": "Pack/Bootup_USen.pack", "CNzh": "Pack/Bootup_CNzh.pack"}
QUEST_TYPES = ["Main", "Sub", "Mini"]
QUEST_TYPE_LABEL = {"Main": "主线 (Main)", "Sub": "支线 (Sub)", "Mini": "迷你挑战 (Mini)"}


class QuestError(Exception):
    pass


class QuestStore:
    def __init__(self, project: ModProject):
        self.project = project
        self.ref = ContainerRef(project, QUESTPACK_PACK).resolve(QUESTPACK_MEMBER)
        raw = self.ref.raw_bytes()
        inner, was = F.unwrap(raw)
        self.be, self.ver = F.byml_header_info(inner)
        self.was_yaz0 = was
        self.align = F.yaz0_alignment(raw) if was else 0
        self.arr = F.byml_parse(inner)
        if not hasattr(self.arr, "__len__"):
            raise QuestError("QuestProduct 不是数组结构")

    def names(self) -> list[str]:
        return [str(q.get("Name", "")) for q in self.arr]

    def save(self):
        inner = F.byml_dump(self.arr, self.be, self.ver)
        if self.was_yaz0:
            inner = F.wrap_yaz0(inner, self.align, 7)
        self.ref.replace_self_bytes(inner)


def _msg_ref(project: ModProject, lang: str) -> ContainerRef:
    boot_rel = LANG_BOOT[lang]
    boot = ContainerRef(project, boot_rel)
    pack = boot._as_container()[0]
    msg_name = next((f.name for f in pack.get_files() if f.name.startswith("Message/")), None)
    if msg_name is None:
        raise QuestError(f"{boot_rel} 中没有 Message 归档")
    return boot.resolve(msg_name)


def quest_msbt_member(name: str) -> str:
    return f"QuestMsg/QL_{name}.msbt"


def load_quest_msbt(project: ModProject, lang: str, name: str) -> F.Msbt | None:
    try:
        ref = _msg_ref(project, lang)
        data = ref.read_member(quest_msbt_member(name))
        return F.Msbt(data)
    except Exception:
        return None


def save_quest_msbt(project: ModProject, lang: str, name: str, msbt: F.Msbt):
    ref = _msg_ref(project, lang)
    ref.write_member(quest_msbt_member(name), msbt.to_bytes())


def _template_msbt(project: ModProject, lang: str) -> F.Msbt:
    ref = _msg_ref(project, lang)
    sarc = ref._as_container()[0]
    for f in sarc.get_files():
        if f.name.startswith("QuestMsg/") and f.name.endswith(".msbt"):
            b = bytes(f.data)
            if b[:8] == b"MsgStdBn":
                return F.Msbt.from_template(b)
    raise QuestError(f"{lang}: 找不到可用的 QuestMsg 模板")


def create_quest(project: ModProject, store: QuestStore, name: str, qtype: str, location: str, orderer: str,
                 name_zh: str, name_en: str, desc_zh: str, desc_en: str,
                 finish_zh: str = "", finish_en: str = "",
                 dep_flag: str = "", dep_flag_type: str = "bool",
                 step_dep_flags: list | None = None) -> list[str]:
    from .mapedit import mk_hash, _f32

    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{2,47}", name):
        raise QuestError("任务 ID 只能包含字母、数字、下划线，以字母开头，长度 3–48")
    if name in store.names():
        raise QuestError(f"任务 ID 已存在: {name}")
    if not (name_zh or name_en):
        raise QuestError("请至少填写一种语言的名称")
    warnings: list[str] = []
    steps = oead.byml.Array()
    step1 = mk_hash({
        "AttentionOff": False,
        "MessageName": "Desc",
        "Name": "Ready",
        "NextFlag": f"{name}_Activated",
        "UpdateStep": True,
    })
    step2 = mk_hash({
        "AttentionOff": False,
        "MessageName": "Finish",
        "Name": "Finish",
        "NextFlag": f"{name}_Finish",
        "UpdateStep": True,
    })
    steps.append(step1)
    steps.append(step2)
    sdf = oead.byml.Array()
    for d in (step_dep_flags or []):
        if not d.get("DependencyFlag") and not d.get("NextFlag"):
            continue
        sdf.append(mk_hash({
            "DependencyFlag": str(d.get("DependencyFlag", "")),
            "DependencyFlagType": str(d.get("DependencyFlagType", "bool") or "bool"),
            "NextFlag": str(d.get("NextFlag", "")),
        }))
    fields = {
        "Location": location or "HopesPlateau",
        "Name": name,
        "NotPostNote": False,
        "Orderer": orderer or "Npc_King_Parasail002",
        "StepDependencyFlags": sdf,
        "Steps": steps,
        "Type": qtype if qtype in QUEST_TYPES else "Sub",
    }
    if dep_flag:
        fields["QuestDependencyFlag"] = dep_flag
        fields["QuestDependencyFlagType"] = dep_flag_type or "bool"
    q = mk_hash(fields)
    store.arr.append(q)
    store.save()
    for lang, nm, desc, fin in (
        ("USen", name_en or name_zh, desc_en, finish_en or f"Completed: {name_en or name}"),
        ("CNzh", name_zh or name_en, desc_zh, finish_zh or f"已完成：{name_zh or name}"),
    ):
        try:
            m = _template_msbt(project, lang)
            m.add_label(f"QL_{name}_Name", nm or name)
            m.add_label(f"QL_{name}_Desc", desc or "")
            m.add_label(f"QL_{name}_Finish", fin)
            save_quest_msbt(project, lang, name, m)
        except Exception as e:
            warnings.append(f"{lang}: {type(e).__name__}: {e}")
    return warnings


# ---------------------------------------------------------------- quest events (EventFlow)
# name, kind, default, label
EVENT_PRESETS = {
    "give_item": ("给予物品 / 武器 / 装备 (IncreasePorchItem)", "Demo_IncreasePorchItem",
                  [("PorchItemName", "str", "Weapon_Sword_001", "对象 Actor 名（如 Weapon_Sword_001 / Armor_042_Head / Item_Ore_B）"),
                   ("Value", "int", 1, "数量")]),
    "give_rupee": ("给予卢比 (IncreaseRupee)", "Demo_IncreaseRupee", [("Value", "int", 100, "卢比数量")]),
    "set_flag": ("设置标志 (FlagON)", "Demo_FlagON", [("FlagName", "str", "MyFlag", "标志名")]),
    "clear_flag": ("清除标志 (FlagOFF)", "Demo_FlagOFF", [("FlagName", "str", "MyFlag", "标志名")]),
    "advance_quest": ("推进任务步骤 (AdvanceQuest)", "Demo_AdvanceQuest",
                      [("QuestName", "str", "", "任务 ID"), ("StepName", "str", "Finish", "步骤名"),
                       ("ForceRunTelop", "bool", True, "强制播放提示")]),
    "recover_life": ("回复玩家生命 (RecoverPlayerLife)", "Demo_RecoverPlayerLife", []),
    "warp": ("传送玩家到坐标 (WarpPlayerToDestination)", "Demo_WarpPlayerToDestination",
             [("DestinationX", "float", 0.0, "X"), ("DestinationY", "float", 0.0, "Y"),
              ("DestinationZ", "float", 0.0, "Z"), ("DirectionY", "float", 0.0, "朝向角度")]),
    "xlink": ("召唤关联敌人/物件 (XLinkEventCreate)", "Demo_XLinkEventCreate",
              [("ELinkKey", "str", "", "ELinkKey（地图关联对象键）"), ("SLinkKey", "str", "", "SLinkKey"),
               ("IsTargetDemoSLinkUser", "bool", False, "IsTargetDemoSLinkUser")]),
}


def _evfl_build_flow_bytes(quest_name: str, events: list[dict]) -> bytes:
    """Build a standalone EventFlow (.bfevfl) with an EventSystemActor action chain + WaitFrames."""
    import io
    try:
        import evfl
        from evfl.actor import Actor, ActorIdentifier
        from evfl.common import StringHolder
        from evfl.container import Container
        from evfl.entry_point import EntryPoint
        from evfl.event import ActionEvent, Event
        from evfl.flowchart import Flowchart
        from evfl.util import make_index, make_rindex
    except Exception as e:
        raise QuestError(f"evfl 库不可用: {e}")

    def holder_of(a, name):
        for h in a.actions:
            if h.v == name:
                return h
        h = StringHolder(name)
        a.actions.append(h)
        return h

    def append_chain(fc, act_events, entry_name):
        a = None
        for act in fc.actors:
            if act.identifier and act.identifier.name == "EventSystemActor":
                a = act
                break
        if a is None:
            a = Actor()
            a.identifier = ActorIdentifier("EventSystemActor")
            a.argument_name = ""
            a.actions = []
            a.queries = []
            a.params = None
            a.concurrent_clips = 0xFFFF
            fc.actors.append(a)

        def wait_evt(nxt):
            ev = Event()
            ev.data = ActionEvent()
            ev.data.actor = make_rindex(a)
            ev.data.actor_action = make_rindex(holder_of(a, "Demo_WaitFrame"))
            c = Container()
            c.data["IsWaitFinish"] = True
            c.data["Frame"] = 1
            ev.data.params = c
            ev.data.nxt = make_index(nxt)
            ev.name = "ModWait%d" % len(fc.events)
            fc.events.append(ev)
            return ev

        first_wait = wait_evt(None)
        prev = first_wait
        entry_ev = None
        for spec in act_events:
            ev = Event()
            ev.data = ActionEvent()
            ev.data.actor = make_rindex(a)
            ev.data.actor_action = make_rindex(holder_of(a, spec["action"]))
            c = Container()
            c.data["IsWaitFinish"] = True
            for k, v in spec.get("params", {}).items():
                c.data[k] = v
            ev.data.params = c
            ev.data.nxt = make_index(None)
            ev.name = "ModAction%d" % len(fc.events)
            fc.events.append(ev)
            # link previous -> this
            if entry_ev is None:
                entry_ev = ev
                first_wait.data.nxt = make_index(ev)
            else:
                prev.data.nxt = make_index(ev)
            prev = ev
        last_wait = wait_evt(None)
        if prev is not None:
            prev.data.nxt = make_index(last_wait)
        ep = EntryPoint(entry_name)
        ep.main_event = make_index(first_wait)
        fc.entry_points.append(ep)

    act_events = []
    for e in events:
        key = e.get("type")
        if key not in EVENT_PRESETS:
            raise QuestError(f"未知事件类型: {key}")
        label, action, specs = EVENT_PRESETS[key]
        params = {}
        for pname, kind, default, _lbl in specs:
            v = e.get("params", {}).get(pname, default)
            if kind == "int":
                try:
                    v = int(v)
                except Exception:
                    v = int(default)
            elif kind == "float":
                try:
                    v = float(v)
                except Exception:
                    v = float(default)
            elif kind == "bool":
                v = bool(v)
            else:
                v = str(v)
            params[pname] = v
        act_events.append({"action": action, "params": params, "label": label})

    flow = evfl.EventFlow()
    flow.name = quest_name
    fc = Flowchart()
    fc.name = quest_name
    append_chain(fc, act_events, "ModEvent")
    flow.flowchart = fc
    buf = io.BytesIO()
    flow.write(buf)
    return buf.getvalue()


def _new_sarc_bytes(files: dict[str, bytes]) -> bytes:
    w = oead.SarcWriter()
    w.set_endianness(oead.Endianness.Little)
    w.set_min_alignment(4)
    for name, data in files.items():
        w.files[name] = data
    _, out = w.write()
    return bytes(out)


def write_mod_event_pack(project: ModProject, quest_name: str, events: list[dict], also_existing: bool = False) -> dict:
    """Write quest events as an EventFlow pack Event/ModTask_<quest>.sbeventpack (and optionally append to existing pack)."""
    result = {"paths": [], "warnings": [], "readback": ""}
    flow_bytes = _evfl_build_flow_bytes(quest_name, events)
    fname = f"ModTask_{quest_name}.bfevfl"
    sarc = _new_sarc_bytes({f"EventFlow/{fname}": flow_bytes})
    rel = f"Event/ModTask_{quest_name}.sbeventpack"
    project.set_romfs(rel, F.wrap_yaz0(sarc, 0, 7))
    result["paths"].append(rel)
    # readback verification
    try:
        import evfl

        f2 = evfl.EventFlow()
        f2.read(flow_bytes)
        result["readback"] = f"回读校验: 事件 {len(f2.flowchart.events)} 个，入口点 {[e.name for e in f2.flowchart.entry_points]}"
    except Exception as e:
        result["warnings"].append(f"事件流回读失败: {e}")

    if also_existing:
        existing_rel = f"Event/{quest_name}.sbeventpack"
        try:
            if project.romfs_dir and (project.romfs_dir / existing_rel).is_file() or project.is_overlay(existing_rel):
                import evfl
                from evfl.actor import Actor, ActorIdentifier
                from evfl.common import StringHolder
                from evfl.container import Container
                from evfl.entry_point import EntryPoint
                from evfl.event import ActionEvent, Event
                from evfl.util import make_index, make_rindex

                raw = project.read_romfs(existing_rel)
                inner, was = F.unwrap(raw)
                sarc2 = oead.Sarc(bytes(inner))
                target = None
                for f in sarc2.get_files():
                    if f.name.endswith(".bfevfl"):
                        target = f.name
                        break
                if target is None:
                    result["warnings"].append(f"{existing_rel} 中没有 .bfevfl 文件")
                else:
                    flow = evfl.EventFlow()
                    flow.read(bytes(sarc2.get_file(target).data))
                    fc = flow.flowchart
                    a = None
                    for act in fc.actors:
                        if act.identifier and act.identifier.name == "EventSystemActor":
                            a = act
                            break
                    if a is None:
                        a = Actor()
                        a.identifier = ActorIdentifier("EventSystemActor")
                        a.argument_name = ""
                        a.actions = []
                        a.queries = []
                        a.params = None
                        a.concurrent_clips = 0xFFFF
                        fc.actors.append(a)

                    def holder_of(act_, nm):
                        for h in act_.actions:
                            if h.v == nm:
                                return h
                        h = StringHolder(nm)
                        act_.actions.append(h)
                        return h

                    # build events chain
                    evs = []
                    for e in events:
                        key = e.get("type")
                        if key not in EVENT_PRESETS:
                            continue
                        _label, action, specs = EVENT_PRESETS[key]
                        ev = Event()
                        ev.data = ActionEvent()
                        ev.data.actor = make_rindex(a)
                        ev.data.actor_action = make_rindex(holder_of(a, action))
                        c = Container()
                        c.data["IsWaitFinish"] = True
                        for pname, kind, default, _lbl in specs:
                            v = e.get("params", {}).get(pname, default)
                            if kind == "int":
                                v = int(v)
                            elif kind == "float":
                                v = float(v)
                            elif kind == "bool":
                                v = bool(v)
                            else:
                                v = str(v)
                            c.data[pname] = v
                        ev.data.params = c
                        ev.name = "ModAction%d" % (len(fc.events) + len(evs))
                        fc.events.append(ev)
                        evs.append(ev)
                    w1 = Event()
                    w1.data = ActionEvent()
                    w1.data.actor = make_rindex(a)
                    w1.data.actor_action = make_rindex(holder_of(a, "Demo_WaitFrame"))
                    c = Container()
                    c.data["IsWaitFinish"] = True
                    c.data["Frame"] = 1
                    w1.data.params = c
                    w1.name = "ModWait%d" % len(fc.events)
                    fc.events.append(w1)
                    w2 = Event()
                    w2.data = ActionEvent()
                    w2.data.actor = make_rindex(a)
                    w2.data.actor_action = make_rindex(holder_of(a, "Demo_WaitFrame"))
                    c = Container()
                    c.data["IsWaitFinish"] = True
                    c.data["Frame"] = 1
                    w2.data.params = c
                    w2.name = "ModWait%d" % len(fc.events)
                    fc.events.append(w2)
                    w1.data.nxt = make_index(w2)
                    for i in range(len(evs) - 1):
                        evs[i].data.nxt = make_index(evs[i + 1])
                    if evs:
                        w1.data.nxt = make_index(evs[0])
                        evs[-1].data.nxt = make_index(w2)
                    ep = EntryPoint(f"ModEvent_{quest_name}")
                    ep.main_event = make_index(w1)
                    fc.entry_points.append(ep)
                    buf = io.BytesIO()
                    flow.write(buf)
                    new_sarc = F.sarc_rebuild_with(sarc2, {target: buf.getvalue()}, was, F.yaz0_alignment(raw) if was else 0)
                    project.set_romfs(existing_rel, new_sarc)
                    result["paths"].append(existing_rel + f" (新增入口点 ModEvent_{quest_name})")
            else:
                result["warnings"].append(f"未找到同名事件包 {existing_rel}，已仅写入 ModTask 事件包")
        except Exception as e:
            result["warnings"].append(f"写入同名事件包失败: {type(e).__name__}: {e}")
    return result


def read_event_pack_summary(project: ModProject, pack_name: str) -> str:
    """Read-only summary of Event/<pack_name>.sbeventpack event flows using evfl."""
    try:
        import evfl
        import io
    except Exception as e:
        return f"evfl 库不可用: {e}"
    lines: list[str] = []
    try:
        ref = ContainerRef(project, f"Event/{pack_name}.sbeventpack")
        sarc = ref._as_container()[0]
        for f in sarc.get_files():
            if not f.name.endswith(".bfevfl"):
                continue
            data = bytes(f.data)
            try:
                flow = evfl.EventFlow()
                flow.read(data)
                fc = flow.flowchart
                lines.append(f"── {f.name}  (flow: {flow.name or '?'} / {fc.name or '?'})")
                eps = list(fc.entry_points)
                lines.append(f"   入口点 ({len(eps)}): " + ", ".join((getattr(e, 'name', '') or '?') for e in eps[:16]) + (" ..." if len(eps) > 16 else ""))
                evs = list(fc.events)
                names = [getattr(e, 'name', '') for e in evs]
                lines.append(f"   事件 ({len(evs)}): " + ", ".join(names[:12]) + (" ..." if len(names) > 12 else ""))
                acts = sum(1 for e in evs if isinstance(e.data, evfl.ActionEvent))
                forks = sum(1 for e in evs if isinstance(e.data, evfl.ForkEvent))
                joins = sum(1 for e in evs if isinstance(e.data, evfl.JoinEvent))
                switches = sum(1 for e in evs if isinstance(e.data, (evfl.SwitchEvent, evfl.SubFlowSwitchEvent)))
                lines.append(f"   类型统计: Action={acts}, Fork={forks}, Join={joins}, Switch={switches}")
            except Exception as e:
                lines.append(f"── {f.name}: 解析失败 ({type(e).__name__}: {e})")
    except Exception as e:
        return f"读取事件包失败: {e}"
    return "\n".join(lines) if lines else "该事件包中没有 .bfevfl 事件流程文件"


def list_event_packs(project: ModProject) -> list[str]:
    names: list[str] = []
    if project.romfs_dir:
        ed = project.romfs_dir / "Event"
        if ed.is_dir():
            for p in ed.iterdir():
                if p.is_file() and p.name.endswith(".sbeventpack"):
                    names.append(p.name[: -len(".sbeventpack")])
    return sorted(names)
