"""ModProject: RomFS/ExeFS base folders + overlay of modified/added files."""
from __future__ import annotations

import json
import os
from pathlib import Path

DEFAULT_TITLE_ID = 0x01007EF00011E000
RSTB_REL = "System/Resource/ResourceSizeTable.product.srsizetable"


class ProjectError(Exception):
    pass


class ModProject:
    def __init__(self, romfs_dir: str | Path | None = None, exefs_dir: str | Path | None = None, name: str = "未命名工程"):
        self.name = name
        self.romfs_dir: Path | None = Path(romfs_dir) if romfs_dir else None
        self.exefs_dir: Path | None = Path(exefs_dir) if exefs_dir else None
        self.title_id: int = DEFAULT_TITLE_ID
        self.romfs_overlay: dict[str, bytes] = {}
        self.exefs_overlay: dict[str, bytes] = {}
        self.extra: dict = {}
        self.cache: dict[str, object] = {}
        self.project_dir: Path | None = None

    # ---------------- paths
    @staticmethod
    def norm_rel(rel: str) -> str:
        return rel.replace("\\", "/").lstrip("/")

    def base_romfs_path(self, rel: str) -> Path:
        if not self.romfs_dir:
            raise ProjectError("尚未设置 RomFS 目录")
        return self.romfs_dir / self.norm_rel(rel)

    # ---------------- RomFS access
    def is_overlay(self, rel: str) -> bool:
        return self.norm_rel(rel) in self.romfs_overlay

    def read_romfs(self, rel: str) -> bytes:
        rel = self.norm_rel(rel)
        if rel in self.romfs_overlay:
            return self.romfs_overlay[rel]
        p = self.base_romfs_path(rel)
        if not p.is_file():
            raise FileNotFoundError(rel)
        return p.read_bytes()

    def set_romfs(self, rel: str, data: bytes):
        self.romfs_overlay[self.norm_rel(rel)] = bytes(data)

    def remove_overlay(self, rel: str):
        self.romfs_overlay.pop(self.norm_rel(rel), None)

    def write_to_overlay_dir(self, out_dir: str | Path):
        out = Path(out_dir)
        for rel, data in self.romfs_overlay.items():
            p = out / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)

    def romfs_version(self) -> str:
        try:
            raw = self.read_romfs("System/Version.txt")
            text = raw.decode("utf-8", errors="ignore").strip()
            # BotW 1.9.0 has a BOM; take first line
            return text.splitlines()[0].strip().lstrip("\ufeff") if text else ""
        except Exception:
            return ""

    # ---------------- ExeFS access
    def read_exefs(self, name: str) -> bytes:
        if name in self.exefs_overlay:
            return self.exefs_overlay[name]
        if not self.exefs_dir:
            raise ProjectError("尚未设置 ExeFS 目录")
        p = self.exefs_dir / name
        if not p.is_file():
            raise FileNotFoundError(name)
        return p.read_bytes()

    def set_exefs(self, name: str, data: bytes):
        self.exefs_overlay[name] = bytes(data)

    def remove_exefs_overlay(self, name: str):
        self.exefs_overlay.pop(name, None)

    def list_exefs(self) -> list[dict]:
        names: set[str] = set()
        if self.exefs_dir and self.exefs_dir.is_dir():
            names.update(p.name for p in self.exefs_dir.iterdir() if p.is_file())
        names.update(self.exefs_overlay.keys())
        out = []
        for n in sorted(names):
            data = self.read_exefs(n)
            out.append({"name": n, "size": len(data), "modified": n in self.exefs_overlay})
        return out

    # ---------------- project persistence
    def save(self, project_dir: str | Path):
        d = Path(project_dir)
        d.mkdir(parents=True, exist_ok=True)
        ov = d / "overlay"
        # remove old overlay dir contents to keep it in sync
        if ov.exists():
            import shutil

            shutil.rmtree(ov)
        meta = {
            "name": self.name,
            "romfs_dir": str(self.romfs_dir) if self.romfs_dir else None,
            "exefs_dir": str(self.exefs_dir) if self.exefs_dir else None,
            "title_id": self.title_id,
            "romfs_files": sorted(self.romfs_overlay.keys()),
            "exefs_files": sorted(self.exefs_overlay.keys()),
            "extra": self.extra,
        }
        (d / "project.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        for rel, data in self.romfs_overlay.items():
            p = ov / "romfs" / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        for name, data in self.exefs_overlay.items():
            p = ov / "exefs" / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        self.project_dir = d

    @classmethod
    def load(cls, project_dir: str | Path) -> "ModProject":
        d = Path(project_dir)
        meta = json.loads((d / "project.json").read_text(encoding="utf-8"))
        proj = cls(meta.get("romfs_dir"), meta.get("exefs_dir"), meta.get("name") or "未命名工程")
        proj.title_id = int(meta.get("title_id") or DEFAULT_TITLE_ID)
        proj.extra = meta.get("extra") or {}
        ov = d / "overlay"
        for rel in meta.get("romfs_files", []):
            p = ov / "romfs" / rel
            if p.is_file():
                proj.romfs_overlay[rel] = p.read_bytes()
        for name in meta.get("exefs_files", []):
            p = ov / "exefs" / name
            if p.is_file():
                proj.exefs_overlay[name] = p.read_bytes()
        proj.project_dir = d
        return proj

    def summary(self) -> dict:
        return {
            "name": self.name,
            "romfs_modified": len(self.romfs_overlay),
            "exefs_modified": len(self.exefs_overlay),
            "version": self.romfs_version(),
        }
