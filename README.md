**English** | [简体中文](README.zh-CN.md)

# BotW_Helper

A friendly, all-in-one **graphical mod editor for *The Legend of Zelda: Breath of the Wild* (Nintendo Switch, 1.6.0 / 1.8.0 / 1.9.0)** — a Windows desktop tool (Python + PySide6) with a Windows 10 tile-style solid-colour UI.

> **You provide your own game files.** BotW_Helper contains **no game data, no keys and no copyrighted assets**. Point it at your own legally dumped `romFS` and `exeFS` folders (and optionally your own `prod.keys` for NSP packing).
**This editor has not yet been empirically validated. The author and its AI assume no responsibility for any consumption or consequences arising from the use of this editor.**
---

## Features

### RomFS browser & editors
- Browse the RomFS tree and **nested SARC archives** (`Bootup_<lang>.pack → Message/...ssarc → *.msbt`, actor packs, …).
- Built-in graphical/text editors for common BotW formats:
  - **MSBT** v3 text (label list + text editor, control codes preserved; label hash table rebuilt correctly when adding labels)
  - **BYML** (YAML text editing, endianness/version preserved)
  - **AAMP** parameters (`.bgparamlist`, `.bxml`, `.baiprog`, … as YAML)
  - **RSTB** resource size table (auto-updated on export/pack)
- Replace / add / delete (inside containers) / restore originals; raw hex preview & local export. All edits live in a **project overlay**; original files are never modified.

### ExeFS tools
- NSO0 header inspection (module name, Module ID, segments, compressed sizes, BSS).
- **IPS / IPS32** patch application (with RLE support), replace/export/restore files.

### Export & packaging
- **LayeredFS export**: `atmosphere/contents/01007ef00011e000/{romfs,exefs}` for Atmosphere / emulators, automatic `ResourceSizeTable` update, optional full-RomFS copy, ZIP packaging.
- **Built-in NSP builder** (pure Python): Program / Control / Meta NCAs, ExeFS PFS0 + RomFS IVFC hashing, AES-CTR section encryption, AES-XTS header encryption, key area, CNMT (Application & Patch), common ticket + cert.
  - Base NSP (`01007EF00011E000`) and Update/Patch NSP (`01007EF00011E800`) modes.
  - **Live step list + percentage progress bar** (7 stages: prepare → RomFS image → Program NCA → Control NCA → CNMT/Meta → ticket/cert → write NSP).
  - Requires `prod.keys`; generated NSPs are **unsigned** → install/run needs Atmosphere + matching-firmware sigpatches (or an emulator with keys/firmware configured).

### Map editor
- HD **Hyrule world map** background (4800×4000, aligned to game world coordinates `img = (x/2+3000, z/2+2500)`), 80 MainField tiles (A-1 … J-8), yellow current-tile frame.
- Fixed on-screen marker size (markers do not blow up / overlap when zooming), category filters (chest / weapon / item / mineral / enemy / other), search, all-world markers mode (≈13k points across 80 tiles, click to jump tile & select), **Chinese/English localized object names** (`Item_Plant_O` → 速速紫罗兰 / Silent Princess …).
- Place / edit / delete spawn points: **click directly on the map to add** (auto world X/Z, auto tile detection, Y = nearest object height), pick position on map, chest contents (`DropActor`), automatic unique HashId + sorted `Objs` + SRTHash, restore tile.
- **Region batch editing**: drag-pick two corners → batch delete / translate (ΔX,ΔY,ΔZ) / replace object Actor / set chest DropActor for visible-category spawns (current tile or all-world).

### Weapon library
- 193 weapons/shields with CN/EN names, category, attack, durability; edit 8 stats (Power, Life, IsLifeInfinite, Speed, Range, GuardBreakPower, GuardPower, Rank) + full AAMP text; restore original.
- **3D preview** (built-in BFRES reader + software renderer; drag rotate, wheel zoom), export `.sbfres` / `.obj`, **import model (`.sbfres`)** to project overlay.
- **Clone as new weapon** (copies actor pack, renames internal users, registers `ActorInfo` in sorted `Hashes`, adds USen/CNzh MSBT name/desc labels) and delete custom weapons (experimental).
- “Place this weapon on map…” shortcut.

