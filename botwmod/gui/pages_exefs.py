"""ExeFS / NSO / IPS patch page."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QAbstractItemView, QHeaderView, QFileDialog, QMessageBox, QPlainTextEdit,
)

from .. import exefs as EX


class ExefsPage(QWidget):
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
        title = QLabel("ExeFS 工具 / IPS 补丁")
        title.setObjectName("PageTitle")
        top.addWidget(title, 1)
        lay.addLayout(top)

        hint = QLabel("ExeFS 包含 main (NSO 可执行模块)、main.npdm、rtld、sdk、subsdk0。可用 IPS 补丁修改代码段，或直接替换文件；修改结果会随 LayeredFS（atmosphere/contents/<title id>/exefs）或 NSP 一起导出。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        row = QHBoxLayout()
        self.btn_ips = QPushButton("应用 IPS 补丁...")
        self.btn_ips.clicked.connect(self._apply_ips)
        self.btn_replace = QPushButton("替换为本地文件...")
        self.btn_replace.setObjectName("secondary")
        self.btn_replace.clicked.connect(self._replace_file)
        self.btn_export = QPushButton("导出到本地...")
        self.btn_export.setObjectName("secondary")
        self.btn_export.clicked.connect(self._export_file)
        self.btn_restore = QPushButton("恢复原版")
        self.btn_restore.setObjectName("secondary")
        self.btn_restore.clicked.connect(self._restore)
        self.btn_refresh = QPushButton("刷新")
        self.btn_refresh.setObjectName("secondary")
        self.btn_refresh.clicked.connect(self.refresh)
        for b in (self.btn_ips, self.btn_replace, self.btn_export, self.btn_restore, self.btn_refresh):
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["文件", "大小", "模块", "状态"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._show_info)
        lay.addWidget(self.table, 1)

        self.info = QPlainTextEdit()
        self.info.setReadOnly(True)
        self.info.setFixedHeight(200)
        self.info.setStyleSheet("font-family: Consolas, monospace;")
        lay.addWidget(self.info)

    def on_project_changed(self):
        self.refresh()

    def refresh(self):
        proj = self.win.project
        self.table.setRowCount(0)
        if proj is None or not proj.exefs_dir:
            self.info.setPlainText("尚未设置 ExeFS 目录，请回到主页点击“打开 ExeFS 目录”。")
            return
        try:
            rows = proj.list_exefs()
        except Exception as e:
            self.info.setPlainText(f"读取 ExeFS 失败: {e}")
            return
        for r in rows:
            i = self.table.rowCount()
            self.table.insertRow(i)
            data = proj.read_exefs(r["name"])
            nso = EX.parse_nso(data)
            module = nso["module_name"] if nso else ("NPDM" if r["name"].endswith(".npdm") else "")
            for col, val in enumerate([r["name"], f"{r['size']:,}", module, "已修改" if r["modified"] else ""]):
                it = QTableWidgetItem(val)
                if col == 3 and r["modified"]:
                    it.setForeground(Qt.yellow)
                self.table.setItem(i, col, it)
        if rows:
            self.table.selectRow(0)

    def _selected_name(self) -> str | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        it = self.table.item(row, 0)
        return it.text() if it else None

    def _show_info(self):
        name = self._selected_name()
        proj = self.win.project
        if not name or proj is None:
            self.info.setPlainText("")
            return
        try:
            data = proj.read_exefs(name)
        except Exception as e:
            self.info.setPlainText(str(e))
            return
        nso = EX.parse_nso(data)
        if not nso:
            self.info.setPlainText(f"{name}\n大小: {len(data):,} 字节\n（非 NSO0 模块，例如 main.npdm 为 NPDM 元数据）\n前 32 字节: {data[:32].hex(' ')}")
            return
        lines = [
            f"文件: {name}  ({nso['size']:,} 字节)",
            f"模块名: {nso['module_name']}    Module ID: {nso['module_id'][:32]}...",
            f"版本: {nso['version']}    Flags: 0x{nso['flags']:08X}  "
            f"(text压缩={nso['text_compressed']}, rodata压缩={nso['rodata_compressed']}, data压缩={nso['data_compressed']})",
            f".text   : file 0x{nso['text_file_offset']:X} (压缩后 {nso['text_file_size']:,})  mem 0x{nso['text_memory_offset']:X} (大小 {nso['text_size']:,})",
            f".rodata : file 0x{nso['rodata_file_offset']:X} (压缩后 {nso['rodata_file_size']:,})  mem 0x{nso['rodata_memory_offset']:X} (大小 {nso['rodata_size']:,})",
            f".data   : file 0x{nso['data_file_offset']:X} (压缩后 {nso['data_file_size']:,})  mem 0x{nso['data_memory_offset']:X} (大小 {nso['data_size']:,})",
            f".bss    : {nso['bss_size']:,} 字节",
        ]
        self.info.setPlainText("\n".join(lines))

    def _apply_ips(self):
        proj = self.win.project
        name = self._selected_name()
        if proj is None or not name:
            QMessageBox.information(self, "提示", "请先选择要打补丁的 ExeFS 文件（通常是 main）。")
            return
        path, _ = QFileDialog.getOpenFileName(self, "选择 IPS / IPS32 补丁文件", "", "IPS 补丁 (*.ips *.ips32);;所有文件 (*.*)")
        if not path:
            return
        try:
            patch = open(path, "rb").read()
            data = proj.read_exefs(name)
            out = EX.apply_ips(data, patch)
            proj.set_exefs(name, out)
        except Exception as e:
            QMessageBox.critical(self, "补丁失败", f"{type(e).__name__}: {e}")
            return
        self.win.notify_changed()
        self.refresh()
        QMessageBox.information(self, "完成", f"已对 {name} 应用补丁：{len(data):,} → {len(out):,} 字节。")

    def _replace_file(self):
        proj = self.win.project
        name = self._selected_name()
        if proj is None or not name:
            return
        path, _ = QFileDialog.getOpenFileName(self, f"选择用于替换 {name} 的本地文件", "", "所有文件 (*.*)")
        if not path:
            return
        try:
            proj.set_exefs(name, open(path, "rb").read())
        except Exception as e:
            QMessageBox.critical(self, "失败", str(e))
            return
        self.win.notify_changed()
        self.refresh()

    def _export_file(self):
        proj = self.win.project
        name = self._selected_name()
        if proj is None or not name:
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出到本地", name, "所有文件 (*.*)")
        if not path:
            return
        with open(path, "wb") as f:
            f.write(proj.read_exefs(name))
        QMessageBox.information(self, "已导出", path)

    def _restore(self):
        proj = self.win.project
        name = self._selected_name()
        if proj is None or not name:
            return
        if name not in proj.exefs_overlay:
            return
        r = QMessageBox.question(self, "恢复原版", f"移除对 {name} 的修改，恢复原版文件？")
        if r != QMessageBox.Yes:
            return
        proj.remove_exefs_overlay(name)
        self.win.notify_changed()
        self.refresh()
