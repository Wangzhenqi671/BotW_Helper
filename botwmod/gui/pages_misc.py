"""Help page and settings page."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QFormLayout, QLineEdit,
    QMessageBox,
)

from ..i18n import get_lang

APP_DIR = Path(__file__).resolve().parents[2]


class HelpPage(QWidget):
    def __init__(self, win):
        super().__init__(win)
        self.setObjectName("Page")
        self.win = win
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(10)
        top = QHBoxLayout()
        btn_back = QPushButton("主页")
        btn_back.setObjectName("tileBack")
        btn_back.clicked.connect(lambda: self.win.show_page("home"))
        top.addWidget(btn_back)
        top.addSpacing(10)
        title = QLabel("教程 / 帮助")
        title.setObjectName("PageTitle")
        top.addWidget(title, 1)
        lay.addLayout(top)
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(False)
        lay.addWidget(self.browser, 1)
        self.load()

    def load(self):
        en = get_lang() == "en"
        md = APP_DIR / ("Tutorial_EN.md" if en else "教程.md")
        if md.is_file():
            try:
                self.browser.setMarkdown(md.read_text(encoding="utf-8"))
                return
            except Exception:
                pass
        self.browser.setPlainText(
            "Tutorial_EN.md not found in program folder." if en
            else "未找到 教程.md（位于程序目录）。"
        )


class SettingsPage(QWidget):
    def __init__(self, win):
        super().__init__(win)
        self.setObjectName("Page")
        self.win = win
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(10)
        top = QHBoxLayout()
        btn_back = QPushButton("主页")
        btn_back.setObjectName("tileBack")
        btn_back.clicked.connect(lambda: self.win.show_page("home"))
        top.addWidget(btn_back)
        top.addSpacing(10)
        title = QLabel("设置")
        title.setObjectName("PageTitle")
        top.addWidget(title, 1)
        lay.addLayout(top)
        hint = QLabel("这些设置保存在程序目录的 config.json 中。当前工程的 RomFS/ExeFS 也可以在主页的“打开 … 目录”按钮里设置。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        form = QFormLayout()
        self.ed_romfs = QLineEdit()
        self.ed_exefs = QLineEdit()
        self.ed_keys = QLineEdit()
        self.ed_export = QLineEdit()
        self.ed_nsp = QLineEdit()
        form.addRow("默认 RomFS 目录:", self.ed_romfs)
        form.addRow("默认 ExeFS 目录:", self.ed_exefs)
        form.addRow("prod.keys 路径:", self.ed_keys)
        form.addRow("默认 LayeredFS 导出目录:", self.ed_export)
        form.addRow("默认 NSP 输出路径:", self.ed_nsp)
        lay.addLayout(form)
        row = QHBoxLayout()
        btn_save = QPushButton("保存设置")
        btn_save.clicked.connect(self._save)
        btn_apply = QPushButton("保存并应用到当前工程")
        btn_apply.setObjectName("secondary")
        btn_apply.clicked.connect(self._apply)
        row.addWidget(btn_save)
        row.addWidget(btn_apply)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addStretch(1)

    def refresh(self):
        cfg = self.win.config
        self.ed_romfs.setText(cfg.get("romfs_dir", "") or "")
        self.ed_exefs.setText(cfg.get("exefs_dir", "") or "")
        self.ed_keys.setText(cfg.get("keys_path", "") or "")
        self.ed_export.setText(cfg.get("export_dir", "") or "")
        self.ed_nsp.setText(cfg.get("nsp_out", "") or "")

    def _collect(self):
        return {
            "romfs_dir": self.ed_romfs.text().strip(),
            "exefs_dir": self.ed_exefs.text().strip(),
            "keys_path": self.ed_keys.text().strip(),
            "export_dir": self.ed_export.text().strip(),
            "nsp_out": self.ed_nsp.text().strip(),
        }

    def _save(self):
        self.win.config.update(self._collect())
        self.win.save_config()
        QMessageBox.information(self, "已保存", "设置已保存到 config.json。")

    def _apply(self):
        self._save()
        proj = self.win.project
        d = self._collect()
        if d["romfs_dir"] and Path(d["romfs_dir"]).is_dir():
            proj.romfs_dir = Path(d["romfs_dir"])
        if d["exefs_dir"] and Path(d["exefs_dir"]).is_dir():
            proj.exefs_dir = Path(d["exefs_dir"])
        self.win.notify_changed()
        QMessageBox.information(self, "已应用", "设置已保存并应用到当前工程。")