### Armor library
- 413 armor pieces (head/upper/lower) with names, defense, special effect/level, prices; edit & restore.
- **3D appearance preview** filtered by `mainModel`, model import/export, OBJ export.

### Enemy library
- 195 enemies with names and 13 editable combat stats; restore; **3D model preview** + model import/export + “Place this enemy on map…”.

### Quest editor
- Reads `QuestProduct.sbquestpack` inside `Pack/TitleBG.pack` (170 quests) and CN/EN `QuestMsg/QL_*.msbt`.
- Edit Type / Location / Orderer / NotPostNote, **StepDependencyFlags** table, **prerequisite quest** auto-filling `QuestDependencyFlag` + type, quest Steps table (add/remove/edit), CN/EN quest texts via MSBT editor.
- **New quest (advanced)**: CN/EN name, description, completion text, prerequisite flag, step flags.
- **Quest events (advanced authoring)**: ordered action chain presets built from real `EventSystemActor` actions — give item/weapon/armor (`Demo_IncreasePorchItem`), give rupees, set/clear flag (`Demo_FlagON/OFF`), advance quest step (`Demo_AdvanceQuest`), recover life, teleport player, summon linked enemy/object (`Demo_XLinkEventCreate`). Generates a valid `.bfevfl` EventFlow into `Event/ModTask_<QuestID>.sbeventpack` (entry `ModEvent`), optionally appending a new entry point to the same-name event pack; verified by `evfl` readback.
- Read-only **event flow viewer**: parses `.bfevfl` inside `Event/*.sbeventpack` (entry points, events, type statistics).

### Standalone 3D Editor
- **Built-in procedural base models**: one-handed sword, greatsword, bow, shield, cloth, small enemy (Bokoblin-like), large enemy (Moblin-like), Guardian-like, Boss-like.
- **Import Blender-compatible OBJ** / export OBJ (groups, v/vn/f).
- Part-based editing: translate/rotate/scale, color, duplicate/delete, add primitives (cube / cylinder / sphere / cone).
- **Face-level mesh editing**: face selection mode (click-to-pick with screen-space barycentric test, Shift multi-select), **subdivide selected faces (add center grid point, 1→3 faces)**, **extrude selected faces along normals** (top + sides), delete faces.
- **Per-face texture overlay** (PNG/JPG shown clipped on selected faces in preview; preview-only, not written to OBJ/sbfres), part color palette, palette PNG export, average-color-from-image, **`.Tex.sbfres` whole-file override**.
- **Export sbfres via template transplant**: picks an original game `.sbfres` template, keeps its materials/skeleton/texture references, rewrites geometry into a new GPU memory pool and patches pointers/counts/strides/bounds; validated by the built-in BFRES parser (in-game loading is experimental / not verified on hardware).

### Localization & UX
- **Language picker window** on first launch and a **Language / 语言** tile on the Home page (switch 中文 ⇄ English live; game names follow the UI language).
- Font: SimSun (宋体). Win10 Start-menu-style solid-colour tiles.

---

## Requirements

- Windows 10/11 (x64)
- Python 3.14 with a virtualenv (this repo was developed with `E:\Program files\Python\Python314`)
- Packages: `PySide6`, `oead`, `pycryptodome`, `rstb`, `Pillow`, `numpy`, `evfl`
- Your own dumped game files:
  - `romFS/` (~14 GB) and `exeFS/` (`main`, `main.npdm`, `rtld`, `sdk`, `subsdk0`)
  - optional `prod.keys` for NSP packing
- For NSP packing: ~50 GB free disk space on the output drive and several minutes.

## Quick start

```powershell
# one-time setup (anywhere outside the C: drive recommended)
python -m venv venv
.\venv\Scripts\python.exe -m pip install PySide6 oead pycryptodome rstb Pillow numpy evfl

# run
.\run_editor.bat            # or: .\venv\Scripts\python.exe app.py
```

On first launch a **Language** window appears (中文 / English). Then use the Home tiles:
1. **Open RomFS Folder** (pick your `romFS` folder or BotW root containing `romFS` + `exeFS`) and **Open ExeFS Folder** if needed.
2. Edit with any library/editor; everything is kept in a project overlay until you export.
3. **Export LayeredFS** (Atmosphere/emulators) or **Pack NSP** (needs `prod.keys`).

