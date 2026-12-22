"""Embedded software-rendered 3D preview widget for BFRES models (numpy + QPainter)."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt, QPointF, Signal
from PySide6.QtGui import QColor, QPainter, QPolygonF, QBrush, QPen, QFont, QPixmap, QImage, QPainterPath
from PySide6.QtWidgets import QWidget

SHAPE_COLORS = [
    (0.62, 0.55, 0.48), (0.45, 0.56, 0.68), (0.66, 0.50, 0.42), (0.50, 0.62, 0.52),
    (0.62, 0.58, 0.40), (0.55, 0.48, 0.66), (0.52, 0.52, 0.55), (0.68, 0.46, 0.50),
]


class ModelPreviewWidget(QWidget):
    """Rotate with left-drag, zoom with wheel, double-click to reset.
    Supports per-face texture overlay images, selected-face highlight and face picking."""
    faceClicked = Signal(int, bool)  # global face index, shift/ctrl additive

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(260, 260)
        self.setMouseTracking(True)
        self.setStyleSheet("background-color: #1A1E22;")
        self._message = "未选择模型"
        self._has_model = False
        self._yaw = 0.6
        self._pitch = 0.25
        self._zoom = 1.0
        self._drag_pos = None
        self._V = None  # (N,3) normalized vertices (centered & scaled)
        self._F = None  # (M,3) int
        self._FC = None  # (M,3) base colors
        self._FN = None  # optional per-face vertex normals? compute from geometry
        self._face_images: dict[int, QPixmap] = {}
        self._selected_faces: set[int] = set()
        self._screen_tris: list = []
        self._dragged = False
        self.face_pick_mode = False

    def set_face_images(self, images: dict):
        """dict: global face index -> QImage (or QPixmap)."""
        out = {}
        for k, v in (images or {}).items():
            if isinstance(v, QPixmap):
                out[int(k)] = v
            elif isinstance(v, QImage) and not v.isNull():
                out[int(k)] = QPixmap.fromImage(v)
        self._face_images = out
        self.update()

    def set_selected_faces(self, faces):
        self._selected_faces = set(int(i) for i in faces)
        self.update()

    def set_message(self, text: str):
        self._message = text
        self._has_model = False
        self._V = self._F = self._FC = None
        self.update()

    def set_model(self, model, shape_filter: str | None = None):
        if model is None:
            self.set_message(self._message or "未选择模型")
            return
        shapes = list(model.shapes)
        if shape_filter:
            f = shape_filter.lower()
            sel = [s for s in shapes if s.model.lower() == f or s.name.lower().startswith(f)]
            if not sel:
                sel = [s for s in shapes if f in s.model.lower() or f in s.name.lower()]
            if sel:
                shapes = sel
        if not shapes:
            self.set_message("模型中没有几何数据")
            return
        vs = []
        fs = []
        fcs = []
        off = 0
        for i, sh in enumerate(shapes):
            v = np.asarray(sh.positions, dtype=np.float64)
            t = np.asarray(sh.triangles, dtype=np.int64)
            if len(v) == 0 or len(t) == 0:
                continue
            vs.append(v)
            fs.append(t + off)
            col = SHAPE_COLORS[i % len(SHAPE_COLORS)]
            fcs.append(np.tile(np.array(col, dtype=np.float64), (len(t), 1)))
            off += len(v)
        if not vs:
            self.set_message("模型中没有几何数据")
            return
        V = np.concatenate(vs, axis=0)
        F = np.concatenate(fs, axis=0)
        FC = np.concatenate(fcs, axis=0)
        self.set_raw_geometry(V, F, FC)

    def set_raw_geometry(self, V, F, FC):
        V = np.asarray(V, dtype=np.float64)
        F = np.asarray(F, dtype=np.int64)
        FC = np.asarray(FC, dtype=np.float64)
        if len(V) == 0 or len(F) == 0:
            self._has_model = False
            self._message = "没有可显示的几何"
            self.update()
            return
        center = (V.min(axis=0) + V.max(axis=0)) / 2.0
        extent = float(np.max(V.max(axis=0) - V.min(axis=0)))
        if extent <= 0:
            extent = 1.0
        scale = 2.4 / extent
        self._V = (V - center) * scale
        self._F = F
        self._FC = FC
        self._has_model = True
        self.update()

    def reset_view(self):
        self._yaw = 0.6
        self._pitch = 0.25
        self._zoom = 1.0
        self.update()

    # ---------------- interaction
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            if self.face_pick_mode:
                pos = e.position()
                px, py = float(pos.x()), float(pos.y())
                best = None
                best_z = None
                for idx, mz, (x0, y0, x1, y1, x2, y2) in self._screen_tris:
                    d = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
                    if abs(d) < 1e-9:
                        continue
                    l1 = ((y1 - y2) * (px - x2) + (x2 - x1) * (py - y2)) / d
                    l2 = ((y2 - y0) * (px - x2) + (x0 - x2) * (py - y2)) / d
                    l3 = 1.0 - l1 - l2
                    if l1 >= -0.001 and l2 >= -0.001 and l3 >= -0.001:
                        if best_z is None or mz > best_z:
                            best_z = mz
                            best = idx
                if best is not None:
                    additive = bool(e.modifiers() & (Qt.ShiftModifier | Qt.ControlModifier))
                    self.faceClicked.emit(int(best), additive)
                e.accept()
                return
            self._drag_pos = e.position()
            self._dragged = False

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and e.buttons() & Qt.LeftButton:
            d = e.position() - self._drag_pos
            self._drag_pos = e.position()
            if abs(d.x()) + abs(d.y()) > 1:
                self._dragged = True
            self._yaw += d.x() * 0.01
            self._pitch += d.y() * 0.01
            self._pitch = max(-1.5, min(1.5, self._pitch))
            self.update()

    def mouseReleaseEvent(self, e):
        self._drag_pos = None

    def mouseDoubleClickEvent(self, e):
        self.reset_view()

    def wheelEvent(self, e):
        self._zoom *= 1.12 if e.angleDelta().y() > 0 else 1 / 1.12
        self._zoom = max(0.2, min(8.0, self._zoom))
        self.update()

    # ---------------- painting
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#1A1E22"))
        if not self._has_model or self._V is None:
            p.setPen(QColor("#8A8A8A"))
            p.setFont(QFont("SimSun", 10))
            p.drawText(self.rect(), Qt.AlignCenter, self._message)
            p.end()
            return
        cy, sy = np.cos(self._yaw), np.sin(self._yaw)
        cp, sp = np.cos(self._pitch), np.sin(self._pitch)
        Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
        Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
        R = Rx @ Ry
        Vr = self._V @ R.T
        F = self._F
        tri = Vr[F]  # (M,3,3)
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        ln = np.linalg.norm(n, axis=1)
        ln[ln == 0] = 1.0
        n = n / ln[:, None]
        # camera looks down -Z; flip normal orientation to face viewer
        nz = n[:, 2]
        visible = nz > -0.05
        light = np.array([0.35, 0.55, 0.76])
        light /= np.linalg.norm(light)
        shade = np.clip(np.abs(n @ light) * 0.72 + 0.30, 0.12, 1.0)
        mean_z = tri[:, :, 2].mean(axis=1)
        order = np.argsort(mean_z)  # far (small z) first
        s = (min(w, h) * 0.46) * self._zoom
        cx, cyy = w / 2.0, h / 2.0
        p.setPen(Qt.NoPen)
        FC = self._FC
        cur_brush = None
        cur_key = None
        self._screen_tris = []
        face_imgs = self._face_images
        sel_faces = self._selected_faces
        for idx in order:
            if not visible[idx]:
                continue
            t = tri[idx]
            sx0, sy0 = cx + t[0, 0] * s, cyy - t[0, 1] * s
            sx1, sy1 = cx + t[1, 0] * s, cyy - t[1, 1] * s
            sx2, sy2 = cx + t[2, 0] * s, cyy - t[2, 1] * s
            poly = QPolygonF([QPointF(sx0, sy0), QPointF(sx1, sy1), QPointF(sx2, sy2)])
            if self._screen_tris is not None:
                self._screen_tris.append((int(idx), float(mean_z[idx]), (sx0, sy0, sx1, sy1, sx2, sy2)))
            img = face_imgs.get(int(idx))
            if img is not None:
                path = QPainterPath()
                path.addPolygon(poly)
                path.closeSubpath()
                p.save()
                p.setClipPath(path)
                br = poly.boundingRect()
                p.drawPixmap(br.topLeft(), img.scaled(max(1, br.width()), max(1, br.height()), Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
                p.restore()
                # subtle shading overlay to keep 3D depth cue
                sh = QColor(0, 0, 0, int((1.0 - float(shade[idx])) * 120))
                p.setBrush(QBrush(sh))
                p.setPen(Qt.NoPen)
                p.drawPolygon(poly)
            else:
                col = FC[idx] * shade[idx]
                key = (int(col[0] * 24), int(col[1] * 24), int(col[2] * 24))
                if key != cur_key:
                    cur_key = key
                    cur_brush = QBrush(QColor(int(min(255, col[0] * 255)), int(min(255, col[1] * 255)), int(min(255, col[2] * 255))))
                    p.setBrush(cur_brush)
                p.setPen(Qt.NoPen)
                p.drawPolygon(poly)
            if int(idx) in sel_faces:
                p.setBrush(QBrush(QColor(255, 200, 0, 110)))
                p.setPen(QPen(QColor("#FFD54F"), 2))
                p.drawPolygon(poly)
                p.setPen(Qt.NoPen)
        # overlay hint
        p.setPen(QColor(255, 255, 255, 130))
        p.setFont(QFont("SimSun", 8))
        tip = "面选择模式：左键点击选择面（Shift 追加）" if self.face_pick_mode else "左键拖动旋转 · 滚轮缩放 · 双击复位"
        p.drawText(8, h - 8, tip)
        p.end()
