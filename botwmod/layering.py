"""Export mods as Atmosphere LayeredFS overlays or zip archives."""
from __future__ import annotations

import shutil
import zipfile
from pathlib import Path
from typing import Callable

from . import formats as F
from .project import ModProject, RSTB_REL


def _update_rstb(project: ModProject, out_romfs: Path, progress: Callable[[str], None] | None = None) -> bool:
    """Write an updated ResourceSizeTable into the exported romfs for changed/added files."""
    data = _updated_rstb_bytes(project, progress)
    if data is None:
        return False
    try:
        dst = out_romfs / RSTB_REL
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        if progress:
            progress("已写入更新后的 ResourceSizeTable")
        return True
    except Exception as e:
        if progress:
            progress(f"警告: 写入 RSTB 失败: {e}")
        return False


def export_layeredfs(
    project: ModProject,
    out_dir: str | Path,
    *,
    include_romfs: bool = True,
    include_exefs: bool = True,
    full_romfs: bool = False,
    update_rstb: bool = True,
    progress: Callable[[str], None] | None = None,
) -> dict:
    """Create atmosphere/contents/<title_id>/{romfs,exefs} under out_dir."""
    tid = f"{project.title_id:016x}"
    base = Path(out_dir) / "atmosphere" / "contents" / tid
    written = []
    if include_romfs:
        romfs_out = base / "romfs"
        romfs_out.mkdir(parents=True, exist_ok=True)
        if full_romfs and project.romfs_dir and project.romfs_dir.is_dir():
            if progress:
                progress("复制完整 RomFS（可能需要较长时间）...")
            shutil.copytree(project.romfs_dir, romfs_out, dirs_exist_ok=True)
        for rel, data in project.romfs_overlay.items():
            p = romfs_out / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            written.append(str(p))
            if progress:
                progress(f"写入 romfs/{rel} ({len(data)} 字节)")
        if update_rstb:
            _update_rstb(project, romfs_out, progress)
    if include_exefs:
        exefs_out = base / "exefs"
        exefs_out.mkdir(parents=True, exist_ok=True)
        for name, data in project.exefs_overlay.items():
            p = exefs_out / name
            p.write_bytes(data)
            written.append(str(p))
            if progress:
                progress(f"写入 exefs/{name} ({len(data)} 字节)")
    if progress:
        progress(f"LayeredFS 导出完成: {base}")
    return {"base_dir": str(base), "title_id": tid, "files": written}


def zip_directory(src_dir: str | Path, zip_path: str | Path, progress: Callable[[str], None] | None = None) -> str:
    src = Path(src_dir)
    zp = Path(zip_path)
    zp.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
        for p in sorted(src.rglob("*")):
            if p.is_file():
                arc = p.relative_to(src).as_posix()
                zf.write(p, arc)
                if progress:
                    progress(f"压缩 {arc}")
    return str(zp)


def _updated_rstb_bytes(project: ModProject, progress: Callable[[str], None] | None = None) -> bytes | None:
    """Build an updated RSTB (stored form, Yaz0 as original) for the project's overlay, or None."""
    changed = [rel for rel in project.romfs_overlay.keys() if rel != RSTB_REL]
    if not changed:
        return None
    try:
        raw_old = project.read_romfs(RSTB_REL)
    except Exception:
        return None
    import rstb as _rstb_pkg

    try:
        inner, was_yaz0 = F.unwrap(raw_old)
        align = F.yaz0_alignment(raw_old) if was_yaz0 else 0
        table = F.rstb_parse(inner)
        calc = _rstb_pkg.SizeCalculator()
        updated = 0
        for rel in changed:
            data = project.romfs_overlay[rel]
            ext = ""
            base_name = rel.rsplit("/", 1)[-1]
            if "." in base_name:
                ext = base_name[base_name.rfind(".") :]
            try:
                size = F.rstdb_calc_size_bytes(bytes(data), ext)
            except Exception:
                size = 0
            if size > 0:
                table.set_size(F.rstdb_key(rel), size)
                updated += 1
        out = F.rstb_dump(table)
        if was_yaz0:
            out = F.wrap_yaz0(out, align, 7)
        if progress:
            progress(f"ResourceSizeTable: 已更新 {updated} 项")
        return out
    except Exception as e:
        if progress:
            progress(f"警告: 更新 RSTB 失败: {e}")
        return None


def prepare_romfs_entries(project: ModProject, update_rstb: bool = True, progress: Callable[[str], None] | None = None) -> list[tuple[str, int, object]]:
    """RomFS entries (relative path, size, path-or-bytes) with overlay applied and RSTB updated."""
    from .nsp.romfs import collect_dir_entries

    entries: dict[str, tuple[int, object]] = {}
    if project.romfs_dir and project.romfs_dir.is_dir():
        for rel, size, src in collect_dir_entries(project.romfs_dir):
            entries[rel] = (size, src)
    for rel, data in project.romfs_overlay.items():
        entries[rel] = (len(data), data)
    if update_rstb:
        new_rstb = _updated_rstb_bytes(project, progress)
        if new_rstb is not None:
            entries[RSTB_REL] = (len(new_rstb), new_rstb)
    return [(rel, size, src) for rel, (size, src) in sorted(entries.items())]


def prepare_exefs_items(project: ModProject) -> list[tuple[str, object]]:
    """ExeFS (name, path-or-bytes) list with overlay applied."""
    items: dict[str, object] = {}
    if project.exefs_dir and project.exefs_dir.is_dir():
        for p in sorted(project.exefs_dir.iterdir(), key=lambda p: p.name):
            if p.is_file():
                items[p.name] = str(p)
    for name, data in project.exefs_overlay.items():
        items[name] = data
    return sorted(items.items())
