"""Main window: stacked pages with a Win10 tile start page."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QStackedWidget, QFileDialog, QMessageBox, QLabel, QApplication, QDialog

from .. import i18n
from ..project import ModProject
from .theme import QSS
from .pages_home import HomePage
from .pages_romfs import RomfsPage
from .pages_exefs import ExefsPage
from .pages_mods import ModsPage, ExportPage
from .pages_nsp import NspPage
from .pages_misc import HelpPage, SettingsPage
from .pages_weapons import WeaponsPage
from .pages_map import MapPage
from .pages_armor import ArmorPage
from .pages_enemies import EnemiesPage
from .pages_quests import QuestsPage
from ..messages import MessageDB

APP_DIR = Path(__file__).resolve().parents[2]
CONFIG_PATH = APP_DIR / "config.json"
DEFAULT_KEYS = {"romfs_dir": "", "exefs_dir": "", "keys_path": "", "export_dir": "", "nsp_out": "", "language": ""}


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BotW_Helper - 旷野之息 MOD 编辑器")
        self.resize(1220, 840)
        self.setMinimumSize(1020, 700)
        self.setStyleSheet(QSS)
        self.config = self._load_config()
        romfs = self.config.get("romfs_dir") or None
        exefs = self.config.get("exefs_dir") or None
        if romfs and not Path(romfs).is_dir():
            romfs = None
        if exefs and not Path(exefs).is_dir():
            exefs = None
        self.project = ModProject(romfs, exefs)

        central = QWidget()
        vl = QVBoxLayout(central)
        vl.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        vl.addWidget(self.stack)
        self.setCentralWidget(central)

        self.pages: dict[str, QWidget] = {}
        self._msg_db: MessageDB | None = None
        self._model_editor = None
        self.page_order = []
        self._create_pages()

        self.status_label = QLabel("")
        self.statusBar().addPermanentWidget(self.status_label)
        self.statusBar().setStyleSheet("QStatusBar { background-color: #171717; color: #A8A8A8; }")
        self.show_page("home")
        self.notify_changed()
        self._i18n_timer = QTimer(self)
        self._i18n_timer.setInterval(450)
        self._i18n_timer.timeout.connect(self._i18n_tick)
        self._i18n_timer.start()

    def _create_pages(self):
        self.page_order = [
            ("home", HomePage(self)),
            ("romfs", RomfsPage(self)),
            ("exefs", ExefsPage(self)),
            ("mods", ModsPage(self)),
            ("export", ExportPage(self)),
            ("nsp", NspPage(self)),
            ("map", MapPage(self)),
            ("weapons", WeaponsPage(self)),
            ("armor", ArmorPage(self)),
            ("enemies", EnemiesPage(self)),
            ("quests", QuestsPage(self)),
            ("help", HelpPage(self)),
            ("settings", SettingsPage(self)),
        ]
        for name, page in self.page_order:
            self.pages[name] = page
            self.stack.addWidget(page)
        if i18n.get_lang() == "en":
            try:
                for _, page in self.page_order:
                    i18n.apply_tree(page)
            except Exception:
                pass

    def _i18n_tick(self):
        if i18n.get_lang() != "en":
            return
        try:
            self.setWindowTitle(i18n.translate_text("BotW_Helper - 旷野之息 MOD 编辑器"))
            cur = self.stack.currentWidget()
            if cur is not None:
                i18n.apply_tree(cur)
            i18n.apply_tree(self.status_label)
            ed = self._model_editor
            if ed is not None and ed.isVisible():
                i18n.apply_tree(ed)
        except Exception:
            pass

    def open_language_dialog(self):
        from .language_dialog import LanguageDialog

        cur = i18n.get_lang()
        dlg = LanguageDialog(self, cur)
        if dlg.exec() == QDialog.Accepted and dlg.result_lang and dlg.result_lang != cur:
            self.apply_language(dlg.result_lang)

    def apply_language(self, lang: str):
        i18n.set_lang(lang)
        self.config["language"] = lang
        self.save_config()
        self._msg_db = None
        # close model editor (its texts are created in the previous language)
        if self._model_editor is not None:
            try:
                self._model_editor.close()
            except Exception:
                pass
            self._model_editor = None
        old = [p for _, p in self.page_order]
        for p in old:
            try:
                self.stack.removeWidget(p)
                p.deleteLater()
            except Exception:
                pass
        self.pages = {}
        self._create_pages()
        try:
            i18n.apply_tree(self)
        except Exception:
            pass
        self.show_page("home")
        self.notify_changed()

    # ---------------- config
    def _load_config(self) -> dict:
        cfg = dict(DEFAULT_KEYS)
        try:
            if CONFIG_PATH.is_file():
                data = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
                if isinstance(data, dict):
                    for k, v in data.items():
                        if k in DEFAULT_KEYS:
                            cfg[k] = v.strip().strip('"').strip("'") if isinstance(v, str) else v
        except Exception:
            pass
        return cfg

    def save_config(self):
        try:
            CONFIG_PATH.write_text(json.dumps(self.config, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def update_config(self, **kw):
        self.config.update(kw)
        self.save_config()

    # ---------------- navigation
    def show_page(self, name: str):
        page = self.pages.get(name)
        if page is None:
            return
        if hasattr(page, "refresh"):
            try:
                page.refresh()
            except Exception:
                pass
        if hasattr(page, "on_show"):
            try:
                page.on_show()
            except Exception:
                pass
        self.stack.setCurrentWidget(page)
        try:
            i18n.apply_tree(page)
        except Exception:
            pass

    def app_process_events(self):
        QApplication.processEvents()

    def get_message_db(self) -> MessageDB:
        if self._msg_db is None:
            self._msg_db = MessageDB(self.project)
        return self._msg_db

    def open_model_editor(self):
        from .model_editor_window import ModelEditorWindow

        if self._model_editor is None:
            self._model_editor = ModelEditorWindow(self)
            try:
                i18n.apply_tree(self._model_editor)
            except Exception:
                pass
        self._model_editor.show()
        self._model_editor.raise_()
        self._model_editor.activateWindow()

    # ---------------- project operations
    def set_project(self, proj: ModProject):
        self.project = proj
        self._msg_db = None
        self.pages["romfs"].reset_view()
        self.pages["exefs"].refresh()
        self.pages["mods"].refresh()
        self.pages["export"].refresh()
        self.pages["home"].update_status()
        self._update_statusbar()

    def notify_changed(self):
        hp = self.pages.get("home")
        if hp:
            hp.update_status()
        for name in ("exefs", "mods", "export"):
            p = self.pages.get(name)
            if p is not None and hasattr(p, "refresh"):
                try:
                    p.refresh()
                except Exception:
                    pass
        rp = self.pages.get("romfs")
        if rp is not None and self.stack.currentWidget() is rp:
            try:
                rp.refresh()
            except Exception:
                pass
        self._update_statusbar()
        try:
            i18n.apply_tree(hp) if hp is not None else None
            i18n.apply_tree(self.status_label)
        except Exception:
            pass

    def _update_statusbar(self):
        proj = self.project
        if proj and proj.romfs_dir:
            ver = proj.romfs_version() or "未知"
            self.status_label.setText(
                f"RomFS: {proj.romfs_dir}  ·  版本 {ver}  ·  RomFS 修改 {len(proj.romfs_overlay)}  ·  ExeFS 修改 {len(proj.exefs_overlay)}"
            )
        else:
            self.status_label.setText("未加载 RomFS —— 请在主页点击“打开 RomFS 目录”")

    def require_romfs(self) -> bool:
        proj = self.project
        if proj is None or not proj.romfs_dir or not Path(proj.romfs_dir).is_dir():
            QMessageBox.information(self, "需要 RomFS", "请先在主页点击“打开 RomFS 目录”，选择游戏 RomFS 文件夹（或包含 romFS 与 exeFS 的 BotW 根目录）。")
            return False
        return True

    def _detect_layout(self, chosen: Path):
        romfs = None
        exefs = None
        for sub in ("romFS", "romfs", "RomFS"):
            if (chosen / sub).is_dir():
                romfs = chosen / sub
                break
        if romfs is None:
            romfs = chosen
        root = romfs.parent
        for sub in ("exeFS", "exefs", "ExeFS"):
            if (root / sub).is_dir():
                exefs = root / sub
                break
        if chosen.name.lower() == "exefs":
            exefs = chosen
            for sub in ("romFS", "romfs", "RomFS"):
                if (chosen.parent / sub).is_dir():
                    romfs = chosen.parent / sub
                    break
        return romfs, exefs

    def open_romfs_dialog(self):
        start = self.config.get("romfs_dir") or ""
        if not start or not Path(start).is_dir():
            cand = Path("E:/NS/BotW")
            start = str(cand) if cand.is_dir() else ""
        d = QFileDialog.getExistingDirectory(self, "选择 RomFS 目录（或 BotW 根目录）", start)
        if not d:
            return
        chosen = Path(d)
        romfs, exefs = self._detect_layout(chosen)
        if not romfs.is_dir():
            QMessageBox.warning(self, "目录无效", "未找到有效的 RomFS 目录。")
            return
        self.project.romfs_dir = romfs
        if exefs is not None:
            self.project.exefs_dir = exefs
        self.config["romfs_dir"] = str(romfs)
        if self.project.exefs_dir:
            self.config["exefs_dir"] = str(self.project.exefs_dir)
        self.save_config()
        self.pages["romfs"].reset_view()
        self.set_project(self.project)
        # jump to browser so the user sees the content immediately
        self.show_page("romfs")

    def open_exefs_dialog(self):
        start = self.config.get("exefs_dir") or ""
        if not start or not Path(start).is_dir():
            cand = Path("E:/NS/BotW/exeFS")
            start = str(cand) if cand.is_dir() else ""
        d = QFileDialog.getExistingDirectory(self, "选择 ExeFS 目录", start)
        if not d:
            return
        exefs = Path(d)
        if not (exefs / "main").is_file() and not (exefs / "main.npdm").is_file():
            r = QMessageBox.question(self, "目录确认", "该目录中未发现 main / main.npdm，仍要设置为 ExeFS 目录？")
            if r != QMessageBox.Yes:
                return
        self.project.exefs_dir = exefs
        self.config["exefs_dir"] = str(exefs)
        self.save_config()
        self.notify_changed()
        QMessageBox.information(self, "已设置", f"ExeFS 目录已设置为:\n{exefs}")
