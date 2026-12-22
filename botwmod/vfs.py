"""Virtual view over the RomFS + overlay, including nested SARC containers."""
from __future__ import annotations

from pathlib import PurePosixPath

from . import formats as F
from .project import ModProject


class NotContainer(Exception):
    pass


class ContainerRef:
    """A file inside the RomFS, optionally nested inside one or more SARC containers.

    top: romfs-relative path of the outermost file (e.g. "Pack/Bootup_USen.pack")
    chain: tuple of member paths inside nested containers; the last component is the
           file this ref points at (for the outer container ref, chain is empty).
    """

    def __init__(self, project: ModProject, top: str, chain: tuple[str, ...] = ()):
        self.project = project
        self.top = ModProject.norm_rel(top)
        self.chain = tuple(chain)

    # ---------------- basic access
    def raw_bytes(self) -> bytes:
        data = self.project.read_romfs(self.top)
        for member in self.chain:
            try:
                sarc, _, _ = self._open(data)
                f = sarc.get_file(member)
                if f is None:
                    raise KeyError(f"容器中不存在: {member}")
                data = bytes(f.data)
            except NotContainer:
                raise KeyError(f"路径中包含非容器文件: {member}")
        return data

    @staticmethod
    def _open(raw: bytes):
        try:
            sarc, was_yaz0, align = F.sarc_parse(raw)
        except Exception as e:
            raise NotContainer(str(e))
        return sarc, was_yaz0, align

    def is_container(self) -> bool:
        try:
            self._open(self.raw_bytes())
            return True
        except NotContainer:
            return False
        except Exception:
            return False

    def describe(self) -> dict:
        return F.describe_file(self.raw_bytes())

    # ---------------- container operations (this node must be a container file)
    def _as_container(self):
        raw = self.raw_bytes()
        sarc, was_yaz0, align = self._open(raw)
        return sarc, was_yaz0, align

    def list_entries(self) -> list[dict]:
        """Return immediate children (dirs and files) of this container."""
        try:
            sarc, _, _ = self._as_container()
        except NotContainer:
            raise
        names = [f.name for f in sarc.get_files()]
        dirs: set[str] = set()
        files: dict[str, int] = {}
        for n in names:
            parts = n.strip("/").split("/")
            for i in range(len(parts) - 1):
                dirs.add("/".join(parts[: i + 1]))
            files[n] = len(bytes(sarc.get_file(n).data))
        # only immediate children
        dir_names: set[str] = set()
        for d in dirs:
            parts = d.split("/")
            dir_names.add("/".join(parts[:1]) if len(parts) > 1 else parts[0])
        # immediate dirs are those with no '/' in their first-level representation
        out = []
        first_dirs = {d.split("/")[0] for d in dirs}
        for d in sorted(first_dirs):
            out.append({"name": d, "is_dir": True, "size": 0})
        seen = set()
        for n, size in sorted(files.items()):
            if "/" in n:
                continue
            if n in seen:
                continue
            seen.add(n)
            out.append({"name": n, "is_dir": False, "size": size})
        out.sort(key=lambda e: (not e["is_dir"], e["name"]))
        return out

    def _member_under(self, prefix_dir: str, exact_name: str | None = None):
        """Map an immediate child (dir name or file name) to full member paths."""
        sarc, _, _ = self._as_container()
        names = [f.name for f in sarc.get_files()]
        if exact_name is not None:
            matches = [n for n in names if n == exact_name]
        else:
            matches = [n for n in names if n.startswith(prefix_dir + "/")]
        return matches

    def child_ref(self, child_name: str) -> "ContainerRef":
        """Return ref for an immediate child file, or a ref representing a sub-dir prefix ref."""
        sarc, _, _ = self._as_container()
        if sarc.get_file(child_name) is not None:
            return ContainerRef(self.project, self.top, self.chain + (child_name,))
        # directory -> represent as prefix marker with trailing '/'
        return ContainerRef(self.project, self.top, self.chain + (child_name + "/",))

    def resolve(self, rel_inside: str) -> "ContainerRef":
        """Resolve a path relative to this container (file path)."""
        rel_inside = rel_inside.replace("\\", "/").strip("/")
        return ContainerRef(self.project, self.top, self.chain + (rel_inside,))

    def list_dir(self, dir_prefix: str) -> list[dict]:
        """List immediate children under dir_prefix inside this container."""
        sarc, _, _ = self._as_container()
        dir_prefix = dir_prefix.strip("/")
        pre = dir_prefix + "/" if dir_prefix else ""
        dirs: set[str] = set()
        files: dict[str, int] = {}
        for f in sarc.get_files():
            n = f.name
            if not n.startswith(pre):
                continue
            rest = n[len(pre) :]
            if "/" in rest:
                dirs.add(rest.split("/")[0])
            else:
                files[rest] = len(bytes(f.data))
        out = [{"name": d, "is_dir": True, "size": 0} for d in sorted(dirs)]
        out += [{"name": n, "is_dir": False, "size": s} for n, s in sorted(files.items())]
        return out

    def read_member(self, rel_inside: str) -> bytes:
        sarc, _, _ = self._as_container()
        f = sarc.get_file(rel_inside)
        if f is None:
            raise KeyError(rel_inside)
        return bytes(f.data)

    def write_member(self, rel_inside: str, data: bytes | None):
        """Replace/add (or delete if data is None) a member, then propagate up to RomFS overlay."""
        sarc, was_yaz0, align = self._as_container()
        new_container = F.sarc_rebuild_with(sarc, {rel_inside: data}, was_yaz0, align)
        self._replace_self_bytes(new_container)

    def _replace_self_bytes(self, new_bytes: bytes):
        if not self.chain:
            self.project.set_romfs(self.top, new_bytes)
            return
        parent = ContainerRef(self.project, self.top, self.chain[:-1])
        parent.write_member(self.chain[-1], new_bytes)

    def replace_self_bytes(self, new_bytes: bytes):
        self._replace_self_bytes(new_bytes)


