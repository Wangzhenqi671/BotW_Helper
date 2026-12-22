"""Graphical map spawn editor with full Hyrule map background, tile grid & scatter markers."""
from __future__ import annotations

import math
import re
from pathlib import Path

from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QColor, QBrush, QPen, QPixmap, QPainter
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox, QCompleter, QCheckBox,
    QGraphicsView, QGraphicsScene, QGraphicsEllipseItem, QGraphicsRectItem, QTableWidget,
    QTableWidgetItem, QAbstractItemView, QHeaderView, QLineEdit, QDoubleSpinBox, QFormLayout,
    QGroupBox, QMessageBox, QSplitter, QDialog, QDialogButtonBox, QGridLayout, QFrame,
    QScrollArea, QApplication, QGraphicsPixmapItem, QGraphicsItem,
)

from .. import mapedit as M
from ..weapons import list_weapon_actors

ASSET_MAP = Path(__file__).resolve().parents[1] / "assets" / "hyrule_map.jpg"
WORLD_X0, WORLD_Z0, WORLD_W, WORLD_H = -6000, -5000, 12000, 10000
POINT_R = 24.0

CAT_COLORS = {
    "item": "#52D17C",
    "weapon": "#FF7A7A",
    "chest": "#FFB900",
    "enemy": "#C58AF9",
    "mineral": "#4FC3F7",
    "other": "#B0B0B0",
}
CAT_ORDER = ["chest", "weapon", "item", "mineral", "enemy", "other"]


def _filter_combo(parent=None) -> QComboBox:
    c = QComboBox(parent)
    c.setEditable(True)
    c.setInsertPolicy(QComboBox.NoInsert)
    comp = c.completer()
    if comp is not None:
        comp.setCompletionMode(QCompleter.PopupCompletion)
        comp.setFilterMode(Qt.MatchContains)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
    return c


def _combo_actor(c: QComboBox) -> str:
    t = c.currentText().strip()
    return t.split("  ·  ")[0].strip()


