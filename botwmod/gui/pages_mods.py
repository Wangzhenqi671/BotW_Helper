"""Mods list / project save-load page and LayeredFS export page."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QAbstractItemView, QHeaderView, QFileDialog, QMessageBox, QPlainTextEdit, QLineEdit, QCheckBox,
    QFormLayout, QGroupBox,
)

from .. import layering as LY
from ..project import ModProject


class ModsPage(QWidget):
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
        title = QLabel("修改清单 / 工程")
        title.setObjectName("PageTitle")
        top.addWidget(title, 1)
        lay.addLayout(top)
        hint = QLabel("这里列出当前工程对原版 RomFS / ExeFS 的所有修改与新增（覆盖层）。工程可保存为文件夹（project.json + overlay 文件），下次打开继续编辑。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        row = QHBoxLayout()
        self.btn_save = QPushButton("保存工程...")
        self.btn_save.clicked.connect(self._save_project)
        self.btn_load = QPushButton("打开工程...")
        self.btn_load.setObjectName("secondary")
        self.btn_load.clicked.connect(self._load_project)
        self.btn_remove = QPushButton("移除所选修改")
        self.btn_remove.setObjectName("secondary")
        self.btn_remove.clicked.connect(self._remove_selected)
        self.btn_clear = QPushButton("清空全部修改")
        self.btn_clear.setObjectName("danger")
        self.btn_clear.clicked.connect(self._clear_all)
        self.btn_refresh = QPushButton("刷新")
        self.btn_refresh.setObjectName("secondary")
        self.btn_refresh.clicked.connect(self.refresh)
        for b in (self.btn_save, self.btn_load, self.btn_remove, self.btn_clear, self.btn_refresh):
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["类型", "路径", "大小", "说明"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        lay.addWidget(self.table, 1)
        self.lbl = QLabel("")
        self.lbl.setObjectName("Hint")
        lay.addWidget(self.lbl)

    def on_project_changed(self):
        self.refresh()

    def refresh(self):
        proj = self.win.project
        self.table.setRowCount(0)
        if proj is None:
            return
        for rel in sorted(proj.romfs_overlay.keys()):
            i = self.table.rowCount()
            self.table.insertRow(i)
            note = "覆盖原版文件" if (proj.romfs_dir and (proj.romfs_dir / rel).is_file()) else "新增文件"
            for c, v in enumerate(["RomFS", rel, f"{len(proj.romfs_overlay[rel]):,}", note]):
                self.table.setItem(i, c, QTableWidgetItem(v))
        for name in sorted(proj.exefs_overlay.keys()):
            i = self.table.rowCount()
            self.table.insertRow(i)
            for c, v in enumerate(["ExeFS", name, f"{len(proj.exefs_overlay[name]):,}", "覆盖/补丁"]):
                self.table.setItem(i, c, QTableWidgetItem(v))
        self.lbl.setText(f"共 {len(proj.romfs_overlay)} 个 RomFS 修改，{len(proj.exefs_overlay)} 个 ExeFS 修改。RomFS: {proj.romfs_dir}  ·  ExeFS: {proj.exefs_dir}")

    def _remove_selected(self):
        proj = self.win.project
        row = self.table.currentRow()
        if proj is None or row < 0:
            return
        kind = self.table.item(row, 0).text()
        path = self.table.item(row, 1).text()
        r = QMessageBox.question(self, "移除修改", f"移除对 {path} 的修改，恢复原版？")
        if r != QMessageBox.Yes:
            return
        if kind == "RomFS":
            proj.remove_overlay(path)
        else:
            proj.remove_exefs_overlay(path)
        self.win.notify_changed()
        self.refresh()

    def _clear_all(self):
        proj = self.win.project
        if proj is None or (not proj.romfs_overlay and not proj.exefs_overlay):
            return
        r = QMessageBox.question(self, "清空修改", "确定清空当前工程的全部修改？此操作不可撤销。")
        if r != QMessageBox.Yes:
            return
        proj.romfs_overlay.clear()
        proj.exefs_overlay.clear()
        self.win.notify_changed()
        self.refresh()

    def _save_project(self):
        proj = self.win.project
        if proj is None:
            return
        d = QFileDialog.getExistingDirectory(self, "选择工程保存目录（将写入 project.json 与 overlay/）", "")
        if not d:
            return
        try:
            proj.save(d)
        except Exception as e:
            QMessageBox.critical(self, "保存失败", str(e))
            return
        self.lbl.setText(f"工程已保存到 {d}")
        QMessageBox.information(self, "已保存", f"工程已保存到:\n{d}")

    def _load_project(self):
        d = QFileDialog.getExistingDirectory(self, "选择工程目录（包含 project.json）", "")
        if not d:
            return
        try:
            proj = ModProject.load(d)
        except Exception as e:
            QMessageBox.critical(self, "打开失败", f"不是有效的工程目录: {e}")
            return
        self.win.set_project(proj)
        QMessageBox.information(self, "已打开", f"已打开工程: {proj.name}\nRomFS: {proj.romfs_dir}\nExeFS: {proj.exefs_dir}")


class ExportPage(QWidget):
    def __init__(self, win):
        super().__init__(win)
        self.setObjectName("Page")
        self.win = win
        self._last_out: str | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(10)
        top = QHBoxLayout()
        btn_back = QPushButton("主页")
        btn_back.setObjectName("tileBack")
        btn_back.clicked.connect(lambda: self.win.show_page("home"))
        top.addWidget(btn_back)
        top.addSpacing(10)
        title = QLabel("导出 LayeredFS（ Atmosphere / 模拟器）")
        title.setObjectName("PageTitle")
        top.addWidget(title, 1)
        lay.addLayout(top)
        hint = QLabel("LayeredFS 是 Switch 破解系统 Atmosphere 加载 MOD 的标准方式：把导出目录中的 atmosphere 文件夹复制到 SD 卡根目录即可。\n"
                      "目录结构为 atmosphere/contents/<Title ID>/romfs 与 exefs，只包含被修改/新增的文件（除非勾选“包含完整原版 RomFS”）。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        form = QFormLayout()
        row_out = QHBoxLayout()
        self.ed_out = QLineEdit()
        self.ed_out.setPlaceholderText("选择导出目录...")
        btn_browse = QPushButton("浏览...")
        btn_browse.setObjectName("secondary")
        btn_browse.clicked.connect(self._browse)
        row_out.addWidget(self.ed_out, 1)
        row_out.addWidget(btn_browse)
        form.addRow("导出目录:", row_out)
        self.lbl_tid = QLabel("")
        form.addRow("Title ID:", self.lbl_tid)
        lay.addLayout(form)

        self.chk_romfs = QCheckBox("导出 RomFS 覆盖文件")
        self.chk_romfs.setChecked(True)
        self.chk_exefs = QCheckBox("导出 ExeFS 覆盖文件（IPS 补丁等）")
        self.chk_exefs.setChecked(True)
        self.chk_full = QCheckBox("包含完整原版 RomFS（复制全部文件，耗时长、占用大，一般不需要）")
        self.chk_rstb = QCheckBox("自动更新 ResourceSizeTable（推荐）")
        self.chk_rstb.setChecked(True)
        for c in (self.chk_romfs, self.chk_exefs, self.chk_full, self.chk_rstb):
            lay.addWidget(c)

        row = QHBoxLayout()
        self.btn_export = QPushButton("导出 LayeredFS")
        self.btn_export.clicked.connect(self._export)
        self.btn_zip = QPushButton("压缩为 ZIP...")
        self.btn_zip.setObjectName("secondary")
        self.btn_zip.setEnabled(False)
        self.btn_zip.clicked.connect(self._zip)
        row.addWidget(self.btn_export)
        row.addWidget(self.btn_zip)
        row.addStretch(1)
        lay.addLayout(row)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        lay.addWidget(self.log, 1)

    def refresh(self):
        proj = self.win.project
        if proj:
            self.lbl_tid.setText(f"{proj.title_id:016x}")
        if not self.ed_out.text() and proj:
            base = proj.project_dir or (Path.cwd() if False else None)
            default = self.win.config.get("export_dir")
            if default:
                self.ed_out.setText(default)

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "选择导出目录", self.ed_out.text() or "")
        if d:
            self.ed_out.setText(d)
            self.win.update_config(export_dir=d)

    def _export(self):
        proj = self.win.project
        if proj is None or not proj.romfs_dir:
            QMessageBox.information(self, "提示", "请先打开 RomFS 目录。")
            return
        out = self.ed_out.text().strip()
        if not out:
            QMessageBox.information(self, "提示", "请选择导出目录。")
            return
        if not proj.romfs_overlay and not proj.exefs_overlay:
            r = QMessageBox.question(self, "没有修改", "当前工程没有任何修改，仍要继续导出（仅生成空目录结构）？")
            if r != QMessageBox.Yes:
                return
        self.log.clear()
        self.btn_export.setEnabled(False)
        try:
            res = LY.export_layeredfs(
                proj, out,
                include_romfs=self.chk_romfs.isChecked(),
                include_exefs=self.chk_exefs.isChecked(),
                full_romfs=self.chk_full.isChecked(),
                update_rstb=self.chk_rstb.isChecked(),
                progress=lambda m: (self.log.appendPlainText(m), self.win.app_process_events()),
            )
        except Exception as e:
            QMessageBox.critical(self, "导出失败", f"{type(e).__name__}: {e}")
            self.btn_export.setEnabled(True)
            return
        self.btn_export.setEnabled(True)
        self._last_out = res["base_dir"]
        self.btn_zip.setEnabled(True)
        self.log.appendPlainText(f"完成：{len(res['files'])} 个文件，输出目录 {res['base_dir']}")
        self.win.update_config(export_dir=out)

    def _zip(self):
        if not self._last_out:
            return
        out_root = self.ed_out.text().strip()
        default_zip = str(Path(out_root) / "botw_mod_layeredfs.zip")
        zp, _ = QFileDialog.getSaveFileName(self, "保存 ZIP", default_zip, "ZIP 压缩包 (*.zip)")
        if not zp:
            return
        try:
            path = LY.zip_directory(Path(out_root), zp, progress=lambda m: (self.log.appendPlainText(m), self.win.app_process_events()))
        except Exception as e:
            QMessageBox.critical(self, "压缩失败", str(e))
            return
        self.log.appendPlainText(f"ZIP 已生成: {path}")