See the bundled documentation for full details:

| File | Language | Contents |
|---|---|---|
| `教程.md` / `Tutorial_EN.md` | 中文 / English | Complete user tutorial (17 chapters, FAQ, verified items) |
| `AI交接文档.md` / `AI_HANDOFF.md` | 中文 / English | Developer/AI hand-off: architecture, all format specs & pitfalls, test methods, open points |
| `验证步骤清单.md` / `VERIFICATION_CHECKLIST.md` | 中文 / English | Step-by-step manual verification checklist |
| `README.md` / `README.zh-CN.md` | English / 中文 | Project overview |

## Repository layout

```
app.py                     entry point (Font, QApplication, language selection)
run_editor.bat             launcher (pythonw)
config.json                local paths / language (created/modified at runtime)
botwmod/
  project.py, vfs.py, formats.py, exefs.py, layering.py
  messages.py, weapons.py, armor.py, enemies.py, quests.py
  mapedit.py, bfres.py, sbfres_write.py, model3d.py
  i18n.py, i18n_en.py
  assets/hyrule_map.jpg
  gui/                     theme, widgets, dialogs, model_view, pages_*, main_window,
                           model_editor_window.py, language_dialog.py
  nsp/                     built-in NSP builder (keys, pfs0, romfs, ivfc, nca, cnmt, ticket, nacp, builder)
教程.md  Tutorial_EN.md  AI交接文档.md  AI_HANDOFF.md  验证步骤清单.md  VERIFICATION_CHECKLIST.md
README.md  README.zh-CN.md
```

## Status & limitations (honest list)

**Verified in this repo (parsers, writers, round-trips, GUI interactions):**
- Yaz0/SARC/BYML/AAMP/MSBT/RSTB round-trips on real 1.9.0 data; nested SARC editing; IPS patches; project save/load.
- LayeredFS export; NSP structure validated with `hactool` (NCA decrypt, ExeFS/RomFS extraction, IVFC levels 1–5, CNMT/Title IDs for base & patch).
- Map editor on all 80 tiles (add/edit/delete/batch/undo, 13,374 all-world markers).
- Weapon/armor/enemy libraries (193 / 413 / 195 entries), 3D previews (real BFRES parsing & software rendering), OBJ export.
- sbfres template-transplant writer produces files that re-parse with the built-in BFRES reader (Weapon sword/bow, Armor_012, Enemy_Bokoblin/Lynel templates).
- 3D editor built-ins, OBJ round-trip, face picking, subdivide/extrude/delete, face texture preview.
- Quest editing, new quest creation, EventFlow generation (evfl readback).

**Experimental / not verified on real hardware or emulators:**
- Installing & running generated (unsigned) NSPs on a real Switch (needs Atmosphere + matching sigpatches) or emulators.
- In-game behavior of map-added spawn points (SRTHash uses community FNV-1a fallback), cloned custom weapons, new quests & quest events (trigger wiring), and sbfres files produced by the 3D editor / template transplant.
- Game BNTX textures (`.Tex.sbfres`) are not decoded for preview; only whole-file replacement is supported.
- Per-face textures and part colors in the 3D editor are preview-only (not exported).
- sbfres export keeps only the template's first shape/material.

## Disclaimer

BotW_Helper is an unofficial fan-made modding tool, not affiliated with or endorsed by Nintendo. *The Legend of Zelda: Breath of the Wild* is a trademark of Nintendo. Use only with game files you legally own; do not distribute game files, keys, or generated NSPs. The bundled background map image is a downscaled community-made map from [mrcheeze/botw-waypoint-map](https://github.com/mrcheeze/botw-waypoint-map); credits to its author.

Built-in open-source libraries: [oead](https://github.com/zeldamods/oead), [rstb](https://github.com/NiceneNerd/rstb), [evfl](https://github.com/leoetlino/evfl), PySide6, PyCryptodome, Pillow, NumPy. Format research credits: zeldamods wiki, hacBrewPack, LibHac/hactoolnet, hactool, Wexos Wiki (BFRES).
