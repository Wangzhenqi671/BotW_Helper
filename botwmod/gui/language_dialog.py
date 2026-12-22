"""Bilingual language picker dialog (shown on first launch and from the Home page)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame

from .theme import QSS, BLUE, TEAL


class LanguageDialog(QDialog):
    def __init__(self, parent=None, current: str | None = None):
        super().__init__(parent)
        self.setWindowTitle("Language / 语言 · BotW_Helper")
        self.setStyleSheet(QSS)
        self.setFixedSize(480, 270)
        self.result_lang: str | None = None
        f = QFont("SimSun")
        f.setFamilies(["SimSun", "NSimSun"])
        f.setPointSize(11)
        self.setFont(f)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(10)
        brand = QLabel("BotW_Helper")
        brand.setObjectName("PageTitle")
        brand.setAlignment(Qt.AlignCenter)
        lay.addWidget(brand)
        hint = QLabel("Choose the interface language.  You can change it later from the Home page.\n请选择界面语言，之后可在主页的 Language / 语言 磁贴中随时切换。")
        hint.setObjectName("Hint")
        hint.setAlignment(Qt.AlignCenter)
        hint.setWordWrap(True)
        lay.addWidget(hint)
        lay.addStretch(1)
        row = QHBoxLayout()
        row.setSpacing(16)
        self.btn_zh = QPushButton("中文")
        self.btn_zh.setMinimumHeight(64)
        self.btn_zh.setStyleSheet(f"QPushButton {{ background-color: {BLUE}; font-size: 20px; font-weight: 700; }}")
        self.btn_en = QPushButton("English")
        self.btn_en.setMinimumHeight(64)
        self.btn_en.setStyleSheet(f"QPushButton {{ background-color: {TEAL}; font-size: 20px; font-weight: 700; }}")
        if current == "zh":
            self.btn_zh.setStyleSheet(f"QPushButton {{ background-color: {BLUE}; font-size: 20px; font-weight: 700; border: 3px solid #FFFFFF; }}")
        elif current == "en":
            self.btn_en.setStyleSheet(f"QPushButton {{ background-color: {TEAL}; font-size: 20px; font-weight: 700; border: 3px solid #FFFFFF; }}")
        self.btn_zh.clicked.connect(lambda: self._pick("zh"))
        self.btn_en.clicked.connect(lambda: self._pick("en"))
        row.addWidget(self.btn_zh)
        row.addWidget(self.btn_en)
        lay.addLayout(row)
        lay.addStretch(1)

    def _pick(self, lang: str):
        self.result_lang = lang
        self.accept()
