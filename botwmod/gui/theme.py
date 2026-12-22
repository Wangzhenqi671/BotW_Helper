"""Windows 10 tile-style solid-colour theme for the BotW mod editor."""

BLUE = "#0078D7"
STEEL = "#005A9E"
TEAL = "#00B7C3"
DARK_TEAL = "#038387"
GREEN = "#107C10"
LIME = "#498205"
PURPLE = "#8764B8"
ORANGE = "#D83B01"
GOLD = "#FFB900"
MAGENTA = "#B4009E"
RED = "#E81123"
CRIMSON = "#C30052"
GRAY = "#505050"
DARK = "#2B2B2B"

TILE_SMALL = (140, 140)
TILE_WIDE = (292, 140)
TILE_LARGE = (292, 292)

QSS = """
* {
    font-family: "SimSun", "NSimSun", "宋体", serif;
    font-size: 14px;
    color: #FFFFFF;
}
QMainWindow, QWidget#Page, QDialog {
    background-color: #1F1F1F;
}
QWidget#HomePage { background-color: #1B1B1B; }
QLabel#Brand {
    font-size: 32px;
    font-weight: 700;
    letter-spacing: 2px;
    color: #FFFFFF;
}
QLabel#BrandSub { color: #B9B9B9; font-size: 13px; }
QLabel#PageTitle { font-size: 24px; font-weight: 600; }
QLabel#PageSub { color: #A8A8A8; font-size: 12px; }
QLabel#Hint { color: #A8A8A8; font-size: 12px; }
QLabel#CardTitle { font-size: 15px; font-weight: 600; }
QLabel#Chip {
    background-color: #2B2B2B;
    border-left: 4px solid #0078D7;
    padding: 6px 10px;
    color: #E6E6E6;
}
QFrame#Card {
    background-color: #262626;
    border: 1px solid #333333;
}
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }

QPushButton {
    background-color: #0078D7;
    border: none;
    padding: 8px 16px;
    color: #FFFFFF;
    font-weight: 600;
}
QPushButton:hover { background-color: #1A88E0; }
QPushButton:pressed { background-color: #0065B8; }
QPushButton:disabled { background-color: #2E2E2E; color: #6E6E6E; }
QPushButton#secondary { background-color: #3A3A3A; font-weight: 400; }
QPushButton#secondary:hover { background-color: #4A4A4A; }
QPushButton#secondary:pressed { background-color: #2F2F2F; }
QPushButton#secondary:disabled { background-color: #2A2A2A; color: #666666; }
QPushButton#danger { background-color: #C30052; }
QPushButton#danger:hover { background-color: #D61062; }
QPushButton#tileBack { background-color: #333333; padding: 6px 14px; font-weight: 400; }
QPushButton#tileBack:hover { background-color: #444444; }

QLineEdit, QPlainTextEdit, QTextEdit, QTextBrowser, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #262626;
    border: 1px solid #3C3C3C;
    padding: 5px 7px;
    selection-background-color: #0078D7;
}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #0078D7;
}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled { color: #777777; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background-color: #262626; border: 1px solid #3C3C3C; selection-background-color: #0078D7; }

QTreeWidget, QTableWidget, QListWidget {
    background-color: #232323;
    alternate-background-color: #282828;
    border: 1px solid #363636;
    gridline-color: #303030;
    outline: 0;
}
QTreeWidget::item, QTableWidget::item, QListWidget::item { padding: 4px 6px; }
QTreeWidget::item:selected, QTableWidget::item:selected, QListWidget::item:selected {
    background-color: #0078D7;
    color: #FFFFFF;
}
QTreeWidget::item:hover, QTableWidget::item:hover, QListWidget::item:hover { background-color: #303030; }
QTreeWidget::item:selected:hover { background-color: #0078D7; }
QHeaderView::section {
    background-color: #333333;
    border: none;
    padding: 6px;
    font-weight: 600;
}
QTableCornerButton::section { background-color: #333333; border: none; }

QProgressBar {
    background-color: #2B2B2B;
    border: 1px solid #3C3C3C;
    height: 18px;
    text-align: center;
    color: #FFFFFF;
}
QProgressBar::chunk { background-color: #00B7C3; }

QCheckBox { spacing: 8px; }
QCheckBox::indicator {
    width: 16px; height: 16px;
    border: 1px solid #6A6A6A;
    background-color: #262626;
}
QCheckBox::indicator:checked { background-color: #0078D7; border: 1px solid #0078D7; }

QScrollBar:vertical { background: #1F1F1F; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #444444; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #5A5A5A; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: #1F1F1F; height: 10px; margin: 0; }
QScrollBar::handle:horizontal { background: #444444; min-width: 30px; }
QScrollBar::handle:horizontal:hover { background: #5A5A5A; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

QTabWidget::pane { border: 1px solid #363636; top: -1px; }
QTabBar::tab {
    background: #2B2B2B; color: #BBBBBB; padding: 7px 16px; border: none; margin-right: 2px;
}
QTabBar::tab:selected { background: #0078D7; color: #FFFFFF; }
QTabBar::tab:hover { background: #3A3A3A; color: #FFFFFF; }

QMenuBar { background-color: #1F1F1F; }
QMenuBar::item:selected { background-color: #333333; }
QMenu { background-color: #262626; border: 1px solid #3C3C3C; }
QMenu::item:selected { background-color: #0078D7; }

QMessageBox { background-color: #262626; }
QMessageBox QLabel { color: #FFFFFF; }
QToolTip { background-color: #333333; color: #FFFFFF; border: 1px solid #555555; padding: 4px; }
QSplitter::handle { background-color: #333333; }
QGroupBox { border: 1px solid #363636; margin-top: 10px; padding-top: 10px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
"""
