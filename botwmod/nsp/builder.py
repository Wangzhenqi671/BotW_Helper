"""High level NSP builder: ExeFS + RomFS -> Program/Control/Meta NCAs -> NSP."""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from typing import Callable

from . import cnmt as cnmt_mod
from .keys import Keys, KeysError
from .nacp import build_nacp
from .nca import Pfs0Section, RomFsSection, build_nca, DEFAULT_SDK_VERSION
from .pfs0 import write_pfs0
from .romfs import build_romfs, collect_dir_entries
from .ticket import build_ticket

BOTW_BASE_TITLE_ID = 0x01007EF00011E000
BOTW_PATCH_TITLE_ID = 0x01007EF00011E800
ASSETS_DIR = Path(__file__).parent / "assets"
COMMON_CERT = ASSETS_DIR / "common.cert"
DEFAULT_ICON = ASSETS_DIR / "default_icon.dat"

# Switch title versions: (major << 16) | (minor << 8) | patch
VERSION_PRESETS = {
    "1.0.0": 0x00010000,
    "1.6.0": 0x00010600,
    "1.8.0": 0x00010800,
    "1.9.0": 0x00010900,
}


def parse_version(text: str) -> int:
    text = text.strip().lstrip("vV")
    parts = text.split(".")
    if not parts or not all(p.isdigit() for p in parts if p) or len(parts) > 3:
        raise ValueError("版本号格式应为 主.次.修订，例如 1.9.0")
    nums = [int(p or "0") for p in parts] + [0] * (3 - len(parts))
    major, minor, patch = nums[:3]
    if not (0 <= major < 0x8000 and 0 <= minor < 256 and 0 <= patch < 256):
        raise ValueError("版本号数值超出范围")
    return (major << 16) | (minor << 8) | patch


def format_version(v: int) -> str:
    return f"{v >> 16}.{(v >> 8) & 0xFF}.{v & 0xFF}"


class NspBuildError(Exception):
    pass


STAGE_NAMES = [
    "准备工程条目",
    "构建 RomFS 镜像",
    "构建 Program NCA (ExeFS + RomFS)",
    "构建 Control NCA",
    "构建 CNMT 与 Meta NCA",
    "生成 ticket / cert",
    "写入 NSP",
]


