"""BotW_Helper entry point."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
CONFIG_PATH = APP_DIR / "config.json"


def _load_lang() -> str:
    try:
        if CONFIG_PATH.is_file():
            d = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
            v = d.get("language")
            if v in ("zh", "en"):
                return v
    except Exception:
        pass
    return ""


def _save_lang(lang: str):
    try:
        d = {}
        if CONFIG_PATH.is_file():
            d = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
            if not isinstance(d, dict):
                d = {}
        d["language"] = lang
        CONFIG_PATH.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def main():
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QFont

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    font = QFont("SimSun")
    font.setFamilies(["SimSun", "NSimSun"])
    font.setPointSize(10)
    app.setFont(font)

    from botwmod import i18n
    from botwmod.gui.language_dialog import LanguageDialog

    i18n.install()
    lang = _load_lang()
    if lang not in ("zh", "en"):
        dlg = LanguageDialog(None, None)
        dlg.exec()
        lang = dlg.result_lang or "zh"
        _save_lang(lang)
    i18n.set_lang(lang)

    from botwmod.gui.main_window import MainWindow

    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