class MapScatterView(QGraphicsView):
    pointClicked = Signal(str, int)
    positionPicked = Signal(float, float)
    regionPicked = Signal(float, float, float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.Antialiasing, True)
        self.setRenderHint(QPainter.SmoothPixmapTransform, True)
        self.setDragMode(QGraphicsView.NoDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setBackgroundBrush(QBrush(QColor("#151515")))
        self._point_items: list[QGraphicsEllipseItem] = []
        self._rebuilding = False
        self.pick_mode = False
        self.region_mode = False
        self._region_p1: tuple[float, float] | None = None
        self._panning = False
        self._pan_last = None
        self._selected_key = None
        sc = self.scene()
        sc.setSceneRect(WORLD_X0, WORLD_Z0, WORLD_W, WORLD_H)
        # background map image (6000x5000 -> world 12000x10000)
        if ASSET_MAP.is_file():
            pm = QPixmap(str(ASSET_MAP))
            if not pm.isNull():
                bg = QGraphicsPixmapItem(pm)
                bg.setScale(WORLD_W / pm.width())
                bg.setPos(WORLD_X0, WORLD_Z0)
                bg.setZValue(-10)
                bg.setTransformationMode(Qt.SmoothTransformation)
                sc.addItem(bg)
        self._tile_rect = QGraphicsRectItem()
        pen = QPen(QColor("#FFD54F"))
        pen.setWidth(2)
        pen.setCosmetic(True)
        self._tile_rect.setPen(pen)
        self._tile_rect.setBrush(QBrush(QColor(255, 213, 79, 28)))
        self._tile_rect.setZValue(-5)
        self._tile_rect.setVisible(False)
        sc.addItem(self._tile_rect)
        self._region_rect = QGraphicsRectItem()
        rpen = QPen(QColor("#00E5A0"))
        rpen.setWidth(2)
        rpen.setCosmetic(True)
        self._region_rect.setPen(rpen)
        self._region_rect.setBrush(QBrush(QColor(0, 229, 160, 42)))
        self._region_rect.setZValue(3)
        self._region_rect.setVisible(False)
        sc.addItem(self._region_rect)
        sc.selectionChanged.connect(self._on_scene_selection)

    def set_region_rect(self, x0: float, z0: float, x1: float, z1: float, visible: bool = True):
        self._region_rect.setRect(min(x0, x1), min(z0, z1), abs(x1 - x0), abs(z1 - z0))
        self._region_rect.setVisible(visible)

    def cancel_region(self):
        self.region_mode = False
        self._region_p1 = None
        self._region_rect.setVisible(False)

    def set_tile_rect(self, tile: str | None):
        if not tile:
            self._tile_rect.setVisible(False)
            return
        m = re.fullmatch(r"([A-Z])-(\d+)", tile)
        if not m:
            self._tile_rect.setVisible(False)
            return
        r = ord(m.group(1)) - ord("A")
        c = int(m.group(2))
        x0 = -5000 + r * 1000
        z0 = -4000 + (c - 1) * 1000
        self._tile_rect.setRect(x0, z0, 1000, 1000)
        self._tile_rect.setVisible(True)

    def set_points(self, points: list, selected_key=None):
        sc = self.scene()
        self._rebuilding = True
        sc.blockSignals(True)
        for it in self._point_items:
            sc.removeItem(it)
        self._point_items = []
        self._selected_key = selected_key
        for item in points:
            tile, idx, x, y, z, name, cat, tip = item
            it = QGraphicsEllipseItem()
            it.setFlag(QGraphicsItem.ItemIgnoresTransformations, True)
            it.setPos(x, z)
            it.setBrush(QBrush(QColor(CAT_COLORS.get(cat, "#B0B0B0"))))
            pen = QPen(QColor("#FFFFFF") if cat == "chest" else QColor(20, 20, 20, 160))
            pen.setWidth(1.2 if cat == "chest" else 0.8)
            pen.setCosmetic(True)
            it.setPen(pen)
            it.setFlag(QGraphicsEllipseItem.ItemIsSelectable, True)
            it.setData(0, (tile, idx))
            it.setToolTip(tip)
            it.setZValue(1)
            if selected_key is not None and (tile, idx) == selected_key:
                p2 = QPen(QColor("#FFFFFF"))
                p2.setWidth(2.2)
                p2.setCosmetic(True)
                it.setPen(p2)
                it.setZValue(2)
                it.setSelected(True)
            sc.addItem(it)
            self._point_items.append(it)
        self._update_point_sizes()
        sc.blockSignals(False)
        self._rebuilding = False

    def _update_point_sizes(self):
        """Keep markers at a constant on-screen pixel size (grow slightly when zoomed in) so
        zooming in never magnifies overlapping dots."""
        scale = abs(self.transform().m11()) or 0.04
        ratio = max(scale / 0.04, 1e-3)
        r = 1.9 + 1.15 * math.log10(ratio)
        r = max(1.6, min(4.2, r))
        for it in self._point_items:
            it.setRect(-r, -r, r * 2.0, r * 2.0)

    def _on_scene_selection(self):
        if self._rebuilding:
            return
        items = self.scene().selectedItems()
        sel = [it for it in items if isinstance(it, QGraphicsEllipseItem)]
        for it in self._point_items:
            if it not in sel:
                pen = QPen(QColor(20, 20, 20, 160))
                pen.setWidth(0.8)
                pen.setCosmetic(True)
                it.setPen(pen)
                it.setZValue(1)
        if not sel:
            return
        it = sel[0]
        p = QPen(QColor("#FFFFFF"))
        p.setWidth(2.2)
        p.setCosmetic(True)
        it.setPen(p)
        it.setZValue(2)
        key = it.data(0)
        if key:
            self._selected_key = tuple(key)
            self.pointClicked.emit(key[0], int(key[1]))

    def wheelEvent(self, e):
        factor = 1.18 if e.angleDelta().y() > 0 else 1 / 1.18
        self.scale(factor, factor)
        self._update_point_sizes()
        e.accept()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._update_point_sizes()

    def mousePressEvent(self, e):
        if e.button() == Qt.MiddleButton:
            self._panning = True
            self._pan_last = e.position()
            self.setCursor(Qt.ClosedHandCursor)
            e.accept()
            return
        if e.button() == Qt.LeftButton and self.pick_mode:
            p = self.mapToScene(e.position().toPoint())
            self.positionPicked.emit(float(p.x()), float(p.y()))
            e.accept()
            return
        if e.button() == Qt.LeftButton and self.region_mode:
            p = self.mapToScene(e.position().toPoint())
            x, z = float(p.x()), float(p.y())
            if self._region_p1 is None:
                self._region_p1 = (x, z)
                self.set_region_rect(x, z, x, z, True)
            else:
                x0, z0 = self._region_p1
                self._region_p1 = None
                self.region_mode = False
                self.set_region_rect(x0, z0, x, z, True)
                self.regionPicked.emit(x0, z0, x, z)
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._panning and self._pan_last is not None:
            delta = e.position() - self._pan_last
            self._pan_last = e.position()
            h = self.horizontalScrollBar()
            v = self.verticalScrollBar()
            h.setValue(h.value() - int(delta.x()))
            v.setValue(v.value() - int(delta.y()))
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MiddleButton and self._panning:
            self._panning = False
            self.unsetCursor()
            e.accept()
            return
        super().mouseReleaseEvent(e)


class AddSpawnDialog(QDialog):
    def __init__(self, page, preset_actor: str | None = None, preset_pos: tuple[float, float, float] | None = None):
        super().__init__(page)
        self.page = page
        self.setWindowTitle("新增地图生成点")
        self.resize(540, 400)
        self.actor = ""
        self.drop_actor = ""
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("<b>在地图上放置新的生成点</b>"))
        hint = QLabel("选择类别与对象（对象列表已显示中文名），填写世界坐标（约 1 单位 ≈ 1 米）。可参考背景地图上现有标记的位置；创建后还可用“在地图上点选位置”微调 X/Z，或直接改 Y 高度。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        form = QFormLayout()
        self.cmb_cat = QComboBox()
        for cat in ("item", "weapon", "chest", "mineral", "enemy"):
            self.cmb_cat.addItem(M.CATEGORY_LABELS[cat], cat)
        self.cmb_cat.currentIndexChanged.connect(self._fill_actors)
        form.addRow("类别:", self.cmb_cat)
        self.cmb_actor = _filter_combo()
        form.addRow("对象:", self.cmb_actor)
        lay.addLayout(form)
        self.lbl_info = QLabel("")
        self.lbl_info.setObjectName("Hint")
        self.lbl_info.setWordWrap(True)
        lay.addWidget(self.lbl_info)
        form2 = QFormLayout()
        self.sp_x = QDoubleSpinBox(); self.sp_y = QDoubleSpinBox(); self.sp_z = QDoubleSpinBox()
        for sp in (self.sp_x, self.sp_y, self.sp_z):
            sp.setDecimals(2)
            sp.setRange(-8000, 8000)
        if preset_pos:
            self.sp_x.setValue(preset_pos[0]); self.sp_y.setValue(preset_pos[1]); self.sp_z.setValue(preset_pos[2])
        form2.addRow("X:", self.sp_x)
        form2.addRow("Y (高度):", self.sp_y)
        form2.addRow("Z:", self.sp_z)
        lay.addLayout(form2)
        self.w_drop = QWidget()
        dl = QHBoxLayout(self.w_drop)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.addWidget(QLabel("宝箱内容:"))
        self.cmb_drop = _filter_combo()
        dl.addWidget(self.cmb_drop, 1)
        lay.addWidget(self.w_drop)
        self._fill_drop_candidates()
        self.cmb_cat.currentIndexChanged.connect(self._toggle_drop)
        self.cmb_actor.currentTextChanged.connect(self._update_info)
        self._fill_actors()
        if preset_actor:
            self._preset(preset_actor)
        self._toggle_drop()
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("放置")
        bb.button(QDialogButtonBox.Cancel).setText("取消")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _preset(self, actor: str):
        cat = M.obj_category(actor)
        idx = self.cmb_cat.findData(cat)
        if idx >= 0:
            self.cmb_cat.setCurrentIndex(idx)
            self._fill_actors()
        for i in range(self.cmb_actor.count()):
            if _combo_actor_text(self.cmb_actor.itemText(i)) == actor:
                self.cmb_actor.setCurrentIndex(i)
                break
        else:
            self.cmb_actor.setCurrentText(actor)

    def _fill_drop_candidates(self):
        try:
            cands = M.drop_actor_candidates(self.page.win.project)
        except Exception:
            cands = []
        msgs = self.page.win.get_message_db()
        self.cmb_drop.clear()
        items = []
        for a in cands:
            d = msgs.display_name(a)
            items.append(f"{a}  ·  {d}" if d and d != a else a)
        self.cmb_drop.addItems(items)
        self.cmb_drop.setCurrentText("Item_Ore_B")

    def _fill_actors(self):
        cat = self.cmb_cat.currentData()
        self.cmb_actor.clear()
        items = []
        for actor in self.page.actor_candidates(cat):
            disp = self.page.display_name(actor)
            items.append(f"{actor}  ·  {disp}" if disp and disp != actor else actor)
        self.cmb_actor.addItems(items)
        if items:
            self.cmb_actor.setCurrentIndex(0)
        self._update_info()

    def _update_info(self):
        cat = self.cmb_cat.currentData()
        actor = _combo_actor(self.cmb_actor)
        disp = self.page.display_name(actor)
        if cat == "chest":
            self.lbl_info.setText(f"宝箱：{disp}。下方选择宝箱内容物（DropActor，即开启/破坏后获得的物品或武器）。")
        elif cat == "weapon":
            self.lbl_info.setText(f"武器：{disp}。会在地图上生成一把可拾取的武器。")
        else:
            self.lbl_info.setText(f"{M.CATEGORY_LABELS.get(cat, '')}：{disp}。生成后可在右侧编辑坐标与参数。")

    def _toggle_drop(self):
        self.w_drop.setVisible(self.cmb_cat.currentData() == "chest")

    def _ok(self):
        self.actor = _combo_actor(self.cmb_actor)
        if not self.actor:
            QMessageBox.warning(self, "提示", "请选择/输入对象。")
            return
        self.drop_actor = _combo_actor(self.cmb_drop) if self.cmb_cat.currentData() == "chest" else ""
        self.accept()

    def coords(self) -> tuple[float, float, float]:
        return (self.sp_x.value(), self.sp_y.value(), self.sp_z.value())


def _combo_actor_text(text: str) -> str:
    return text.split("  ·  ")[0].strip()


class RegionBatchDialog(QDialog):
    """Batch edit for all visible-category spawn points inside a world-coordinate rectangle."""

    def __init__(self, page, count: int, scope: str, rect: tuple[float, float, float, float]):
        super().__init__(page)
        self.page = page
        self.setWindowTitle("区域批量编辑")
        self.resize(560, 380)
        self.result: dict | None = None
        x0, z0, x1, z1 = rect
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(f"<b>区域批量编辑</b>　范围: X [{x0:.0f}, {x1:.0f}]　Z [{z0:.0f}, {z1:.0f}]"))
        lbl = QLabel(f"在 {scope} 的当前可见类别中，区域内共找到 <b>{count}</b> 个生成点。")
        lbl.setObjectName("Hint")
        lbl.setWordWrap(True)
        lay.addWidget(lbl)
        form = QFormLayout()
        self.cmb_op = QComboBox()
        self.cmb_op.addItem("批量删除这些生成点", "delete")
        self.cmb_op.addItem("批量平移 (ΔX, ΔY, ΔZ)", "move")
        self.cmb_op.addItem("批量更换对象 Actor", "set_actor")
        self.cmb_op.addItem("批量设置宝箱内容 (DropActor)", "set_drop")
        self.cmb_op.currentIndexChanged.connect(self._on_op)
        form.addRow("操作:", self.cmb_op)
        lay.addLayout(form)

        self.w_move = QWidget()
        fm = QFormLayout(self.w_move)
        fm.setContentsMargins(0, 0, 0, 0)
        self.sp_dx = QDoubleSpinBox(); self.sp_dy = QDoubleSpinBox(); self.sp_dz = QDoubleSpinBox()
        for sp in (self.sp_dx, self.sp_dy, self.sp_dz):
            sp.setDecimals(2)
            sp.setRange(-5000, 5000)
        fm.addRow("ΔX:", self.sp_dx)
        fm.addRow("ΔY:", self.sp_dy)
        fm.addRow("ΔZ:", self.sp_dz)
        lay.addWidget(self.w_move)

        self.w_actor = QWidget()
        fa = QFormLayout(self.w_actor)
        fa.setContentsMargins(0, 0, 0, 0)
        self.cmb_cat = QComboBox()
        for cat in ("item", "weapon", "chest", "mineral", "enemy"):
            self.cmb_cat.addItem(M.CATEGORY_LABELS[cat], cat)
        self.cmb_cat.currentIndexChanged.connect(self._fill_actors)
        self.cmb_actor = _filter_combo()
        fa.addRow("类别:", self.cmb_cat)
        fa.addRow("新对象:", self.cmb_actor)
        lay.addWidget(self.w_actor)

        self.w_drop = QWidget()
        fd = QFormLayout(self.w_drop)
        fd.setContentsMargins(0, 0, 0, 0)
        self.cmb_drop = _filter_combo()
        try:
            msgs = page.win.get_message_db()
            items = []
            for a in M.drop_actor_candidates(page.win.project):
                d = msgs.display_name(a)
                items.append(f"{a}  ·  {d}" if d and d != a else a)
            self.cmb_drop.addItems(items)
            self.cmb_drop.setCurrentText("Item_Ore_B")
        except Exception:
            pass
        fd.addRow("宝箱内容 DropActor:", self.cmb_drop)
        lay.addWidget(self.w_drop)

        self.lbl_info = QLabel("")
        self.lbl_info.setObjectName("Hint")
        self.lbl_info.setWordWrap(True)
        lay.addWidget(self.lbl_info)

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("执行")
        bb.button(QDialogButtonBox.Cancel).setText("取消")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._fill_actors()
        self._on_op()

    def _fill_actors(self):
        cat = self.cmb_cat.currentData()
        self.cmb_actor.clear()
        items = []
        for actor in self.page.actor_candidates(cat):
            disp = self.page.display_name(actor)
            items.append(f"{actor}  ·  {disp}" if disp and disp != actor else actor)
        self.cmb_actor.addItems(items)

    def _on_op(self):
        op = self.cmb_op.currentData()
        self.w_move.setVisible(op == "move")
        self.w_actor.setVisible(op == "set_actor")
        self.w_drop.setVisible(op == "set_drop")
        if op == "delete":
            self.lbl_info.setText("将删除区域内的这些生成点（写入各自地图瓦片覆盖层）。")
        elif op == "move":
            self.lbl_info.setText("把这些生成点的坐标各自加上 (ΔX, ΔY, ΔZ)。")
        elif op == "set_actor":
            self.lbl_info.setText("把这些生成点统一替换为新对象（参数模板取同瓦片内同名对象或默认模板）。")
        else:
            self.lbl_info.setText("只对区域内的宝箱 (TBox*) 生效：统一修改其宝箱内容物 DropActor。")
        self.adjustSize()

    def _ok(self):
        op = self.cmb_op.currentData()
        res = {"op": op}
        if op == "move":
            res.update({"dx": self.sp_dx.value(), "dy": self.sp_dy.value(), "dz": self.sp_dz.value()})
        elif op == "set_actor":
            name = _combo_actor(self.cmb_actor)
            if not name:
                QMessageBox.warning(self, "提示", "请选择新对象。")
                return
            res["name"] = name
        elif op == "set_drop":
            drop = _combo_actor(self.cmb_drop)
            if not drop:
                QMessageBox.warning(self, "提示", "请选择宝箱内容物。")
                return
            res["drop"] = drop
        self.result = res
        self.accept()


