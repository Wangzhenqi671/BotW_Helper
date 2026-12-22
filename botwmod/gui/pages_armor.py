"""Armor (服装库) page: list + stat editor + 3D preview + model import/export."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, QComboBox, QTableWidget,
    QTableWidgetItem, QAbstractItemView, QHeaderView, QCheckBox, QGroupBox, QFormLayout, QSpinBox,
    QMessageBox, QApplication, QSplitter, QFileDialog,
)

from .. import formats as F
from .. import bfres as B
from ..armor import ArmorLibrary, ARMOR_FIELDS, EFFECT_TYPES
from .dialogs import TextFormatDialog
from .model_view import ModelPreviewWidget

SLOTS = ["头部", "上身", "下身", "其他"]


class ArmorPage(QWidget):
    def __init__(self, win):
        super().__init__(win)
        self.setObjectName("Page")
        self.win = win
        self.lib: ArmorLibrary | None = None
        self._lib_proj = None
        self._cur: str | None = None
        self._editors: dict[str, tuple[str, QWidget]] = {}
        self._filtered: list[str] = []
        self._model = None
        self._model_rel: str | None = None
        self._build_ui()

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
        title = QLabel("服装库（防具 / 3D 预览 / 导入导出）")
        title.setObjectName("PageTitle")
        top.addWidget(title, 1)
        self.lbl_count = QLabel("")
        self.lbl_count.setObjectName("Hint")
        top.addWidget(self.lbl_count)
        lay.addLayout(top)
        hint = QLabel("实时查看全部服装部件：中文名、部位、防御力、特殊效果；右侧可修改数值并应用，中间 3D 预览可拖动旋转查看外观（双击复位）。支持导入/导出 BFRES 模型（.sbfres）以及导出 .obj 几何。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        frow = QHBoxLayout()
        self.cmb_slot = QComboBox()
        self.cmb_slot.addItem("全部部位", "")
        for s in SLOTS:
            self.cmb_slot.addItem(s, s)
        self.cmb_slot.currentIndexChanged.connect(self._apply_filter)
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("搜索名称 / 服装 ID...")
        self.ed_search.textChanged.connect(self._apply_filter)
        self.chk_modified = QCheckBox("只看已修改")
        self.chk_modified.toggled.connect(self._apply_filter)
        frow.addWidget(QLabel("部位:"))
        frow.addWidget(self.cmb_slot)
        frow.addWidget(self.ed_search, 1)
        frow.addWidget(self.chk_modified)
        lay.addLayout(frow)

        split = QSplitter(Qt.Horizontal)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["名称", "部位", "防御", "效果", "状态"])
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

        # 3D preview column
        mid = QWidget()
        ml = QVBoxLayout(mid)
        ml.setContentsMargins(6, 0, 6, 0)
        lbl_m = QLabel("3D 外观预览（查看效果）")
        lbl_m.setObjectName("CardTitle")
        ml.addWidget(lbl_m)
        self.preview = ModelPreviewWidget()
        self.preview.setMinimumHeight(300)
        ml.addWidget(self.preview, 1)
        self.lbl_model_info = QLabel("")
        self.lbl_model_info.setObjectName("Hint")
        self.lbl_model_info.setWordWrap(True)
        ml.addWidget(self.lbl_model_info)
        r1 = QHBoxLayout()
        self.btn_reset = QPushButton("重置视角")
        self.btn_reset.setObjectName("secondary")
        self.btn_reset.clicked.connect(self.preview.reset_view)
        self.btn_imp = QPushButton("导入模型 (.sbfres)...")
        self.btn_imp.setObjectName("secondary")
        self.btn_imp.clicked.connect(self._import_model)
        r1.addWidget(self.btn_reset)
        r1.addWidget(self.btn_imp)
        ml.addLayout(r1)
        r2 = QHBoxLayout()
        self.btn_exp = QPushButton("导出模型 .sbfres...")
        self.btn_exp.setObjectName("secondary")
        self.btn_exp.clicked.connect(self._export_model)
        self.btn_obj = QPushButton("导出几何 .obj...")
        self.btn_obj.setObjectName("secondary")
        self.btn_obj.clicked.connect(self._export_obj)
        r2.addWidget(self.btn_exp)
        r2.addWidget(self.btn_obj)
        ml.addLayout(r2)
        split.addWidget(mid)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(6, 0, 0, 0)
        self.lbl_name = QLabel("未选择服装")
        self.lbl_name.setObjectName("CardTitle")
        self.lbl_name.setWordWrap(True)
        self.lbl_actor = QLabel("")
        self.lbl_actor.setObjectName("Hint")
        self.lbl_actor.setTextInteractionFlags(Qt.TextSelectableByMouse)
        rl.addWidget(self.lbl_name)
        rl.addWidget(self.lbl_actor)
        box = QGroupBox("属性")
        self.form = QFormLayout(box)
        rl.addWidget(box)
        self.lbl_none = QLabel("← 在左侧列表选择一件服装")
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
        b1 = QHBoxLayout()
        b1.addWidget(self.btn_apply)
        b1.addWidget(self.btn_revert)
        rl.addLayout(b1)
        rl.addWidget(self.btn_adv)
        rl.addStretch(1)
        split.addWidget(right)
        split.setSizes([470, 380, 380])
        lay.addWidget(split, 1)
        self._set_enabled(False)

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
                self.lib = ArmorLibrary(proj, self.win.get_message_db())
            except Exception as e:
                QApplication.restoreOverrideCursor()
                QMessageBox.critical(self, "加载失败", f"读取服装库失败: {e}")
                return
            QApplication.restoreOverrideCursor()
            self._lib_proj = proj
            self.lbl_count.setText(f"共 {len(self.lib.armors)} 件服装部件")
            self._apply_filter()

    def _apply_filter(self):
        if self.lib is None:
            return
        slot = self.cmb_slot.currentData() or ""
        q = self.ed_search.text().strip().lower()
        only_mod = self.chk_modified.isChecked()
        names = []
        for actor, a in self.lib.armors.items():
            if slot and a.slot != slot:
                continue
            if only_mod and not a.modified:
                continue
            if q and q not in actor.lower() and q not in a.display_name.lower():
                continue
            names.append(actor)
        self._filtered = names
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for actor in names:
            a = self.lib.armors[actor]
            i = self.table.rowCount()
            self.table.insertRow(i)
            df = a.fields.get("DefenceAddLevel")
            eff = a.fields.get("EffectType", "")
            lvl = a.fields.get("EffectLevel", 0)
            eff_txt = "" if not eff or eff == "None" else f"{eff} {lvl}"
            vals = [a.display_name, a.slot, "" if df is None else str(int(df)), eff_txt, "已修改" if a.modified else ""]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 4 and a.modified:
                    it.setForeground(Qt.yellow)
                self.table.setItem(i, c, it)
        self.table.blockSignals(False)
        if self._cur in names:
            self.table.selectRow(names.index(self._cur))
        elif names:
            self.table.selectRow(0)
        else:
            self._cur = None
            self._show(None)

    def _on_select(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self._filtered):
            self._cur = None
            self._show(None)
            return
        self._cur = self._filtered[row]
        self._show(self.lib.armors.get(self._cur))

    def _set_enabled(self, en: bool):
        for b in (self.btn_apply, self.btn_revert, self.btn_adv, self.btn_reset, self.btn_imp, self.btn_exp, self.btn_obj):
            b.setEnabled(en)
        if not en:
            self.lbl_name.setText("未选择服装")
            self.lbl_actor.setText("")
            self._model = None
            self._model_rel = None
            self.preview.set_message("未选择服装")
            self.lbl_model_info.setText("")

    def _clear_form(self):
        while self.form.rowCount():
            self.form.removeRow(0)
        self._editors.clear()

    def _load_preview(self, a):
        self._model_rel = a.model_rel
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
        self.preview.set_model(model, a.main_model or None)
        self.lbl_model_info.setText(f"{self._model_rel} · {model.vertex_count} 顶点 / {model.triangle_count} 三角形" + (f"\n显示部件: {a.main_model}" if a.main_model else ""))

    def _show(self, a):
        self._clear_form()
        if a is None:
            self._set_enabled(False)
            self.lbl_none.setVisible(True)
            return
        self.lbl_none.setVisible(False)
        self._set_enabled(True)
        self.lbl_name.setText(a.display_name)
        self.lbl_actor.setText(f"ID: {a.actor}　·　部位: {a.slot}" + ("　·　已修改" if a.modified else ""))
        for key, obj, kind, label in ARMOR_FIELDS:
            if key not in a.fields:
                continue
            val = a.fields[key]
            if kind == "str":
                ed = QComboBox()
                ed.setEditable(True)
                ed.addItems(EFFECT_TYPES)
                ed.setCurrentText(str(val))
            else:
                ed = QSpinBox()
                ed.setRange(-999999, 9999999)
                ed.setValue(int(float(val)))
            self._editors[key] = (kind, ed)
            self.form.addRow(label + ":", ed)
        self.btn_revert.setEnabled(a.modified)
        self._load_preview(a)

    def _collect(self) -> dict:
        out = {}
        for key, (kind, ed) in self._editors.items():
            if kind == "str":
                out[key] = ed.currentText().strip()
            else:
                out[key] = int(ed.value())
        return out

    def _apply(self):
        if self.lib is None or self._cur is None:
            return
        try:
            self.lib.update_fields(self._cur, self._collect())
        except Exception as e:
            QMessageBox.critical(self, "修改失败", str(e))
            return
        self.win.notify_changed()
        self._apply_filter()
        self._show(self.lib.armors.get(self._cur))
        QMessageBox.information(self, "已应用", f"已保存 {self._cur} 的属性修改。")

    def _revert(self):
        if self.lib is None or self._cur is None:
            return
        a = self.lib.armors.get(self._cur)
        if a is None or not a.modified:
            return
        r = QMessageBox.question(self, "恢复原版", f"移除对 {self._cur} 的修改，恢复原版？")
        if r != QMessageBox.Yes:
            return
        self.lib.revert(self._cur)
        self.win.notify_changed()
        self._apply_filter()
        self._show(self.lib.armors.get(self._cur))

    def _advanced(self):
        if self.lib is None or self._cur is None:
            return
        a = self.lib.armors.get(self._cur)
        if a is None:
            return
        dlg = TextFormatDialog(
            self, f"服装参数 AAMP 文本 - {self._cur}",
            "完整 AAMP 参数文本（Armor / ArmorEffect / ArmorHead... / Item 等）。修改后点击“应用并保存”。",
            a.bg_text, lambda t: bytes(F.aamp_from_text(t).to_binary()),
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
        self._show(self.lib.armors.get(self._cur))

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
            QMessageBox.critical(self, "模型无效", f"无法解析该 BFRES 文件:\n{e}")
            return
        r = QMessageBox.question(self, "导入模型", f"用此模型替换 {self._model_rel}？\n注意：服装模型文件可能由同一套的多个部件（头/上/下身）共用，替换会影响整套外观。")
        if r != QMessageBox.Yes:
            return
        self.lib.project.set_romfs(self._model_rel, raw)
        self.win.notify_changed()
        if self._cur:
            self._load_preview(self.lib.armors[self._cur])
        QMessageBox.information(self, "已导入", f"已替换 {self._model_rel}。")

    def _export_model(self):
        if not self._model_rel:
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出模型 .sbfres", self._model_rel.split("/")[-1], "BFRES 模型 (*.sbfres)")
        if not path:
            return
        try:
            open(path, "wb").write(self.lib.project.read_romfs(self._model_rel))
        except Exception as e:
            QMessageBox.critical(self, "导出失败", str(e))
            return
        QMessageBox.information(self, "已导出", path)

    def _export_obj(self):
        if self._model is None:
            QMessageBox.information(self, "提示", "当前没有可用的模型。")
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出几何 .obj", (self._cur or "armor") + ".obj", "Wavefront OBJ (*.obj)")
        if not path:
            return
        try:
            B.export_obj(self._model, path)
        except Exception as e:
            QMessageBox.critical(self, "导出失败", str(e))
            return
        QMessageBox.information(self, "已导出", path)
