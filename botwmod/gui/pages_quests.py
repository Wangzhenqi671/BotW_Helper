"""Quest (任务/事件流程) editor page."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, QComboBox, QTableWidget,
    QTableWidgetItem, QAbstractItemView, QHeaderView, QCheckBox, QMessageBox, QApplication,
    QSplitter, QFormLayout, QGroupBox, QPlainTextEdit, QDialog, QDialogButtonBox, QFileDialog,
    QScrollArea, QDoubleSpinBox, QSpinBox, QListWidget, QTextEdit, QFrame,
)

import oead

from .. import quests as QS
from ..quests import QuestStore, QuestError
from .dialogs import MsbtDialog


class EventEditDialog(QDialog):
    """Add/edit one quest event action (preset + params)."""

    def __init__(self, parent, preset: dict | None = None, existing: dict | None = None):
        super().__init__(parent)
        self.setWindowTitle("任务事件编辑")
        self.resize(560, 360)
        self._editors: dict[str, tuple[str, QWidget]] = {}
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("<b>选择事件类型并填写参数</b>"))
        hint = QLabel("事件将生成 BotW EventFlow (.bfevfl) 动作链（EventSystemActor 动作），写入任务事件包；需要由游戏事件触发系统调用才会执行（详见说明）。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        form = QFormLayout()
        self.cmb_type = QComboBox()
        for key, (label, action, specs) in QS.EVENT_PRESETS.items():
            self.cmb_type.addItem(f"{label}  [{action}]", key)
        form.addRow("事件类型:", self.cmb_type)
        lay.addLayout(form)
        self.params_box = QGroupBox("参数")
        self.params_form = QFormLayout(self.params_box)
        lay.addWidget(self.params_box)
        lay.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("确定")
        bb.button(QDialogButtonBox.Cancel).setText("取消")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.cmb_type.currentIndexChanged.connect(self._rebuild_params)
        self._existing = existing or {}
        if preset and preset.get("type") in QS.EVENT_PRESETS:
            idx = self.cmb_type.findData(preset["type"])
            if idx >= 0:
                self.cmb_type.setCurrentIndex(idx)
        self._rebuild_params()

    def _rebuild_params(self):
        while self.params_form.rowCount():
            self.params_form.removeRow(0)
        self._editors.clear()
        key = self.cmb_type.currentData()
        label, action, specs = QS.EVENT_PRESETS[key]
        vals = self._existing.get("params", {}) if self._existing.get("type") == key else {}
        for pname, kind, default, plabel in specs:
            val = vals.get(pname, default)
            if kind == "bool":
                ed = QCheckBox()
                ed.setChecked(bool(val))
            elif kind == "int":
                ed = QSpinBox()
                ed.setRange(-99999999, 99999999)
                ed.setValue(int(val))
            elif kind == "float":
                ed = QDoubleSpinBox()
                ed.setDecimals(3)
                ed.setRange(-100000, 100000)
                ed.setValue(float(val))
            else:
                ed = QLineEdit(str(val))
            self._editors[pname] = (kind, ed)
            self.params_form.addRow(plabel or pname, ed)
        if not specs:
            self.params_form.addRow(QLabel("（此事件无需参数）"))

    def result_event(self) -> dict:
        key = self.cmb_type.currentData()
        params = {}
        for pname, (kind, ed) in self._editors.items():
            if kind == "bool":
                params[pname] = bool(ed.isChecked())
            elif kind == "int":
                params[pname] = int(ed.value())
            elif kind == "float":
                params[pname] = float(ed.value())
            else:
                params[pname] = ed.text().strip()
        return {"type": key, "params": params}


def _event_summary(evt: dict) -> str:
    key = evt.get("type", "")
    label = QS.EVENT_PRESETS.get(key, (key, "", []))[0]
    ps = evt.get("params", {})
    parts = []
    for pname, _kind, _default, _lbl in QS.EVENT_PRESETS.get(key, ("", "", []))[2]:
        parts.append(f"{pname}={ps.get(pname, '')}")
    return label + ("：" + ", ".join(parts) if parts else "")


class NewQuestDialog(QDialog):
    def __init__(self, parent, quest_names: list[str] | None = None):
        super().__init__(parent)
        self.setWindowTitle("新增任务（高级编写）")
        self.resize(580, 560)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("<b>向 QuestProduct 添加新任务</b>"))
        hint = QLabel("会写入：任务定义（QuestProduct.sbquestpack，位于 Pack/TitleBG.pack）、中英文任务文本（QuestMsg/QL_<ID>.msbt，加入 Bootup_CNzh/USen.pack）。\n默认流程步骤：Ready（激活标志 <ID>_Activated） → Finish（完成标志 <ID>_Finish）。前置条件/事件可在创建后继续编辑。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        form = QFormLayout()
        self.ed_id = QLineEdit()
        self.ed_id.setPlaceholderText("例如 MyFirstQuest（字母/数字/下划线）")
        form.addRow("任务 ID:", self.ed_id)
        self.cmb_type = QComboBox()
        for t in QS.QUEST_TYPES:
            self.cmb_type.addItem(QS.QUEST_TYPE_LABEL[t], t)
        self.cmb_type.setCurrentIndex(1)
        form.addRow("类型:", self.cmb_type)
        self.ed_loc = QLineEdit("HopesPlateau")
        form.addRow("Location:", self.ed_loc)
        self.ed_orderer = QLineEdit("Npc_King_Parasail002")
        form.addRow("Orderer:", self.ed_orderer)
        self.ed_zh = QLineEdit()
        form.addRow("中文名称:", self.ed_zh)
        self.ed_en = QLineEdit()
        form.addRow("英文名称:", self.ed_en)
        self.ed_dzh = QLineEdit()
        form.addRow("中文描述:", self.ed_dzh)
        self.ed_den = QLineEdit()
        form.addRow("英文描述:", self.ed_den)
        self.ed_fzh = QLineEdit()
        form.addRow("中文完成文本:", self.ed_fzh)
        self.ed_fen = QLineEdit()
        form.addRow("英文完成文本:", self.ed_fen)
        self.cmb_prereq = QComboBox()
        self.cmb_prereq.addItem("（无前置任务）", "")
        for n in (quest_names or []):
            self.cmb_prereq.addItem(n, n)
        self.cmb_prereq.currentIndexChanged.connect(self._on_prereq)
        form.addRow("前置任务（自动生成标志）:", self.cmb_prereq)
        self.ed_depflag = QLineEdit()
        self.ed_depflag.setPlaceholderText("前置标志（如 FirstTower_Finish），可留空")
        form.addRow("QuestDependencyFlag:", self.ed_depflag)
        self.cmb_deptype = QComboBox()
        self.cmb_deptype.addItems(["bool", "s32", "f32"])
        form.addRow("DependencyFlagType:", self.cmb_deptype)
        lay.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("创建")
        bb.button(QDialogButtonBox.Cancel).setText("取消")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _on_prereq(self):
        n = self.cmb_prereq.currentData()
        if n:
            self.ed_depflag.setText(f"{n}_Finish")
            self.cmb_deptype.setCurrentText("bool")

    def _ok(self):
        if not self.ed_id.text().strip():
            QMessageBox.warning(self, "提示", "请填写任务 ID")
            return
        if not self.ed_zh.text().strip() and not self.ed_en.text().strip():
            QMessageBox.warning(self, "提示", "请至少填写一个语言的名称")
            return
        self.accept()

    def values(self) -> dict:
        return {
            "name": self.ed_id.text().strip(),
            "qtype": self.cmb_type.currentData(),
            "location": self.ed_loc.text().strip(),
            "orderer": self.ed_orderer.text().strip(),
            "name_zh": self.ed_zh.text().strip(),
            "name_en": self.ed_en.text().strip(),
            "desc_zh": self.ed_dzh.text().strip(),
            "desc_en": self.ed_den.text().strip(),
            "finish_zh": self.ed_fzh.text().strip(),
            "finish_en": self.ed_fen.text().strip(),
            "dep_flag": self.ed_depflag.text().strip(),
            "dep_flag_type": self.cmb_deptype.currentText().strip() or "bool",
        }


class QuestsPage(QWidget):
    def __init__(self, win):
        super().__init__(win)
        self.setObjectName("Page")
        self.win = win
        self.store: QuestStore | None = None
        self._store_proj = None
        self._quests: list = []
        self._filtered_idx: list[int] = []
        self._cur_idx: int | None = None
        self._msbt_cache: dict[tuple[str, str], object] = {}
        self._events: list[dict] = []
        self._build_ui()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 16, 24, 16)
        lay.setSpacing(8)
        top = QHBoxLayout()
        btn_back = QPushButton("主页")
        btn_back.setObjectName("tileBack")
        btn_back.clicked.connect(lambda: self.win.show_page("home"))
        top.addWidget(btn_back)
        top.addSpacing(10)
        title = QLabel("任务编辑器（任务文本 / 流程步骤 / 事件流程）")
        title.setObjectName("PageTitle")
        top.addWidget(title, 1)
        self.lbl_count = QLabel("")
        self.lbl_count.setObjectName("Hint")
        top.addWidget(self.lbl_count)
        top.addSpacing(8)
        self.btn_add_q = QPushButton("新增任务...")
        self.btn_add_q.clicked.connect(self._add_quest)
        top.addWidget(self.btn_add_q)
        lay.addLayout(top)
        hint = QLabel("实时读取游戏当前工程中的任务定义 QuestProduct.sbquestpack（Pack/TitleBG.pack）与任务文本 QuestMsg（Bootup_CNzh / Bootup_USen.pack）。可编辑任务字段与步骤流程、编辑中英文文本、或新增任务；也可只读查看关联的事件流程 .bfevfl 结构。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        frow = QHBoxLayout()
        self.cmb_type = QComboBox()
        self.cmb_type.addItem("全部类型", "")
        for t in QS.QUEST_TYPES:
            self.cmb_type.addItem(QS.QUEST_TYPE_LABEL[t], t)
        self.cmb_type.currentIndexChanged.connect(self._apply_filter)
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("搜索任务名（中文 / 英文 / ID）...")
        self.ed_search.textChanged.connect(self._apply_filter)
        frow.addWidget(QLabel("类型:"))
        frow.addWidget(self.cmb_type)
        frow.addWidget(self.ed_search, 1)
        lay.addLayout(frow)

        split = QSplitter(Qt.Horizontal)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["名称", "类型", "Location", "ID"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._on_select)
        split.addWidget(self.table)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(6, 0, 0, 0)
        self.lbl_title = QLabel("未选择任务")
        self.lbl_title.setObjectName("CardTitle")
        self.lbl_title.setWordWrap(True)
        rl.addWidget(self.lbl_title)
        self.lbl_sub = QLabel("")
        self.lbl_sub.setObjectName("Hint")
        self.lbl_sub.setWordWrap(True)
        rl.addWidget(self.lbl_sub)

        box = QGroupBox("任务定义（修改后点下方“应用修改”）")
        form = QFormLayout(box)
        self.cmb_qtype = QComboBox()
        for t in QS.QUEST_TYPES:
            self.cmb_qtype.addItem(t, t)
        self.ed_loc = QLineEdit()
        self.ed_orderer = QLineEdit()
        self.chk_post = QCheckBox("NotPostNote")
        form.addRow("Type:", self.cmb_qtype)
        form.addRow("Location:", self.ed_loc)
        form.addRow("Orderer:", self.ed_orderer)
        form.addRow("", self.chk_post)
        self.cmb_prereq = QComboBox()
        self.cmb_prereq.currentIndexChanged.connect(self._on_prereq_pick)
        form.addRow("前置任务(自动填标志):", self.cmb_prereq)
        self.ed_depflag = QLineEdit()
        self.ed_depflag.setPlaceholderText("QuestDependencyFlag，如 FirstTower_Finish（可留空=无前置）")
        form.addRow("前置标志 Flag:", self.ed_depflag)
        self.cmb_deptype = QComboBox()
        self.cmb_deptype.setEditable(True)
        self.cmb_deptype.addItems(["bool", "s32", "f32"])
        form.addRow("Flag 类型:", self.cmb_deptype)
        rl.addWidget(box)

        trow = QHBoxLayout()
        self.btn_txt_zh = QPushButton("编辑任务文本 (中文)...")
        self.btn_txt_zh.clicked.connect(lambda: self._edit_text("CNzh"))
        self.btn_txt_en = QPushButton("编辑任务文本 (English)...")
        self.btn_txt_en.setObjectName("secondary")
        self.btn_txt_en.clicked.connect(lambda: self._edit_text("USen"))
        trow.addWidget(self.btn_txt_zh)
        trow.addWidget(self.btn_txt_en)
        rl.addLayout(trow)

        slbl = QLabel("流程步骤 (Steps)")
        slbl.setObjectName("CardTitle")
        rl.addWidget(slbl)
        self.steps = QTableWidget(0, 4)
        self.steps.setHorizontalHeaderLabels(["步骤名", "MessageName", "NextFlag", "UpdateStep"])
        self.steps.setAlternatingRowColors(True)
        self.steps.verticalHeader().setVisible(False)
        self.steps.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.steps.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.steps.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.steps.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.steps.setMinimumHeight(120)
        rl.addWidget(self.steps, 1)
        srow = QHBoxLayout()
        btn_add_step = QPushButton("添加步骤")
        btn_add_step.setObjectName("secondary")
        btn_add_step.clicked.connect(self._add_step)
        btn_del_step = QPushButton("删除所选步骤")
        btn_del_step.setObjectName("secondary")
        btn_del_step.clicked.connect(self._del_step)
        srow.addWidget(btn_add_step)
        srow.addWidget(btn_del_step)
        self.btn_apply = QPushButton("应用修改")
        self.btn_apply.clicked.connect(self._apply)
        srow.addWidget(self.btn_apply)
        rl.addLayout(srow)
        self.lbl_dep = QLabel("")
        self.lbl_dep.setObjectName("Hint")
        self.lbl_dep.setWordWrap(True)

        dlbl = QLabel("步骤依赖标志 StepDependencyFlags")
        dlbl.setObjectName("CardTitle")
        rl.addWidget(dlbl)
        self.dep_table = QTableWidget(0, 3)
        self.dep_table.setHorizontalHeaderLabels(["DependencyFlag", "DependencyFlagType", "NextFlag"])
        self.dep_table.setAlternatingRowColors(True)
        self.dep_table.verticalHeader().setVisible(False)
        self.dep_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.dep_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.dep_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.dep_table.setFixedHeight(96)
        rl.addWidget(self.dep_table)
        drow = QHBoxLayout()
        btn_dep_add = QPushButton("添加依赖标志")
        btn_dep_add.setObjectName("secondary")
        btn_dep_add.clicked.connect(self._add_dep_row_empty)
        btn_dep_del = QPushButton("删除所选依赖")
        btn_dep_del.setObjectName("secondary")
        btn_dep_del.clicked.connect(self._del_dep_row)
        drow.addWidget(btn_dep_add)
        drow.addWidget(btn_dep_del)
        rl.addLayout(drow)

        elbl = QLabel("关联事件流程（只读，.bfevfl 事件流程解析）")
        elbl.setObjectName("CardTitle")
        rl.addWidget(elbl)
        erow = QHBoxLayout()
        self.cmb_ev = QComboBox()
        erow.addWidget(self.cmb_ev, 1)
        btn_ev = QPushButton("读取流程")
        btn_ev.setObjectName("secondary")
        btn_ev.clicked.connect(self._read_event)
        erow.addWidget(btn_ev)
        rl.addLayout(erow)
        self.ev_out = QPlainTextEdit()
        self.ev_out.setReadOnly(True)
        self.ev_out.setFixedHeight(110)
        self.ev_out.setStyleSheet("font-family: Consolas, monospace;")
        rl.addWidget(self.ev_out)

        glbl = QLabel("任务事件（高级编写：给予物品/武器/装备、卢比、标志、推进任务、传送、召唤关联敌人等）")
        glbl.setObjectName("CardTitle")
        glbl.setWordWrap(True)
        rl.addWidget(glbl)
        self.ev_table = QTableWidget(0, 2)
        self.ev_table.setHorizontalHeaderLabels(["事件类型", "参数"])
        self.ev_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.ev_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.ev_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.ev_table.setAlternatingRowColors(True)
        self.ev_table.verticalHeader().setVisible(False)
        self.ev_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.ev_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.ev_table.setFixedHeight(96)
        rl.addWidget(self.ev_table)
        erow2 = QHBoxLayout()
        btn_ev_add = QPushButton("添加事件...")
        btn_ev_add.clicked.connect(self._ev_add)
        btn_ev_edit = QPushButton("编辑所选...")
        btn_ev_edit.setObjectName("secondary")
        btn_ev_edit.clicked.connect(self._ev_edit)
        btn_ev_del = QPushButton("删除事件")
        btn_ev_del.setObjectName("danger")
        btn_ev_del.clicked.connect(self._ev_del)
        erow2.addWidget(btn_ev_add)
        erow2.addWidget(btn_ev_edit)
        erow2.addWidget(btn_ev_del)
        rl.addLayout(erow2)
        self.chk_also_existing = QCheckBox("同时写入同名事件包 Event/<任务ID>.sbeventpack（新增入口点 ModEvent_<任务ID>；谨慎：会修改该事件包）")
        self.chk_also_existing.setChecked(False)
        rl.addWidget(self.chk_also_existing)
        self.btn_gen_ev = QPushButton("生成/更新任务事件流程")
        self.btn_gen_ev.clicked.connect(self._gen_events)
        rl.addWidget(self.btn_gen_ev)
        evhint = QLabel("事件将生成为 BotW EventFlow 动作链，写入 Event/ModTask_<任务ID>.sbeventpack（可勾选追加进同名事件包）。结构经 evfl 回读校验；在游戏内被执行仍需事件触发（如由任务/其他事件 Demo_CallDemo 调用入口点 ModEvent）——未在真机验证。")
        evhint.setObjectName("Hint")
        evhint.setWordWrap(True)
        rl.addWidget(evhint)

        rl.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(right)
        split.addWidget(scroll)
        split.setSizes([420, 680])
        lay.addWidget(split, 1)
        self._set_enabled(False)

    # ------------------------------------------------------------ load
    def on_show(self):
        self._ensure_store()

    def refresh(self):
        self._ensure_store()

    def _ensure_store(self, force=False):
        proj = self.win.project
        if proj is None or not proj.romfs_dir:
            return
        if force or self.store is None or self._store_proj is not proj:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                self.store = QuestStore(proj)
            except Exception as e:
                QApplication.restoreOverrideCursor()
                QMessageBox.critical(self, "读取失败", f"无法读取任务数据（Pack/TitleBG.pack → {QS.QUESTPACK_MEMBER}）:\n{e}")
                return
            QApplication.restoreOverrideCursor()
            self._store_proj = proj
            self._msbt_cache.clear()
            self._quests = list(self.store.arr)
            self.lbl_count.setText(f"共 {len(self._quests)} 个任务")
            self._fill_prereq_combo()
            self._apply_filter()

    def _fill_prereq_combo(self):
        cur = self.cmb_prereq.currentData()
        self.cmb_prereq.blockSignals(True)
        self.cmb_prereq.clear()
        self.cmb_prereq.addItem("（无前置任务）", "")
        names = []
        try:
            names = [str(q.get("Name", "")) for q in self._quests]
        except Exception:
            pass
        for n in names:
            self.cmb_prereq.addItem(n, n)
        if cur is not None:
            idx = self.cmb_prereq.findData(cur)
            if idx >= 0:
                self.cmb_prereq.setCurrentIndex(idx)
        self.cmb_prereq.blockSignals(False)

    def _on_prereq_pick(self):
        n = self.cmb_prereq.currentData()
        if n:
            self.ed_depflag.setText(f"{n}_Finish")
            self.cmb_deptype.setCurrentText("bool")

    def _add_dep_row(self, flag: str, ftype: str, nxt: str):
        i = self.dep_table.rowCount()
        self.dep_table.insertRow(i)
        for c, v in enumerate([flag, ftype or "bool", nxt]):
            self.dep_table.setItem(i, c, QTableWidgetItem(v))

    def _add_dep_row_empty(self):
        self._add_dep_row("FlagName", "bool", "")

    def _del_dep_row(self):
        row = self.dep_table.currentRow()
        if row >= 0:
            self.dep_table.removeRow(row)

    def _ev_refresh(self):
        self.ev_table.setRowCount(0)
        for ev in self._events:
            i = self.ev_table.rowCount()
            self.ev_table.insertRow(i)
            key = ev.get("type", "")
            label = QS.EVENT_PRESETS.get(key, (key,))[0]
            self.ev_table.setItem(i, 0, QTableWidgetItem(label))
            self.ev_table.setItem(i, 1, QTableWidgetItem(_event_summary(ev).split("：", 1)[-1] if "：" in _event_summary(ev) else ""))

    def _ev_persist(self):
        if self._cur_idx is None or self.store is None:
            return
        name = str(self._quests[self._cur_idx].get("Name", ""))
        if self._events:
            self.win.project.extra.setdefault("quest_events", {})[name] = [dict(e) for e in self._events]
        else:
            try:
                self.win.project.extra.get("quest_events", {}).pop(name, None)
            except Exception:
                pass

    def _ev_add(self):
        if self._cur_idx is None:
            return
        dlg = EventEditDialog(self)
        if not dlg.exec():
            return
        self._events.append(dlg.result_event())
        self._ev_persist()
        self._ev_refresh()

    def _ev_edit(self):
        row = self.ev_table.currentRow()
        if row < 0 or row >= len(self._events):
            return
        dlg = EventEditDialog(self, preset=self._events[row], existing=self._events[row])
        if not dlg.exec():
            return
        self._events[row] = dlg.result_event()
        self._ev_persist()
        self._ev_refresh()

    def _ev_del(self):
        row = self.ev_table.currentRow()
        if row < 0 or row >= len(self._events):
            return
        self._events.pop(row)
        self._ev_persist()
        self._ev_refresh()

    def _gen_events(self):
        if self._cur_idx is None or self.store is None:
            return
        if not self._events:
            QMessageBox.information(self, "提示", "请先添加至少一个任务事件。")
            return
        name = str(self._quests[self._cur_idx].get("Name", ""))
        try:
            res = QS.write_mod_event_pack(self.win.project, name, self._events, also_existing=self.chk_also_existing.isChecked())
        except Exception as e:
            QMessageBox.critical(self, "生成失败", f"{type(e).__name__}: {e}")
            return
        self.win.notify_changed()
        msg = "任务事件流程已写入工程覆盖层：\n" + "\n".join("  " + p for p in res["paths"])
        if res.get("readback"):
            msg += "\n" + res["readback"]
        if res.get("warnings"):
            msg += "\n\n警告:\n" + "\n".join(res["warnings"])
        msg += "\n\n说明：事件流程文件结构有效；游戏内执行需要事件触发（由任务/事件调用入口点 ModEvent），未在真机验证。"
        QMessageBox.information(self, "已生成", msg)

    def _quest_texts(self, name: str) -> dict:
        res = {"zh": None, "en": None}
        for key, lang in (("zh", "CNzh"), ("en", "USen")):
            ck = (lang, name)
            if ck not in self._msbt_cache:
                self._msbt_cache[ck] = QS.load_quest_msbt(self.win.project, lang, name)
            res[key] = self._msbt_cache[ck]
        return res

    def _display(self, q) -> str:
        from .. import i18n

        name = str(q.get("Name", ""))
        texts = self._quest_texts(name)
        zh = _label(texts["zh"], f"QL_{name}_Name")
        en = _label(texts["en"], f"QL_{name}_Name")
        if zh and en and zh != en:
            return f"{en}  ·  {zh}" if i18n.get_lang() == "en" else f"{zh}  ·  {en}"
        return (en or zh or name) if i18n.get_lang() == "en" else (zh or en or name)

    def _apply_filter(self):
        if self.store is None:
            return
        typ = self.cmb_type.currentData() or ""
        q = self.ed_search.text().strip().lower()
        self._filtered_idx = []
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for idx, quest in enumerate(self._quests):
            qtype = str(quest.get("Type", ""))
            if typ and qtype != typ:
                continue
            name = str(quest.get("Name", ""))
            disp = self._display(quest)
            if q and q not in name.lower() and q not in disp.lower():
                continue
            self._filtered_idx.append(idx)
            i = self.table.rowCount()
            self.table.insertRow(i)
            vals = [disp, qtype, str(quest.get("Location", "")), name]
            for c, v in enumerate(vals):
                self.table.setItem(i, c, QTableWidgetItem(v))
        self.table.blockSignals(False)
        if self._cur_idx is not None and self._cur_idx in self._filtered_idx:
            self.table.selectRow(self._filtered_idx.index(self._cur_idx))
        elif self._filtered_idx:
            self.table.selectRow(0)
        else:
            self._cur_idx = None
            self._load_quest(None)

    def _on_select(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self._filtered_idx):
            self._cur_idx = None
            self._load_quest(None)
            return
        self._cur_idx = self._filtered_idx[row]
        self._load_quest(self._quests[self._cur_idx])

    # ------------------------------------------------------------ editor
    def _set_enabled(self, en: bool):
        for w in (self.cmb_qtype, self.ed_loc, self.ed_orderer, self.chk_post, self.btn_txt_zh, self.btn_txt_en,
                  self.steps, self.btn_apply, self.cmb_prereq, self.ed_depflag, self.cmb_deptype,
                  self.dep_table, self.ev_table):
            w.setEnabled(en)
        if not en:
            self.lbl_title.setText("未选择任务")
            self.lbl_sub.setText("")
            self.lbl_dep.setText("")

    def _load_quest(self, q):
        self.steps.setRowCount(0)
        self.dep_table.setRowCount(0)
        self.ev_table.setRowCount(0)
        self._events = []
        self.ev_out.setPlainText("")
        if q is None:
            self._set_enabled(False)
            return
        self._set_enabled(True)
        name = str(q.get("Name", ""))
        texts = self._quest_texts(name)
        zh = _label(texts["zh"], f"QL_{name}_Name")
        en = _label(texts["en"], f"QL_{name}_Name")
        from .. import i18n as _i18n

        if _i18n.get_lang() == "en":
            self.lbl_title.setText((en or zh or name) + (f"  ·  {zh}" if zh and en and zh != en else ""))
        else:
            self.lbl_title.setText((zh or en or name) + (f"  ·  {en}" if zh and en and zh != en else ""))
        dzh = _label(texts["zh"], f"QL_{name}_Desc")
        den = _label(texts["en"], f"QL_{name}_Desc")
        self.lbl_sub.setText(f"ID: {name}\n中文描述: {dzh[:80]}\nEnglish: {den[:90]}")
        qtype = str(q.get("Type", "Sub"))
        idx = self.cmb_qtype.findData(qtype)
        if idx >= 0:
            self.cmb_qtype.setCurrentIndex(idx)
        self.ed_loc.setText(str(q.get("Location", "")))
        self.ed_orderer.setText(str(q.get("Orderer", "")))
        self.chk_post.setChecked(bool(q.get("NotPostNote", False)))
        dep_flag = str(q.get("QuestDependencyFlag", "") or "")
        self.ed_depflag.setText(dep_flag)
        dep_type = str(q.get("QuestDependencyFlagType", "bool") or "bool")
        self.cmb_deptype.setCurrentText(dep_type)
        self.cmb_prereq.blockSignals(True)
        self.cmb_prereq.setCurrentIndex(0)
        if dep_flag:
            for qi in range(self.cmb_prereq.count()):
                qn = self.cmb_prereq.itemData(qi)
                if qn and dep_flag in (f"{qn}_Finish", f"{qn}_Activated"):
                    self.cmb_prereq.setCurrentIndex(qi)
                    break
        self.cmb_prereq.blockSignals(False)
        steps = q.get("Steps")
        if steps is not None:
            for st in steps:
                self._add_step_row(st, str(st.get("Name", "")), str(st.get("MessageName", "")),
                                   str(st.get("NextFlag", "")), bool(st.get("UpdateStep", False)))
        deps = q.get("StepDependencyFlags")
        if deps:
            for d in deps:
                self._add_dep_row(str(d.get("DependencyFlag", "")), str(d.get("DependencyFlagType", "bool")), str(d.get("NextFlag", "")))
        self._events = [dict(e) for e in self.win.project.extra.get("quest_events", {}).get(name, [])]
        self._ev_refresh()
        self._fill_event_candidates(name)

    def _add_step_row(self, step_hash, name: str, msg: str, nxt: str, upd: bool):
        i = self.steps.rowCount()
        self.steps.insertRow(i)
        it0 = QTableWidgetItem(name)
        if step_hash is not None:
            it0.setData(Qt.UserRole, step_hash)
        it1 = QTableWidgetItem(msg)
        it2 = QTableWidgetItem(nxt)
        it3 = QTableWidgetItem("")
        it3.setFlags(it3.flags() | Qt.ItemIsUserCheckable)
        it3.setCheckState(Qt.Checked if upd else Qt.Unchecked)
        for c, it in enumerate((it0, it1, it2, it3)):
            self.steps.setItem(i, c, it)

    def _add_step(self):
        self._add_step_row(None, "Step", "Desc", "", True)

    def _del_step(self):
        row = self.steps.currentRow()
        if row >= 0:
            self.steps.removeRow(row)

    def _apply(self):
        if self.store is None or self._cur_idx is None:
            return
        q = self._quests[self._cur_idx]
        try:
            q["Type"] = self.cmb_qtype.currentData() or "Sub"
            q["Location"] = self.ed_loc.text().strip()
            q["Orderer"] = self.ed_orderer.text().strip()
            q["NotPostNote"] = bool(self.chk_post.isChecked())
            dep_flag = self.ed_depflag.text().strip()
            if dep_flag:
                q["QuestDependencyFlag"] = dep_flag
                q["QuestDependencyFlagType"] = self.cmb_deptype.currentText().strip() or "bool"
            else:
                try:
                    if "QuestDependencyFlag" in q.keys():
                        del q["QuestDependencyFlag"]
                except Exception:
                    pass
            # StepDependencyFlags
            new_deps = oead.byml.Array()
            from ..mapedit import mk_hash
            for r in range(self.dep_table.rowCount()):
                f0 = self.dep_table.item(r, 0).text().strip() if self.dep_table.item(r, 0) else ""
                f1 = self.dep_table.item(r, 1).text().strip() if self.dep_table.item(r, 1) else "bool"
                f2 = self.dep_table.item(r, 2).text().strip() if self.dep_table.item(r, 2) else ""
                if not f0 and not f2:
                    continue
                new_deps.append(mk_hash({"DependencyFlag": f0, "DependencyFlagType": f1 or "bool", "NextFlag": f2}))
            q["StepDependencyFlags"] = new_deps
            new_steps = oead.byml.Array()
            for r in range(self.steps.rowCount()):
                h = self.steps.item(r, 0).data(Qt.UserRole) if self.steps.item(r, 0) else None
                nm = self.steps.item(r, 0).text().strip() if self.steps.item(r, 0) else ""
                msg = self.steps.item(r, 1).text().strip() if self.steps.item(r, 1) else ""
                nxt = self.steps.item(r, 2).text().strip() if self.steps.item(r, 2) else ""
                upd = self.steps.item(r, 3).checkState() == Qt.Checked if self.steps.item(r, 3) else True
                if h is None:
                    from ..mapedit import mk_hash
                    h = mk_hash({"AttentionOff": False, "MessageName": msg, "Name": nm, "NextFlag": nxt, "UpdateStep": upd})
                else:
                    h["Name"] = nm
                    h["MessageName"] = msg
                    h["NextFlag"] = nxt
                    h["UpdateStep"] = bool(upd)
                new_steps.append(h)
            q["Steps"] = new_steps
            self.store.save()
            self._ev_persist()
        except Exception as e:
            QMessageBox.critical(self, "保存失败", str(e))
            return
        self.win.notify_changed()
        self._apply_filter()
        self._load_quest(q)
        QMessageBox.information(self, "已应用", f"已保存任务 {q.get('Name', '')} 的修改到工程覆盖层（Pack/TitleBG.pack）。")

    def _edit_text(self, lang: str):
        if self._cur_idx is None or self.store is None:
            return
        q = self._quests[self._cur_idx]
        name = str(q.get("Name", ""))
        msbt = QS.load_quest_msbt(self.win.project, lang, name)
        if msbt is None:
            QMessageBox.warning(self, "提示", f"{lang} 中没有该任务的消息文件 QuestMsg/QL_{name}.msbt。")
            return
        dlg = MsbtDialog(self, msbt, f"QuestMsg/QL_{name}.msbt ({lang})")
        if not dlg.exec():
            return
        try:
            new_msbt = dlg.msbt
            QS.save_quest_msbt(self.win.project, lang, name, new_msbt)
        except Exception as e:
            QMessageBox.critical(self, "保存失败", str(e))
            return
        self._msbt_cache.pop((lang, name), None)
        self.win.notify_changed()
        self._apply_filter()
        self._load_quest(q)

    def _fill_event_candidates(self, name: str):
        self.cmb_ev.clear()
        try:
            packs = QS.list_event_packs(self.win.project)
        except Exception:
            packs = []
        tokens = [t for t in name.split("_") if len(t) >= 4]
        cands = [p for p in packs if p == name or p in name or any(t.lower() in p.lower() for t in tokens) or name.lower() in p.lower()]
        seen = set()
        out = []
        for c in cands + ([name] if name in packs else []):
            if c not in seen:
                seen.add(c)
                out.append(c)
        if not out and packs:
            out = packs[:200]
        self.cmb_ev.addItems(out)
        if not out:
            self.ev_out.setPlainText("没有匹配的事件包")

    def _read_event(self):
        pack = self.cmb_ev.currentText().strip()
        if not pack:
            return
        try:
            txt = QS.read_event_pack_summary(self.win.project, pack)
        except Exception as e:
            txt = f"读取失败: {e}"
        self.ev_out.setPlainText(txt)

    def _add_quest(self):
        if self.store is None:
            self._ensure_store()
        if self.store is None:
            return
        dlg = NewQuestDialog(self, self.store.names())
        if not dlg.exec():
            return
        v = dlg.values()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            warns = QS.create_quest(self.win.project, self.store, **v)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "创建失败", str(e))
            return
        QApplication.restoreOverrideCursor()
        self._quests = list(self.store.arr)
        self._msbt_cache.clear()
        self._cur_idx = len(self._quests) - 1
        self._fill_prereq_combo()
        self.win.notify_changed()
        self.lbl_count.setText(f"共 {len(self._quests)} 个任务")
        self._apply_filter()
        msg = f"已创建新任务 {v['name']}（Type={v['qtype']}）。\n已写入任务定义与中英文任务文本。\n\n提示：游戏内任务触发取决于事件流程(EventFlow)/触发条件；本工具只补充定义与默认步骤标志（{v['name']}_Activated / {v['name']}_Finish），未验证游戏内触发。"
        if warns:
            msg += "\n\n警告:\n" + "\n".join(warns)
        QMessageBox.information(self, "已创建", msg)


def _label(msbt, label: str) -> str:
    if msbt is None:
        return ""
    idx = msbt.labels.get(label)
    if idx is None:
        return ""
    return msbt.strings[idx] if 0 <= idx < len(msbt.strings) else ""
