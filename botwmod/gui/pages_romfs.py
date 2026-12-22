"""RomFS browser page: explore directories and nested SARC containers, edit files."""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTreeWidget, QTreeWidgetItem,
    QLineEdit, QFileDialog, QMessageBox, QAbstractItemView, QHeaderView, QMenu,
)

from .. import formats as F
from ..project import ModProject
from ..vfs import ContainerRef, list_romfs_dir
from .dialogs import TextFormatDialog, MsbtDialog, RstbDialog, RawFileDialog

EXT_TYPE = {
    ".sbfarc": "SARC 归档", ".sblarc": "SARC 归档", ".ssarc": "SARC 归档", ".pack": "SARC 归档",
    ".sbactorpack": "SARC 归档", ".sbeventpack": "SARC 归档", ".sstats": "SARC 归档",
    ".bactorpack": "SARC 归档", ".beventpack": "SARC 归档", ".sarc": "SARC 归档",
    ".byml": "BYML 数据", ".sbyml": "BYML 数据", ".smubin": "BYML 数据", ".sblwp": "BYML 数据",
    ".bxml": "AAMP 参数", ".baiprog": "AAMP 参数", ".bgparamlist": "AAMP 参数",
    ".bmodellist": "AAMP 参数", ".bphysics": "AAMP 参数", ".batcllist": "AAMP 参数", ".aamp": "AAMP 参数",
    ".msbt": "MSBT 文本",
    ".srsizetable": "RSTB 大小表",
    ".sbfres": "BFRES 模型/贴图", ".sbmaptex": "BFRES 贴图", ".sbitemico": "BFRES 图标",
    ".sbstftex": "BFRES 贴图", ".sbreviewtex": "BFRES 贴图", ".sbmapopen": "BFRES 贴图",
    ".bfstm": "音频", ".bars": "音频", ".bfsar": "音频",
    ".sstera": "地形", ".shktmrb": "物理/碰撞", ".shknm2": "物理/碰撞", ".shksc": "物理/碰撞",
    ".sesetlist": "特效列表", ".sfmc": "地图缓存", ".sbfttf": "字体", ".sbfotf": "字体",
    ".txt": "文本", ".webm": "视频", ".jpg": "图片",
}


def guess_type(name: str) -> str:
    ext = os.path.splitext(name)[1].lower()
    return EXT_TYPE.get(ext, "原始文件")


def _human(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / (1024 * 1024):.2f} MB"


