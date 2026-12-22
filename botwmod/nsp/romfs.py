"""Switch RomFS image builder (matches hacBrewPack's romfs.c algorithm)."""
from __future__ import annotations

import struct
from pathlib import Path

ROMFS_ENTRY_EMPTY = 0xFFFFFFFF
ROMFS_FILEPARTITION_OFS = 0x200


def _align(v: int, a: int) -> int:
    return (v + a - 1) & ~(a - 1)


def _path_hash(parent: int, name: bytes) -> int:
    h = (parent ^ 123456789) & 0xFFFFFFFF
    for b in name:
        h = ((h >> 5) | ((h << 27) & 0xFFFFFFFF)) & 0xFFFFFFFF
        h ^= b
    return h & 0xFFFFFFFF


def _hash_table_count(n: int) -> int:
    if n < 3:
        return 3
    if n < 19:
        return n | 1
    c = n
    while c % 2 == 0 or c % 3 == 0 or c % 5 == 0 or c % 7 == 0 or c % 11 == 0 or c % 13 == 0 or c % 17 == 0:
        c += 1
    return c


class _Dir:
    __slots__ = ("path", "name", "parent", "offset", "children_dirs", "children_files", "sibling", "child", "file", "hash")

    def __init__(self, path: str, name: str, parent: "_Dir | None"):
        self.path = path
        self.name = name
        self.parent = parent
        self.offset = 0
        self.children_dirs: list["_Dir"] = []
        self.children_files: list["_File"] = []
        self.sibling = ROMFS_ENTRY_EMPTY
        self.child = ROMFS_ENTRY_EMPTY
        self.file = ROMFS_ENTRY_EMPTY
        self.hash = ROMFS_ENTRY_EMPTY


class _File:
    __slots__ = ("path", "name", "parent", "offset", "size", "source", "entry_offset", "sibling", "hash")

    def __init__(self, path: str, name: str, parent: _Dir, size: int, source):
        self.path = path
        self.name = name
        self.parent = parent
        self.offset = 0
        self.size = size
        self.source = source
        self.entry_offset = 0
        self.sibling = ROMFS_ENTRY_EMPTY
        self.hash = ROMFS_ENTRY_EMPTY


def _norm_path(p: str) -> str:
    p = p.replace("\\", "/").strip("/")
    return p


