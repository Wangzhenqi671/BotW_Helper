**English** | [简体中文](教程.md)

# BotW_Helper User Tutorial

> Mod editor for *The Legend of Zelda: Breath of the Wild* (Switch version)
> Supported game versions: **1.6.0 / 1.8.0 / 1.9.0** (based on the version of the RomFS / ExeFS files you provide; the program detects it automatically from `System/Version.txt`)
> Built in: RomFS browsing/editing, ExeFS / IPS patching, Atmosphere LayeredFS export, built-in NSP packer

---

## 1. Launching and First-Time Setup

- **Language selection**: On first launch (when `language` in `config.json` is empty), a Language / 语言 picker window (中文 / English) appears first. You can switch again at any time via the **Language / 语言** tile on the Home page; after switching, the UI and in-game object names immediately use the chosen language.
- The Pack NSP page shows a **7-step list (✔/▶/…), a percentage progress bar, and the current step text** (Prepare project entries → Build RomFS image → Program NCA → Control NCA → CNMT/Meta → ticket/cert → Write NSP).

- Double-click **`run_editor.bat`** in the program folder to start (`run_editor_debug.bat` keeps the console window open so you can see errors).
- Program folder: `E:\Program files\Python\BotW_Helper\` (Python virtual environment in `venv\` in the same folder; dependencies are already installed: PySide6, oead, pycryptodome, rstb, Pillow).
- This tool **ships with no game data**. You must provide your own:
  - **RomFS folder**: game resources (`romFS/`, about 14 GB, thousands of `.sbactorpack`, `.sbfres`, `.pack`, etc.)
  - **ExeFS folder**: `main`, `main.npdm`, `rtld`, `sdk`, `subsdk0` (about 28 MB)
- Paths on your machine are pre-filled in `config.json`: `E:\NS\BotW\romFS` and `E:\NS\BotW\exeFS`. After launch, the Home status tile should show "RomFS loaded · version 1.9.0".
  - If the path changes: click **Open RomFS Folder** on Home (you can pick the `romFS` folder directly, or pick the `BotW` root folder that contains `romFS` + `exeFS`; the program will also detect ExeFS automatically), or change it on the Settings page.
- The original folders are **read-only at all times**: every change you make is recorded in the "project overlay" and never touches the original files.

---

## 2. Home Page (Windows 10 Tile Style) and Feature Entries

| Tile | Function |
|---|---|
| **RomFS Browser** (large tile) | Browse the RomFS tree and nested SARC containers; open/edit/replace/add files |
| **Open RomFS Folder** / **Open ExeFS Folder** | Choose the original game folders |
| **ExeFS / IPS Patch** | Inspect NSO headers, apply IPS/IPS32 patches, replace exefs files |
| **Changes / Project** | View all changes, remove a single change, save/open a project |
| **Map Editor** (green wide tile) | HD Hyrule base map + all-world markers / click map to add / region batch editing / localized names (see section 4) |
| **3D Editor** (grass-green wide tile, separate window) | Built-in base models for swords/bows/shields/cloth/enemies, OBJ import, live editing, color textures, export sbfres (see section 8) |
| **Weapons** (gold wide tile) | GUI view/edit of all weapon stats, create/delete custom weapons, 3D model preview and import/export (see section 5) |
| **Armor** (teal wide tile) | View all armor pieces, edit defense/effects, 3D appearance preview, import/export models (see section 6) |
| **Enemies** (magenta wide tile) | GUI editing of life/speed/attack/rank etc. for all enemies (see section 7) |
| **Quests** (purple wide tile) | Read/edit quest definitions, Chinese/English texts and flow steps, read-only event flow viewer, create new quests (see section 9) |
| **Export LayeredFS** | Generate `atmosphere/contents/<TitleID>/romfs`, `exefs`; can be zipped |
| **Pack NSP** | Use the built-in builder to wrap "original RomFS/ExeFS + your changes" into an NSP |
| **Tutorial / Help** | This tutorial |
| **Settings** | Default paths, `prod.keys` path, etc. |
| Status tile | Shows RomFS version and number of changes |

> The UI font is **SimSun (宋体)** throughout.

---

## 3. RomFS Browser (Core Editing)

### 3.1 Browsing and Entering Containers

- List columns: **Name / Type / Size / Status**. The filter box at the top-right filters by name.
- **Double-click a folder** to enter it; **double-click a SARC container** (`.pack`, `.sbactorpack`, `.sbeventpack`, `.ssarc`, `.sbfarc`, `.sblarc`, `.sstats`, etc.) to browse inside it, with support for **multiple nesting levels** (e.g. `Pack/Bootup_USen.pack → Message/Msg_USen.product.ssarc → DemoMsg/DemoXXX.msbt`).
- The breadcrumb at the top shows the current path; **← Back** goes up one level; **Home** returns to the tile page.
- The status bar at the bottom-right shows the project's change count; the "Status" column marks **Modified / Container modified**.

### 3.2 Editable Formats (double-click a file to open its editor)

| Format | Typical extension | Editing |
|---|---|---|
| **BYML** | `.byml` `.sbyml` `.smubin` `.sblwp` etc. | YAML text editing (`oead` parses/generates; original endianness and BYML version preserved) |
| **AAMP parameters** | `.bgparamlist` `.bxml` `.baiprog` `.bmodellist` `.bphysics` `.batcllist` etc. | YAML text editing (`ParameterIO`); click "Apply & Save" when done |
| **MSBT text** | `.msbt` (inside `Message/Msg_<lang>.product.ssarc` of `Bootup_<lang>.pack`) | Label list on the left + text editor on the right; "Save & Write" |
| **RSTB resource size table** | `System/Resource/ResourceSizeTable.product.srsizetable` | Query/set resource entry sizes (normally no manual edit needed; updated automatically on export/pack) |
| **Plain text** | `.txt` (e.g. `System/Version.txt`) | Edit directly in the "Text" tab |
| Others (BFRES models/textures, audio, terrain, physics, etc.) | `.sbfres` `.bfstm` `.bars` `.sstera` etc. | Read-only hex/info view; can be replaced as a whole file via "Replace with local file…" (you need to create the target file with a tool such as Switch Toolbox) |

**Notes:**
- Characters `< 0x20` in MSBT text are **game control codes** (e.g. `\x0e\x04\x02…\x0e\x05\x02` toggles text effects/styles) and are shown as raw characters in the editor. **Do not delete or move these control codes**; only change normal text and line breaks. Breaking the format can make in-game dialogue misbehave.
- If BYML/AAMP text fails to parse, an error is shown and no corrupted data is written; YAML indentation, quotes, and types must remain valid.
- After editing, the text/content is written back into the original container, which is repacked with its original compression (Yaz0) and alignment and stored in the project overlay. Saving large containers (tens of MB) takes a few seconds.

### 3.3 Replace / Add / Delete / Restore

- **Replace with local file…**: overwrite the selected file with a file you prepared locally (replaces its complete stored data; for `.s*` compressed types you must supply the stored format itself).
- **Add file…**: add a local file to the current directory (top-level RomFS folder or inside a SARC container); if the name exists, you are asked whether to overwrite. New members inside a SARC get the current subfolder prefix in their path.
- **Delete member** (only available inside containers): remove the member from the SARC container. *Top-level RomFS files cannot be deleted* (LayeredFS cannot delete original files; the game still reads the original).
- **Restore Original**: remove the modification mark on the current file (top level) or the whole container, reverting to reading the original data.
- After each write you can manage everything in "Changes / Project".

---

## 4. Map Editor (GUI Placement of Items / Weapons / Chests / Enemies)

Home → **Map Editor** (green tile). No BYML syntax needed; everything is graphical. The center **shows the HD Hyrule world map** (base image 4800×4000, ~2.6 MB; precisely aligned with game world coordinates: X ∈ [-6000, 6000], Z ∈ [-5000, 5000], pixel mapping `img_x = x/2 + 3000, img_y = z/2 + 2500`). Spawn points are drawn as **small colored dots** (radius 24 world units); **items, weapons, chests, etc. all show localized names** (e.g. `Item_Plant_O` → 速速紫罗兰 / Silent Princess, `TBox` → 宝箱 / Treasure Chest, weapons such as `Weapon_Sword_001` → 旅人之剑 / Traveler's Sword):

1. **Select a map tile**: The 9×9 button grid on the left represents the 80 `Map/MainField` tiles of Hyrule (A-1 … J-8). Blue highlight = current tile; yellow border = tile has been modified.
2. **Scatter view** (center):
   - Mouse wheel zooms; hold the **middle mouse button** to pan; "Fit to window" restores the full view.
   - Each dot is a spawn point, colored by category: **chest = gold**, **weapon = pink**, **collectible item = green**, **mineral = light blue**, **enemy = purple**, other = gray.
   - Left-click a dot to select it (white outline); the right side shows details.
   - The "Show Categories" checkboxes on the left/right toggle categories (enemy/other are hidden by default; tick to show).
3. **Object list** (top-right): lists spawn points of the visible categories (type, object, X, Z); search box above filters by name/coordinates.
4. **Edit selected spawn point** (bottom-right form):
   - **Actor**: dropdown to change the object (candidates include localized names, e.g. weapons appear as `Weapon_Sword_001 · 旅人之剑`).
   - **X / Y (height) / Z**: world coordinates (about 1 unit ≈ 1 meter). Tick "Pick position on map" then left-click an empty spot on the scatter view to pick X/Z directly.
   - **Chest contents** (only for chests): `DropActor`, the item or weapon obtained from the chest/when destroyed (e.g. `Weapon_Sword_001`, `Item_Ore_B`, `PutRupee_Gold`).
   - Click "Apply Changes" to write to the project; "Delete Spawn Point" removes it; edits are written to the map tile overlay immediately.
5. **Add spawn point…**: opens a dialog → choose category (item / weapon / chest / mineral / enemy) → choose object (with localized name) → fill X/Y/Z (and chest contents for chests) → "Place". The new object automatically gets a unique HashId and the whole `Objs` array is re-sorted by HashId (the game binary-searches by HashId, so it must be sorted), and an SRTHash is generated.
   - **Y is height**: it is best to first look at the Y of nearby spawn points of the same kind and fine-tune, otherwise the object may float or be buried.
   - Parameter template: prefers copying a same-name object in the same tile; otherwise built-in default parameters are used (generic templates for items/weapons/chests/minerals/enemies).
6. **Restore Tile Original**: removes all changes to that tile's `.smubin`.
7. **All-world marker mode**: tick "Show all spawn points (80 tiles)" on the left → draws spawn points of the visible categories from all 80 tiles on the Hyrule map at once (about 13k points, ~1 s to load). Clicking any point automatically switches to and selects its tile; "Focus Current Tile" zooms to the current tile's extent (yellow frame), "Full Map" returns to the overview. Markers are small (radius 24 world units) with a thin outline; cyan/white highlight indicates selection.
8. **Click map to add a spawn point**: click "Click Map to Add Spawn" on the left (turns blue) → left-click anywhere on the map → the world coordinates X/Z are read from the click, **Y is automatically taken from the nearest object's height in that tile**, and the tile containing the click is determined automatically (X∈[-5000,5000), Z∈[-4000,4000) maps to tiles A-1…J-8; out of range shows a warning) → the Add Spawn dialog opens (X/Y/Z pre-filled) → after confirming, the point is added to the proper tile and selected there.
9. **Region-select batch editing**: click "Region Select / Batch Edit" on the left → left-click two opposite corners of a rectangle on the map (green translucent selection box) → the batch dialog opens showing the region coordinates and the number of "currently visible category" spawn points inside (if "Show all spawn points" is not ticked it only applies to the current tile; if ticked, to all tiles). You can:
   - **Batch delete** these spawn points;
   - **Batch translate** (ΔX / ΔY / ΔZ);
   - **Batch replace Actor** (category + object dropdown with localized names; parameter template prefers a same-name object in the same tile);
   - **Batch set chest contents** (DropActor; applies only to chests in the region).
   All affected tiles are written back and recorded in "Changes / Project"; you can "Restore Tile Original" per tile.

**Notes and limitations:**
- This edits `Map/MainField/<tile>/<tile>_Dynamic.smubin` (dynamically loaded map objects), which contains weapon spawns such as `Weapon_Shield_021`, items `Item_Plant_O`, chests `TBox_Field_Iron/Stone/Wood`, etc. Static tiles (`_Static.smubin`) and Link systems are out of scope of this page.
- The **SRTHash** of newly added objects is a deterministic hash of position + object name (not the official known formula; community tools also cannot reproduce the official algorithm and commonly fall back to FNV-1a). In theory it is just an object identity/state tag, but it has **not been verified on real hardware**; for the safest result, prefer "copy a nearby spawn point of the same kind" and only change coordinates/chest contents.
- The "Place this weapon on map…" button in the Weapons page links here: it jumps to this page with the weapon preselected in the add dialog.

---

## 5. Weapons Editor (GUI Editing / Custom Weapons)

Home → **Weapons** (gold tile). On startup it reads 193 weapons/shields (scanning `.bgparamlist` in `Actor/Pack/Weapon_*.sbactorpack`); the right side shows names (Chinese + English, from MSBT text):

- **Filter**: category (one-handed sword / two-handed sword / spear / bow / shield / arrow), search box (name or ID), "modified/custom only".
- **List columns**: name, category, attack, durability, status (modified/custom).
- **Right form** (edit values directly → "Apply Changes" saves to the project overlay):
  - Attack power `Attack.Power`
  - Durability `General.Life`
  - Unlimited durability `General.IsLifeInfinite` (checkbox)
  - Swing speed `General.Speed`
  - Attack range `Attack.Range`
  - Guard break `Attack.GuardBreakPower`
  - Shield guard `WeaponCommon.GuardPower`
  - Rank `WeaponCommon.Rank`
  - "Advanced: full AAMP text…" lets you edit all parameters of the weapon (including special fields not listed).
  - "Restore Original" reverts changes to this weapon (built-in weapons only).
- **Add weapon (new custom weapon)**: "Clone as new weapon…" → enter the new weapon ID (must start with the same-category prefix, e.g. `Weapon_Sword_901`), English name, Chinese name, initial attack/durability → "Create". The program automatically:
  1. Copies the original weapon's actor pack and renames internal paths to the new ID (`bgparamlist / bxml / bphysics / bmodellist` etc.); the ActorLink's `GParamUser / ModelUser / PhysicsUser / ActorCaptureUser` point to the new ID; the model/icon reuse those of the original weapon;
  2. Inserts the new entry into `Actor/ActorInfo.product.sbyml`'s `Actors` and sorted `Hashes` arrays in CRC32 hash order;
  3. In `Bootup_USen.pack` and `Bootup_CNzh.pack`, in the matching `ActorType/Weapon*.msbt`, rebuilds the label table and adds `<NewID>_Name` and `<ID>_Desc` text (the MSBT label hash table is rebuilt with the original algorithm; byte-identical when unchanged).
  - The new weapon appears in the list (status "custom"), can be further edited, and can be placed on the map via "Place this weapon on map…".
  - **Experimental**: this feature is structurally complete (verified by parse round-trip), but the new weapon's appearance and pickup have not been verified on real hardware/emulators; even if not accepted by the game, you can delete it at any time without affecting other mods.
- **Remove weapon (delete)**: "Delete Custom Weapon" is only available for "custom" weapons — removes its actor pack and rebuilds ActorInfo (removing the entry); the written name texts remain but are no longer referenced. **Built-in game weapons cannot be deleted** (it would break map/drop/save references); you can only edit or restore them.
- Note: adding/removing weapons rebuilds the overlay based on the **original** `ActorInfo.product.sbyml`; if you have manually edited `ActorInfo.product.sbyml` in the browser, those manual edits will be overwritten (other files are unaffected).
- **3D model live preview**: the center "3D Model Preview" automatically reads the `bfres` model registered for the weapon in `ActorInfo` (e.g. `Model/Weapon_Sword_001.sbfres`) and renders it in real time (flat-color lighting; drag to rotate, wheel to zoom, double-click to reset). Below are the model path, vertex count/triangle count.
  - **Import Model (.sbfres)**: pick a local BFRES model (`.sbfres`, validated with the built-in parser first) → replaces `Model/<bfres>.sbfres` in the project overlay and previews immediately. Use this to swap models (BFRES made/edited with external tools).
  - **Export Model .sbfres**: export the current (with overlay changes) model file to local disk.
  - **Export Geometry .obj**: export the current preview geometry as Wavefront OBJ (v/vn/f, viewable/editable in Blender etc.; no textures/materials).
  - Note: the built-in BFRES reader targets BotW Switch FRES 5.0.3 structures (FMDL/FSHP/FVTX/FMAT/index and vertex formats fp16, 10_10_10_2, snorm, etc.); it cannot rebuild/encode BFRES, so "import" imports a BFRES file rather than importing OBJ for write-back.

---

## 6. Armor Library (Armor Stats + 3D Appearance Preview + Import/Export)

Home → **Armor** (teal wide tile). Scans `Actor/Pack/Armor_*.sbactorpack` in real time (413 pieces: head/upper/lower); names from MSBT (e.g. `Armor_042_Head` → Stealth Mask):

- Left list: name, slot (Head/Upper/Lower), defense, special effect (EffectType + EffectLevel), status; filter by slot, search, modified only.
- Right attribute form (click "Apply Changes" to write to the project overlay; "Restore Original" reverts):
  - Defense `Armor.DefenceAddLevel`
  - Star level `Armor.StarNum`
  - Special effect type `ArmorEffect.EffectType` (dropdown with None / AttackUp / DefenseUp / ColdResist / FireResist / ElectricResist / SwimSpeedUp / ClimbSpeedUp / Quietness / SandSpeedUp / SnowSpeedUp / AncientWeaponAttackUp / ChargeAttackStamina / GuardParry / LifeRegeneration, or type your own)
  - Effect level `ArmorEffect.EffectLevel`
  - Buying price `Item.BuyingPrice`, selling price `Item.SellingPrice`
  - "Advanced: full AAMP text…" edits all fields.
- Center **3D appearance preview**: reads the armor's `bfres` and `mainModel` in `ActorInfo` (e.g. part `Armor_012_Head_A` in `Model/Armor_012.sbfres`), rendering only the matching part's shape (model files are usually shared by a whole set of head/upper/lower parts); drag to rotate to see how it looks, combined with the stats/effects on the right. Also supports **Import Model (.sbfres) / Export Model .sbfres / Export Geometry .obj / Reset View**.
  - Note: a set (e.g. `Armor_012.sbfres`) is usually shared by head/upper/lower parts; replacing the model file affects the whole set's appearance.

---

## 7. Enemy Library (GUI Enemy Stat Editing)

Home → **Enemies** (magenta wide tile). Scans `Actor/Pack/Enemy_*.sbactorpack` (195 enemy types); names (e.g. 波克布林 · Bokoblin, 冰岩人 / Frost Talus, etc.) come from MSBT:

- List: name, race, life, attack, status; search + modified only.
- Right form (Apply Changes writes to overlay; Restore Original reverts):
  - Life `General.Life`
  - Movement speed `General.Speed`
  - Attack power `Enemy.Power`
  - Rank `Enemy.Rank`
  - Drop life `Enemy.DropLife`
  - Discover distance `Enemy.LostDist`, LOD distance `Enemy.LODLostDist`
  - Intelligence/Emotion/Courage levels `Enemy.IntelligenceLevel / EmotionalLevel / HeroismLevel`
  - Guard rate `EnemyLevel.GuardPer`, swift attack `EnemyLevel.IsSwiftAttack`, just guard `EnemyLevel.IsJustGuard`
  - "Advanced: full AAMP text…" edits all parameters; "Place this enemy on map…" links to the Map Editor to place this enemy on a map tile (note: the enemy category is hidden by default in the scatter view; tick "enemy" to see it).
- Note: different enemies have different fields (e.g. Guardians have no `HeroismLevel`); the form only shows fields the enemy actually has. For attack moves/health scaling and more parameters, use the advanced AAMP text.
- **3D model preview / import / export**: the center renders the enemy's `bfres` model registered in `ActorInfo` in real time (only the `mainModel` part, e.g. `Enemy_Bokoblin_Junior` → `Bokoblin_Red` part of `Model/Enemy_Bokoblin.sbfres`); supports Reset View, **Import Model (.sbfres)** into the project overlay, **Export Model .sbfres**, **Export Geometry .obj** (same as Weapons/Armor).

---

## 8. 3D Editor (Standalone Tool)

Home → **3D Editor** (grass-green wide tile) opens a **separate window** (can be used for modeling without loading a project first; exporting the template / overriding textures uses the main window's project). Features:

1. **Built-in base models** (bundled, no external assets; all assembled procedurally from basic geometry):
   - One-handed sword, greatsword, bow, shield, cloth (tunic + sleeves), enemy · small (Bokoblin-like), enemy · large (Moblin-like), enemy · Guardian-like, enemy · Boss-like.
   - Choose in the top dropdown → "New" to preview in the center immediately.
2. **Import Blender-compatible 3D formats**: "Import OBJ…" supports Wavefront `.obj` exported from Blender (v / vn / f; supports `o`/`g` groups as multiple parts, n-gons are triangulated automatically, missing normals are computed; MTL textures are not read, geometry only).
3. **Simple 3D editing**:
   - Left "Parts" list: select a part; "Duplicate Part", "Delete Part";
   - Right "Selected Part": name, **color/material color** (click to open a color dialog), translate X/Y/Z, rotate X/Y/Z (degrees), scale X/Y/Z — changes apply immediately and refresh the preview;
   - "Add Primitive": cube / cylinder / sphere / cone (can then be transformed/recolored/duplicated).
   - Center preview: left-drag to rotate, wheel to zoom, double-click or "Reset View" to reset; bottom-left shows model dimensions (meters).
4. **Textures / color table**:
   - Part color table (Palette): shows each part's material color as a solid swatch; click a swatch to select the part; changing the color edits the "color texture/material color".
   - "Set current part from image average color…": choose a PNG/JPG, its average color becomes the current part's color;
   - "Export color table PNG…": export all part colors as a PNG strip;
   - "Override .Tex.sbfres texture file…": after a template is chosen, pick a `.sbfres` texture file to override `Model/<template name>.Tex.sbfres` in the project overlay as a whole file (replaces the model texture in-game); "View texture info" shows the current template's texture file status and byte info. *Note: BotW textures are BFRES/BNTX with embedded BCN compressed textures; no decoding preview is implemented — only whole-file override is supported.*
5. **Mesh editing (face-level operations)**:
   - Click "Face Select Mode" on the right, then in the 3D preview **left-click the model surface** to select the nearest face (orange highlight with outline; **Shift/right-click** adds/removes from the multi-selection); "Clear Selection" empties it; the label shows "Faces selected: N". (In face select mode left-click picks faces; turn the mode off before dragging to rotate the view.)
   - "**Subdivide Selected Faces (+ grid point)**": adds a new grid point at the **centroid** of each selected face and splits that face into 3 faces (increasing mesh density / a starting point for later extrusion).
   - "**Extrude Selected Faces**": for each selected face, extrudes along its **face normal** by the "Distance" (can be negative, sinking along -normal), generating a top face + 3 side faces (6 new triangles total), enabling push-pull modeling.
   - "**Delete Selected Faces**": removes the selected faces.
   - "**Texture Selected Faces…**": choose a PNG/JPG image to overlay the selected faces and render them with this texture in the preview (clipped to triangle shapes, with shading); "Clear Face Texture" restores flat color. Textures are saved with the part (face textures are reset when topology changes). *Face textures are editor preview only and are not written to OBJ/sbfres.*
   - Notes: mesh editing works on the part's own vertex/triangle arrays; a multi-selection can span several parts for batch subdivide/extrude/delete; OBJ and sbfres export use the edited mesh.
6. **Export OBJ**: "Model → OBJ" (keeps part groups, v/vn/f; usable for further work in Blender).
7. **Export sbfres (final usable model file approach)**: "Export sbfres (choose template)…":
   - Choose an **original game `.sbfres` as template** (the dialog opens at the project RomFS `Model` folder by default; the template type should match the target, e.g. `Weapon_Sword_001.sbfres` for a sword, `Enemy_Bokoblin.sbfres` for a monster, etc.);
   - The program merges all parts in the 3D editor into a single mesh, re-encodes it using the template's vertex attribute layout (position fp16×4 / normal 10_10_10_2 snorm, etc.) and index format, writes a new GPU memory pool at the end of the file, and patches FMDL/FVTX/FSHP/LOD pointers, counts, buffer sizes, bounds, and radius; the template's materials, skeleton, texture references, and relocation data are kept;
   - After generation, it self-checks with the built-in BFRES parser and shows the result (vertex/triangle count, size). Save as `.sbfres`, then in Weapons / Armor / Enemies use "Import Model (.sbfres)…" to replace the corresponding model (into the project overlay).
   - *Limitations*: export keeps only the template's first shape/material (other shapes of multi-part original models are disabled); numeric formats/pointers/counts are patched per the template structure and pass this tool's BFRES parse check, but **actual in-game loading and rendering has not been verified on hardware/emulators**; for the safest path, export OBJ with this tool → build a BFRES with mature tools such as Switch Toolbox/Blender → "Import Model".

---

## 9. Quest Editor (Read Existing Quests and Flows + Create New Quests)

Home → **Quests** (purple wide tile). Reads live from the current project:
- **Quest definitions**: `Pack/TitleBG.pack` → `Quest/QuestProduct.sbquestpack` (Yaz0-compressed BYML array, 170 quests; fields: Name / Type(Main/Sub/Mini) / Location / Orderer / NotPostNote / Steps / StepDependencyFlags / QuestDependencyFlag etc.).
- **Quest texts**: `Bootup_CNzh.pack` / `Bootup_USen.pack` → `Message/Msg_<lang>.product.ssarc` → `QuestMsg/QL_<QuestID>.msbt` (labels: `QL_<ID>_Name`, `_Desc`, `_Finish`, `_StepN`, `_Maracus`, etc.). The list shows Chinese and English names directly.

Features:
1. Left quest list (170): Chinese name · English, type, Location, ID; search and type filter.
2. Right "Quest definition": Type (Main/Sub/Mini), Location, Orderer, NotPostNote editable; "Apply Changes" writes back to `Pack/TitleBG.pack` (project overlay).
3. **Quest texts**: "Edit quest texts (Chinese)…" / "(English)…" opens the MSBT label editor to change Name/Desc/Finish/Step texts (do not touch control codes `\x0e…`); saving writes back to the corresponding Bootup pack.
4. **Steps table**: each row = step Name / text label MessageName / completion flag NextFlag / UpdateStep (checkbox). You can "Add Step" and "Delete Selected Step"; "Apply Changes" writes back to the quest definition (complex fields of existing steps such as Actors / IndicatorActors are preserved as-is).
5. **Prerequisites and dependencies (advanced authoring)**:
   - **Prerequisite quest (auto-fill flag)** dropdown: pick any existing quest → automatically sets `QuestDependencyFlag` to `<QuestID>_Finish` (you can also edit it to `_Activated` or any custom flag); leaving the "prerequisite flag" empty and applying removes the prerequisite; `Flag type` supports bool / s32 / f32. Writes back `QuestDependencyFlag` / `QuestDependencyFlagType`.
   - **StepDependencyFlags** table (DependencyFlag / DependencyFlagType / NextFlag): edit cells directly, add/remove rows with "Add Dependency Flag" / "Delete Selected Dependency"; the `StepDependencyFlags` array is rebuilt on apply.
6. **Quest events (advanced authoring: give weapons/armor, rupees, summon, etc.)**:
   - In the "Quest Events" area, "Add Event…" → choose a preset and fill parameters (editable/deletable; they form an action chain in order):
     - **Give item / weapon / armor** (`Demo_IncreasePorchItem`: candidate names such as `Weapon_Sword_001`, `Armor_042_Head`, `Item_Ore_B`, plus quantity)
     - **Give rupees** (`Demo_IncreaseRupee`)
     - **Set flag / clear flag** (`Demo_FlagON` / `Demo_FlagOFF`: FlagName)
     - **Advance quest step** (`Demo_AdvanceQuest`: QuestName / StepName / force telop)
     - **Recover player life** (`Demo_RecoverPlayerLife`)
     - **Teleport player to coordinates** (`Demo_WarpPlayerToDestination`: X/Y/Z/facing)
     - **Summon linked enemy/object** (`Demo_XLinkEventCreate`: ELinkKey / SLinkKey — triggers the enemy/object spawn linked via map XLink; requires matching XLink configuration on the map side)
   - Click "**Generate / Update Quest Event Flow**": builds a standard EventFlow action chain from the event list with `evfl` (automatically inserting `Demo_WaitFrame`), writes it to `Event/ModTask_<QuestID>.sbeventpack` (internally `EventFlow/ModTask_<QuestID>.bfevfl`, entry point `ModEvent`), and performs readback verification showing the event count/entry points.
   - When "**Also write to same-name event pack**" is ticked, if `Event/<QuestID>.sbeventpack` exists, it reads its first `.bfevfl`, appends the required actions to `EventSystemActor`, adds a new entry point `ModEvent_<QuestID>`, and replaces that event pack (**modifies the original event pack — use with care**; can be removed/restored in Changes).
   - Note: the event flow file structure is valid (evfl readback passes); when it runs in-game depends on the event system invoking it (e.g. a quest/other event calling entry point `ModEvent` via `Demo_CallDemo`, or writing an EventInfo trigger key); this tool does not wire up triggers automatically and it is **not verified on hardware**.
7. **Related event flows (read-only)**: the dropdown lists `Event/*.sbeventpack` matching the quest name; "Read Flow" parses the `.bfevfl` inside with the `evfl` library and shows, for each flow file, its name, entry points, event list, and event type statistics (Action/Fork/Join/Switch) — for "reading existing quest flows live".
8. **New Quest… (advanced authoring)**: fill in quest ID (letters/digits/underscore), type, Location, Orderer, **Chinese/English name, description, completion text**, prerequisite quest/flag and type → automatically:
   - Appends a quest entry to the end of `QuestProduct.sbquestpack` (default steps `Ready`→`<ID>_Activated`, `Finish`→`<ID>_Finish`; Type as chosen);
   - In the Message archives of `Bootup_CNzh.pack` and `Bootup_USen.pack`, adds `QuestMsg/QL_<ID>.msbt` respectively (rebuilding the LBL1 label table and TXT2 text from an existing QuestMsg template, writing `QL_<ID>_Name/_Desc/_Finish`);
   - Everything is written to the project overlay and takes effect on export/pack.
   - **Note**: a new quest has a full definition and texts, but whether it appears/triggers in the in-game adventure log still depends on the EventFlow, trigger conditions, save flags, etc. (this tool does not generate trigger scripts); this is experimental and not verified on hardware.

---

## 10. ExeFS Tools / IPS Patching

- Lists `main`, `main.npdm`, `rtld`, `sdk`, `subsdk0`; selecting one shows the NSO0 header info below (module name, Module ID, file/memory offsets and compressed sizes of .text/.rodata/.data, .bss, etc.).
  For example, on this machine's dump: `main` (U-King), `rtld` (nnrtld), `sdk` (nnSdk), `subsdk0` (multimedia).
- **Apply IPS Patch…**: select the target (usually `main`) → choose an `.ips` / `.ips32` patch file → it is applied directly to the current contents.
- **Replace with local file…** / **Export to local…** / **Restore Original**.
- Changes take effect when exporting LayeredFS (`exefs/` folder) or packing NSP.

---

## 11. Changes / Project Save

- The table lists all RomFS/ExeFS overlay entries (type, path, size, override/add note).
- **Save Project…**: choose a folder; writes `project.json` + `overlay/romfs/...` + `overlay/exefs/...`. Next time use **Open Project…** to pick that folder and continue (the original RomFS/ExeFS paths must still be valid).
- **Remove Selected Change** / **Clear All Changes**.

---

## 12. Export LayeredFS (Atmosphere hardware / emulators)

1. Home → **Export LayeredFS**.
2. Choose the export folder and tick:
   - ☑ Export RomFS override files (only modified/added files are written; most common)
   - ☑ Export ExeFS override files (the IPS-patched main etc.)
   - ☐ Include full original RomFS (copies all 14 GB of the original + overrides; slow and space-hungry, usually unnecessary)
   - ☑ Auto-update ResourceSizeTable (recommended): automatically rewrites the corresponding RSTB entries for every modified/added resource, to avoid game out-of-memory crashes
3. Click "Export LayeredFS" to generate:

```
<export folder>\atmosphere\contents\01007ef00011e000\romfs\<modified files...>
<export folder>\atmosphere\contents\01007ef00011e000\exefs\<modified files...>
```

4. Optionally click "Compress to ZIP…" (after unzipping, put `atmosphere` at the SD card root).
5. On hardware: make sure Atmosphere has LayeredFS enabled (on by default); merge the `atmosphere` folder into the SD card root and restart the game.
   - Base game Title ID: `01007EF00011E000` (mods always go here).
   - DLC (if any): `01007EF00011F001` (this tool exports to the base ID by default; DLC mods can be placed in the DLC folder manually).
   - Emulators: Eden/Yuzu/Ryujinx can use this `atmosphere` structure in the emulator's SD card folder, or use an NSP directly.

---

## 13. Packing an NSP Installable File

> Built-in builder (pure Python, based on public format specs of hacBrewPack/LibHac): generates Program NCA (ExeFS + RomFS sections, AES-CTR encryption, IVFC / PFS0 hashes), Control NCA (`control.nacp` + 256×256 icon), Meta NCA (CNMT), ticket (common ticket, titlekey encrypted with titlekek), `common.cert`, packaged as a standard PFS0 NSP.

### 13.1 What You Need

- **`prod.keys`** (or `keys.dat` in the same format): a keys file dumped from your own console (e.g. Lockpick_RCM). This tool needs:
  - `header_key` (NCA header XTS encryption)
  - `key_area_key_application_XX` (key area encryption; choose the matching keygen)
  - `titlekek_XX` (ticket title key encryption; can also be derived from `master_key_XX` + `titlekek_source`)
- On the NSP page, click "Browse…" to choose the keys file, then click **Check Keys**; "OK" plus a selectable keygen dropdown means you are ready.
- **Output file path** (the `E:\` drive is recommended to have enough space).
- Optional: custom icon (256×256 JPEG); otherwise the built-in default icon is used.

### 13.2 Parameters

| Parameter | Description |
|---|---|
| Key generation (keygen) | Corresponds to `key_area_key_application_{keygen-1:02x}`. By default an available value is picked automatically (usually 1 is enough; any keygen whose corresponding keys exist works, independent of the game version) |
| Pack mode | **Base NSP (Application)**: Title ID `01007EF00011E000`, installed as a standalone game (title type Application).<br>**Update NSP (Patch)**: Title ID `01007EF00011E800`, CNMT type Patch, with ApplicationId = base ID; used to override an installed base game (more like an official update). |
| Base Title ID | Default `01007EF00011E000` (BotW base game); normally do not change |
| Version | Switch version format `(major<<16)\|(minor<<8)\|patch`. Presets 1.0.0/1.6.0/1.8.0/1.9.0, or type any version such as `1.9.1`. **Patch mode requires a version > the version currently installed on the console/emulator** (e.g. if 1.9.0 is installed, enter 1.9.0 or higher to be able to overwrite) |
| Game title / publisher | Written into `control.nacp`, shown in the HOME menu |
| Icon file | Optional 256×256 JPEG |
| Auto-update ResourceSizeTable before packing | Recommended (same as LayeredFS) |

### 13.3 Process and Resource Requirements

1. Fill in parameters → "Start Packing NSP". The program logs:
   `Build RomFS image → Program NCA (ExeFS + RomFS + IVFC hashes + encryption) → Control NCA → CNMT / Meta NCA → ticket / cert → write NSP`.
2. **Space and time**: the RomFS is ~14 GB. A temporary folder is created next to the output directory for the whole process:
   - Peak usage about **30 GB temp + 15 GB output** (reserve at least 50 GB free; temp files are deleted automatically at the end);
   - Time depends on disk speed, typically several minutes to a quarter of an hour; the UI stays responsive — please be patient.
3. When done, a dialog shows the NSP path, size, Title ID, and version.

### 13.4 Important Limitations (Must Read)

- **Unsigned**: generated NSPs have no official Nintendo signature (NCA and ACID signatures are zero/placeholder).
  - **Hardware**: you must use Atmosphere (or a similar CFW) with **sigpatches matching your firmware** to install and run; **stock/official systems cannot install it**.
  - **Emulators** (Eden/Yuzu/Ryujinx etc.): usually do not verify signatures, but the emulator itself needs keys (`prod.keys`) and firmware configured; just install the NSP into the emulator.
  - The update NSP's NPDM header keeps the original Title ID (different from the Patch Title ID in the NCA header — this is normal by design).
- **Version override rule**: when installing an update NSP the system requires its version ≥/＞ the installed version, otherwise it refuses; if installation fails, raise the version number.
- **If the same Title ID original is already installed in the emulator/hardware**: installing a base NSP replaces the existing installation of the same Title ID (saves are kept per Title ID, but please back up your saves first).
- **Game code is unchanged**: the NSP's ExeFS uses the original files you provided (or the patched exefs if you applied IPS patches); apart from mod content it matches the official game.

---

## 14. Version Compatibility (1.6.0 / 1.8.0 / 1.9.0)

- These three versions share the same resource containers/formats (Yaz0, SARC, BYML, AAMP, MSBT, RSTB); the editor identifies formats by content magic, not by extension.
- Version differences are mainly resource contents and `ResourceSizeTable` entries: this tool always uses the **RSTB from your RomFS** and updates on top of it, never mixing across versions; `System/Version.txt` is read automatically for display and the default version number.
- To edit another version, replace the files under `E:\NS\BotW` with a 1.6.0 or 1.8.0 RomFS/ExeFS (or reselect the folders on Home); keeping ExeFS and RomFS the same version is recommended.
- This machine's dump is **1.9.0** (a 2025 update including Brazilian Portuguese etc.); 1.8.0 has the same structure.

---

## 15. FAQ

| Question | Solution |
|---|---|
| Installing the NSP on hardware fails / errors on launch | Unsigned NSPs need Atmosphere with sigpatches matching the firmware version; the update version must be higher than the installed version; make sure the keygen's keys exist |
| Game crashes at launch, hangs on load, out of memory | Usually ResourceSizeTable was not updated. Make sure "Auto-update ResourceSizeTable" is ticked; if you replaced original files manually, export/pack again so RSTB updates |
| Dialogue garbled/missing after editing MSBT | Control codes (`\x0e…`) or labels were broken; restore the original and edit again, changing only normal characters |
| Saving a large SARC is slow | It must decompress and re-Yaz0-compress the entire container — normal (`Bootup.pack` is ~31 MB, `Msg_*.ssarc` ~6 MB decompressed) |
| NSP packing reports "missing … in keys file" | `prod.keys` is incomplete or malformed; it needs `header_key`, at least one `key_area_key_application_XX`, and the matching `titlekek_XX` (or `master_key_XX`) |
| Out of space during packing | Reserve ≥ 50 GB on the output drive; make sure it is not the C: drive (C: only has ~53 GB free, not enough) |
| No changes in-game after modding (LayeredFS) | Check that `atmosphere/contents/01007ef00011e000/romfs` is under the SD card root; that Atmosphere LayeredFS is enabled; that the game was restarted |
| Map dots do not line up with the base map / dots too small | The base map is the community BotW-Map (6000×5000, mapped by x/2+3000, z/2+2500); world range X ±6000, Z ±5000; to see only the current tile, click "Focus Current Tile" (yellow frame) to zoom in and select dots more easily |
| 3D preview blank or parse error | The model may not be standard BotW BFRES 5.0.3 layout or the model file is missing; check `Model/<bfres>.sbfres` exists; this preview draws geometry only (flat-color lighting), no textures/materials |
| Imported custom model has no effect / game misbehaves | "Import Model" only accepts `.sbfres` (parse-checked) and replaces the whole model file (shared by an entire armor set); models must be made with external tools as Switch BFRES |
| Armor 3D preview does not show the part I selected | The preview shows only the shape matching `mainModel`; if unmatched it falls back to showing parts of the whole model file |
| New quest does not appear in-game | The current implementation writes a complete QuestProduct entry + Chinese/English QuestMsg texts + default Ready/Finish step flags; but display/triggering in the adventure log still depends on EventFlow/save flags; not verified on hardware |
| Want to place things on the map directly without picking a tile first | Use "Click Map to Add Spawn": click anywhere on the map (tile auto-detected, X/Z read, Y = nearest object height in that tile); out of MainField range (X ±5000 / Z ±4000) shows a warning |
| Region batch editing selects nothing / count is 0 | The selection only includes spawn points of ticked "Show Categories"; for all-world range tick "Show all spawn points"; hidden categories (enemy/other off by default) are not included |
| sbfres exported by the 3D editor is invalid/garbled in-game | Export uses "template geometry transplant": keeps the chosen template's materials/skeleton/textures, writes geometry to a new GPU pool and patches counts and pointers, only keeping the first shape; same-kind templates (sword template for a sword, that monster's template for a monster) are more reliable; not verified on hardware — cross-check with OBJ + Switch Toolbox |
| 3D editor textures show no image | This tool does not decode BotW's embedded BNTX/BCN textures; the texture panel provides the part color table (editable, exported as PNG) and whole-file `.Tex.sbfres` override |
| Clicking the model in the 3D editor selects no face | Turn on "Face Select Mode" first (button turns blue) and click a **visible front face**; Shift/right-click for multi-select; left-click does not rotate in face select mode — turn the mode off to rotate |
| Face textures are lost after export | Face textures are an editor preview/design plan and are not written to OBJ/sbfres (sbfres uses template materials and game textures); for in-game textures use "Override .Tex.sbfres texture file…" |
| Quest events do not happen in-game after generation | Generated event packs only provide a callable EventFlow entry point (ModEvent); it must be invoked by a quest/other event (e.g. `Demo_CallDemo`) or an EventInfo trigger — this tool does not wire triggers; "summon enemy" uses the XLink mechanism and requires matching XLink links on the map; not verified on hardware |
| A text cannot be found in RomFS | BotW texts live in `Pack/Bootup_<lang>.pack` → `Message/Msg_<lang>.product.ssarc`, double-click in layer by layer; English uses `USen`, Simplified Chinese `CNzh`, Traditional `TWzh` |
| Too many chests/weapons/items on the map editor to find anything | Use "Show Categories" on the left to tick only what you need; the top-right filter searches by name or coordinates; clicking a list row centers the scatter view on it (wheel zoom) |
| New map spawn points do not appear in-game | Check Y height is sensible (compare nearby same-kind points); check LayeredFS export includes `Map/MainField/<tile>/<tile>_Dynamic.smubin`; the SRTHash auto-generation formula is a community fallback and not verified on hardware (see section 4) |
| Weapon stat edits have no effect | Make sure you clicked "Apply Changes" in Weapons; confirm `Actor/Pack/Weapon_xxx.sbactorpack` is listed in Changes; takes effect after export/pack |
| New custom weapon missing/odd in-game | This feature is experimental: internal structure is complete (new actor pack, ActorInfo registration, USen/CNzh name texts) but not verified on hardware; delete the custom weapon to restore |

---

## 16. Program Folder Layout (for Reference / Further Development)

```
E:\Program files\Python\BotW_Helper\
├─ app.py                       entry point (PySide6 GUI + first-run language dialog)
├─ run_editor.bat               launcher (no console)
├─ run_editor_debug.bat         debug launcher (with console errors)
├─ config.json                  default path configuration
├─ 教程.md / Tutorial_EN.md     this tutorial (Chinese / English)
├─ AI交接文档.md / AI_HANDOFF.md developer/AI hand-off (Chinese / English)
├─ 验证步骤清单.md / VERIFICATION_CHECKLIST.md  verification checklist (Chinese / English)
├─ README.md / README.zh-CN.md  project overview (English / Chinese)
├─ venv\                        installed dependencies: PySide6 oead pycryptodome rstb Pillow numpy evfl
└─ botwmod\
   ├─ formats.py               Yaz0 / SARC / BYML / AAMP / MSBT / RSTB parsing and generation
   ├─ project.py               project model (original folders + overlay)
   ├─ vfs.py                   virtual browsing and write-back for RomFS / nested SARC
   ├─ exefs.py                 NSO0 header parsing, IPS/IPS32 patches
   ├─ layering.py              LayeredFS export, ZIP, RSTB auto-update
   ├─ messages.py              MSBT name reading (incl. ActorInfo mapping: item icon name → name, model bfres)
   ├─ weapons.py               weapon library (stat editing, clone/delete custom weapons)
   ├─ armor.py                 armor library (defense/effect editing + model lookup)
   ├─ enemies.py               enemy library (life/speed/attack etc. editing)
   ├─ quests.py                quest data: QuestProduct.sbquestpack read/write, QuestMsg MSBT, evfl flow summaries
   ├─ mapedit.py               map tile .smubin: spawn add/remove/edit, HashId sorting, SRTHash generation
   ├─ bfres.py                 BFRES (FRES 5.0.3) geometry parser + OBJ export
   ├─ model3d.py               3D editor core: built-in base models/primitives, OBJ import/export, part transforms
   ├─ sbfres_write.py          template-based sbfres geometry transplant writer (new GPU pool + pointer/count patching)
   ├─ i18n.py / i18n_en.py     Chinese ⇄ English UI localization (dictionary + dynamic pattern rules)
   ├─ assets\hyrule_map.jpg    HD Hyrule world map background (4800×4000, mapping x/2+3000, z/2+2500)
   └─ gui\                     theme / widgets / dialogs / pages_* / main_window / model_view / model_editor_window /
       │                       language_dialog
       ├─ theme.py             Win10 tile solid-color theme and QSS (SimSun)
       ├─ widgets.py           TileButton tile control
       ├─ dialogs.py           BYML/AAMP text, MSBT, RSTB, raw file dialogs
       ├─ model_view.py        3D preview widget (numpy software raster + QPainter real-time rendering)
       ├─ pages_map.py         map editor (Hyrule base map + tile grid + all-world markers + spawn form)
       ├─ pages_weapons.py     weapons editor (list + property form + 3D preview/import/export + clone/delete)
       ├─ pages_armor.py       armor library page (list + properties + 3D appearance preview/import/export)
       ├─ pages_enemies.py     enemy library page (with 3D preview/import/export)
       ├─ model_editor_window.py standalone 3D editor window
       ├─ pages_quests.py      quest editor page
       ├─ pages_home.py        tile home page (incl. Language / 语言 tile)
       ├─ pages_romfs.py / pages_exefs.py / pages_mods.py / pages_nsp.py
       ├─ pages_misc.py        help/settings (help loads the tutorial matching the UI language)
       ├─ language_dialog.py   first-run / on-demand language picker
       └─ main_window.py       main window, page switching, project and config management
   └─ nsp\                     built-in NSP builder
       ├─ keys.py              prod.keys parsing and derivation
       ├─ pfs0.py / romfs.py / ivfc.py
       ├─ nca.py               NCA3 writer (AES-CTR section encryption, AES-XTS header encryption, key area)
       ├─ cnmt.py / ticket.py / nacp.py
       ├─ builder.py           build_nsp() flow, stage callback and version helpers
       └─ assets\common.cert, default_icon.dat
```

---

## 17. Verified Items (from Development Testing)

- Real BotW 1.9.0 files: Yaz0 decompress/compress, SARC rebuild (byte-identical when unmodified), nested SARC (Bootup_USen.pack → Msg_USen.product.ssarc → MSBT), BYML/AAMP text round-trip, MSBT round-trip (byte-identical when unmodified, including LBL1 label table rebuild) and text editing, RSTB read/write round-trip.
- Map editor: all 80 tiles read; added chest (DropActor pointing to a weapon), weapon, and item spawn points to tile A-1 and saved/re-read: `Objs` count/HashId ordering/parameters/coordinates consistent; delete and restore-original work; GUI interactions (select, form apply, delete, restore) pass offscreen tests.
- Weapons: loads 193 weapons/shields with Chinese/English names; attack/durability/unlimited-durability edits write back and re-read correctly; restore-original works; "Clone as new weapon" creates a new actor pack, registers a new entry in sorted Actors/Hashes, and adds Name/Desc labels to the USen/CNzh ActorType MSBT (label hash slots verified); "Delete Custom Weapon" cleans up the overlay correctly; GUI interactions pass offscreen tests. 3D preview: real weapon models (e.g. Traveler's Sword 466 vertices/356 triangles, Bow 1479/1220) parse and render; OBJ export works; Armor_012.sbfres with 4 FMDLs totalling 12258 vertices/15862 triangles parses correctly (Stealth Mask renders only its matching part).
- Armor: loads 413 pieces with Chinese/English names; defense/effect type/level edits re-read correctly; restore-original works; 3D appearance preview and screenshot checks pass.
- Enemies: loads 195 enemy types with Chinese/English names; life/attack/speed edits re-read correctly; restore-original works.
- Quest editor: reads 170 quests (QuestProduct) and Chinese/English QuestMsg texts; edits Location and the steps table (add step) and re-reads correctly; new quest (definition + new CN/EN QuestMsg msbt) succeeds; read-only event flow summaries (evfl parsing of .bfevfl, incl. entry points/event statistics) work.
- Map editor: Hyrule base map mapping (the A-1 tile frame sits on the northwest snowfield; dots line up with the base map); all-world mode loads 13374 spawn points (80 tiles, ~1.1 s); clicking a point in another tile switches to and selects it; items/weapons/chests/enemies show localized names (`Item_Plant_O`→速速紫罗兰/Silent Princess, `Item_Mushroom_B`→冰冷蘑菇/Chillshroom, `Enemy_Golem_Little_Ice`→冰岩人/Frost Talus, `TBox`→宝箱/Treasure Chest).
- IPS/IPS32 patch logic; project save/load (incl. extra metadata).
- Generated NSP verified with `hactool`: PFS0 structure, NCA header decryption, key area decryption, ExeFS extraction (`main`, `main.npdm`), RomFS files extracted one by one, IVFC levels 1–5 hash validation pass, CNMT/Title ID correct (both base and Patch modes verified).
- Note: actual installation/running of the unsigned NSP on hardware/emulators has not been verified on this machine (requires a real console environment and your keys/firmware); the in-game behavior of added map spawn points and added custom weapons is unverified (experimental); the full GUI flow passes offscreen interaction tests and visible-window screenshot checks.
- Latest added tests: HD base map (4800×4000) loading and smaller markers; click-to-add on map (tile_at coordinate→tile mapping A-1/C-1 correct, Y auto-taken from nearest object height 493.3/478.2, cross-tile click auto-switches and selects); region batch editing (A-1 region 60 points translated by Δ(100,5,-50) and written back, chest DropActor batch-changed to `Item_Ore_J`, re-read consistent); enemy library 3D preview (`Enemy_Bokoblin` → `Bokoblin_Red` part of `Model/Enemy_Bokoblin.sbfres`, 4984 vertices/5137 triangles); 3D editor built-in 9 base models all generate and render; OBJ export/re-import 5 parts/116 vertices/176 triangles consistent; part transform/rotate/scale/add primitive/duplicate/delete; color table and palette; the sbfres template-transplant writer generated new sbfres from weapon (Sword/Bow), armor (Armor_012, 17 shapes), and enemy (Bokoblin/Lynel) templates that all pass the built-in BFRES parser: shapes 1, vertices/triangles/bounds consistent with the input mesh (±fp16 precision).
- Face-level mesh editing: subdivide 2 faces → vertices 8→10, faces 12→16; extrude 1 face → +3 vertices, faces -1+7; delete faces; recomputed normals finite; UI face picking (screen-space triangle barycentric/depth test) hits the expected face; UI subdivide (vertices 86→87, faces 152→154), extrude (vertices 87→90, faces 154→160), face texture overlay rendered in preview; edited geometry exported via the sbfres writer and re-parsed (90 vertices/160 triangles) consistent.
- Advanced quest editing: prerequisite quest dropdown auto-fills `FindDungeon_Finish` and writes back QuestDependencyFlag/Type; StepDependencyFlags table row added and applied (re-read 2 entries); quest events (give_item Weapon_Sword_001 + set_flag) generate `Event/ModTask_FirstTower.sbeventpack` and pass evfl readback (4 events, entry ModEvent); ticking "Also write to same-name event pack" adds entry point `ModEvent_GanonQuest` to `Event/GanonQuest.sbeventpack` with successful readback; new quest with advanced parameters (Chinese/English completion text, prerequisite flag, StepDependencyFlags) written and read back correctly.

---

*Disclaimer: this tool is only for editing a copy of the game that you legally own. Do not distribute game files or generated NSPs.*