class MapPage(QWidget):
    def __init__(self, win):
        super().__init__(win)
        self.setObjectName("Page")
        self.win = win
        self.tile: M.MapTile | None = None
        self.tile_name: str | None = None
        self.selected_obj = None
        self._objs_table_idx: list[int] = []
        self._tile_buttons: dict[str, QPushButton] = {}
        self._actor_cache: dict[str, list[str]] = {}
        self._tile_cache: dict[str, M.MapTile] = {}
        self._cat_visible: dict[str, bool] = {"chest": True, "weapon": True, "item": True, "mineral": True, "enemy": False, "other": False}
        self._proj = None
        self._first_fit_done = False
        self._build_ui()

    # ------------------------------------------------------------ UI
    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 14, 24, 12)
        lay.setSpacing(8)
        top = QHBoxLayout()
        btn_back = QPushButton("主页")
        btn_back.setObjectName("tileBack")
        btn_back.clicked.connect(lambda: self.win.show_page("home"))
        top.addWidget(btn_back)
        top.addSpacing(10)
        title = QLabel("地图编辑器（物品 / 武器 / 宝箱生成点）")
        title.setObjectName("PageTitle")
        top.addWidget(title, 1)
        self.lbl_tile_info = QLabel("")
        self.lbl_tile_info.setObjectName("Hint")
        top.addWidget(self.lbl_tile_info)
        lay.addLayout(top)
        hint = QLabel("背景为海拉鲁全图（与游戏世界坐标对应）。中间地图：滚轮缩放、中键拖动、左键选择生成点、勾选“在地图上点选位置”后左键拾取坐标；黄色方框为当前瓦片。左侧选择瓦片(80 个)与显示类别；勾选“显示全图所有生成点”可在地图全图上显示所有瓦片的点，点击任意点会切换并选中它。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        split = QSplitter(Qt.Horizontal)
        # -------- left
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 6, 0)
        lbl = QLabel("地图瓦片 (MainField)")
        lbl.setObjectName("CardTitle")
        ll.addWidget(lbl)
        self.tile_grid_host = QWidget()
        self.tile_grid = QGridLayout(self.tile_grid_host)
        self.tile_grid.setSpacing(3)
        self.tile_grid.setContentsMargins(0, 0, 0, 0)
        self.tile_scroll = QScrollArea()
        self.tile_scroll.setWidgetResizable(True)
        self.tile_scroll.setFrameShape(QFrame.NoFrame)
        self.tile_scroll.setWidget(self.tile_grid_host)
        self.tile_scroll.setFixedHeight(310)
        ll.addWidget(self.tile_scroll)
        lbl2 = QLabel("显示类别")
        lbl2.setObjectName("CardTitle")
        ll.addWidget(lbl2)
        self.cat_checks: dict[str, QCheckBox] = {}
        for cat in CAT_ORDER:
            cb = QCheckBox(f"{M.CATEGORY_LABELS[cat]}  ({cat})")
            cb.setChecked(self._cat_visible[cat])
            cb.toggled.connect(lambda v, c=cat: self._on_cat_toggle(c, v))
            self.cat_checks[cat] = cb
            ll.addWidget(cb)
        self.chk_all = QCheckBox("显示全图所有生成点 (80 瓦片)")
        self.chk_all.toggled.connect(self._on_all_toggled)
        ll.addWidget(self.chk_all)
        self.btn_click_add = QPushButton("点击地图添加生成点")
        self.btn_click_add.setCheckable(True)
        self.btn_click_add.setToolTip("开启后：在地图上左键点击某位置，自动读取 X/Z 坐标并估算 Y，弹出新增生成点对话框。")
        self.btn_click_add.toggled.connect(self._on_click_add_toggled)
        ll.addWidget(self.btn_click_add)
        self.btn_region = QPushButton("框选区域批量编辑")
        self.btn_region.setCheckable(True)
        self.btn_region.setToolTip("开启后：在地图上依次点击矩形的两个对角点，对区域内（当前显示类别）生成点批量删除/平移/换对象/改宝箱内容。")
        self.btn_region.toggled.connect(self._on_region_toggled)
        ll.addWidget(self.btn_region)
        legend = QLabel("滚轮：缩放　·　中键拖动：平移\n左键：选择生成点　·　黄色框：当前瓦片\n绿框：批量编辑选区")
        legend.setObjectName("Hint")
        ll.addWidget(legend)
        ll.addStretch(1)
        split.addWidget(left)

        # -------- center
        center = QWidget()
        cl = QVBoxLayout(center)
        cl.setContentsMargins(0, 0, 0, 0)
        self.view = MapScatterView()
        self.view.pointClicked.connect(self._on_point_clicked)
        self.view.positionPicked.connect(self._on_view_left_click)
        self.view.regionPicked.connect(self._on_region_selected)
        cl.addWidget(self.view, 1)
        row_fit = QHBoxLayout()
        self.btn_fit = QPushButton("全图")
        self.btn_fit.setObjectName("secondary")
        self.btn_fit.clicked.connect(self._fit_map)
        self.btn_fit_tile = QPushButton("定位当前瓦片")
        self.btn_fit_tile.setObjectName("secondary")
        self.btn_fit_tile.clicked.connect(self._fit_tile)
        row_fit.addWidget(self.btn_fit)
        row_fit.addWidget(self.btn_fit_tile)
        cl.addLayout(row_fit)
        split.addWidget(center)

        # -------- right
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(6, 0, 0, 0)
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("筛选名称 / 坐标...")
        self.ed_search.textChanged.connect(self._populate_table)
        rl.addWidget(self.ed_search)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["类型", "对象", "X", "Z"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._on_table_select)
        self.table.setMinimumHeight(160)
        rl.addWidget(self.table, 1)

        gb = QGroupBox("编辑选中生成点")
        gl = QVBoxLayout(gb)
        self.lbl_sel = QLabel("（未选择）")
        self.lbl_sel.setObjectName("CardTitle")
        self.lbl_sel.setWordWrap(True)
        gl.addWidget(self.lbl_sel)
        form = QFormLayout()
        self.cmb_obj = _filter_combo()
        form.addRow("对象:", self.cmb_obj)
        self.sp_x = QDoubleSpinBox(); self.sp_y = QDoubleSpinBox(); self.sp_z = QDoubleSpinBox()
        for sp in (self.sp_x, self.sp_y, self.sp_z):
            sp.setDecimals(2)
            sp.setRange(-8000, 8000)
        form.addRow("X:", self.sp_x)
        form.addRow("Y (高度):", self.sp_y)
        form.addRow("Z:", self.sp_z)
        self.w_drop = QWidget()
        dl = QHBoxLayout(self.w_drop)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.addWidget(QLabel("宝箱内容:"))
        self.cmb_drop = _filter_combo()
        dl.addWidget(self.cmb_drop, 1)
        form.addRow(self.w_drop)
        gl.addLayout(form)
        self.btn_pick = QPushButton("在地图上点选位置")
        self.btn_pick.setCheckable(True)
        self.btn_pick.toggled.connect(self._on_pick_toggled)
        gl.addWidget(self.btn_pick)
        r = QHBoxLayout()
        self.btn_apply = QPushButton("应用修改")
        self.btn_apply.clicked.connect(self._apply_edit)
        self.btn_del = QPushButton("删除生成点")
        self.btn_del.setObjectName("danger")
        self.btn_del.clicked.connect(self._delete_selected)
        r.addWidget(self.btn_apply)
        r.addWidget(self.btn_del)
        gl.addLayout(r)
        rl.addWidget(gb)

        r2 = QHBoxLayout()
        self.btn_add = QPushButton("新增生成点...")
        self.btn_add.clicked.connect(lambda: self._open_add_dialog())
        self.btn_revert = QPushButton("恢复原版瓦片")
        self.btn_revert.setObjectName("secondary")
        self.btn_revert.clicked.connect(self._revert_tile)
        r2.addWidget(self.btn_add)
        r2.addWidget(self.btn_revert)
        rl.addLayout(r2)
        split.addWidget(right)
        split.setSizes([420, 500, 360])
        lay.addWidget(split, 1)
        self._set_editor_enabled(False)

    # ------------------------------------------------------------ project / tiles
    def on_show(self):
        proj = self.win.project
        if proj is not self._proj:
            self._proj = proj
            self._actor_cache.clear()
            self._tile_cache.clear()
            self._first_fit_done = False
            self._build_tiles()
            tiles = M.list_tiles(proj) if proj and proj.romfs_dir else []
            if tiles and self.tile_name not in tiles:
                self.load_tile(tiles[0])

    def refresh(self):
        proj = self.win.project
        if proj is not None and proj is not self._proj:
            self.on_show()

    def _build_tiles(self):
        while self.tile_grid.count():
            it = self.tile_grid.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self._tile_buttons.clear()
        proj = self.win.project
        if proj is None or not proj.romfs_dir:
            return
        tiles = M.list_tiles(proj)
        rows = sorted({t.split("-")[0] for t in tiles if "-" in t})
        cols = sorted({int(t.split("-")[1]) for t in tiles if "-" in t})
        tset = set(tiles)
        for i, row in enumerate(rows):
            for j, col in enumerate(cols):
                name = f"{row}-{col}"
                if name not in tset:
                    continue
                b = QPushButton(name)
                b.setCheckable(True)
                b.setFixedSize(40, 24)
                b.clicked.connect(lambda checked=False, n=name: self.load_tile(n))
                self.tile_grid.addWidget(b, i, j)
                self._tile_buttons[name] = b

    def _update_tile_buttons(self):
        proj = self.win.project
        for name, b in self._tile_buttons.items():
            sel = name == self.tile_name
            mod = proj is not None and (proj.is_overlay(M.tile_rel(name)) or (name in self._tile_cache and self._tile_cache[name].modified))
            b.setChecked(sel)
            if sel:
                b.setStyleSheet("background-color:#0078D7; color:#FFF; font-weight:600; border:none; padding:2px;")
            elif mod:
                b.setStyleSheet("background-color:#4A3F1E; color:#FFD54F; border:1px solid #FFB900; padding:2px;")
            else:
                b.setStyleSheet("background-color:#333333; color:#DDD; border:none; padding:2px;")

    def _get_tile(self, name: str) -> M.MapTile:
        t = self._tile_cache.get(name)
        if t is None:
            t = M.MapTile(self.win.project, name)
            self._tile_cache[name] = t
        return t

    def load_tile(self, name: str):
        proj = self.win.project
        if proj is None:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.tile = self._get_tile(name)
            self.tile_name = name
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "加载失败", f"读取地图瓦片 {name} 失败: {e}")
            return
        QApplication.restoreOverrideCursor()
        self.selected_obj = None
        self.view.set_tile_rect(name)
        self._rebuild_scatter()
        self._populate_table()
        self._update_tile_buttons()
        self._set_editor_enabled(False)
        total = len(self.tile.objs)
        mod = "  ·  已修改" if self.tile.modified else ""
        self.lbl_tile_info.setText(f"当前瓦片: {name}  ·  对象 {total} 个{mod}")
        if not self._first_fit_done:
            self._first_fit_done = True
            QTimer.singleShot(60, self._fit_map)

    def _fit_map(self):
        sc = self.view.scene()
        self.view.fitInView(sc.sceneRect(), Qt.KeepAspectRatio)
        self.view._update_point_sizes()

    def _fit_tile(self):
        if not self.tile_name:
            return
        m = re.fullmatch(r"([A-Z])-(\d+)", self.tile_name)
        if not m:
            return
        r = ord(m.group(1)) - ord("A")
        c = int(m.group(2))
        x0 = -5000 + r * 1000
        z0 = -4000 + (c - 1) * 1000
        from PySide6.QtCore import QRectF

        self.view.fitInView(QRectF(x0 - 150, z0 - 150, 1300, 1300), Qt.KeepAspectRatio)
        self.view._update_point_sizes()

    # ------------------------------------------------------------ scatter & table
    def _rebuild_scatter(self):
        pts = []
        selected_key = None
        show_all = self.chk_all.isChecked()
        if show_all:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                tiles = M.list_tiles(self.win.project) if self.win.project and self.win.project.romfs_dir else []
                for tn in tiles:
                    try:
                        t = self._get_tile(tn)
                    except Exception:
                        continue
                    for idx, o in enumerate(t.objs):
                        name = M.obj_name(o)
                        cat = M.obj_category(name)
                        if not self._cat_visible.get(cat, False):
                            continue
                        x, y, z = M.obj_pos(o)
                        disp = self.display_name(name)
                        tip = (f"[{tn}] {name}" + (f"（{disp}）" if disp != name else "") +
                               f"\n类别: {M.CATEGORY_LABELS.get(cat, cat)}\nX {x:.1f}  Y {y:.1f}  Z {z:.1f}\n左键选择（切换瓦片）")
                        pts.append((tn, idx, x, y, z, name, cat, tip))
            finally:
                QApplication.restoreOverrideCursor()
            if self.tile is not None and self.selected_obj is not None:
                try:
                    si = next(i for i, o in enumerate(self.tile.objs) if o is self.selected_obj)
                    selected_key = (self.tile_name, si)
                except StopIteration:
                    pass
        elif self.tile is not None:
            for idx, o in enumerate(self.tile.objs):
                name = M.obj_name(o)
                cat = M.obj_category(name)
                if not self._cat_visible.get(cat, False):
                    continue
                x, y, z = M.obj_pos(o)
                disp = self.display_name(name)
                tip = (f"{name}" + (f"（{disp}）" if disp != name else "") +
                       f"\n类别: {M.CATEGORY_LABELS.get(cat, cat)}\nX {x:.1f}  Y {y:.1f}  Z {z:.1f}\n左键选择")
                pts.append((self.tile_name, idx, x, y, z, name, cat, tip))
            if self.selected_obj is not None:
                try:
                    si = next(i for i, o in enumerate(self.tile.objs) if o is self.selected_obj)
                    selected_key = (self.tile_name, si)
                except StopIteration:
                    pass
        self.view.set_points(pts, selected_key)

    def _visible_objects(self) -> list[int]:
        if self.tile is None:
            return []
        q = self.ed_search.text().strip().lower()
        out = []
        for idx, o in enumerate(self.tile.objs):
            name = M.obj_name(o)
            cat = M.obj_category(name)
            if not self._cat_visible.get(cat, False):
                continue
            if q:
                x, _, z = M.obj_pos(o)
                disp = self.display_name(name)
                hay = f"{name} {disp} {x:.0f} {z:.0f}".lower()
                if q not in hay:
                    continue
            out.append(idx)
        return out

    def _populate_table(self):
        self._objs_table_idx = self._visible_objects()
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        if self.tile is not None:
            for idx in self._objs_table_idx:
                o = self.tile.objs[idx]
                name = M.obj_name(o)
                cat = M.obj_category(name)
                x, y, z = M.obj_pos(o)
                i = self.table.rowCount()
                self.table.insertRow(i)
                disp = self.display_name(name)
                label = f"{disp}（{name}）" if disp != name else name
                cells = [M.CATEGORY_LABELS.get(cat, cat), label, f"{x:.1f}", f"{z:.1f}"]
                for c, v in enumerate(cells):
                    it = QTableWidgetItem(v)
                    if c == 0:
                        it.setForeground(QColor(CAT_COLORS.get(cat, "#FFFFFF")))
                    if c == 1:
                        it.setData(Qt.UserRole, idx)
                    self.table.setItem(i, c, it)
        self.table.blockSignals(False)
        if self.selected_obj is not None and self.tile is not None:
            try:
                idx = next(i for i, o in enumerate(self.tile.objs) if o is self.selected_obj)
            except StopIteration:
                idx = None
            if idx is not None and idx in self._objs_table_idx:
                row = self._objs_table_idx.index(idx)
                self.table.blockSignals(True)
                self.table.selectRow(row)
                self.table.blockSignals(False)

    # ------------------------------------------------------------ selection & editor
    def _set_editor_enabled(self, en: bool):
        for w in (self.cmb_obj, self.sp_x, self.sp_y, self.sp_z, self.cmb_drop, self.btn_pick, self.btn_apply, self.btn_del):
            w.setEnabled(en)
        self.btn_revert.setEnabled(bool(self.tile and (self.tile.modified or self.win.project.is_overlay(M.tile_rel(self.tile_name)))))

    def _select_object(self, o):
        self.selected_obj = o
        if o is None or self.tile is None:
            self._set_editor_enabled(False)
            self.lbl_sel.setText("（未选择）")
            return
        self._set_editor_enabled(True)
        name = M.obj_name(o)
        cat = M.obj_category(name)
        x, y, z = M.obj_pos(o)
        disp = self.display_name(name)
        self.lbl_sel.setText((f"{disp}  ({name})" if disp != name else name) + f"  ·  {M.CATEGORY_LABELS.get(cat, cat)}")
        cands = self.actor_candidates(cat)
        self.cmb_obj.blockSignals(True)
        self.cmb_obj.clear()
        for c in cands:
            d = self.display_name(c)
            self.cmb_obj.addItem(f"{c}  ·  {d}" if d and d != c else c)
        idx = -1
        for i in range(self.cmb_obj.count()):
            if _combo_actor_text(self.cmb_obj.itemText(i)) == name:
                idx = i
                break
        if idx < 0:
            self.cmb_obj.insertItem(0, f"{name}  ·  {disp}" if disp != name else name)
            idx = 0
        self.cmb_obj.setCurrentIndex(idx)
        self.cmb_obj.blockSignals(False)
        self.sp_x.setValue(x)
        self.sp_y.setValue(y)
        self.sp_z.setValue(z)
        is_chest = cat == "chest"
        self.w_drop.setVisible(is_chest)
        if is_chest:
            params = o.get("!Parameters")
            cur = str(params.get("DropActor")) if params is not None and params.get("DropActor") is not None else "Item_Ore_B"
            if self.cmb_drop.count() == 0:
                items = []
                for a in M.drop_actor_candidates(self.win.project):
                    d = self.display_name(a)
                    items.append(f"{a}  ·  {d}" if d and d != a else a)
                self.cmb_drop.addItems(items)
                self.cmb_drop.setCurrentText(cur)
            else:
                found = False
                for i in range(self.cmb_drop.count()):
                    if _combo_actor_text(self.cmb_drop.itemText(i)) == cur:
                        self.cmb_drop.setCurrentIndex(i)
                        found = True
                        break
                if not found:
                    self.cmb_drop.setCurrentText(cur)
        self.btn_pick.setChecked(False)

    def _on_point_clicked(self, tile: str, idx: int):
        if tile != self.tile_name:
            self.load_tile(tile)
        if self.tile is None or idx < 0 or idx >= len(self.tile.objs):
            return
        o = self.tile.objs[idx]
        self.selected_obj = o
        self._populate_table()
        self._select_object(o)
        self._rebuild_scatter()
        # scroll view to the clicked point gently
        x, y, z = M.obj_pos(o)
        self.view.centerOn(x, z)

    def _on_table_select(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self._objs_table_idx) or self.tile is None:
            return
        idx = self._objs_table_idx[row]
        o = self.tile.objs[idx]
        if o is self.selected_obj:
            return
        self.selected_obj = o
        self._select_object(o)
        self.view._selected_key = (self.tile_name, idx)
        self.view.scene().blockSignals(True)
        self.view.scene().clearSelection()
        for it in self.view._point_items:
            k = it.data(0)
            if k and tuple(k) == (self.tile_name, idx):
                it.setSelected(True)
                pen = QPen(QColor("#FFFFFF"))
                pen.setWidth(3)
                pen.setCosmetic(True)
                it.setPen(pen)
                it.setZValue(2)
                self.view.centerOn(it)
            else:
                pen = QPen(QColor(20, 20, 20, 160))
                pen.setWidth(1.0)
                pen.setCosmetic(True)
                it.setPen(pen)
                it.setZValue(1)
        self.view.scene().blockSignals(False)

    def _on_cat_toggle(self, cat: str, val: bool):
        self._cat_visible[cat] = val
        self._rebuild_scatter()
        self._populate_table()

    def _on_all_toggled(self, checked: bool):
        self._rebuild_scatter()

    def _on_pick_toggled(self, checked: bool):
        self.view.pick_mode = checked
        if checked:
            for b in (self.btn_click_add, self.btn_region):
                b.blockSignals(True)
                b.setChecked(False)
                b.blockSignals(False)
            self.btn_region.setChecked(False)
            self.view.cancel_region()
            self.view.setCursor(Qt.CrossCursor)
        else:
            self.view.unsetCursor()

    def _on_click_add_toggled(self, checked: bool):
        self.view.pick_mode = checked
        if checked:
            for b in (self.btn_pick, self.btn_region):
                b.blockSignals(True)
                b.setChecked(False)
                b.blockSignals(False)
            self.view.region_mode = False
            self.view._region_p1 = None
            self.view.setCursor(Qt.CrossCursor)
        else:
            if not self.view.region_mode:
                self.view.unsetCursor()

    def _on_region_toggled(self, checked: bool):
        if checked:
            for b in (self.btn_pick, self.btn_click_add):
                b.blockSignals(True)
                b.setChecked(False)
                b.blockSignals(False)
            self.view.pick_mode = False
            self.view.region_mode = True
            self.view._region_p1 = None
            self.view.set_region_rect(0, 0, 0, 0, False)
            self.view.setCursor(Qt.CrossCursor)
        else:
            self.view.cancel_region()
            self.view.unsetCursor()

    def _on_view_left_click(self, x: float, z: float):
        if self.btn_click_add.isChecked():
            self._on_add_clicked(x, z)
        else:
            self._on_position_picked(x, z)

    def _on_position_picked(self, x: float, z: float):
        self.sp_x.setValue(x)
        self.sp_z.setValue(z)
        self.btn_pick.setChecked(False)
        self.view.unsetCursor()

    def _tile_at(self, x: float, z: float) -> str | None:
        if not (-5000.0 <= x < 5000.0 and -4000.0 <= z < 4000.0):
            return None
        row = int((x + 5000.0) // 1000.0)
        col = int((z + 4000.0) // 1000.0) + 1
        if not (0 <= row <= 9) or not (1 <= col <= 8):
            return None
        return f"{chr(ord('A') + row)}-{col}"

    def _nearest_y(self, tile: M.MapTile, x: float, z: float) -> float:
        best = None
        bestd = None
        for o in tile.objs:
            ox, oy, oz = M.obj_pos(o)
            d = (ox - x) ** 2 + (oz - z) ** 2
            if bestd is None or d < bestd:
                bestd = d
                best = oy
        return float(best) if best is not None else 0.0

    def _on_add_clicked(self, x: float, z: float):
        proj = self.win.project
        if proj is None:
            return
        tile_name = self._tile_at(x, z)
        if tile_name is None:
            QMessageBox.information(self, "超出地图范围", "点击位置不在海拉鲁 MainField 地图范围内（有效范围: X -5000..5000, Z -4000..4000）。")
            return
        try:
            tile = self._get_tile(tile_name)
        except Exception as e:
            QMessageBox.critical(self, "失败", f"读取瓦片 {tile_name} 失败: {e}")
            return
        y = self._nearest_y(tile, x, z)
        self.btn_click_add.blockSignals(True)
        self.btn_click_add.setChecked(False)
        self.btn_click_add.blockSignals(False)
        self.view.pick_mode = False
        self.view.unsetCursor()
        dlg = AddSpawnDialog(self, None, (x, y, z))
        if not dlg.exec():
            return
        try:
            o = tile.add_object(dlg.actor, x, y, z, drop_actor=dlg.drop_actor or None)
            tile.save()
        except Exception as e:
            QMessageBox.critical(self, "添加失败", str(e))
            return
        self.selected_obj = o
        self.win.notify_changed()
        if self.tile_name != tile_name:
            self.load_tile(tile_name)
        else:
            self._rebuild_scatter()
            self._populate_table()
        if self.tile is not tile:
            self.tile = tile
            self.tile_name = tile_name
        # make sure the new object is selected
        self.selected_obj = o
        self._populate_table()
        self._rebuild_scatter()
        self._select_object(o)
        self._update_tile_buttons()
        self.btn_revert.setEnabled(True)
        self.lbl_tile_info.setText(f"当前瓦片: {self.tile_name}  ·  对象 {len(self.tile.objs)} 个  ·  已修改")
        QMessageBox.information(self, "已添加", f"已在 {tile_name} 的 X {x:.1f} / Y {y:.1f}（自动取最近物体高度）/ Z {z:.1f} 放置 {dlg.actor}" +
                            (f"（宝箱内容: {dlg.drop_actor}）" if dlg.drop_actor else "") + "。\n可在右侧微调 X/Y/Z 与参数。")

    # ------------------------------------------------------------ region batch edit
    def _ensure_all_tiles(self) -> list[M.MapTile]:
        tiles = []
        proj = self.win.project
        names = M.list_tiles(proj) if proj and proj.romfs_dir else []
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for tn in names:
                try:
                    tiles.append(self._get_tile(tn))
                except Exception:
                    continue
        finally:
            QApplication.restoreOverrideCursor()
        return tiles

    def _on_region_selected(self, x0: float, z0: float, x1: float, z1: float):
        self.btn_region.blockSignals(True)
        self.btn_region.setChecked(False)
        self.btn_region.blockSignals(False)
        self.view.unsetCursor()
        rx0, rx1 = min(x0, x1), max(x0, x1)
        rz0, rz1 = min(z0, z1), max(z0, z1)
        show_all = self.chk_all.isChecked()
        if show_all:
            tiles = self._ensure_all_tiles()
            scope = "全图所有已加载瓦片"
        elif self.tile is not None:
            tiles = [self.tile]
            scope = f"当前瓦片 {self.tile_name}"
        else:
            return
        targets: list[tuple[M.MapTile, object]] = []
        for t in tiles:
            for idx, o in enumerate(t.objs):
                name = M.obj_name(o)
                cat = M.obj_category(name)
                if not self._cat_visible.get(cat, False):
                    continue
                x, y, z = M.obj_pos(o)
                if rx0 <= x <= rx1 and rz0 <= z <= rz1:
                    targets.append((t, o))
        self.view.set_region_rect(rx0, rz0, rx1, rz1, True)
        if not targets:
            QMessageBox.information(self, "区域为空", "选区内没有当前显示类别的生成点。\n（可勾选更多显示类别，或开启“显示全图所有生成点”后再框选全图）")
            self.view.set_region_rect(0, 0, 0, 0, False)
            return
        dlg = RegionBatchDialog(self, len(targets), scope, (rx0, rz0, rx1, rz1))
        if not dlg.exec():
            self.view.set_region_rect(0, 0, 0, 0, False)
            return
        res = dlg.result
        try:
            changed = self._apply_region_batch(targets, res)
        except Exception as e:
            QMessageBox.critical(self, "批量操作失败", str(e))
            return
        self.win.notify_changed()
        self.view.set_region_rect(0, 0, 0, 0, False)
        self.tile = self._tile_cache.get(self.tile_name) if self.tile_name else self.tile
        if self.tile is not None:
            self._rebuild_scatter()
            self._populate_table()
            self._update_tile_buttons()
            self.btn_revert.setEnabled(True)
            self.lbl_tile_info.setText(f"当前瓦片: {self.tile_name}  ·  对象 {len(self.tile.objs)} 个")
        QMessageBox.information(self, "批量编辑完成", f"{res.get('desc', '操作完成')}：影响 {changed} 个生成点（涉及 {len({id(t) for t, _ in targets})} 个瓦片）。")

    def _apply_region_batch(self, targets, res: dict) -> int:
        op = res["op"]
        affected: set[int] = set()
        tile_map: dict[int, M.MapTile] = {}
        changed = 0
        if op == "delete":
            for t, o in targets:
                t.remove_object(o)
                tile_map[id(t)] = t
                changed += 1
        elif op == "move":
            dx, dy, dz = res["dx"], res["dy"], res["dz"]
            for t, o in targets:
                x, y, z = M.obj_pos(o)
                t.update_object(o, x=x + dx, y=y + dy, z=z + dz)
                tile_map[id(t)] = t
                changed += 1
        elif op == "set_actor":
            name = res["name"]
            cat = M.obj_category(name)
            for t, o in targets:
                params = t.find_template(name)
                if params is None:
                    params = M.default_params(name)
                drop = None
                if cat == "chest":
                    p = params
                    drop = str(p.get("DropActor")) if p.get("DropActor") is not None else "Item_Ore_B"
                x, y, z = M.obj_pos(o)
                t.update_object(o, name=name, x=x, y=y, z=z, drop_actor=drop, params=params)
                tile_map[id(t)] = t
                changed += 1
        elif op == "set_drop":
            drop = res["drop"]
            for t, o in targets:
                if M.obj_category(M.obj_name(o)) != "chest":
                    continue
                x, y, z = M.obj_pos(o)
                t.update_object(o, x=x, y=y, z=z, drop_actor=drop)
                tile_map[id(t)] = t
                changed += 1
        for t in tile_map.values():
            t.save()
        if self.selected_obj is not None:
            try:
                alive = any(so is self.selected_obj for t in tile_map.values() for so in t.objs)
                if not alive:
                    self.selected_obj = None
            except Exception:
                self.selected_obj = None
        return changed

    # ------------------------------------------------------------ candidates / names
    def actor_candidates(self, cat: str) -> list[str]:
        if cat in self._actor_cache:
            return self._actor_cache[cat]
        proj = self.win.project
        if proj is None or not proj.romfs_dir:
            return []
        try:
            if cat == "item":
                names = M.list_actor_names(proj, "Item_")
            elif cat == "weapon":
                names = list_weapon_actors(proj)
            elif cat == "chest":
                names = M.list_actor_names(proj, "TBox")
            elif cat == "mineral":
                names = M.list_actor_names(proj, "Obj_Mineral")
            elif cat == "enemy":
                names = M.list_actor_names(proj, "Enemy_")
            else:
                names = []
        except Exception:
            names = []
        self._actor_cache[cat] = names
        return names

    def display_name(self, actor: str) -> str:
        try:
            return self.win.get_message_db().display_name(actor)
        except Exception:
            return actor

    # ------------------------------------------------------------ actions
    def _apply_edit(self):
        if self.tile is None or self.selected_obj is None:
            return
        o = self.selected_obj
        old_name = M.obj_name(o)
        new_name = _combo_actor(self.cmb_obj) or old_name
        x, y, z = self.sp_x.value(), self.sp_y.value(), self.sp_z.value()
        try:
            params = None
            if new_name != old_name:
                params = self.tile.find_template(new_name)
                if params is None:
                    params = M.default_params(new_name)
                    if M.obj_category(new_name) == "chest":
                        params["DropActor"] = _combo_actor(self.cmb_drop) or "Item_Ore_B"
            drop = _combo_actor(self.cmb_drop) if M.obj_category(new_name) == "chest" else None
            self.tile.update_object(o, name=new_name, x=x, y=y, z=z,
                                    drop_actor=drop if M.obj_category(new_name) == "chest" else None, params=params)
            self.tile.save()
        except Exception as e:
            QMessageBox.critical(self, "保存失败", str(e))
            return
        self.win.notify_changed()
        self._rebuild_scatter()
        self._populate_table()
        self._select_object(o)
        self._update_tile_buttons()
        self.lbl_tile_info.setText(f"当前瓦片: {self.tile_name}  ·  对象 {len(self.tile.objs)} 个  ·  已修改")
        self.btn_revert.setEnabled(True)

    def _delete_selected(self):
        if self.tile is None or self.selected_obj is None:
            return
        name = M.obj_name(self.selected_obj)
        r = QMessageBox.question(self, "删除生成点", f"从地图瓦片 {self.tile_name} 删除 {name}？")
        if r != QMessageBox.Yes:
            return
        self.tile.remove_object(self.selected_obj)
        self.selected_obj = None
        self.tile.save()
        self.win.notify_changed()
        self._rebuild_scatter()
        self._populate_table()
        self._set_editor_enabled(False)
        self.lbl_sel.setText("（未选择）")
        self.btn_revert.setEnabled(True)
        self.lbl_tile_info.setText(f"当前瓦片: {self.tile_name}  ·  对象 {len(self.tile.objs)} 个  ·  已修改")

    def _open_add_dialog(self, preset_actor: str | None = None, preset_pos=None):
        if self.tile is None:
            QMessageBox.information(self, "提示", "请先选择左侧地图瓦片。")
            return
        dlg = AddSpawnDialog(self, preset_actor, preset_pos)
        if not dlg.exec():
            return
        x, y, z = dlg.coords()
        try:
            o = self.tile.add_object(dlg.actor, x, y, z, drop_actor=dlg.drop_actor or None)
            self.tile.save()
        except Exception as e:
            QMessageBox.critical(self, "添加失败", str(e))
            return
        self.selected_obj = o
        self.win.notify_changed()
        self._rebuild_scatter()
        self._populate_table()
        self._select_object(o)
        self._update_tile_buttons()
        self.btn_revert.setEnabled(True)
        self.lbl_tile_info.setText(f"当前瓦片: {self.tile_name}  ·  对象 {len(self.tile.objs)} 个  ·  已修改")
        msg = f"已放置 {dlg.actor}" + (f"（宝箱内容: {dlg.drop_actor}）" if dlg.drop_actor else "") + f" 于 X {x:.1f} / Y {y:.1f} / Z {z:.1f}。"
        QMessageBox.information(self, "已添加", msg + "\n提示：Y 为高度，建议参考附近同类生成点的 Y 值；可用“在地图上点选位置”微调 X/Z。")

    def _revert_tile(self):
        if self.tile is None:
            return
        if not self.tile.modified:
            return
        r = QMessageBox.question(self, "恢复原版瓦片", f"移除对地图瓦片 {self.tile_name} 的全部修改，恢复原版？")
        if r != QMessageBox.Yes:
            return
        self.tile.revert()
        self._tile_cache.pop(self.tile_name, None)
        self.win.notify_changed()
        self.load_tile(self.tile_name)

    def place_weapon(self, actor: str):
        """Called from WeaponsPage / EnemiesPage: open add dialog preset to the given actor."""
        self.on_show()
        self.win.show_page("map")
        if self.tile is None:
            return
        preset_pos = M.obj_pos(self.selected_obj) if self.selected_obj is not None else None
        self._open_add_dialog(preset_actor=actor, preset_pos=preset_pos)
