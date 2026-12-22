"""Start page: Windows 10 style solid colour tile grid."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout, QScrollArea, QFrame

from .theme import (
    BLUE, STEEL, TEAL, DARK_TEAL, GREEN, LIME, PURPLE, ORANGE, GOLD, MAGENTA, RED, CRIMSON, GRAY, DARK,
)
from .widgets import TileButton


class HomePage(QWidget):
    def __init__(self, win):
        super().__init__(win)
        self.setObjectName("HomePage")
        self.win = win
        outer = QVBoxLayout(self)
        outer.setContentsMargins(36, 26, 36, 24)
        outer.setSpacing(6)

        brand_row = QHBoxLayout()
        left = QVBoxLayout()
        title = QLabel("BotW_Helper")
        title.setObjectName("Brand")
        sub = QLabel("《塞尔达传说：旷野之息》MOD 编辑器　·　Switch 1.6.0 / 1.8.0 / 1.9.0　·　RomFS · ExeFS · LayeredFS · NSP")
        sub.setObjectName("BrandSub")
        left.addWidget(title)
        left.addWidget(sub)
        brand_row.addLayout(left)
        brand_row.addStretch(1)
        outer.addLayout(brand_row)
        outer.addSpacing(14)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        host = QWidget()
        grid = QGridLayout(host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        scroll.setWidget(host)
        outer.addWidget(scroll, 1)

        S, W, L = 140, 292, 292

        # large tile: RomFS browser (2x2)
        self.t_browser = TileButton("▤", "RomFS 浏览器", "浏览游戏资源 / 编辑 SARC · BYML · AAMP · MSBT · RSTB", PURPLE, L, L)
        self.t_browser.clicked.connect(lambda: self._go("romfs"))
        grid.addWidget(self.t_browser, 0, 0, 2, 2)

        # open dirs
        self.t_open_romfs = TileButton("▶", "打开 RomFS 目录", "选择 romFS / BotW 根目录", TEAL, S, S)
        self.t_open_romfs.clicked.connect(self.win.open_romfs_dialog)
        grid.addWidget(self.t_open_romfs, 0, 2)

        self.t_open_exefs = TileButton("⚙", "打开 ExeFS 目录", "main / npdm / rtld", DARK_TEAL, S, S)
        self.t_open_exefs.clicked.connect(self.win.open_exefs_dialog)
        grid.addWidget(self.t_open_exefs, 0, 3)

        self.t_exefs = TileButton("✎", "ExeFS / IPS 补丁", "查看 NSO 头 / 应用 IPS", LIME, S, S)
        self.t_exefs.clicked.connect(lambda: self._go("exefs"))
        grid.addWidget(self.t_exefs, 1, 2)

        self.t_mods = TileButton("☰", "修改清单 / 工程", "保存与打开工程", ORANGE, S, S)
        self.t_mods.clicked.connect(lambda: self._go("mods"))
        grid.addWidget(self.t_mods, 1, 3)

        # wide: graphical map editor & weapon library
        self.t_map = TileButton("⌖", "地图编辑器", "图形化放置 / 编辑 / 删除 物品·武器·宝箱·敌人 生成点", GREEN, W, S)
        self.t_map.clicked.connect(lambda: self._go("map"))
        grid.addWidget(self.t_map, 2, 0, 1, 2)

        self.t_weapons = TileButton("⚔", "武器库", "图形化查看/修改武器数值 · 新增自定义武器", GOLD, W, S, dark_text=True)
        self.t_weapons.clicked.connect(lambda: self._go("weapons"))
        grid.addWidget(self.t_weapons, 2, 2, 1, 2)

        # wide: armor & enemies
        self.t_armor = TileButton("◈", "服装库", "查看/修改防具防御与特效 · 3D 外观预览 · 导入导出模型", DARK_TEAL, W, S)
        self.t_armor.clicked.connect(lambda: self._go("armor"))
        grid.addWidget(self.t_armor, 3, 0, 1, 2)

        self.t_enemies = TileButton("☠", "敌人库", "图形化修改敌人生命 / 攻击 / 速度 / 等级等数值", MAGENTA, W, S)
        self.t_enemies.clicked.connect(lambda: self._go("enemies"))
        grid.addWidget(self.t_enemies, 3, 2, 1, 2)

        # wide: quest editor & export
        self.t_quests = TileButton("✎", "任务编辑器", "读取/编辑任务文本与流程步骤 · 关联事件流程 · 新增任务", PURPLE, W, S)
        self.t_quests.clicked.connect(lambda: self._go("quests"))
        grid.addWidget(self.t_quests, 4, 0, 1, 2)

        self.t_export = TileButton("⇩", "导出 LayeredFS", "atmosphere/contents/<title id>/{romfs,exefs} · 可打包 ZIP", STEEL, W, S)
        self.t_export.clicked.connect(lambda: self._go("export"))
        grid.addWidget(self.t_export, 4, 2, 1, 2)

        self.t_nsp = TileButton("◈", "打包 NSP 安装档", "内置 NSP 构建器：Program / Control / Meta NCA + ticket + cert", CRIMSON, W, S)
        self.t_nsp.clicked.connect(lambda: self._go("nsp"))
        grid.addWidget(self.t_nsp, 5, 0, 1, 2)

        self.t_help = TileButton("?", "教程 / 帮助", "使用说明与注意事项", GRAY, S, S)
        self.t_help.clicked.connect(lambda: self._go("help"))
        grid.addWidget(self.t_help, 5, 2)

        self.t_settings = TileButton("⚒", "设置", "默认路径与配置", GRAY, S, S)
        self.t_settings.clicked.connect(lambda: self._go("settings"))
        grid.addWidget(self.t_settings, 5, 3)

        self.t_status_romfs = TileButton("●", "RomFS 未加载", "点击“打开 RomFS 目录”", DARK, S, S, clickable=True)
        self.t_status_romfs.clicked.connect(self.win.open_romfs_dialog)
        grid.addWidget(self.t_status_romfs, 6, 0)

        self.t_status_mods = TileButton("■", "修改 0 项", "版本 —", DARK, S, S, clickable=False)
        grid.addWidget(self.t_status_mods, 6, 1)

        self.t_editor3d = TileButton("⬢", "3D 编辑器", "独立工具：内置基础模型 / OBJ 导入 / 实时编辑 / 贴图颜色 / 导出 sbfres", LIME, W, S)
        self.t_editor3d.clicked.connect(self.win.open_model_editor)
        grid.addWidget(self.t_editor3d, 6, 2, 1, 2)

        self.t_lang = TileButton("A/文", "Language / 语言", "中文 / English", STEEL, S, S)
        self.t_lang.clicked.connect(self.win.open_language_dialog)
        grid.addWidget(self.t_lang, 7, 0)

        grid.setColumnStretch(4, 1)
        grid.setRowStretch(8, 1)

        self.update_status()

    def _go(self, page: str):
        if page in ("romfs", "exefs", "export", "nsp", "mods", "map", "weapons", "armor", "enemies", "quests") and not self.win.require_romfs():
            return
        self.win.show_page(page)

    def update_status(self):
        from .. import i18n

        proj = self.win.project
        if hasattr(self, "t_lang"):
            cur = "English" if i18n.get_lang() == "en" else "中文"
            self.t_lang.set_text("Language / 语言", f"当前 / Current: {cur}")
        if proj and proj.romfs_dir:
            ver = proj.romfs_version() or "未知"
            self.t_status_romfs.set_text("RomFS 已加载", f"版本 {ver} · {proj.romfs_dir}")
            exefs = "ExeFS 已设置" if proj.exefs_dir else "ExeFS 未设置"
            self.t_status_mods.set_text(f"修改 {len(proj.romfs_overlay) + len(proj.exefs_overlay)} 项", f"版本 {ver} · {exefs}")
        else:
            self.t_status_romfs.set_text("RomFS 未加载", "点击“打开 RomFS 目录”")
            self.t_status_mods.set_text("修改 0 项", "版本 —")