def list_romfs_dir(project: ModProject, rel_dir: str = "") -> list[dict]:
    """List a directory in the RomFS (base + overlay additions)."""
    rel_dir = rel_dir.replace("\\", "/").strip("/")
    entries: dict[str, dict] = {}
    if project.romfs_dir and project.romfs_dir.is_dir():
        base = project.romfs_dir / rel_dir if rel_dir else project.romfs_dir
        if base.is_dir():
            for p in base.iterdir():
                if p.is_dir():
                    entries[p.name] = {"name": p.name, "is_dir": True, "size": 0}
                elif p.is_file():
                    rel = f"{rel_dir}/{p.name}" if rel_dir else p.name
                    entries[p.name] = {
                        "name": p.name,
                        "is_dir": False,
                        "size": p.stat().st_size,
                        "modified": project.is_overlay(rel),
                    }
    for rel in project.romfs_overlay.keys():
        if rel_dir:
            if not rel.startswith(rel_dir + "/"):
                continue
            rest = rel[len(rel_dir) + 1 :]
        else:
            rest = rel
        parts = rest.split("/")
        name = parts[0]
        if len(parts) == 1:
            entries[name] = {"name": name, "is_dir": False, "size": len(project.romfs_overlay[rel]), "modified": True}
        else:
            entries.setdefault(name, {"name": name, "is_dir": True, "size": 0})
    out = list(entries.values())
    out.sort(key=lambda e: (not e["is_dir"], e["name"].lower()))
    return out


def romfs_modified_flag(project: ModProject, rel: str) -> bool:
    rel = ModProject.norm_rel(rel)
    if project.is_overlay(rel):
        return True
    # modified if an overlay file lives below this directory
    prefix = rel + "/"
    return any(k.startswith(prefix) for k in project.romfs_overlay)
