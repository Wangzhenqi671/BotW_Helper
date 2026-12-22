"""Weapon library page: friendly graphical list + stat editor + clone/delete custom weapons."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, QComboBox, QTableWidget,
    QTableWidgetItem, QAbstractItemView, QHeaderView, QCheckBox, QGroupBox, QFormLayout, QSpinBox,
    QDoubleSpinBox, QMessageBox, QDialog, QDialogButtonBox, QApplication, QSplitter, QFrame,
    QFileDialog,
)

from .. import formats as F
from .. import bfres as B
from ..weapons import WeaponLibrary, FIELD_SPECS, CATEGORIES, weapon_token
from .dialogs import TextFormatDialog
from .model_view import ModelPreviewWidget


class CloneWeaponDialog(QDialog):
    def __init__(self, parent, lib: WeaponLibrary, base_actor: str):
        super().__init__(parent)
        self.setWindowTitle(f"复制为新武器 - 原型 {base_actor}")
        self.resize(520, 380)
        self.base_actor = base_actor
        self.new_actor = ""
        base = lib.get(base_actor)
        lay = QVBoxLayout(self)
        info = QLabel(f"<b>以 {base_actor}</b> 为模板新增一把自定义武器。<br>"
                      "新武器会复制原武器的模型/图标/攻击动作，使用新的 ID、名称与属性（实验性功能：未在内置测试环境验证实际游戏内显示）。")
        info.setWordWrap(True)
        lay.addWidget(info)
        form = QFormLayout()
        tok = weapon_token(base_actor) or "Sword"
        self.ed_id = QLineEdit(self._suggest_id(lib, tok))
        self.ed_id.setPlaceholderText(f"Weapon_{tok}_901")
        form.addRow("新武器 ID:", self.ed_id)
        self.ed_en = QLineEdit(f"{base.name_en or base_actor} (Custom)" if base else "")
        form.addRow("英文名称:", self.ed_en)
        self.ed_zh = QLineEdit(f"{base.name_zh or base.name_en or base_actor}·改" if base else "")
        form.addRow("中文名称:", self.ed_zh)
        self.sp_power = QSpinBox()
        self.sp_power.setRange(0, 99999)
        self.sp_power.setValue(int(float(base.fields.get("Power", 10))) if base else 10)
        form.addRow("攻击力 Power:", self.sp_power)
        self.sp_life = QSpinBox()
        self.sp_life.setRange(1, 99999)
        self.sp_life.setValue(max(1, int(float(base.fields.get("Life", 20))) if base else 20))
        form.addRow("耐久 Life:", self.sp_life)
        lay.addLayout(form)
        hint = QLabel("提示：ID 必须以 Weapon_" + tok + "_ 开头（同类别，才能复用原武器 Profile）。新增后可在武器列表或地图编辑器中直接使用。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("创建")
        bb.button(QDialogButtonBox.Cancel).setText("取消")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    @staticmethod
    def _suggest_id(lib: WeaponLibrary, tok: str) -> str:
        for n in range(900, 1000):
            cand = f"Weapon_{tok}_{n}"
            if cand not in lib.weapons:
                return cand
        return f"Weapon_{tok}_999"

    def _ok(self):
        self.new_actor = self.ed_id.text().strip()
        if not self.new_actor:
            QMessageBox.warning(self, "提示", "请填写新武器 ID")
            return
        if not self.ed_en.text().strip() and not self.ed_zh.text().strip():
            QMessageBox.warning(self, "提示", "请至少填写一个语言的名称")
            return
        self.accept()


class WeaponsPage(QWidget):
    def __init__(self, win):
        super().__init__(win)
        self.setObjectName("Page")
        self.win = win
        self.lib: WeaponLibrary | None = None
        self._lib_proj = None
        self._cur: str | None = None
        self._editors: dict[str, tuple[str, QWidget]] = {}
        self._filtered: list[str] = []
        self._model_rel: str | None = None
        self._main_model: str = ""
        self._model = None
        self._build_ui()

    # ------------------------------------------------------------ UI
    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(10)
        top = QHBoxLayout()
        btn_back = QPushButton("主页")
        btn_back.setObjectName("tileBack")
        btn_back.clicked.connect(lambda: self.win.show_page("home"))
        top.addWidget(btn_back)
        top.addSpacing(10)
        title = QLabel("武器库编辑器")
        title.setObjectName("PageTitle")
        top.addWidget(title, 1)
        self.lbl_count = QLabel("")
        self.lbl_count.setObjectName("Hint")
        top.addWidget(self.lbl_count)
        lay.addLayout(top)
        hint = QLabel("直接查看并修改所有武器的数值（左键选中 → 右侧表单修改 → 应用修改即写入工程覆盖层）。支持“复制为新武器”增加自定义武器，以及删除自定义武器；游戏内置武器不可删除，只可修改或恢复原版。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        frow = QHBoxLayout()
        self.cmb_cat = QComboBox()
        self.cmb_cat.addItem("全部类别", "")
        for tok, zh in CATEGORIES.items():
            self.cmb_cat.addItem(zh, tok)
        self.cmb_cat.currentIndexChanged.connect(self._apply_filter)
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("搜索名称 / 武器 ID...")
        self.ed_search.textChanged.connect(self._apply_filter)
        self.chk_modified = QCheckBox("只看已修改 / 自定义")
        self.chk_modified.toggled.connect(self._apply_filter)
        frow.addWidget(QLabel("类别:"))
        frow.addWidget(self.cmb_cat)
        frow.addWidget(self.ed_search, 1)
        frow.addWidget(self.chk_modified)
        lay.addLayout(frow)

        split = QSplitter(Qt.Horizontal)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["名称", "类别", "攻击", "耐久", "状态"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1, 2, 3, 4):
            self.table.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._on_select)
        split.addWidget(self.table)

        mid = QWidget()
        ml = QVBoxLayout(mid)
        ml.setContentsMargins(6, 0, 6, 0)
        lbl_m = QLabel("3D 模型预览")
        lbl_m.setObjectName("CardTitle")
        ml.addWidget(lbl_m)
        self.preview = ModelPreviewWidget()
        self.preview.setMinimumHeight(300)
        ml.addWidget(self.preview, 1)
        self.lbl_model_info = QLabel("")
        self.lbl_model_info.setObjectName("Hint")
        self.lbl_model_info.setWordWrap(True)
        ml.addWidget(self.lbl_model_info)
        mrow1 = QHBoxLayout()
        self.btn_m_reset = QPushButton("重置视角")
        self.btn_m_reset.setObjectName("secondary")
        self.btn_m_reset.clicked.connect(self.preview.reset_view)
        self.btn_m_imp = QPushButton("导入模型 (.sbfres)...")
        self.btn_m_imp.setObjectName("secondary")
        self.btn_m_imp.clicked.connect(self._import_model)
        mrow1.addWidget(self.btn_m_reset)
        mrow1.addWidget(self.btn_m_imp)
        ml.addLayout(mrow1)
        mrow2 = QHBoxLayout()
        self.btn_m_exp = QPushButton("导出模型 .sbfres...")
        self.btn_m_exp.setObjectName("secondary")
        self.btn_m_exp.clicked.connect(self._export_model)
        self.btn_m_obj = QPushButton("导出几何 .obj...")
        self.btn_m_obj.setObjectName("secondary")
        self.btn_m_obj.clicked.connect(self._export_obj)
        mrow2.addWidget(self.btn_m_exp)
        mrow2.addWidget(self.btn_m_obj)
        ml.addLayout(mrow2)
        split.addWidget(mid)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(6, 0, 0, 0)
        self.lbl_name = QLabel("未选择武器")
        self.lbl_name.setObjectName("CardTitle")
        self.lbl_name.setWordWrap(True)
        self.lbl_actor = QLabel("")
        self.lbl_actor.setObjectName("Hint")
        self.lbl_actor.setTextInteractionFlags(Qt.TextSelectableByMouse)
        rl.addWidget(self.lbl_name)
        rl.addWidget(self.lbl_actor)

        box = QGroupBox("基础属性")
        self.form = QFormLayout(box)
        rl.addWidget(box)
        self.lbl_none = QLabel("← 在左侧列表选择一把武器")
        self.lbl_none.setObjectName("Hint")

        rl.addWidget(self.lbl_none)
        self.btn_apply = QPushButton("应用修改")
        self.btn_apply.clicked.connect(self._apply)
        self.btn_revert = QPushButton("恢复原版")
        self.btn_revert.setObjectName("secondary")
        self.btn_revert.clicked.connect(self._revert)
        self.btn_adv = QPushButton("高级：完整 AAMP 文本...")
        self.btn_adv.setObjectName("secondary")
        self.btn_adv.clicked.connect(self._advanced)
        self.btn_map = QPushButton("在地图上生成此武器...")
        self.btn_map.setObjectName("secondary")
        self.btn_map.clicked.connect(self._place_on_map)
        self.btn_clone = QPushButton("复制为新武器...")
        self.btn_clone.clicked.connect(self._clone)
        self.btn_del = QPushButton("删除自定义武器")
        self.btn_del.setObjectName("danger")
        self.btn_del.clicked.connect(self._delete_custom)

        r1 = QHBoxLayout()
        r1.addWidget(self.btn_apply)
        r1.addWidget(self.btn_revert)
        rl.addLayout(r1)
        r2 = QHBoxLayout()
        r2.addWidget(self.btn_adv)
        r2.addWidget(self.btn_map)
        rl.addLayout(r2)
        r3 = QHBoxLayout()
        r3.addWidget(self.btn_clone)
        r3.addWidget(self.btn_del)
        rl.addLayout(r3)
        rl.addStretch(1)
        split.addWidget(right)
        split.setSizes([460, 360, 400])
        lay.addWidget(split, 1)
        self._set_edit_enabled(False)

    # ------------------------------------------------------------ data
    def on_show(self):
        self._ensure_lib()

    def refresh(self):
        self._ensure_lib()

    def _ensure_lib(self, force=False):
        proj = self.win.project
        if proj is None or not proj.romfs_dir:
            return
        if force or self.lib is None or self._lib_proj is not proj:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                self.lib = WeaponLibrary(proj, self.win.get_message_db())
            except Exception as e:
                QApplication.restoreOverrideCursor()
                QMessageBox.critical(self, "加载失败", f"读取武器库失败: {e}")
                return
            QApplication.restoreOverrideCursor()
            self._lib_proj = proj
            self._populate()

    def _populate(self):
        if self.lib is None:
            return
        total = len(self.lib.weapons)
        self.lbl_count.setText(f"共 {total} 把武器/盾牌")
        self._apply_filter()

    def _apply_filter(self):
        if self.lib is None:
            return
        tok = self.cmb_cat.currentData() or ""
        q = self.ed_search.text().strip().lower()
        only_mod = self.chk_modified.isChecked()
        names = []
        for actor, w in self.lib.weapons.items():
            if tok and w.token != tok:
                continue
            if only_mod and not w.modified:
                continue
            if q and q not in actor.lower() and q not in w.display_name.lower():
                continue
            names.append(actor)
        self._filtered = names
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for actor in names:
            w = self.lib.weapons[actor]
            i = self.table.rowCount()
            self.table.insertRow(i)
            pw = w.fields.get("Power")
            lf = w.fields.get("Life")
            status = "自定义" if w.custom else ("已修改" if w.modified else "")
            vals = [w.display_name, w.category, "" if pw is None else str(int(pw)), "" if lf is None else str(int(lf)), status]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 4 and status:
                    it.setForeground(Qt.yellow if w.modified else Qt.cyan)
                    it.setText("已修改" if not w.custom else "自定义")
                self.table.setItem(i, c, it)
        self.table.blockSignals(False)
        if self._cur in names:
            self.table.selectRow(names.index(self._cur))
        elif names:
            self.table.selectRow(0)
        else:
            self._cur = None
            self._show_weapon(None)

    def _on_select(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self._filtered):
            self._cur = None
            self._show_weapon(None)
            return
        actor = self._filtered[row]
        if actor != self._cur:
            self._cur = actor
        self._show_weapon(self.lib.weapons.get(actor))

    def _set_edit_enabled(self, en: bool):
        for b in (self.btn_apply, self.btn_revert, self.btn_adv, self.btn_map, self.btn_clone, self.btn_del,
                  self.btn_m_reset, self.btn_m_imp, self.btn_m_exp, self.btn_m_obj):
            b.setEnabled(en)
        if not en:
            self.lbl_name.setText("未选择武器")
            self.lbl_actor.setText("")
            self._model_rel = None
            self._model = None
            self.preview.set_message("未选择武器")
            self.lbl_model_info.setText("")

    def _clear_form(self):
        while self.form.rowCount():
            self.form.removeRow(0)
        self._editors.clear()

    # ------------------------------------------------------------ 3D model
    def _load_preview(self):
        if not self._model_rel:
            self._model = None
            self.preview.set_message("ActorInfo 中没有模型信息")
            self.lbl_model_info.setText("")
            return
        try:
            raw = self.lib.project.read_romfs(self._model_rel)
            model = B.load_bfres(raw)
        except FileNotFoundError:
            self._model = None
            self.preview.set_message(f"未找到模型文件:\n{self._model_rel}")
            self.lbl_model_info.setText(self._model_rel)
            return
        except Exception as e:
            self._model = None
            self.preview.set_message(f"模型解析失败: {e}")
            self.lbl_model_info.setText(self._model_rel)
            return
        self._model = model
        self.preview.set_model(model, self._main_model or None)
        self.lbl_model_info.setText(f"{self._model_rel} · {model.vertex_count} 顶点 / {model.triangle_count} 三角形")

    def _import_model(self):
        if self.lib is None or not self._model_rel:
            return
        path, _ = QFileDialog.getOpenFileName(self, "选择用于替换的 BFRES 模型 (.sbfres)", "", "BFRES 模型 (*.sbfres);;所有文件 (*.*)")
        if not path:
            return
        try:
            raw = open(path, "rb").read()
            B.load_bfres(raw)
        except Exception as e:
            QMessageBox.critical(self, "模型无效", f"无法解析该 BFRES 文件（不是有效模型或版本不支持）:\n{e}")
            return
        r = QMessageBox.question(self, "导入模型", f"用此模型替换 {self._model_rel}？\n（写入工程覆盖层，导出/打包时生效；仅当该模型文件专属此武器时安全）")
        if r != QMessageBox.Yes:
            return
        self.lib.project.set_romfs(self._model_rel, raw)
        self.win.notify_changed()
        self._load_preview()
        QMessageBox.information(self, "已导入", f"已替换 {self._model_rel}。")

    def _export_model(self):
        if not self._model_rel:
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出模型 .sbfres", self._model_rel.split("/")[-1], "BFRES 模型 (*.sbfres)")
        if not path:
            return
        try:
            raw = self.lib.project.read_romfs(self._model_rel)
            open(path, "wb").write(raw)
        except Exception as e:
            QMessageBox.critical(self, "导出失败", str(e))
            return
        QMessageBox.information(self, "已导出", path)

    def _export_obj(self):
        if self._model is None:
            QMessageBox.information(self, "提示", "当前没有可用的模型。")
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出几何 .obj", (self._cur or "model") + ".obj", "Wavefront OBJ (*.obj)")
        if not path:
            return
        try:
            B.export_obj(self._model, path)
        except Exception as e:
            QMessageBox.critical(self, "导出失败", str(e))
            return
        QMessageBox.information(self, "已导出", path)

    def _show_weapon(self, w):
        self._clear_form()
        if w is None:
            self._set_edit_enabled(False)
            self.lbl_none.setVisible(True)
            return
        self.lbl_none.setVisible(False)
        self._set_edit_enabled(True)
        self.lbl_name.setText(w.display_name)
        extra = "　·　自定义新增" if w.custom else ("　·　已修改" if w.modified else "")
        self.lbl_actor.setText(f"ID: {w.actor}　·　类别: {w.category}{extra}")
        info = self.lib.msgs.actorinfo(w.actor) if self.lib else {}
        bfres = info.get("bfres") or ""
        self._main_model = info.get("mainModel") or ""
        self._model_rel = f"Model/{bfres}.sbfres" if bfres else None
        self._load_preview()
        for key, obj, kind, label in FIELD_SPECS:
            if key not in w.fields:
                continue
            val = w.fields[key]
            if kind == "bool":
                ed = QCheckBox()
                ed.setChecked(bool(val))
            elif kind == "int":
                ed = QSpinBox()
                ed.setRange(-1 if key == "Life" else -999999, 9999999)
                ed.setValue(int(float(val)))
            else:
                ed = QDoubleSpinBox()
                ed.setDecimals(3)
                ed.setRange(-100000.0, 100000.0)
                ed.setValue(float(val))
            self._editors[key] = (kind, ed)
            self.form.addRow(label + ":", ed)
        self.btn_revert.setEnabled(w.modified)
        self.btn_del.setEnabled(w.custom)

    def _collect_values(self) -> dict:
        out = {}
        for key, (kind, ed) in self._editors.items():
            if kind == "bool":
                out[key] = ed.isChecked()
            elif kind == "int":
                out[key] = int(ed.value())
            else:
                out[key] = float(ed.value())
        return out

    # ------------------------------------------------------------ actions
    def _apply(self):
        if self.lib is None or self._cur is None:
            return
        try:
            self.lib.update_fields(self._cur, self._collect_values())
        except Exception as e:
            QMessageBox.critical(self, "修改失败", str(e))
            return
        self.win.notify_changed()
        self._apply_filter()
        row = self._filtered.index(self._cur) if self._cur in self._filtered else -1
        if row >= 0:
            self.table.blockSignals(True)
            self.table.selectRow(row)
            self.table.blockSignals(False)
        self._show_weapon(self.lib.weapons.get(self._cur))
        QMessageBox.information(self, "已应用", f"已保存 {self._cur} 的属性修改到工程覆盖层。")

    def _revert(self):
        if self.lib is None or self._cur is None:
            return
        w = self.lib.get(self._cur)
        if w is None or not w.modified:
            return
        if w.custom:
            QMessageBox.information(self, "提示", "自定义武器请使用“删除自定义武器”。")
            return
        r = QMessageBox.question(self, "恢复原版", f"移除对 {self._cur} 的属性修改，恢复原版？")
        if r != QMessageBox.Yes:
            return
        self.lib.revert(self._cur)
        self.win.notify_changed()
        self._apply_filter()
        self._show_weapon(self.lib.weapons.get(self._cur))

    def _advanced(self):
        if self.lib is None or self._cur is None:
            return
        w = self.lib.get(self._cur)
        if w is None:
            return
        dlg = TextFormatDialog(
            self, f"武器参数 AAMP 文本 - {self._cur}",
            "完整 AAMP 参数文本（objects: System / General / Attack / WeaponCommon / ...）。修改后点击“应用并保存”，将自动验证并写回。",
            w.bg_text, lambda t: bytes(F.aamp_from_text(t).to_binary()),
        )
        if not dlg.exec():
            return
        try:
            self.lib._write_bg(self._cur, dlg.result_bytes)
            self.lib._refresh_one(self._cur)
        except Exception as e:
            QMessageBox.critical(self, "失败", str(e))
            return
        self.win.notify_changed()
        self._apply_filter()
        self._show_weapon(self.lib.weapons.get(self._cur))

    def _place_on_map(self):
        if self._cur is None:
            return
        actor = self._cur
        if not self.win.require_romfs():
            return
        self.win.show_page("map")
        mp = self.win.pages.get("map")
        if mp is not None:
            mp.place_weapon(actor)

    def _clone(self):
        if self.lib is None or self._cur is None:
            return
        base_actor = self._cur
        dlg = CloneWeaponDialog(self, self.lib, base_actor)
        if not dlg.exec():
            return
        new_id = dlg.new_actor
        en = dlg.ed_en.text().strip()
        zh = dlg.ed_zh.text().strip()
        overrides = {"Power": dlg.sp_power.value(), "Life": dlg.sp_life.value()}
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.lib.clone(base_actor, new_id, en, zh, overrides=overrides)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "创建失败", str(e))
            return
        QApplication.restoreOverrideCursor()
        warns = self.lib.project.extra.pop("last_clone_warnings", [])
        self._cur = new_id
        self.win.notify_changed()
        self._populate()
        msg = f"已创建新武器 {new_id}（{zh or en}）。\n可在武器列表中找到（类别同原型），也可用“在地图上生成此武器...”放到地图上。\n\n提示：该功能为实验性，实际游戏内效果未在真机/模拟器验证。"
        if warns:
            msg += "\n\n警告:\n" + "\n".join(warns)
        QMessageBox.information(self, "已创建", msg)

    def _delete_custom(self):
        if self.lib is None or self._cur is None:
            return
        w = self.lib.get(self._cur)
        if w is None or not w.custom:
            return
        r = QMessageBox.question(self, "删除自定义武器", f"删除自定义武器 {self._cur}？\n（会移除它的 actor 包并更新 ActorInfo；已添加的名称文本会保留但不再被引用）")
        if r != QMessageBox.Yes:
            return
        try:
            self.lib.delete_custom(self._cur)
        except Exception as e:
            QMessageBox.critical(self, "删除失败", str(e))
            return
        self._cur = None
        self.win.notify_changed()
        self._populate()