class RomfsPage(QWidget):
    def __init__(self, win):
        super().__init__(win)
        self.setObjectName("Page")
        self.win = win
        self.stack: list[dict] = []
        self._build_ui()
        self.reset_view()

    # ------------------------------------------------------------ UI
    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(10)

        top = QHBoxLayout()
        self.btn_back = QPushButton("← 返回")
        self.btn_back.setObjectName("tileBack")
        self.btn_back.clicked.connect(self._go_back)
        self.btn_home = QPushButton("主页")
        self.btn_home.setObjectName("tileBack")
        self.btn_home.clicked.connect(lambda: self.win.show_page("home"))
        self.crumb = QLabel("RomFS")
        self.crumb.setObjectName("PageTitle")
        self.crumb.setStyleSheet("font-size: 16px; font-weight: 600;")
        top.addWidget(self.btn_back)
        top.addWidget(self.btn_home)
        top.addSpacing(10)
        top.addWidget(self.crumb, 1)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("筛选当前目录...")
        self.filter.setFixedWidth(220)
        self.filter.textChanged.connect(self._apply_filter)
        top.addWidget(self.filter)
        self.btn_refresh = QPushButton("刷新")
        self.btn_refresh.setObjectName("secondary")
        self.btn_refresh.clicked.connect(self.refresh)
        top.addWidget(self.btn_refresh)
        lay.addLayout(top)

        actions = QHBoxLayout()
        self.btn_open = QPushButton("打开 / 编辑")
        self.btn_open.clicked.connect(self._open_selected)
        self.btn_replace = QPushButton("替换为本地文件...")
        self.btn_replace.setObjectName("secondary")
        self.btn_replace.clicked.connect(self._replace_selected)
        self.btn_add = QPushButton("新增文件...")
        self.btn_add.setObjectName("secondary")
        self.btn_add.clicked.connect(self._add_file)
        self.btn_export = QPushButton("导出到本地...")
        self.btn_export.setObjectName("secondary")
        self.btn_export.clicked.connect(self._export_selected)
        self.btn_delete = QPushButton("删除成员")
        self.btn_delete.setObjectName("danger")
        self.btn_delete.clicked.connect(self._delete_selected)
        self.btn_restore = QPushButton("恢复原版")
        self.btn_restore.setObjectName("secondary")
        self.btn_restore.clicked.connect(self._restore_selected)
        for b in (self.btn_open, self.btn_replace, self.btn_add, self.btn_export, self.btn_delete, self.btn_restore):
            actions.addWidget(b)
        actions.addStretch(1)
        lay.addLayout(actions)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(4)
        self.tree.setHeaderLabels(["名称", "类型", "大小", "状态"])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tree.setUniformRowHeights(True)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tree.header().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tree.header().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.tree.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.tree.itemSelectionChanged.connect(self._on_select)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._context_menu)
        lay.addWidget(self.tree, 1)

        self.info = QLabel("")
        self.info.setObjectName("Hint")
        self.info.setWordWrap(True)
        lay.addWidget(self.info)

    # ------------------------------------------------------------ navigation
    def reset_view(self):
        self.stack = [{"kind": "romfs", "rel": ""}]
        self.refresh()

    def on_project_changed(self):
        self.reset_view()

    def _view(self) -> dict:
        return self.stack[-1]

    def _go_back(self):
        if len(self.stack) > 1:
            self.stack.pop()
            self.refresh()
        else:
            self.win.show_page("home")

    def _push(self, view: dict):
        self.stack.append(view)
        self.refresh()

    def _crumb(self) -> str:
        v = self._view()
        parts = ["RomFS"]
        if v["kind"] == "romfs":
            if v["rel"]:
                parts += v["rel"].split("/")
        else:
            parts += v["ref"].top.split("/")
            for c in v["ref"].chain:
                parts += c.strip("/").split("/")
            if v["prefix"]:
                parts += v["prefix"].split("/")
        return " / ".join(parts)

    def refresh(self):
        self.crumb.setText(self._crumb())
        self.tree.clear()
        v = self._view()
        entries = []
        try:
            if self.win.project is None or (v["kind"] == "romfs" and not self.win.project.romfs_dir):
                self.info.setText("尚未设置 RomFS 目录，请回到主页点击“打开 RomFS 目录”。")
                return
            if v["kind"] == "romfs":
                entries = list_romfs_dir(self.win.project, v["rel"])
            else:
                entries = v["ref"].list_dir(v["prefix"])
        except Exception as e:
            self.info.setText(f"读取目录失败: {e}")
            return
        for e in entries:
            name = e["name"]
            is_dir = e["is_dir"]
            if is_dir:
                qitem = QTreeWidgetItem([name + "/", "目录", "", ""])
            else:
                rel_full = self._entry_rel(e)
                status = ""
                if v["kind"] == "romfs" and self.win.project.is_overlay(rel_full):
                    status = "已修改"
                elif v["kind"] == "sarc" and self.win.project.is_overlay(v["ref"].top):
                    status = "容器已修改"
                qitem = QTreeWidgetItem([name, guess_type(name), _human(e["size"]), status])
                qitem.setForeground(3, Qt.GlobalColor.yellow if status else Qt.GlobalColor.gray)
            qitem.setData(0, Qt.UserRole, e)
            self.tree.addTopLevelItem(qitem)
        self._apply_filter(self.filter.text())
        self._update_buttons()

    def _apply_filter(self, text: str):
        t = text.lower()
        for i in range(self.tree.topLevelItemCount()):
            it = self.tree.topLevelItem(i)
            it.setHidden(bool(t) and t not in it.text(0).lower())

    # ------------------------------------------------------------ helpers
    def _entry_rel(self, e: dict) -> str:
        v = self._view()
        base = v["rel"] if v["kind"] == "romfs" else v["prefix"]
        base = base.strip("/")
        return f"{base}/{e['name']}" if base else e["name"]

    def _selected_entry(self) -> dict | None:
        items = self.tree.selectedItems()
        if not items:
            it = self.tree.currentItem()
            return it.data(0, Qt.UserRole) if it is not None else None
        return items[0].data(0, Qt.UserRole)

    def _on_item_double_clicked(self, item, _col=0):
        if item is None:
            return
        self.tree.setCurrentItem(item)
        e = item.data(0, Qt.UserRole)
        if e is None:
            return
        self._open_selected()

    def _update_buttons(self):
        v = self._view()
        e = self._selected_entry()
        is_file = e is not None and not e["is_dir"]
        self.btn_open.setEnabled(e is not None)
        self.btn_replace.setEnabled(is_file)
        self.btn_export.setEnabled(is_file)
        self.btn_delete.setEnabled(is_file and v["kind"] == "sarc")
        can_restore = False
        if v["kind"] == "romfs" and is_file:
            can_restore = self.win.project.is_overlay(self._entry_rel(e))
        elif v["kind"] == "sarc":
            can_restore = self.win.project.is_overlay(v["ref"].top)
        self.btn_restore.setEnabled(can_restore)
        self.btn_add.setEnabled(self.win.project is not None and self.win.project.romfs_dir is not None)
        self.btn_delete.setVisible(v["kind"] == "sarc")

    def _on_select(self):
        self._update_buttons()
        e = self._selected_entry()
        if e is None:
            self.info.setText("")
            return
        if e["is_dir"]:
            self.info.setText(f"目录: {e['name']}")
        else:
            self.info.setText(f"{e['name']} · {guess_type(e['name'])} · {_human(e['size'])}")

    def _context_menu(self, pos):
        e = self._selected_entry()
        if e is None:
            return
        m = QMenu(self)
        m.addAction("打开 / 编辑", self._open_selected)
        if not e["is_dir"]:
            m.addAction("替换为本地文件...", self._replace_selected)
            m.addAction("导出到本地...", self._export_selected)
            if self._view()["kind"] == "sarc":
                m.addAction("删除成员", self._delete_selected)
            m.addAction("恢复原版", self._restore_selected)
        m.exec(self.tree.viewport().mapToGlobal(pos))

    def _ref_for_selected(self):
        """Return (ContainerRef for the selected file, None) or raises."""
        v = self._view()
        e = self._selected_entry()
        if e is None or e["is_dir"]:
            raise ValueError("未选中文件")
        if v["kind"] == "romfs":
            rel = self._entry_rel(e)
            return ContainerRef(self.win.project, rel, ())
        member = self._entry_rel(e)
        return ContainerRef(self.win.project, v["ref"].top, v["ref"].chain + (member,))

    # ------------------------------------------------------------ actions
    def _open_selected(self):
        e = self._selected_entry()
        if e is None:
            return
        v = self._view()
        if e["is_dir"]:
            if v["kind"] == "romfs":
                self._push({"kind": "romfs", "rel": self._entry_rel(e)})
            else:
                self._push({"kind": "sarc", "ref": v["ref"], "prefix": self._entry_rel(e)})
            return
        proj = self.win.project
        try:
            if v["kind"] == "romfs":
                ref = ContainerRef(proj, self._entry_rel(e), ())
            else:
                member = self._entry_rel(e)
                ref = ContainerRef(proj, v["ref"].top, v["ref"].chain + (member,))
            raw = ref.raw_bytes()
        except Exception as ex:
            QMessageBox.critical(self, "读取失败", str(ex))
            return
        name = e["name"]
        ext = os.path.splitext(name)[1].lower()
        # container?
        looks_container = ext in (".pack", ".sarc", ".ssarc", ".sbfarc", ".sblarc", ".sbactorpack",
                                  ".sbeventpack", ".sstats", ".bactorpack", ".beventpack") or raw[:4] == b"SARC"
        if looks_container:
            try:
                if ref.is_container():
                    self._push({"kind": "sarc", "ref": ref, "prefix": ""})
                    return
            except Exception:
                pass
        # editable formats
        try:
            inner, was_yaz0 = F.unwrap(raw)
        except Exception as ex:
            QMessageBox.critical(self, "解压失败", f"Yaz0 解压失败: {ex}")
            return
        kind = F.detect_kind(inner, name)
        result = None
        try:
            if kind == "byml":
                be, ver = F.byml_header_info(inner)
                obj = F.byml_parse(inner)
                text = F.byml_to_text(obj)
                dlg = TextFormatDialog(
                    self, f"BYML 编辑 - {name}",
                    f"YAML 文本编辑（BYML 版本 {ver}，{'大端' if be else '小端'}）。修改后点击“应用并保存”，写回时自动转回二进制。",
                    text, lambda t: F.byml_dump(F.byml_from_text(t), be, ver),
                )
                if dlg.exec():
                    result = dlg.result_bytes
            elif kind == "aamp":
                io_obj = F.aamp_parse(inner)
                text = F.aamp_to_text(io_obj)
                dlg = TextFormatDialog(
                    self, f"AAMP 编辑 - {name}",
                    f"AAMP 参数（type={io_obj.type}）。以 YAML 形式编辑，修改后点击“应用并保存”。",
                    text, lambda t: bytes(F.aamp_from_text(t).to_binary()),
                )
                if dlg.exec():
                    result = dlg.result_bytes
            elif kind == "msbt":
                msbt = F.Msbt(inner)
                dlg = MsbtDialog(self, msbt, name)
                if dlg.exec():
                    result = dlg.result_bytes
            elif kind == "rstb":
                dlg = RstbDialog(self, inner, was_yaz0, F.yaz0_alignment(raw) if was_yaz0 else 0, name)
                if dlg.exec():
                    result = dlg.result_bytes
            else:
                info = F.describe_file(raw)
                dlg = RawFileDialog(self, name, raw, info)
                if dlg.exec():
                    result = dlg.result_bytes
        except Exception as ex:
            QMessageBox.critical(self, "打开失败", f"{type(ex).__name__}: {ex}")
            return
        if result is not None:
            self._write_result(ref, result)

    def _write_result(self, ref: ContainerRef, data: bytes):
        try:
            ref.replace_self_bytes(data)
        except Exception as ex:
            QMessageBox.critical(self, "写入失败", str(ex))
            return
        self.win.notify_changed()
        self.refresh()
        self.info.setText(f"已写入修改（{len(data):,} 字节）。可在“修改清单”查看，导出或打包时生效。")

    def _replace_selected(self):
        e = self._selected_entry()
        if e is None or e["is_dir"]:
            return
        path, _ = QFileDialog.getOpenFileName(self, f"选择用于替换 {e['name']} 的本地文件", "", "所有文件 (*.*)")
        if not path:
            return
        with open(path, "rb") as f:
            data = f.read()
        try:
            ref = self._ref_for_selected()
        except Exception as ex:
            QMessageBox.critical(self, "失败", str(ex))
            return
        self._write_result(ref, data)

    def _add_file(self):
        v = self._view()
        if v["kind"] == "romfs" and not self.win.project.romfs_dir:
            return
        path, _ = QFileDialog.getOpenFileName(self, "选择要新增的本地文件", "", "所有文件 (*.*)")
        if not path:
            return
        with open(path, "rb") as f:
            data = f.read()
        default_name = os.path.basename(path)
        if v["kind"] == "romfs":
            base = v["rel"]
            rel = f"{base}/{default_name}" if base else default_name
            if self.win.project.is_overlay(rel) or (self.win.project.base_romfs_path(rel)).exists():
                r = QMessageBox.question(self, "覆盖确认", f"{rel} 已存在，是否覆盖？")
                if r != QMessageBox.Yes:
                    return
            self.win.project.set_romfs(rel, data)
        else:
            member = f"{v['prefix']}/{default_name}" if v["prefix"] else default_name
            try:
                sarc = v["ref"]._as_container()[0]
                exists = sarc.get_file(member) is not None
            except Exception:
                exists = False
            if exists:
                r = QMessageBox.question(self, "覆盖确认", f"{member} 已存在，是否覆盖？")
                if r != QMessageBox.Yes:
                    return
            try:
                v["ref"].write_member(member, data)
            except Exception as ex:
                QMessageBox.critical(self, "写入失败", str(ex))
                return
        self.win.notify_changed()
        self.refresh()
        self.info.setText(f"已新增/覆盖文件（{len(data):,} 字节）。")

    def _export_selected(self):
        e = self._selected_entry()
        if e is None or e["is_dir"]:
            return
        try:
            ref = self._ref_for_selected()
            data = ref.raw_bytes()
        except Exception as ex:
            QMessageBox.critical(self, "失败", str(ex))
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出到本地", e["name"], "所有文件 (*.*)")
        if not path:
            return
        with open(path, "wb") as f:
            f.write(data)
        self.info.setText(f"已导出到 {path}")

    def _delete_selected(self):
        v = self._view()
        e = self._selected_entry()
        if v["kind"] != "sarc" or e is None or e["is_dir"]:
            return
        member = self._entry_rel(e)
        r = QMessageBox.question(self, "删除确认", f"从容器中删除成员 {member}？\n（只影响工程覆盖数据，不会改动原始 RomFS）")
        if r != QMessageBox.Yes:
            return
        try:
            v["ref"].write_member(member, None)
        except Exception as ex:
            QMessageBox.critical(self, "删除失败", str(ex))
            return
        self.win.notify_changed()
        self.refresh()

    def _restore_selected(self):
        proj = self.win.project
        v = self._view()
        e = self._selected_entry()
        if v["kind"] == "romfs":
            if e is None or e["is_dir"]:
                return
            rel = self._entry_rel(e)
            if not proj.is_overlay(rel):
                return
            r = QMessageBox.question(self, "恢复原版", f"移除对 {rel} 的修改，恢复原版文件？")
            if r != QMessageBox.Yes:
                return
            proj.remove_overlay(rel)
        else:
            top = v["ref"].top
            if not proj.is_overlay(top):
                return
            r = QMessageBox.question(self, "恢复原版", f"移除对容器 {top} 的全部修改，恢复原版容器？")
            if r != QMessageBox.Yes:
                return
            proj.remove_overlay(top)
        self.win.notify_changed()
        self.refresh()
