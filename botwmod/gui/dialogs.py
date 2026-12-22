"""Editor dialogs for BYML/AAMP text, MSBT text, RSTB and raw files."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QMessageBox,
    QListWidget, QListWidgetItem, QSplitter, QLineEdit, QSpinBox, QWidget, QFormLayout,
    QTabWidget, QFileDialog, QDialogButtonBox,
)

from .. import formats as F


def _mono_font() -> QFont:
    f = QFont("Consolas")
    f.setStyleHint(QFont.Monospace)
    f.setPointSize(10)
    return f


class TextFormatDialog(QDialog):
    def __init__(self, parent, title: str, subtitle: str, text: str, apply_fn):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(820, 680)
        self._apply_fn = apply_fn
        self.result_bytes: bytes | None = None
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(f"<b>{title}</b>"))
        sub = QLabel(subtitle)
        sub.setObjectName("Hint")
        sub.setWordWrap(True)
        lay.addWidget(sub)
        self.edit = QPlainTextEdit()
        self.edit.setFont(_mono_font())
        self.edit.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.edit.setPlainText(text)
        lay.addWidget(self.edit, 1)
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self.btn_apply = QPushButton("应用并保存")
        self.btn_apply.setDefault(True)
        self.btn_apply.clicked.connect(self._apply)
        btn_cancel = QPushButton("取消")
        btn_cancel.setObjectName("secondary")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_apply)
        btn_row.addWidget(btn_cancel)
        lay.addLayout(btn_row)

    def _apply(self):
        try:
            self.result_bytes = self._apply_fn(self.edit.toPlainText())
        except Exception as e:
            QMessageBox.warning(self, "解析失败", f"文本无法解析，请检查格式：\n{e}")
            return
        self.accept()


class MsbtDialog(QDialog):
    def __init__(self, parent, msbt: F.Msbt, file_name: str):
        super().__init__(parent)
        self.setWindowTitle(f"MSBT 文本编辑 - {file_name}")
        self.resize(1000, 660)
        self.msbt = msbt
        self.result_bytes: bytes | None = None
        self._cur_label: str | None = None
        self._pairs = msbt.label_pairs()

        lay = QVBoxLayout(self)
        head = QLabel(f"<b>MSBT 文本编辑</b>　<span style='color:#A8A8A8'>{file_name} · {len(self._pairs)} 个标签 · 编码 "
                      f"{'UTF-16' if msbt.encoding == 1 else 'UTF-8'}</span>")
        lay.addWidget(head)
        hint = QLabel("左侧选择标签，右侧编辑文本。文本中的控制符（如 \\x0e）为游戏控制码，请勿删除或改动位置；换行属于正常字符。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("筛选标签...")
        self.filter.textChanged.connect(self._apply_filter)
        ll.addWidget(self.filter)
        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._on_select)
        ll.addWidget(self.list, 1)
        split.addWidget(left)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.lbl_cur = QLabel("（未选择标签）")
        self.lbl_cur.setObjectName("Chip")
        rl.addWidget(self.lbl_cur)
        self.text = QPlainTextEdit()
        self.text.setFont(_mono_font())
        rl.addWidget(self.text, 1)
        split.addWidget(right)
        split.setSizes([300, 700])
        lay.addWidget(split, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_apply = QPushButton("保存并写入")
        btn_apply.setDefault(True)
        btn_apply.clicked.connect(self._save)
        btn_cancel = QPushButton("取消")
        btn_cancel.setObjectName("secondary")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_apply)
        btn_row.addWidget(btn_cancel)
        lay.addLayout(btn_row)

        for label, _ in self._pairs:
            it = QListWidgetItem(label)
            it.setData(Qt.UserRole, label)
            self.list.addItem(it)
        if self.list.count():
            self.list.setCurrentRow(0)

    def _apply_filter(self, text: str):
        t = text.lower()
        for i in range(self.list.count()):
            it = self.list.item(i)
            it.setHidden(bool(t) and t not in it.text().lower())

    def _commit_current(self):
        if self._cur_label is None:
            return
        label = self._cur_label
        new_text = self.text.toPlainText()
        try:
            self.msbt.set_label_text(label, new_text)
        except Exception:
            pass

    def _on_select(self, current, previous):
        if previous is not None and self._cur_label is not None:
            self._commit_current()
        if current is None:
            self._cur_label = None
            self.lbl_cur.setText("（未选择标签）")
            self.text.setPlainText("")
            return
        label = current.data(Qt.UserRole)
        self._cur_label = label
        idx = self.msbt.labels.get(label, -1)
        txt = self.msbt.strings[idx] if 0 <= idx < len(self.msbt.strings) else ""
        self.lbl_cur.setText(f"{label}  (索引 {idx})")
        self.text.setPlainText(txt)

    def _save(self):
        self._commit_current()
        try:
            self.result_bytes = self.msbt.to_bytes()
        except Exception as e:
            QMessageBox.warning(self, "保存失败", str(e))
            return
        self.accept()


class RstbDialog(QDialog):
    def __init__(self, parent, inner: bytes, was_yaz0: bool, alignment: int, file_name: str):
        super().__init__(parent)
        self.setWindowTitle(f"ResourceSizeTable - {file_name}")
        self.resize(760, 520)
        self._was_yaz0 = was_yaz0
        self._alignment = alignment
        self.table = F.rstb_parse(inner)
        self.result_bytes: bytes | None = None

        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("<b>资源大小表 (RSTB)</b>"))
        self.lbl_info = QLabel(f"共 {len(self.table.crc32_map) + len(self.table.name_map)} 条记录（CRC32 表 {len(self.table.crc32_map)} + 名称表 {len(self.table.name_map)}）")
        self.lbl_info.setObjectName("Hint")
        lay.addWidget(self.lbl_info)
        hint = QLabel("键名为资源路径（去掉 .s 前缀，例如 Actor/Pack/Enemy_AirOctarock.sbactorpack → Actor/Pack/Enemy_AirOctarock.bactorpack）。\n改动 RomFS 文件后，导出/打包时会自动更新对应条目，一般无需手动修改。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        form = QFormLayout()
        self.ed_path = QLineEdit()
        self.ed_path.setPlaceholderText("RomFS 路径，例如 Actor/Pack/Enemy_AirOctarock.sbactorpack 或资源键名")
        form.addRow("资源路径:", self.ed_path)
        self.lbl_cur = QLabel("—")
        form.addRow("当前大小:", self.lbl_cur)
        self.spin = QSpinBox()
        self.spin.setRange(0, 0x7FFFFFFF)
        self.spin.setSingleStep(0x100)
        form.addRow("新大小 (字节):", self.spin)
        lay.addLayout(form)

        row = QHBoxLayout()
        btn_q = QPushButton("查询")
        btn_q.setObjectName("secondary")
        btn_q.clicked.connect(self._query)
        self.btn_set = QPushButton("设置")
        self.btn_set.clicked.connect(self._set)
        row.addWidget(btn_q)
        row.addWidget(self.btn_set)
        row.addStretch(1)
        lay.addLayout(row)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFont(_mono_font())
        lay.addWidget(self.log, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_ok = QPushButton("保存并写入")
        btn_ok.clicked.connect(self._save)
        btn_cancel = QPushButton("取消")
        btn_cancel.setObjectName("secondary")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_ok)
        btn_row.addWidget(btn_cancel)
        lay.addLayout(btn_row)

    def _key(self) -> str:
        p = self.ed_path.text().strip()
        if not p:
            return ""
        # accept both romfs relative path and resource key
        return F.rstdb_key(p)

    def _query(self):
        key = self._key()
        if not key:
            return
        size = self.table.get_size(key)
        self.lbl_cur.setText(f"{size} 字节 (0x{size:X})" if size else "未找到条目")
        self.log.appendPlainText(f"查询 {key} -> {size}")
        if size:
            self.spin.setValue(min(size, 0xFFFFFFFF))

    def _set(self):
        key = self._key()
        if not key:
            return
        self.table.set_size(key, int(self.spin.value()))
        self.log.appendPlainText(f"设置 {key} = {self.spin.value()}")

    def _save(self):
        try:
            data = F.rstb_dump(self.table)
            if self._was_yaz0:
                data = F.wrap_yaz0(data, self._alignment, 7)
            self.result_bytes = data
        except Exception as e:
            QMessageBox.warning(self, "保存失败", str(e))
            return
        self.accept()


def hexdump(data: bytes, limit: int = 8192) -> str:
    lines = []
    chunk = data[:limit]
    for off in range(0, len(chunk), 16):
        row = chunk[off : off + 16]
        hexs = " ".join(f"{b:02X}" for b in row)
        asci = "".join(chr(b) if 32 <= b < 127 else "." for b in row)
        lines.append(f"{off:08X}  {hexs:<48}  {asci}")
    if len(data) > limit:
        lines.append(f"... (仅显示前 {limit} 字节，共 {len(data)} 字节)")
    return "\n".join(lines)


class RawFileDialog(QDialog):
    def __init__(self, parent, name: str, raw: bytes, info: dict):
        super().__init__(parent)
        self.setWindowTitle(f"文件信息 - {name}")
        self.resize(760, 600)
        self._raw = raw
        self._info = info
        self._name = name
        self.result_bytes: bytes | None = None
        lay = QVBoxLayout(self)
        inner, was_yaz0 = F.unwrap(raw) if raw[:4] == b"Yaz0" else (raw, False)
        self._inner = inner
        self._was_yaz0 = was_yaz0
        self._align = F.yaz0_alignment(raw) if was_yaz0 else 0
        lay.addWidget(QLabel(f"<b>{name}</b>"))
        summary = (f"类型: {info.get('label','?')}　·　存储大小: {len(raw):,} 字节　·　解压后: {len(inner):,} 字节　·　"
                   f"Yaz0: {'是' if was_yaz0 else '否'}")
        lbl = QLabel(summary)
        lbl.setObjectName("Hint")
        lbl.setWordWrap(True)
        lay.addWidget(lbl)

        self.tabs = QTabWidget()
        self.hexview = QPlainTextEdit()
        self.hexview.setReadOnly(True)
        self.hexview.setFont(_mono_font())
        self.hexview.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.hexview.setPlainText(hexdump(inner))
        self.tabs.addTab(self.hexview, "十六进制预览")

        self.textedit = None
        if name.lower().endswith((".txt", ".json", ".xml", ".cfg")) and len(inner) < 2_000_000:
            self.textedit = QPlainTextEdit()
            self.textedit.setFont(_mono_font())
            self.textedit.setPlainText(inner.decode("utf-8", errors="replace"))
            self.tabs.addTab(self.textedit, "文本编辑")
        lay.addWidget(self.tabs, 1)

        row = QHBoxLayout()
        btn_replace = QPushButton("替换为本地文件...")
        btn_replace.clicked.connect(self._replace)
        btn_export = QPushButton("导出到本地...")
        btn_export.setObjectName("secondary")
        btn_export.clicked.connect(self._export)
        row.addWidget(btn_replace)
        row.addWidget(btn_export)
        row.addStretch(1)
        btn_ok = QPushButton("保存")
        btn_ok.clicked.connect(self._save)
        btn_cancel = QPushButton("关闭")
        btn_cancel.setObjectName("secondary")
        btn_cancel.clicked.connect(self.reject)
        row.addWidget(btn_ok)
        row.addWidget(btn_cancel)
        lay.addLayout(row)

    def _replace(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择替换文件", "", "所有文件 (*.*)")
        if not path:
            return
        with open(path, "rb") as f:
            data = f.read()
        self.result_bytes = data
        self.accept()

    def _export(self):
        path, _ = QFileDialog.getSaveFileName(self, "导出到本地", self._name.split("/")[-1], "所有文件 (*.*)")
        if not path:
            return
        with open(path, "wb") as f:
            f.write(self.result_bytes if self.result_bytes is not None else self._raw)
        QMessageBox.information(self, "已导出", f"已导出到:\n{path}")

    def _save(self):
        if self.textedit is not None:
            data = self.textedit.toPlainText().encode("utf-8")
            if self._was_yaz0:
                data = F.wrap_yaz0(data, self._align, 7)
            self.result_bytes = data
        else:
            self.result_bytes = self._raw
        self.accept()