def build_nsp(
    romfs_dir: str | Path | None,
    exefs_dir: str | Path | None,
    out_nsp: str | Path,
    keys_path: str | Path,
    *,
    mode: str = "base",  # "base" -> Application NSP, "patch" -> Patch (update) NSP
    base_title_id: int = BOTW_BASE_TITLE_ID,
    version: int = VERSION_PRESETS["1.9.0"],
    keygen: int | None = None,
    title_name: str = "The Legend of Zelda: Breath of the Wild (Mod)",
    publisher: str = "BotW Mod Editor",
    display_version: str = "",
    icon_path: str | Path | None = None,
    sdk_version: int = DEFAULT_SDK_VERSION,
    progress: Callable[[str], None] | None = None,
    romfs_entries: list[tuple[str, int, object]] | None = None,
    exefs_items: list[tuple[str, bytes | str | Path]] | None = None,
    stage_cb: Callable[[int, str, float], None] | None = None,
) -> dict:
    def log(msg: str):
        if progress:
            progress(msg)

    def _st(idx: int, frac: float = 0.0):
        if stage_cb:
            stage_cb(idx, STAGE_NAMES[idx], max(0.0, min(1.0, float(frac))))

    out_nsp = Path(out_nsp)
    if romfs_entries is None:
        if romfs_dir is None or not Path(romfs_dir).is_dir():
            raise NspBuildError(f"RomFS 目录不存在: {romfs_dir}")
    if exefs_items is None:
        if exefs_dir is None or not Path(exefs_dir).is_dir():
            raise NspBuildError(f"ExeFS 目录不存在: {exefs_dir}")
        exefs_items = [(p.name, str(p)) for p in sorted(Path(exefs_dir).iterdir(), key=lambda p: p.name) if p.is_file()]
    exefs_names = [n for n, _ in exefs_items]
    if "main" not in exefs_names:
        raise NspBuildError("ExeFS 缺少 main 文件")
    if "main.npdm" not in exefs_names:
        raise NspBuildError("ExeFS 缺少 main.npdm 文件")

    keys = Keys.from_file(keys_path)
    if keygen is None:
        keygen = keys.suggest_keygen()
    if not keys.has_keygen(keygen):
        raise NspBuildError(f"密钥文件不支持 keygen {keygen}（缺少 key_area_key_application_{keygen-1:02x}）")
    keys.header_key()  # validate early
    keys.titlekek(keygen)

    if mode == "patch":
        title_id = (base_title_id + 0x800) & 0xFFFFFFFFFFFFFFFF
        meta_type = cnmt_mod.META_TYPE_PATCH
    else:
        title_id = base_title_id
        meta_type = cnmt_mod.META_TYPE_APPLICATION

    titlekey = os.urandom(16)
    out_nsp.parent.mkdir(parents=True, exist_ok=True)
    tmpdir = tempfile.mkdtemp(prefix=".botw_nsp_tmp_", dir=str(out_nsp.parent))
    try:
        # 1. RomFS image
        _st(1, 0.0)
        log("正在构建 RomFS 镜像（遍历文件）...")
        romfs_img = os.path.join(tmpdir, "program.romfs")
        if romfs_entries is None:
            entries = collect_dir_entries(romfs_dir)
        else:
            entries = romfs_entries
        total_files = len(entries)
        with open(romfs_img, "wb") as f:
            logical_size = build_romfs(f, 0, entries, progress=lambda d, t: _st(1, d / max(1, t)))
        _st(1, 1.0)
        log(f"RomFS 镜像完成: {total_files} 个文件, 逻辑大小 {logical_size / (1024**3):.2f} GiB")

        # 2. Program NCA
        _st(2, 0.0)
        log("构建 Program NCA (ExeFS + RomFS)...")
        prog = os.path.join(tmpdir, "program.nca")
        exefs_sec = Pfs0Section(list(exefs_items), 0x10000, tmpdir, "exefs")
        romfs_sec = RomFsSection(tmpdir, "program_romfs", l6_path=romfs_img, l6_logical_size=logical_size)
        prog_id, prog_sha, prog_size = build_nca(
            prog,
            [exefs_sec, romfs_sec],
            content_type=0,
            title_id=title_id,
            keys=keys,
            keygen=keygen,
            titlekey=titlekey,
            sdk_version=sdk_version,
            progress=log,
            progress_frac=lambda f: _st(2, f),
        )
        _st(2, 1.0)
        log(f"Program NCA 完成: {prog_id}.nca ({prog_size} 字节)")
        try:
            os.remove(romfs_img)
        except OSError:
            pass

        # 3. Control NCA
        _st(3, 0.0)
        log("构建 Control NCA (control.nacp + 图标)...")
        if not display_version:
            display_version = format_version(version)
        nacp = build_nacp(title_name, publisher, display_version, base_title_id)
        icon_bytes = Path(icon_path).read_bytes() if icon_path else DEFAULT_ICON.read_bytes()
        ctrl = os.path.join(tmpdir, "control.nca")
        ctrl_sec = RomFsSection(
            tmpdir,
            "control_romfs",
            files=[("control.nacp", len(nacp), nacp), ("icon_AmericanEnglish.dat", len(icon_bytes), icon_bytes)],
        )
        ctrl_id, ctrl_sha, ctrl_size = build_nca(
            ctrl,
            [ctrl_sec],
            content_type=2,
            title_id=title_id,
            keys=keys,
            keygen=keygen,
            titlekey=titlekey,
            sdk_version=sdk_version,
            progress=log,
            progress_frac=lambda f: _st(3, f),
        )
        _st(3, 1.0)
        log(f"Control NCA 完成: {ctrl_id}.nca ({ctrl_size} 字节)")

        # 4. CNMT + Meta NCA
        _st(4, 0.0)
        log("构建 CNMT 与 Meta NCA...")
        cnmt_bytes = cnmt_mod.build_cnmt(
            title_id,
            version,
            meta_type,
            [
                (prog_sha, bytes.fromhex(prog_id), prog_size, cnmt_mod.CONTENT_TYPE_PROGRAM),
                (ctrl_sha, bytes.fromhex(ctrl_id), ctrl_size, cnmt_mod.CONTENT_TYPE_CONTROL),
            ],
        )
        cnmt_name = cnmt_mod.cnmt_filename(title_id, meta_type)
        meta = os.path.join(tmpdir, "meta.nca")
        meta_sec = Pfs0Section([(cnmt_name, cnmt_bytes)], 0x1000, tmpdir, "meta")
        meta_id, meta_sha, meta_size = build_nca(
            meta,
            [meta_sec],
            content_type=1,
            title_id=title_id,
            keys=keys,
            keygen=keygen,
            titlekey=titlekey,
            sdk_version=sdk_version,
            progress=log,
            progress_frac=lambda f: _st(4, f),
        )
        _st(4, 1.0)
        log(f"Meta NCA 完成: {meta_id}.cnmt.nca ({meta_size} 字节)")

        # 5. Ticket / cert
        _st(5, 0.0)
        rights_id = title_id.to_bytes(8, "little") + b"\x00" * 8
        ticket = build_ticket(rights_id, titlekey, keygen, keys)
        cert = COMMON_CERT.read_bytes()
        rights_hex = rights_id.hex()
        tik_path = os.path.join(tmpdir, rights_hex + ".tik")
        cert_path = os.path.join(tmpdir, rights_hex + ".cert")
        Path(tik_path).write_bytes(ticket)
        Path(cert_path).write_bytes(cert)
        _st(5, 1.0)

        # 6. NSP (PFS0)
        _st(6, 0.0)
        log("正在打包 NSP...")
        nsp_entries = [
            (f"{prog_id}.nca", prog),
            (f"{ctrl_id}.nca", ctrl),
            (f"{meta_id}.cnmt.nca", meta),
            (rights_hex + ".tik", tik_path),
            (rights_hex + ".cert", cert_path),
        ]
        with open(out_nsp, "wb") as f:
            write_pfs0(f, nsp_entries, progress=lambda d, t: _st(6, d / max(1, t)))
        _st(6, 1.0)
        log(f"NSP 已生成: {out_nsp}")
        return {
            "nsp_path": str(out_nsp),
            "title_id": title_id,
            "version": version,
            "keygen": keygen,
            "mode": mode,
            "program_nca": prog_id,
            "control_nca": ctrl_id,
            "meta_nca": meta_id,
            "nsp_size": os.path.getsize(out_nsp),
        }
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def ensure_default_icon():
    """Generate a simple 256x256 JPEG icon if the asset does not exist."""
    if DEFAULT_ICON.exists():
        return
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (256, 256), (0, 120, 215))
    d = ImageDraw.Draw(img)
    d.rectangle([16, 16, 240, 240], outline=(255, 255, 255), width=6)
    d.polygon([(128, 48), (208, 196), (48, 196)], fill=(255, 255, 255))
    d.ellipse([112, 112, 144, 144], fill=(0, 120, 215))
    img.save(DEFAULT_ICON, "JPEG", quality=92)
