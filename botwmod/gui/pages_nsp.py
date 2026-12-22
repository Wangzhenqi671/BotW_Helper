"""NSP packaging page (with background build thread)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, QComboBox, QSpinBox,
    QFormLayout, QPlainTextEdit, QFileDialog, QMessageBox, QCheckBox, QProgressBar, QGroupBox,
    QListWidget,
)

from .. import layering as LY
from ..nsp import builder as NB
from ..nsp.keys import Keys, KeysError


class NspWorker(QThread):
    log = Signal(str)
    stage = Signal(int, str, float)
    done = Signal(dict)
    fail = Signal(str)

    def __init__(self, project, opts: dict):
        super().__init__()
        self.project = project
        self.opts = opts

    def run(self):
        try:
            self.stage.emit(0, NB.STAGE_NAMES[0], 0.0)
            self.log.emit("准备 RomFS 条目（应用工程修改并更新 RSTB）...")
            entries = LY.prepare_romfs_entries(self.project, update_rstb=self.opts["update_rstb"], progress=self.log.emit)
            items = LY.prepare_exefs_items(self.project)
            self.stage.emit(0, NB.STAGE_NAMES[0], 1.0)
            self.log.emit(f"RomFS 条目 {len(entries)} 个，ExeFS 条目 {len(items)} 个")
            res = NB.build_nsp(
                None, None, self.opts["out"], self.opts["keys_path"],
                mode=self.opts["mode"],
                base_title_id=self.opts["title_id"],
                version=self.opts["version"],
                keygen=self.opts["keygen"],
                title_name=self.opts["title_name"],
                publisher=self.opts["publisher"],
                icon_path=self.opts["icon_path"],
                progress=self.log.emit,
                romfs_entries=entries,
                exefs_items=items,
                stage_cb=lambda i, n, f: self.stage.emit(i, n, f),
            )
            self.done.emit(res)
        except Exception as e:
            self.fail.emit(f"{type(e).__name__}: {e}")


class NspPage(QWidget):
    def __init__(self, win):
        super().__init__(win)
        self.setObjectName("Page")
        self.win = win
        self.worker: NspWorker | None = None
        self._keys: Keys | None = None
        self._ver_init = False
        self._build_ui()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(8)
        top = QHBoxLayout()
        btn_back = QPushButton("主页")
        btn_back.setObjectName("tileBack")
        btn_back.clicked.connect(lambda: self.win.show_page("home"))
        top.addWidget(btn_back)
        top.addSpacing(10)
        title = QLabel("打包 NSP 安装档")
        title.setObjectName("PageTitle")
        top.addWidget(title, 1)
        lay.addLayout(top)
        hint = QLabel("把当前工程（RomFS 原版 + 你的修改 + ExeFS）重新封装成可安装的 NSP。\n"
                      "需要 prod.keys（用于 NCA 头/段加密与 title key 加密）。生成的 NSP 没有任天堂官方签名，安装/运行需要 Atmosphere 及对应固件的 sigpatches（签名补丁）；"
                      "在模拟器（Eden / Ryujinx 等）中需先配置好 keys。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        form = QFormLayout()
        row_k = QHBoxLayout()
        self.ed_keys = QLineEdit()
        self.ed_keys.setPlaceholderText("选择 prod.keys / keys.dat")
        btn_kb = QPushButton("浏览...")
        btn_kb.setObjectName("secondary")
        btn_kb.clicked.connect(self._browse_keys)
        self.btn_check = QPushButton("检测密钥")
        self.btn_check.setObjectName("secondary")
        self.btn_check.clicked.connect(self._check_keys)
        row_k.addWidget(self.ed_keys, 1)
        row_k.addWidget(btn_kb)
        row_k.addWidget(self.btn_check)
        form.addRow("密钥文件:", row_k)

        self.lbl_keys = QLabel("未检测")
        self.lbl_keys.setObjectName("Hint")
        form.addRow("密钥状态:", self.lbl_keys)

        row_kg = QHBoxLayout()
        self.cmb_keygen = QComboBox()
        self.cmb_keygen.setEditable(False)
        self.cmb_keygen.setMinimumWidth(160)
        row_kg.addWidget(self.cmb_keygen)
        row_kg.addWidget(QLabel("（key_area_key_application 的索引，1 = 1.0.0 密钥，任意可用值均可）"))
        form.addRow("密钥代 keygen:", row_kg)

        self.cmb_mode = QComboBox()
        self.cmb_mode.addItem("本体 NSP（Application，Title ID 01007EF00011E000）", "base")
        self.cmb_mode.addItem("更新包 NSP（Patch，Title ID 01007EF00011E800，需高于已安装版本）", "patch")
        form.addRow("打包模式:", self.cmb_mode)

        self.ed_tid = QLineEdit("01007EF00011E000")
        form.addRow("基础 Title ID:", self.ed_tid)

        row_v = QHBoxLayout()
        self.cmb_ver = QComboBox()
        self.cmb_ver.setEditable(True)
        self.cmb_ver.addItems(["1.9.0", "1.8.0", "1.6.0", "1.0.0"])
        row_v.addWidget(self.cmb_ver)
        row_v.addWidget(QLabel("（标题版本号：更新包 NSP 必须 > 主机/模拟器已安装的版本，例如已装 1.9.0 时填 1.9.0 或更高）"))
        form.addRow("版本号:", row_v)

        self.ed_name = QLineEdit("Breath of the Wild (Mod)")
        form.addRow("游戏标题:", self.ed_name)
        self.ed_pub = QLineEdit("BotW Mod Editor")
        form.addRow("发布者:", self.ed_pub)

        row_icon = QHBoxLayout()
        self.ed_icon = QLineEdit()
        self.ed_icon.setPlaceholderText("可选：256x256 JPEG 图标（留空使用内置图标）")
        btn_ib = QPushButton("浏览...")
        btn_ib.setObjectName("secondary")
        btn_ib.clicked.connect(self._browse_icon)
        row_icon.addWidget(self.ed_icon, 1)
        row_icon.addWidget(btn_ib)
        form.addRow("图标文件:", row_icon)

        row_out = QHBoxLayout()
        self.ed_out = QLineEdit()
        self.ed_out.setPlaceholderText("输出 NSP 文件路径，例如 E:\\output\\botw_mod.nsp")
        btn_ob = QPushButton("浏览...")
        btn_ob.setObjectName("secondary")
        btn_ob.clicked.connect(self._browse_out)
        row_out.addWidget(self.ed_out, 1)
        row_out.addWidget(btn_ob)
        form.addRow("输出文件:", row_out)
        lay.addLayout(form)

        self.chk_rstb = QCheckBox("打包前自动更新 ResourceSizeTable（推荐）")
        self.chk_rstb.setChecked(True)
        lay.addWidget(self.chk_rstb)

        row = QHBoxLayout()
        self.btn_build = QPushButton("开始打包 NSP")
        self.btn_build.clicked.connect(self._start)
        row.addWidget(self.btn_build)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFormat("%p%")
        self.progress.setVisible(False)
        self.progress.setFixedWidth(340)
        row.addWidget(self.progress)
        self.lbl_stage = QLabel("")
        self.lbl_stage.setObjectName("Hint")
        row.addWidget(self.lbl_stage)
        row.addStretch(1)
        lay.addLayout(row)
        self.lst_steps = QListWidget()
        self.lst_steps.setFixedHeight(176)
        self.lst_steps.setMaximumWidth(560)
        self.lst_steps.setVisible(False)
        lay.addWidget(self.lst_steps)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        lay.addWidget(self.log, 1)

    def refresh(self):
        cfg = self.win.config
        if not self.ed_keys.text() and cfg.get("keys_path"):
            self.ed_keys.setText(cfg["keys_path"])
            self._check_keys(silent=True)
        if not self.ed_out.text():
            default = cfg.get("nsp_out")
            if default:
                self.ed_out.setText(default)
        if not self.cmb_ver.currentText():
            self.cmb_ver.setCurrentText("1.9.0")
        if not self._ver_init:
            self._ver_init = True
            proj = self.win.project
            if proj is not None and proj.romfs_dir:
                ver = proj.romfs_version()
                if ver in NB.VERSION_PRESETS:
                    self.cmb_ver.setCurrentText(ver)

    def _browse_keys(self):
        p, _ = QFileDialog.getOpenFileName(self, "选择密钥文件", self.ed_keys.text() or "", "密钥文件 (prod.keys keys.dat keys.txt *.keys);;所有文件 (*.*)")
        if p:
            self.ed_keys.setText(p)
            self.win.update_config(keys_path=p)
            self._check_keys()

    def _check_keys(self, silent=False):
        path = self.ed_keys.text().strip()
        if not path:
            if not silent:
                QMessageBox.information(self, "提示", "请选择 prod.keys 文件。")
            return
        try:
            keys = Keys.from_file(path)
            keys.header_key()
        except Exception as e:
            self._keys = None
            self.lbl_keys.setText(f"错误: {e}")
            if not silent:
                QMessageBox.warning(self, "密钥无效", str(e))
            return
        self._keys = keys
        avail = keys.available_keygens()
        self.cmb_keygen.clear()
        for kg in avail:
            self.cmb_keygen.addItem(str(kg), kg)
        try:
            sug = keys.suggest_keygen()
            idx = self.cmb_keygen.findData(sug)
            if idx >= 0:
                self.cmb_keygen.setCurrentIndex(idx)
        except KeysError:
            pass
        self.lbl_keys.setText(f"OK：header_key 可用，可用 keygen: {', '.join(map(str, avail)) if avail else '无'}")

    def _browse_icon(self):
        p, _ = QFileDialog.getOpenFileName(self, "选择图标（256x256 JPEG）", "", "图片 (*.jpg *.jpeg *.dat);;所有文件 (*.*)")
        if p:
            self.ed_icon.setText(p)

    def _browse_out(self):
        p, _ = QFileDialog.getSaveFileName(self, "保存 NSP", self.ed_out.text() or "botw_mod.nsp", "NSP 文件 (*.nsp)")
        if p:
            self.ed_out.setText(p)
            self.win.update_config(nsp_out=p)

    def _start(self):
        if self.worker is not None and self.worker.isRunning():
            return
        proj = self.win.project
        if proj is None or not proj.romfs_dir:
            QMessageBox.information(self, "提示", "请先打开 RomFS 目录（主页 → 打开 RomFS 目录）。")
            return
        if not proj.exefs_dir:
            QMessageBox.information(self, "提示", "请先设置 ExeFS 目录（主页 → 打开 ExeFS 目录）。")
            return
        self._check_keys(silent=True)
        if self._keys is None:
            QMessageBox.warning(self, "密钥无效", "请先选择有效的 prod.keys 文件并确认密钥检测通过。")
            return
        if self.cmb_keygen.count() == 0:
            QMessageBox.warning(self, "密钥无效", "密钥文件中没有可用的 key_area_key_application_XX。")
            return
        keygen = self.cmb_keygen.currentData()
        mode = self.cmb_mode.currentData()
        try:
            title_id = int(self.ed_tid.text().strip(), 16)
        except ValueError:
            QMessageBox.warning(self, "Title ID 无效", "Title ID 应为 16 位十六进制，例如 01007EF00011E000")
            return
        try:
            version = NB.parse_version(self.cmb_ver.currentText())
        except Exception as e:
            QMessageBox.warning(self, "版本号无效", str(e))
            return
        out = self.ed_out.text().strip()
        if not out:
            QMessageBox.information(self, "提示", "请先选择输出 NSP 路径。")
            return
        icon = self.ed_icon.text().strip() or None
        if icon and not Path(icon).is_file():
            QMessageBox.warning(self, "图标无效", "图标文件不存在。")
            return
        title_name = self.ed_name.text().strip() or "Breath of the Wild (Mod)"
        publisher = self.ed_pub.text().strip() or "BotW Mod Editor"
        if not proj.romfs_overlay and not proj.exefs_overlay:
            r = QMessageBox.question(self, "没有修改", "当前工程没有任何修改，仍要打包 NSP？")
            if r != QMessageBox.Yes:
                return
        self.win.update_config(keys_path=self.ed_keys.text().strip(), nsp_out=out)
        opts = {
            "out": out, "keys_path": self.ed_keys.text().strip(), "mode": mode,
            "title_id": title_id, "version": version, "keygen": keygen,
            "title_name": title_name, "publisher": publisher, "icon_path": icon,
            "update_rstb": self.chk_rstb.isChecked(),
        }
        self.log.clear()
        self.log.appendPlainText(f"开始打包：模式={mode}, TitleID={title_id:016x}, 版本={NB.format_version(version)} (0x{version:X}), keygen={keygen}")
        self.log.appendPlainText(f"输出: {out}")
        self.btn_build.setEnabled(False)
        self.progress.setValue(0)
        self.progress.setVisible(True)
        self.lst_steps.setVisible(True)
        self._reset_steps()
        self.lbl_stage.setText(f"步骤 1/{len(NB.STAGE_NAMES)}：{NB.STAGE_NAMES[0]}  0%")
        self.worker = NspWorker(proj, opts)
        self.worker.log.connect(self._append_log)
        self.worker.stage.connect(self._on_stage)
        self.worker.done.connect(self._done)
        self.worker.fail.connect(self._fail)
        self.worker.start()

    def _reset_steps(self):
        names = NB.STAGE_NAMES
        self._stage_names = names
        self.lst_steps.clear()
        for i, n in enumerate(names):
            self.lst_steps.addItem(f"…  {i + 1}/{len(names)}  {n}")

    def _on_stage(self, idx: int, name: str, frac: float):
        names = getattr(self, "_stage_names", NB.STAGE_NAMES)
        n = len(names)
        frac = max(0.0, min(1.0, float(frac)))
        overall = ((idx + frac) / n) * 100.0
        self.progress.setValue(int(overall))
        self.lbl_stage.setText(f"步骤 {idx + 1}/{n}：{name}  {int(frac * 100)}%")
        for k, nm in enumerate(names):
            if k < idx or (k == idx and frac >= 1.0):
                mark = "✔"
            elif k == idx:
                mark = "▶"
            else:
                mark = "…"
            it = self.lst_steps.item(k)
            if it is not None:
                it.setText(f"{mark}  {k + 1}/{n}  {nm}")

    def _append_log(self, msg: str):
        self.log.appendPlainText(msg)
        sb = self.log.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _finish_ui(self):
        self.btn_build.setEnabled(True)

    def _done(self, res: dict):
        self._finish_ui()
        self.progress.setValue(100)
        names = getattr(self, "_stage_names", NB.STAGE_NAMES)
        if hasattr(self, "lst_steps"):
            for k, nm in enumerate(names):
                it = self.lst_steps.item(k)
                if it is not None:
                    it.setText(f"✔  {k + 1}/{len(names)}  {nm}")
        self.lbl_stage.setText("全部步骤完成 100%")
        self._append_log(f"NSP 打包完成: {res['nsp_path']} ({res['nsp_size'] / (1024 * 1024):.2f} MiB)")
        self._append_log(f"Program NCA: {res['program_nca']}.nca  Control NCA: {res['control_nca']}.nca  Meta NCA: {res['meta_nca']}.cnmt.nca")
        QMessageBox.information(self, "打包完成", f"NSP 已生成:\n{res['nsp_path']}\n\n大小 {res['nsp_size'] / (1024 * 1024):.2f} MiB\n"
                            f"Title ID: {res['title_id']:016x}\n版本: {NB.format_version(res['version'])}\n\n"
                            "注意：未签名 NSP 需要 Atmosphere + 对应固件的 sigpatches 才能安装运行。")

    def _fail(self, msg: str):
        self._finish_ui()
        self.lbl_stage.setText("打包失败")
        self._append_log(f"失败: {msg}")
        QMessageBox.critical(self, "打包失败", msg)
