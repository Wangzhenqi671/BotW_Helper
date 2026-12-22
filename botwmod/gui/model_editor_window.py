"""Independent simple 3D editor: built-in primitive models, OBJ import/export, part editing,
color/texture palette, and sbfres export by transplanting geometry into a game template."""
from __future__ import annotations

import os
import shutil

import numpy as np
from PySide6.QtCore import Qt, Signal, QPointF
from PySide6.QtGui import QColor, QPainter, QBrush, QPen, QImage, QPixmap
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QPushButton, QComboBox,
    QListWidget, QListWidgetItem, QLineEdit, QDoubleSpinBox, QColorDialog, QFileDialog, QMessageBox,
    QSplitter, QGroupBox, QFrame, QApplication, QCheckBox, QGridLayout,
)

from .. import model3d as M3
from .. import bfres as B
from .. import formats as F
from .. import sbfres_write as SW
from .model_view import ModelPreviewWidget
from .theme import QSS


class PaletteWidget(QWidget):
    partClicked = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(200, 70)
        self._colors: list[tuple] = []
        self.setToolTip("当前模型的材质颜色表（部件颜色贴图）；点击色块选择对应部件")
        self.setStyleSheet("background-color:#1A1E22;")

    def set_colors(self, colors: list[tuple]):
        self._colors = colors
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#1A1E22"))
        n = len(self._colors)
        if n == 0:
            p.setPen(QColor("#888888"))
            p.drawText(self.rect(), Qt.AlignCenter, "（无部件颜色）")
            p.end()
            return
        cols = min(8, n)
        rows = (n + 7) // 8
        cw = max(16, (self.width() - 8) // cols)
        ch = max(14, (self.height() - 8) // rows)
        for i, c in enumerate(self._colors):
            r, g, b = [int(max(0, min(255, x * 255))) for x in c]
            col = QColor(r, g, b)
            x = 4 + (i % 8) * cw
            y = 4 + (i // 8) * ch
            p.fillRect(x, y, cw - 2, ch - 2, col)
            p.setPen(QPen(QColor("#101010")))
            p.drawRect(x, y, cw - 2, ch - 2)
        p.end()

    def mousePressEvent(self, e):
        if not self._colors:
            return
        cols = min(8, len(self._colors))
        cw = max(16, (self.width() - 8) // cols)
        rows = (len(self._colors) + 7) // 8
        ch = max(14, (self.height() - 8) // rows)
        i = (int(e.position().y()) - 4) // ch * 8 + (int(e.position().x()) - 4) // cw
        if 0 <= i < len(self._colors):
            self.partClicked.emit(int(i))


class ModelEditorWindow(QMainWindow):
    def __init__(self, main_win=None):
        super().__init__(None)
        self.main_win = main_win
        self.setWindowTitle("3D 编辑器 - 内置基础模型 / OBJ 导入 / sbfres 导出（独立工具）")
        self.resize(1280, 820)
        self.setStyleSheet(QSS)
        self.model: M3.EditableModel | None = None
        self._cur: int = -1
        self._load_guard = False
        self._template_raw: bytes | None = None
        self._template_path: str | None = None
        self._sel_faces: set[int] = set()
        self._face_ranges: list[tuple[int, int]] = []  # (global_start, count) per part
        self._face_total = 0
        self._build_ui()

    # ------------------------------------------------------------ UI
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        lay = QVBoxLayout(central)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)

        top = QHBoxLayout()
        title = QLabel("3D 编辑器")
        title.setObjectName("PageTitle")
        top.addWidget(title)
        top.addSpacing(16)
        top.addWidget(QLabel("内置基础模型:"))
        self.cmb_builtin = QComboBox()
        for kind, label in M3.BUILTIN_MODELS:
            self.cmb_builtin.addItem(label, kind)
        top.addWidget(self.cmb_builtin)
        btn_new = QPushButton("新建")
        btn_new.clicked.connect(self._new_builtin)
        top.addWidget(btn_new)
        btn_imp = QPushButton("导入 OBJ (Blender 兼容)...")
        btn_imp.setObjectName("secondary")
        btn_imp.clicked.connect(self._import_obj)
        top.addWidget(btn_imp)
        btn_exp = QPushButton("导出 OBJ...")
        btn_exp.setObjectName("secondary")
        btn_exp.clicked.connect(self._export_obj)
        top.addWidget(btn_exp)
        btn_sbf = QPushButton("导出 sbfres (选模板)...")
        btn_sbf.clicked.connect(self._export_sbfres)
        top.addWidget(btn_sbf)
        top.addStretch(1)
        lay.addLayout(top)

        hint = QLabel("流程：选择内置基础模型（单手剑/双手剑/弓/盾/衣物/多种敌人）或导入 Blender 导出的 OBJ → 左侧选部件，右侧调整位置/旋转/缩放/颜色或添加基本体 → 中间实时预览 → 「导出 sbfres」选择一个游戏内原版 .sbfres 作为模板（保留其材质/贴图设置，仅移植你的几何），生成可用于替换的 .sbfres。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        split = QSplitter(Qt.Horizontal)

        # -------- left: parts
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 6, 0)
        lbl = QLabel("部件列表")
        lbl.setObjectName("CardTitle")
        ll.addWidget(lbl)
        self.list_parts = QListWidget()
        self.list_parts.currentRowChanged.connect(self._on_part_select)
        ll.addWidget(self.list_parts, 1)
        prow = QHBoxLayout()
        btn_dup = QPushButton("复制部件")
        btn_dup.setObjectName("secondary")
        btn_dup.clicked.connect(self._dup_part)
        btn_del = QPushButton("删除部件")
        btn_del.setObjectName("danger")
        btn_del.clicked.connect(self._del_part)
        prow.addWidget(btn_dup)
        prow.addWidget(btn_del)
        ll.addLayout(prow)
        lbl2 = QLabel("添加基本体")
        lbl2.setObjectName("CardTitle")
        ll.addWidget(lbl2)
        arow = QHBoxLayout()
        self.cmb_prim = QComboBox()
        self.cmb_prim.addItem("立方体", "cube")
        self.cmb_prim.addItem("圆柱", "cylinder")
        self.cmb_prim.addItem("球体", "sphere")
        self.cmb_prim.addItem("圆锥", "cone")
        btn_addp = QPushButton("添加")
        btn_addp.setObjectName("secondary")
        btn_addp.clicked.connect(self._add_prim)
        arow.addWidget(self.cmb_prim)
        arow.addWidget(btn_addp)
        ll.addLayout(arow)
        self.lbl_model_info = QLabel("尚未创建模型")
        self.lbl_model_info.setObjectName("Hint")
        self.lbl_model_info.setWordWrap(True)
        ll.addWidget(self.lbl_model_info)
        split.addWidget(left)

        # -------- center: preview
        center = QWidget()
        cl = QVBoxLayout(center)
        cl.setContentsMargins(6, 0, 6, 0)
        self.preview = ModelPreviewWidget()
        self.preview.faceClicked.connect(self._on_face_clicked)
        cl.addWidget(self.preview, 1)
        crow = QHBoxLayout()
        btn_reset = QPushButton("重置视角")
        btn_reset.setObjectName("secondary")
        btn_reset.clicked.connect(self.preview.reset_view)
        crow.addWidget(btn_reset)
        crow.addStretch(1)
        cl.addLayout(crow)
        split.addWidget(center)

        # -------- right: part properties + texture/colors
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(6, 0, 0, 0)
        gb = QGroupBox("所选部件")
        form = QFormLayout(gb)
        self.ed_name = QLineEdit()
        self.ed_name.editingFinished.connect(self._apply_prop)
        form.addRow("名称:", self.ed_name)
        self.btn_color = QPushButton("■ 颜色 / 材质色")
        self.btn_color.clicked.connect(self._pick_color)
        form.addRow("颜色:", self.btn_color)
        self.sp_t = []
        for axis in ("X", "Y", "Z"):
            sp = QDoubleSpinBox()
            sp.setDecimals(3)
            sp.setRange(-1000, 1000)
            sp.setSingleStep(0.05)
            sp.valueChanged.connect(self._apply_prop)
            self.sp_t.append(sp)
        self.sp_r = []
        for axis in ("X", "Y", "Z"):
            sp = QDoubleSpinBox()
            sp.setDecimals(1)
            sp.setRange(-360, 360)
            sp.setSingleStep(5)
            sp.valueChanged.connect(self._apply_prop)
            self.sp_r.append(sp)
        self.sp_s = []
        for axis in ("X", "Y", "Z"):
            sp = QDoubleSpinBox()
            sp.setDecimals(3)
            sp.setRange(0.01, 100)
            sp.setSingleStep(0.1)
            sp.setValue(1.0)
            sp.valueChanged.connect(self._apply_prop)
            self.sp_s.append(sp)
        for label, sps in (("平移 X/Y/Z:", self.sp_t), ("旋转(°):", self.sp_r), ("缩放:", self.sp_s)):
            row = QHBoxLayout()
            for sp in sps:
                row.addWidget(sp)
            form.addRow(label, row)
        rl.addWidget(gb)

        gm = QGroupBox("网格编辑（面选择 / 加网格点 / 拉伸 / 面贴图）")
        mvl = QVBoxLayout(gm)
        mrow0 = QHBoxLayout()
        self.btn_face_mode = QPushButton("面选择模式")
        self.btn_face_mode.setCheckable(True)
        self.btn_face_mode.toggled.connect(self._on_face_mode_toggled)
        self.lbl_sel_faces = QLabel("已选面: 0")
        self.lbl_sel_faces.setObjectName("Hint")
        mrow0.addWidget(self.btn_face_mode)
        mrow0.addWidget(self.lbl_sel_faces, 1)
        mvl.addLayout(mrow0)
        mrow1 = QHBoxLayout()
        btn_clr = QPushButton("清除选择")
        btn_clr.setObjectName("secondary")
        btn_clr.clicked.connect(self._clear_face_sel)
        btn_sub = QPushButton("细分所选面\n(加网格点)")
        btn_sub.clicked.connect(self._subdivide_sel)
        mrow1.addWidget(btn_clr)
        mrow1.addWidget(btn_sub)
        mvl.addLayout(mrow1)
        mrow2 = QHBoxLayout()
        self.sp_extrude = QDoubleSpinBox()
        self.sp_extrude.setDecimals(3)
        self.sp_extrude.setRange(-5.0, 5.0)
        self.sp_extrude.setSingleStep(0.02)
        self.sp_extrude.setValue(0.10)
        self.sp_extrude.setPrefix("距离 ")
        btn_ext = QPushButton("沿法线拉伸所选面")
        btn_ext.clicked.connect(self._extrude_sel)
        mrow2.addWidget(self.sp_extrude)
        mrow2.addWidget(btn_ext, 1)
        mvl.addLayout(mrow2)
        mrow3 = QHBoxLayout()
        btn_del = QPushButton("删除所选面")
        btn_del.setObjectName("secondary")
        btn_del.clicked.connect(self._delete_face_sel)
        btn_texf = QPushButton("为所选面覆盖贴图...")
        btn_texf.clicked.connect(self._assign_face_texture)
        btn_texc = QPushButton("清除面贴图")
        btn_texc.setObjectName("secondary")
        btn_texc.clicked.connect(self._clear_face_texture)
        mrow3.addWidget(btn_del)
        mrow3.addWidget(btn_texf)
        mrow3.addWidget(btn_texc)
        mvl.addLayout(mrow3)
        rl.addWidget(gm)

        gt = QGroupBox("贴图 / 颜色表")
        tl = QVBoxLayout(gt)
        info = QLabel("部件颜色表（修改部件颜色即修改材质色/颜色贴图；点击色块可选中部件）。\n游戏内 BNTX 贴图 (.Tex.sbfres) 暂无法解码预览，但可整文件覆盖。")
        info.setObjectName("Hint")
        info.setWordWrap(True)
        tl.addWidget(info)
        self.palette = PaletteWidget()
        self.palette.setFixedHeight(84)
        self.palette.partClicked.connect(lambda i: self.list_parts.setCurrentRow(i))
        tl.addWidget(self.palette)
        trow = QHBoxLayout()
        btn_img = QPushButton("用图片平均色设置当前部件...")
        btn_img.setObjectName("secondary")
        btn_img.clicked.connect(self._color_from_image)
        btn_png = QPushButton("导出颜色表 PNG...")
        btn_png.setObjectName("secondary")
        btn_png.clicked.connect(self._export_palette_png)
        trow.addWidget(btn_img)
        trow.addWidget(btn_png)
        tl.addLayout(trow)
        trow2 = QHBoxLayout()
        btn_tex = QPushButton("覆盖 .Tex.sbfres 贴图文件...")
        btn_tex.setObjectName("secondary")
        btn_tex.clicked.connect(self._override_tex)
        btn_texinfo = QPushButton("查看贴图信息")
        btn_texinfo.setObjectName("secondary")
        btn_texinfo.clicked.connect(self._tex_info)
        trow2.addWidget(btn_tex)
        trow2.addWidget(btn_texinfo)
        tl.addLayout(trow2)
        self.lbl_tex = QLabel("模板贴图: 尚未选择模板（导出 sbfres 时会选定模板，其同名 .Tex.sbfres 可被覆盖）")
        self.lbl_tex.setObjectName("Hint")
        self.lbl_tex.setWordWrap(True)
        tl.addWidget(self.lbl_tex)
        rl.addWidget(gt)
        rl.addStretch(1)
        split.addWidget(right)
        split.setSizes([260, 620, 380])
        lay.addWidget(split, 1)

        self._load_model(None)

    # ------------------------------------------------------------ helpers
    def _msg(self, title, text, warn=False):
        if warn:
            QMessageBox.warning(self, title, text)
        else:
            QMessageBox.information(self, title, text)

    def _update_preview(self):
        if self.model is None or not self.model.parts:
            self.preview.set_message("尚未创建模型\n请选择内置模型新建或导入 OBJ")
            self.lbl_model_info.setText("尚未创建模型")
            self.palette.set_colors([])
            return
        V, N, F, C = self.model.merged()
        # per-face textures -> global face index
        self._face_ranges = []
        self._face_total = 0
        face_imgs = {}
        for p in self.model.parts:
            cnt = len(p.triangles)
            self._face_ranges.append((self._face_total, cnt))
            for local, img in p.face_tex.items():
                if 0 <= local < cnt:
                    face_imgs[self._face_total + local] = img
            self._face_total += cnt
        self._sel_faces = {i for i in self._sel_faces if 0 <= i < self._face_total}
        self.preview.set_face_images(face_imgs)
        self.preview.set_selected_faces(self._sel_faces)
        self.preview.set_raw_geometry(V, F, C)
        self.lbl_sel_faces.setText(f"已选面: {len(self._sel_faces)}")
        self.palette.set_colors([p.color for p in self.model.parts])
        if len(V):
            bmin, bmax = V.min(axis=0), V.max(axis=0)
            self.lbl_model_info.setText(
                f"模型: {self.model.name}\n部件: {len(self.model.parts)}　顶点: {len(V)}　三角形: {len(F)}\n"
                f"尺寸: {bmax[0]-bmin[0]:.2f} × {bmax[1]-bmin[1]:.2f} × {bmax[2]-bmin[2]:.2f} m")

    def _reload_parts(self, select: int = 0):
        self.list_parts.blockSignals(True)
        self.list_parts.clear()
        if self.model is not None:
            for p in self.model.parts:
                self.list_parts.addItem(p.name)
        self.list_parts.blockSignals(False)
        if self.model is not None and self.model.parts:
            self.list_parts.setCurrentRow(max(0, min(select, len(self.model.parts) - 1)))
            self._on_part_select(self.list_parts.currentRow())
        else:
            self._cur = -1
            self._load_props(None)
        self._update_preview()

    def _load_model(self, model):
        self.model = model
        self._sel_faces = set()
        self._reload_parts(0)

    # ------------------------------------------------------------ face selection & mesh editing
    def _on_face_mode_toggled(self, checked: bool):
        self.preview.face_pick_mode = checked
        self.preview.update()

    def _on_face_clicked(self, idx: int, additive: bool):
        if additive:
            if idx in self._sel_faces:
                self._sel_faces.remove(idx)
            else:
                self._sel_faces.add(idx)
        else:
            self._sel_faces = {idx}
        self.preview.set_selected_faces(self._sel_faces)
        self.lbl_sel_faces.setText(f"已选面: {len(self._sel_faces)}")

    def _clear_face_sel(self):
        self._sel_faces = set()
        self.preview.set_selected_faces(self._sel_faces)
        self.lbl_sel_faces.setText("已选面: 0")

    def _faces_by_part(self) -> dict[int, list[int]]:
        out: dict[int, list[int]] = {}
        rng = self._face_ranges
        for g in self._sel_faces:
            for pi, (start, cnt) in enumerate(rng):
                if start <= g < start + cnt:
                    out.setdefault(pi, []).append(g - start)
                    break
        return out

    def _finish_mesh_edit(self):
        self._sel_faces = set()
        self._reload_parts(self._cur if self._cur >= 0 else 0)

    def _subdivide_sel(self):
        if self.model is None or not self._sel_faces:
            self._msg("提示", "请先开启「面选择模式」并在 3D 预览中点击选择至少一个面（Shift 可多选）。")
            return
        groups = self._faces_by_part()
        added = 0
        for pi, locals_ in groups.items():
            if pi < len(self.model.parts):
                added += M3.subdivide_faces(self.model.parts[pi], locals_)
        self._finish_mesh_edit()
        self._msg("已完成", f"已在 {len(groups)} 个部件上为 {added} 个所选面添加中心网格点并各拆分为 3 个面。")

    def _extrude_sel(self):
        if self.model is None or not self._sel_faces:
            self._msg("提示", "请先开启「面选择模式」并选择至少一个面。")
            return
        dist = float(self.sp_extrude.value())
        groups = self._faces_by_part()
        cnt = 0
        for pi, locals_ in groups.items():
            if pi < len(self.model.parts):
                cnt += M3.extrude_faces(self.model.parts[pi], locals_, distance=dist)
        self._finish_mesh_edit()
        self._msg("已完成", f"已沿面法线拉伸 {cnt} 个所选面（距离 {dist}），生成顶面与侧面。")

    def _delete_face_sel(self):
        if self.model is None or not self._sel_faces:
            self._msg("提示", "请先选择至少一个面。")
            return
        groups = self._faces_by_part()
        cnt = 0
        for pi, locals_ in groups.items():
            if pi < len(self.model.parts):
                cnt += M3.delete_faces(self.model.parts[pi], locals_)
        self._finish_mesh_edit()
        self._msg("已完成", f"已删除 {cnt} 个所选面。")

    def _assign_face_texture(self):
        if self.model is None or not self._sel_faces:
            self._msg("提示", "请先开启「面选择模式」并选择要覆盖贴图的面。")
            return
        path, _ = QFileDialog.getOpenFileName(self, "选择贴图图片（覆盖到所选面）", "", "图片 (*.png *.jpg *.jpeg *.bmp);;所有文件 (*.*)")
        if not path:
            return
        img = QImage(path)
        if img.isNull():
            self._msg("无效图片", "无法读取该图片文件。", warn=True)
            return
        groups = self._faces_by_part()
        cnt = 0
        for pi, locals_ in groups.items():
            part = self.model.parts[pi]
            for l in locals_:
                part.face_tex[l] = img
                cnt += 1
        self._update_preview()
        self._msg("已覆盖贴图", f"已为 {cnt} 个所选面覆盖贴图（预览显示）；OBJ/sbfres 导出不写入此预览贴图。")

    def _clear_face_texture(self):
        if self.model is None or not self._sel_faces:
            return
        groups = self._faces_by_part()
        for pi, locals_ in groups.items():
            part = self.model.parts[pi]
            for l in locals_:
                part.face_tex.pop(l, None)
        self._update_preview()

    def _on_part_select(self, row: int):
        if self.model is None or row < 0 or row >= len(self.model.parts):
            self._cur = -1
            self._load_props(None)
            return
        self._cur = row
        self._load_props(self.model.parts[row])

    def _load_props(self, part):
        self._load_guard = True
        en = part is not None
        for w in [self.ed_name, self.btn_color] + self.sp_t + self.sp_r + self.sp_s:
            w.setEnabled(en)
        if not en:
            self.ed_name.setText("")
            self.btn_color.setStyleSheet("")
        else:
            self.ed_name.setText(part.name)
            r, g, b = [int(max(0, min(255, x * 255))) for x in part.color]
            self.btn_color.setStyleSheet(f"background-color: rgb({r},{g},{b}); color: {'#000' if (r+g+b) > 380 else '#FFF'};")
            self.btn_color.setText(f"■ 颜色 rgb({r},{g},{b})")
            for i in range(3):
                self.sp_t[i].setValue(float(part.translate[i]))
                self.sp_r[i].setValue(float(part.rotate[i]))
                self.sp_s[i].setValue(max(0.01, float(part.scale[i])))
        self._load_guard = False

    def _apply_prop(self, *_):
        if self._load_guard or self.model is None or self._cur < 0 or self._cur >= len(self.model.parts):
            return
        p = self.model.parts[self._cur]
        p.name = self.ed_name.text().strip() or p.name
        p.translate = tuple(float(sp.value()) for sp in self.sp_t)
        p.rotate = tuple(float(sp.value()) for sp in self.sp_r)
        p.scale = tuple(max(0.01, float(sp.value())) for sp in self.sp_s)
        it = self.list_parts.item(self._cur)
        if it is not None:
            it.setText(p.name)
        self._update_preview()

    # ------------------------------------------------------------ file actions
    def _new_builtin(self):
        kind = self.cmb_builtin.currentData()
        try:
            m = M3.build_builtin(kind)
        except Exception as e:
            self._msg("失败", str(e), warn=True)
            return
        self._load_model(m)

    def _import_obj(self):
        path, _ = QFileDialog.getOpenFileName(self, "导入 OBJ 模型（Blender 可导出 OBJ）", "", "Wavefront OBJ (*.obj);;所有文件 (*.*)")
        if not path:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            m = M3.load_obj(path)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            self._msg("导入失败", f"无法解析 OBJ 文件:\n{e}", warn=True)
            return
        QApplication.restoreOverrideCursor()
        self._load_model(m)
        self._msg("已导入", f"已导入 OBJ: {os.path.basename(path)}\n部件: {len(m.parts)}　顶点: {m.vertex_count}　三角形: {m.triangle_count}")

    def _export_obj(self):
        if self.model is None:
            self._msg("提示", "请先创建或导入模型。")
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出 OBJ（可用 Blender 打开）", (self.model.name or "model") + ".obj", "Wavefront OBJ (*.obj)")
        if not path:
            return
        try:
            M3.export_obj(self.model, path)
        except Exception as e:
            self._msg("导出失败", str(e), warn=True)
            return
        self._msg("已导出", path)

    def _default_model_dir(self) -> str:
        if self.main_win is not None and self.main_win.project and self.main_win.project.romfs_dir:
            d = self.main_win.project.romfs_dir / "Model"
            if d.is_dir():
                return str(d)
        return ""

    def _export_sbfres(self):
        if self.model is None or not self.model.parts:
            self._msg("提示", "请先创建或导入模型。")
            return
        tpl, _ = QFileDialog.getOpenFileName(self, "选择游戏原版 .sbfres 作为模板（保留材质/贴图设置，仅移植几何）", self._default_model_dir(), "BFRES 模型 (*.sbfres);;所有文件 (*.*)")
        if not tpl:
            return
        try:
            raw = open(tpl, "rb").read()
            B.load_bfres(raw)  # validate template parse
        except Exception as e:
            self._msg("模板无效", f"无法解析该模板 BFRES 文件:\n{e}", warn=True)
            return
        V, N, F, C = self.model.merged()
        if len(V) == 0 or len(F) == 0:
            self._msg("提示", "模型没有几何数据。")
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            out = SW.build_sbfres_from_template(raw, V, N, F)
            B.load_bfres(out)  # self-check
        except Exception as e:
            QApplication.restoreOverrideCursor()
            self._msg("生成失败", f"{type(e).__name__}: {e}", warn=True)
            return
        QApplication.restoreOverrideCursor()
        self._template_raw = raw
        self._template_path = tpl
        self._refresh_tex_label()
        stem = os.path.splitext(os.path.basename(tpl))[0]
        out_path, _ = QFileDialog.getSaveFileName(self, "保存生成的 .sbfres", os.path.join(os.path.dirname(tpl), stem + "_edited.sbfres"), "BFRES 模型 (*.sbfres)")
        if not out_path:
            return
        try:
            open(out_path, "wb").write(out)
        except Exception as e:
            self._msg("保存失败", str(e), warn=True)
            return
        self._msg("已生成 sbfres", f"已生成: {out_path}\n\n尺寸: {len(out):,} 字节\n几何: {len(V)} 顶点 / {len(F)} 三角形（全模型合并为单个形状）\n模板: {os.path.basename(tpl)}\n"
                  "说明：模板的材质/骨骼/贴图引用保留，几何重写入新内存池并修补指针与计数；已通过内置 BFRES 解析器校验。游戏内实际加载效果未在真机验证，请先备份原文件。\n"
                  "可在「武器库 / 服装库 / 敌人库」中用“导入模型 (.sbfres)…”替换对应模型。")

    # ------------------------------------------------------------ part ops
    def _add_prim(self):
        if self.model is None:
            self.model = M3.EditableModel("Untitled")
        kind = self.cmb_prim.currentData()
        p = M3.add_primitive(self.model, kind)
        self._reload_parts(len(self.model.parts) - 1)

    def _dup_part(self):
        if self.model is None or self._cur < 0:
            return
        import copy
        p = copy.deepcopy(self.model.parts[self._cur])
        p.name = p.name + "_copy"
        self.model.parts.append(p)
        self._reload_parts(len(self.model.parts) - 1)

    def _del_part(self):
        if self.model is None or self._cur < 0:
            return
        self.model.parts.pop(self._cur)
        self._reload_parts(min(self._cur, len(self.model.parts) - 1))

    def _pick_color(self):
        if self.model is None or self._cur < 0:
            return
        p = self.model.parts[self._cur]
        r, g, b = [int(max(0, min(255, x * 255))) for x in p.color]
        col = QColorDialog.getColor(QColor(r, g, b), self, f"选择颜色 - {p.name}")
        if not col.isValid():
            return
        p.color = (col.redF(), col.greenF(), col.blueF())
        self._load_props(p)
        self._update_preview()

    # ------------------------------------------------------------ texture / color palette
    def _color_from_image(self):
        if self.model is None or self._cur < 0:
            self._msg("提示", "请先选择一个部件。")
            return
        path, _ = QFileDialog.getOpenFileName(self, "选择图片（取其平均色作为部件颜色/贴图色）", "", "图片 (*.png *.jpg *.jpeg *.bmp);;所有文件 (*.*)")
        if not path:
            return
        img = QImage(path)
        if img.isNull():
            self._msg("无效图片", "无法读取该图片文件。", warn=True)
            return
        img2 = img.scaled(16, 16, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).convertToFormat(QImage.Format_RGB32)
        r = g = b = 0
        n = 0
        for y in range(img2.height()):
            for x in range(img2.width()):
                c = QColor(img2.pixel(x, y))
                r += c.red(); g += c.green(); b += c.blue(); n += 1
        p = self.model.parts[self._cur]
        p.color = (r / max(1, n) / 255.0, g / max(1, n) / 255.0, b / max(1, n) / 255.0)
        self._load_props(p)
        self._update_preview()

    def _export_palette_png(self):
        if self.model is None or not self.model.parts:
            self._msg("提示", "请先创建模型。")
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出颜色表 PNG（每列一个部件颜色）", (self.model.name or "palette") + "_palette.png", "PNG 图片 (*.png)")
        if not path:
            return
        n = len(self.model.parts)
        W, H = 64, max(1, n) * 32
        img = QImage(W, H, QImage.Format_RGB32)
        for i, p in enumerate(self.model.parts):
            r, g, b = [int(max(0, min(255, x * 255))) for x in p.color]
            col = QColor(r, g, b)
            for y in range(i * 32, i * 32 + 32):
                for x in range(W):
                    img.setPixel(x, y, col.rgb())
        img.save(path, "PNG")
        self._msg("已导出", path)

    def _tex_rel(self) -> str | None:
        if not self._template_path:
            return None
        d, f = os.path.split(self._template_path)
        stem = os.path.splitext(f)[0]
        return f"Model/{stem}.Tex.sbfres"

    def _refresh_tex_label(self):
        if not self._template_path:
            self.lbl_tex.setText("模板贴图: 尚未选择模板（导出 sbfres 时会选定模板，其同名 .Tex.sbfres 可被覆盖）")
            return
        rel = self._tex_rel()
        status = ""
        if self.main_win is not None and self.main_win.project:
            proj = self.main_win.project
            if proj.is_overlay(rel):
                status = f"（工程覆盖层已覆盖，{len(proj.romfs_overlay[rel]):,} 字节）"
            else:
                try:
                    size = len(proj.read_romfs(rel))
                    status = f"（原版 {size:,} 字节）"
                except Exception:
                    status = "（未找到该贴图文件）"
        self.lbl_tex.setText(f"当前模板: {os.path.basename(self._template_path)}\n对应贴图文件: {rel} {status}")

    def _tex_info(self):
        self._refresh_tex_label()
        rel = self._tex_rel()
        if not rel:
            self._msg("提示", "尚未选择模板。请先执行“导出 sbfres (选模板)…”以确定对应的贴图文件。")
            return
        extra = ""
        if self.main_win is not None and self.main_win.project:
            try:
                raw = self.main_win.project.read_romfs(rel)
                inner, was = F.unwrap(raw)
                extra = f"\n已读取 {rel}: {len(raw):,} 字节（解压后 {len(inner):,}），魔数 {inner[:4]!r}"
            except Exception as e:
                extra = f"\n读取失败: {e}"
        self._msg("贴图信息", f"贴图文件: {rel}\n{self.lbl_tex.text()}{extra}\n\n说明：BotW 的贴图文件为 BFRES/内嵌 BNTX 压缩纹理，本工具暂不解码显示；可在“覆盖 .Tex.sbfres 贴图文件...”中整文件替换（写入工程覆盖层）。")

    def _override_tex(self):
        if not self._template_path:
            self._msg("提示", "请先执行一次“导出 sbfres (选模板)…”以确定要覆盖的 .Tex.sbfres 文件。")
            return
        if self.main_win is None or self.main_win.project is None or not self.main_win.project.romfs_dir:
            self._msg("提示", "覆盖贴图需要先在主界面加载 RomFS 工程。")
            return
        path, _ = QFileDialog.getOpenFileName(self, "选择用于覆盖的 .Tex.sbfres 文件", "", "BFRES 贴图 (*.sbfres);;所有文件 (*.*)")
        if not path:
            return
        try:
            raw = open(path, "rb").read()
            inner, _ = F.unwrap(raw)
            if inner[:4] != b"FRES":
                raise ValueError("不是 BFRES(.Tex.sbfres) 文件")
        except Exception as e:
            self._msg("无效文件", f"{e}", warn=True)
            return
        rel = self._tex_rel()
        self.main_win.project.set_romfs(rel, raw)
        self.main_win.notify_changed()
        self._refresh_tex_label()
        self._msg("已覆盖", f"已用 {os.path.basename(path)} 覆盖 {rel}（写入工程覆盖层，导出/打包时生效）。")