def build_romfs(out_f, start_offset: int, files: list[tuple[str, int, object]], progress=None) -> int:
    """Write a RomFS image to out_f starting at start_offset.

    files: list of (relative_posix_path, size, source) where source is a path (str/Path) or bytes.
    progress: optional callback(done_bytes, total_bytes) while copying file data.
    Returns the logical (unpadded) RomFS size. The file is padded to 0x4000 after the image.
    """
    root = _Dir("", "", None)
    root.parent = root
    dir_map: dict[str, _Dir] = {"": root}
    file_map: dict[str, _File] = {}

    for rel, size, source in files:
        rel = _norm_path(rel)
        if not rel:
            continue
        parts = rel.split("/")
        cur = root
        curpath = ""
        for part in parts[:-1]:
            curpath = curpath + "/" + part
            d = dir_map.get(curpath)
            if d is None:
                d = _Dir(curpath, part, cur)
                dir_map[curpath] = d
                cur.children_dirs.append(d)
            cur = d
        fpath = curpath + "/" + parts[-1]
        f = _File(fpath, parts[-1], cur, size, source)
        cur.children_files.append(f)
        file_map[fpath] = f

    # sort children by name (byte order of full path == byte order of name among siblings)
    def bkey(s: str) -> bytes:
        return s.encode("utf-8")

    all_dirs = sorted(dir_map.values(), key=lambda d: bkey(d.path))  # root path "" sorts first
    all_files = sorted(file_map.values(), key=lambda f: bkey(f.path))

    for d in all_dirs:
        d.children_dirs.sort(key=lambda c: bkey(c.name))
        d.children_files.sort(key=lambda c: bkey(c.name))

    # entry offsets: dirs then files
    entry_off = 0
    for d in all_dirs:
        d.offset = entry_off
        if d is root:
            entry_off += 0x18
        else:
            entry_off += 0x18 + _align(len(bkey(d.name)), 4)
    dir_table_size = entry_off
    entry_off = 0
    for f in all_files:
        f.entry_offset = entry_off
        entry_off += 0x20 + _align(len(bkey(f.name)), 4)
    file_table_size = entry_off

    # file data offsets
    part_size = 0
    for f in all_files:
        part_size = _align(part_size, 0x10)
        f.offset = part_size
        part_size += f.size

    # sibling / child / file links
    for d in all_dirs:
        if d is root:
            d.sibling = ROMFS_ENTRY_EMPTY
        else:
            siblings = d.parent.children_dirs
            i = siblings.index(d)
            d.sibling = siblings[i + 1].offset if i + 1 < len(siblings) else ROMFS_ENTRY_EMPTY
        d.child = d.children_dirs[0].offset if d.children_dirs else ROMFS_ENTRY_EMPTY
        d.file = d.children_files[0].entry_offset if d.children_files else ROMFS_ENTRY_EMPTY
    for f in all_files:
        siblings = f.parent.children_files
        i = siblings.index(f)
        f.sibling = siblings[i + 1].entry_offset if i + 1 < len(siblings) else ROMFS_ENTRY_EMPTY

    dir_hash_count = _hash_table_count(len(all_dirs))
    file_hash_count = _hash_table_count(len(all_files))
    dir_hash_table = [ROMFS_ENTRY_EMPTY] * dir_hash_count
    file_hash_table = [ROMFS_ENTRY_EMPTY] * file_hash_count

    # build dir table bytes + hash chains
    dir_table = bytearray(dir_table_size)
    for d in all_dirs:
        name_b = bkey(d.name)
        parent_off = 0 if d is root else d.parent.offset
        h = _path_hash(parent_off, name_b)
        slot = h % dir_hash_count
        d.hash = dir_hash_table[slot]
        dir_hash_table[slot] = d.offset
        struct.pack_into(
            "<IIIIII",
            dir_table,
            d.offset,
            parent_off,
            d.sibling,
            d.child,
            d.file,
            d.hash,
            len(name_b),
        )
        dir_table[d.offset + 0x18 : d.offset + 0x18 + len(name_b)] = name_b

    file_table = bytearray(file_table_size)
    for f in all_files:
        name_b = bkey(f.name)
        h = _path_hash(f.parent.offset, name_b)
        slot = h % file_hash_count
        f.hash = file_hash_table[slot]
        file_hash_table[slot] = f.entry_offset
        struct.pack_into(
            "<IIQQII",
            file_table,
            f.entry_offset,
            f.parent.offset,
            f.sibling,
            f.offset,
            f.size,
            f.hash,
            len(name_b),
        )
        file_table[f.entry_offset + 0x20 : f.entry_offset + 0x20 + len(name_b)] = name_b

    dir_hash_bytes = struct.pack(f"<{dir_hash_count}I", *dir_hash_table)
    file_hash_bytes = struct.pack(f"<{file_hash_count}I", *file_hash_table)

    dir_hash_ofs = _align(ROMFS_FILEPARTITION_OFS + part_size, 4)
    dir_table_ofs = dir_hash_ofs + len(dir_hash_bytes)
    file_hash_ofs = dir_table_ofs + len(dir_table)
    file_table_ofs = file_hash_ofs + len(file_hash_bytes)

    header = struct.pack(
        "<10Q",
        struct.calcsize("<10Q"),
        dir_hash_ofs,
        len(dir_hash_bytes),
        dir_table_ofs,
        len(dir_table),
        file_hash_ofs,
        len(file_hash_bytes),
        file_table_ofs,
        len(file_table),
        ROMFS_FILEPARTITION_OFS,
    )

    out_f.seek(start_offset)
    out_f.write(header)
    # write file data
    import time

    total_bytes = sum(f.size for f in all_files) or 1
    done_bytes = 0
    last_report = 0.0
    for f in all_files:
        out_f.seek(start_offset + ROMFS_FILEPARTITION_OFS + f.offset)
        if isinstance(f.source, (bytes, bytearray, memoryview)):
            out_f.write(bytes(f.source))
            done_bytes += f.size
        else:
            with open(f.source, "rb") as fin:
                remaining = f.size
                while remaining:
                    chunk = fin.read(min(1 << 24, remaining))
                    if not chunk:
                        raise IOError(f"文件读取不完整: {f.source}")
                    out_f.write(chunk)
                    remaining -= len(chunk)
                    done_bytes += len(chunk)
                    if progress:
                        now = time.time()
                        if now - last_report > 0.25:
                            last_report = now
                            progress(done_bytes, total_bytes)
        if progress:
            progress(done_bytes, total_bytes)
    out_f.seek(start_offset + dir_hash_ofs)
    out_f.write(dir_hash_bytes)
    out_f.write(dir_table)
    out_f.write(file_hash_bytes)
    out_f.write(file_table)

    logical_size = file_table_ofs + len(file_table)
    # hacbrewpack pads to the next 0x4000 boundary (always at least one block when aligned)
    pad = 0x4000 - (logical_size % 0x4000)
    out_f.write(b"\x00" * pad)
    return logical_size


def collect_dir_entries(root_dir: str | Path) -> list[tuple[str, int, object]]:
    root = Path(root_dir)
    entries: list[tuple[str, int, object]] = []
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            entries.append((rel, p.stat().st_size, str(p)))
    return entries
