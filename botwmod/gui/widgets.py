"""Reusable widgets: Win10 style solid-colour tiles and small helpers."""
from __future__ import annotations

from PySide6.QtCore import Qt, QRect, QSize, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QTextOption, QPalette, QFontMetrics
from PySide6.QtWidgets import QAbstractButton, QWidget, QLabel, QVBoxLayout, QFrame


def _lighter(hex_color: str, factor: int = 118) -> QColor:
    c = QColor(hex_color)
    return c.lighter(factor)


def _darker(hex_color: str, factor: int = 118) -> QColor:
    c = QColor(hex_color)
    return c.darker(factor)


class TileButton(QAbstractButton):
    """Windows 10 Start-menu-style solid-colour tile."""

    def __init__(self, glyph: str, title: str, subtitle: str = "", color: str = "#0078D7",
                 width: int = 140, height: int = 140, clickable: bool = True, dark_text: bool = False, parent=None):
        super().__init__(parent)
        self._glyph = glyph
        self._title = title
        self._subtitle = subtitle
        self._color = color
        self._clickable = clickable
        self._dark_text = dark_text
        self._hover = False
        self._w = width
        self._h = height
        self.setFixedSize(width, height)
        self.setCursor(Qt.PointingHandCursor if clickable else Qt.ArrowCursor)
        self.setText(title)
        self.setStyleSheet("background: transparent; border: none;")

    def sizeHint(self) -> QSize:
        return QSize(self._w, self._h)

    def set_text(self, title: str, subtitle: str = "", glyph: str | None = None):
        self._title = title
        self._subtitle = subtitle
        if glyph is not None:
            self._glyph = glyph
        self.setText(title)
        self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()
        col = QColor(self._color)
        if self._clickable:
            if self.isDown():
                col = _darker(self._color, 115)
            elif self._hover:
                col = _lighter(self._color, 115)
        p.fillRect(rect, col)
        text_col = QColor("#1F1F1F") if self._dark_text else QColor("#FFFFFF")
        if self._clickable and self.hasFocus():
            pen = p.pen()
            pen.setColor(QColor(255, 255, 255, 200))
            pen.setWidth(2)
            p.setPen(pen)
            p.drawRect(rect.adjusted(2, 2, -3, -3))
        # glyph
        big = self._w >= 280 or self._h >= 280
        gf = QFont("Segoe UI Symbol")
        gf.setFamilies(["Segoe UI Symbol", "SimSun"])
        gf.setPixelSize(40 if big else 28)
        gf.setBold(True)
        p.setFont(gf)
        p.setPen(text_col)
        p.drawText(QRect(14, 10, self._w - 28, 56 if big else 44), Qt.AlignLeft | Qt.AlignTop, self._glyph)
        # subtitle at bottom
        sub_rect_h = 0
        if self._subtitle:
            sf = QFont("SimSun")
            sf.setPixelSize(12 if not big else 13)
            fm_s = QFontMetrics(sf)
            sub_rect_h = fm_s.boundingRect(QRect(0, 0, self._w - 28, 40), Qt.TextWordWrap, self._subtitle).height() + 2
            p.setFont(sf)
            p.setPen(QColor(255, 255, 255, 190) if not self._dark_text else QColor(31, 31, 31, 180))
            sr = QRect(14, self._h - 12 - sub_rect_h, self._w - 28, sub_rect_h)
            opt = QTextOption(Qt.AlignLeft | Qt.AlignBottom)
            opt.setWrapMode(QTextOption.WordWrap)
            p.drawText(sr, self._subtitle, opt)
        # title at bottom
        tf = QFont("SimSun")
        tf.setPixelSize(19 if big else 13)
        tf.setBold(True)
        p.setFont(tf)
        p.setPen(text_col)
        fm = QFontMetrics(tf)
        title_h = fm.boundingRect(QRect(0, 0, self._w - 22, 60), Qt.TextWordWrap, self._title).height() + 4
        tr = QRect(11, self._h - 12 - sub_rect_h - title_h, self._w - 20, title_h)
        opt = QTextOption(Qt.AlignLeft | Qt.AlignBottom)
        opt.setWrapMode(QTextOption.WordWrap)
        p.drawText(tr, self._title, opt)
        p.end()


class Card(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")


class Chip(QLabel):
    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setObjectName("Chip")
        self.setWordWrap(True)
