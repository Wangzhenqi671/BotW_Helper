"""Tiny runtime i18n for the GUI.

Chinese is the source language (keys). English translations live in i18n_en.EN plus dynamic
f-string template rules below. apply_tree() walks widgets and (re)applies translations while
remembering original Chinese texts so switching languages can be done live.
"""
from __future__ import annotations

import re
import weakref

from .i18n_en import EN

_CURRENT = "zh"
_ORIG: "weakref.WeakKeyDictionary" = weakref.WeakKeyDictionary()
_PH = re.compile(r"\{[^{}]*\}")


def get_lang() -> str:
    return _CURRENT


def set_lang(lang: str):
    global _CURRENT
    _CURRENT = lang if lang in ("zh", "en") else "zh"


# (Chinese f-string template with {expr} placeholders, English template with {} in same order)
FSTR = [
    ("错误: {e}", "Error: {}"),
    ("压缩 {arc}", "Compress {}"),
    ("失败: {msg}", "Failed: {}"),
    ("读取失败: {e}", "Read failed: {}"),
    ("输出: {out}", "Output: {}"),
    ("\n读取失败: {e}", "\nRead failed: {}"),
    ("工程已保存到 {d}", "Project saved to {}"),
    ("工程已保存到:\n{d}", "Project saved to:\n{}"),
    ("已导出到 {path}", "Exported to {}"),
    ("未知字段: {key}", "Unknown field: {}"),
    ("模型解析失败: {e}", "Model parse failed: {}"),
    ("模板解析失败: {e}", "Template parse failed: {}"),
    ("读取目录失败: {e}", "Read directory failed: {}"),
    ("事件流回读失败: {e}", "Event flow readback failed: {}"),
    ("已导出到:\n{path}", "Exported to:\n{}"),
    ("文件头解析失败: {e}", "Header parse failed: {}"),
    ("模型解析失败: {ex}", "Model parse failed: {}"),
    ("读取事件包失败: {e}", "Read event pack failed: {}"),
    ("读取敌人库失败: {e}", "Load enemy library failed: {}"),
    ("读取服装库失败: {e}", "Load armor library failed: {}"),
    ("读取武器库失败: {e}", "Load weapon library failed: {}"),
    ("文件信息 - {name}", "File Info - {}"),
    ("无法读取密钥文件: {e}", "Cannot read keys file: {}"),
    ("未知事件类型: {key}", "Unknown event type: {}"),
    ("标签不存在: {name}", "Label not found: {}"),
    ("evfl 库不可用: {e}", "evfl library unavailable: {}"),
    ("不是有效的工程目录: {e}", "Not a valid project folder: {}"),
    ("参数对象不存在: {obj}", "Parameter object not found: {}"),
    ("属性 {nm} 超出模板步长", "Attribute {} exceeds template stride"),
    ("文件读取不完整: {src}", "Incomplete file read: {}"),
    ("未知内置模型: {kind}", "Unknown built-in model: {}"),
    ("Yaz0 解压失败: {ex}", "Yaz0 decompress failed: {}"),
    ("ZIP 已生成: {path}", "ZIP generated: {}"),
    ("{rel} 已存在，是否覆盖？", "{} already exists. Overwrite?"),
    ("已删除 {cnt} 个所选面。", "Deleted {} selected faces."),
    ("已放置 {dlg.actor}", "Placed {}"),
    ("目录: {e['name']}", "Dir: {}"),
    ("选择颜色 - {p.name}", "Choose Color - {}"),
    ("AAMP 编辑 - {name}", "AAMP Edit - {}"),
    ("BYML 编辑 - {name}", "BYML Edit - {}"),
    ("共 {total} 把武器/盾牌", "Total: {} weapons/shields"),
    ("容器中不存在: {member}", "Not found in container: {}"),
    ("无法解析 OBJ 文件:\n{e}", "Cannot parse OBJ file:\n{}"),
    ("读取 ExeFS 失败: {e}", "Read ExeFS failed: {}"),
    ("任务 ID 已存在: {name}", "Quest ID already exists: {}"),
    ("文本无法解析，请检查格式：\n{e}", "Cannot parse text. Check the format:\n{}"),
    ("NSP 已生成: {out_nsp}", "NSP generated: {}"),
    ("{member} 已存在，是否覆盖？", "{} already exists. Overwrite?"),
    ("参数不存在: {obj}.{key}", "Parameter not found: {}.{}"),
    ("查询 {key} -> {size}", "Query {} -> {}"),
    ("版本 {ver} · {exefs}", "Version {} · {}"),
    ("OBJ 面引用了不存在的顶点 {vi}", "OBJ face references missing vertex {}"),
    ("{label}  (索引 {idx})", "{}  (index {})"),
    ("文件读取不完整: {f.source}", "Incomplete file read: {}"),
    ("无法解析该 BFRES 文件:\n{e}", "Cannot parse this BFRES file:\n{}"),
    ("警告: 写入 RSTB 失败: {e}", "Warning: writing RSTB failed: {}"),
    ("警告: 更新 RSTB 失败: {e}", "Warning: updating RSTB failed: {}"),
    ("选择用于替换 {name} 的本地文件", "Select local file to replace {}"),
    ("（原版 {size:f','} 字节）", " (original {} bytes)"),
    ("   事件 ({len(evs)}): ", "   Events ({}): "),
    ("无效的 keygen: {keygen}", "Invalid keygen: {}"),
    ("无法解析该 BFRES 文件:\n{ex}", "Cannot parse this BFRES file:\n{}"),
    ("移除对 {path} 的修改，恢复原版？", "Remove changes to {}. Restore original?"),
    ("路径中包含非容器文件: {member}", "Path contains non-container file: {}"),
    ("\n显示部件: {a.main_model}", "\nShowing part: {}"),
    ("   入口点 ({len(eps)}): ", "   Entry points ({}): "),
    ("ExeFS 目录已设置为:\n{exefs}", "ExeFS directory set to:\n{}"),
    ("{lang}: 缺少 {boot_rel}", "{}: missing {}"),
    ("■ 颜色 rgb({r},{g},{b})", "■ Color rgb({},{},{})"),
    ("已完成：{name_zh or name}", "Completed: {}"),
    ("当前瓦片 {self.tile_name}", "current tile {}"),
    ("无法解析该模板 BFRES 文件:\n{e}", "Cannot parse this template BFRES file:\n{}"),
    ("移除对 {rel} 的修改，恢复原版文件？", "Remove changes to {}. Restore original file?"),
    ("读取地图瓦片 {name} 失败: {e}", "Reading map tile {} failed: {}"),
    ("LayeredFS 导出完成: {base}", "LayeredFS export complete: {}"),
    ("{lang}: 未找到 Message 归档", "{}: Message archive not found"),
    ("已保存 {self._cur} 的属性修改。", "Saved {} property changes."),
    ("已替换 {self._model_rel}。", "Replaced {}."),
    ("移除对 {name} 的修改，恢复原版文件？", "Remove changes to {}. Restore original file?"),
    ("MSBT 文本编辑 - {file_name}", "MSBT Text Edit - {}"),
    ("ExeFS 目录不存在: {exefs_dir}", "ExeFS directory does not exist: {}"),
    ("RomFS 目录不存在: {romfs_dir}", "RomFS directory does not exist: {}"),
    ("复制为新武器 - 原型 {base_actor}", "Clone Weapon - Template {}"),
    ("读取瓦片 {tile_name} 失败: {e}", "Reading tile {} failed: {}"),
    ("选择用于替换 {e['name']} 的本地文件", "Select local file to replace {}"),
    ("（宝箱内容: {dlg.drop_actor}）", " (chest contents: {})"),
    ("\n显示部件: {self._main_model}", "\nShowing part: {}"),
    ("{boot_rel} 中没有 Message 归档", "{} contains no Message archive"),
    ("{size} 字节 (0x{size:f'X'})", "{} bytes (0x{})"),
    ("共 {len(self._quests)} 个任务", "Total: {} quests"),
    ("移除对 {self._cur} 的修改，恢复原版？", "Remove changes to {}. Restore original?"),
    ("移除对容器 {top} 的全部修改，恢复原版容器？", "Remove all changes to container {}. Restore original container?"),
    ("{lang}: 找不到可用的 QuestMsg 模板", "{}: no usable QuestMsg template found"),
    ("敌人参数 AAMP 文本 - {self._cur}", "Enemy AAMP Text - {}"),
    ("服装参数 AAMP 文本 - {self._cur}", "Armor AAMP Text - {}"),
    ("未找到模型文件:\n{self._model_rel}", "Model file not found:\n{}"),
    ("武器参数 AAMP 文本 - {self._cur}", "Weapon AAMP Text - {}"),
    ("武器：{disp}。会在地图上生成一把可拾取的武器。", "Weapon: {}. Places a collectible weapon on the map."),
    ("{self.tag}: 计算 IVFC 哈希层级...", "{}: computing IVFC hash levels..."),
    ("已选面: {len(self._sel_faces)}", "Faces selected: {}"),
    ("版本 {ver} · {proj.romfs_dir}", "Version {} · {}"),
    ("移除对 {self._cur} 的属性修改，恢复原版？", "Remove property changes of {}. Restore original?"),
    ("ID: {a.actor}　·　部位: {a.slot}", "ID: {}  ·  Slot: {}"),
    ("密钥文件缺少 titlekek_{idx:f'02x'}", "Keys file missing titlekek_{}"),
    ("已保存 {self._cur} 的属性修改到工程覆盖层。", "Saved {} property changes to project overlay."),
    ("ID: {e.actor}　·　种族: {e.group}", "ID: {}  ·  Race: {}"),
    ("{existing_rel} 中没有 .bfevfl 文件", "{} contains no .bfevfl file"),
    ("共 {len(self.lib.enemies)} 种敌人", "Total: {} enemies"),
    (" (新增入口点 ModEvent_{quest_name})", " (new entry point ModEvent_{})"),
    ("{lang}: 未找到 {base_actor} 的名称文本", "{}: name text for {} not found"),
    ("共 {len(self.lib.armors)} 件服装部件", "Total: {} armor pieces"),
    ("写入 NCA 段 {idx} ({total} 字节)...", "Writing NCA section {} ({} bytes)..."),
    ("已新增/覆盖文件（{len(data):f','} 字节）。", "File added/overwritten ({} bytes)."),
    ("设置 {key} = {self.spin.value()}", "Set {} = {}"),
    ("写入 romfs/{rel} ({len(data)} 字节)", "Writing romfs/{} ({} bytes)"),
    ("写入 exefs/{name} ({len(data)} 字节)", "Writing exefs/{} ({} bytes)"),
    ("从地图瓦片 {self.tile_name} 删除 {name}？", "Delete {} from map tile {}?"),
    ("无法解析该 BFRES 文件（不是有效模型或版本不支持）:\n{e}", "Cannot parse this BFRES file (invalid model or unsupported version):\n{}"),
    ("ResourceSizeTable: 已更新 {updated} 项", "ResourceSizeTable: updated {} entries"),
    ("写入同名事件包失败: {type(e).__name__}: {e}", "Write same-name event pack failed: {}: {}"),
    ("当前瓦片: {name}  ·  对象 {total} 个{mod}", "Current tile: {}  ·  {} objects{}"),
    (".bss    : {nso['bss_size']:f','} 字节", ".bss    : {} bytes"),
    ("BFRES 解析失败: {type(e).__name__}: {e}", "BFRES parse failed: {}: {}"),
    ("文件: {name}  ({nso['size']:f','} 字节)", "File: {}  ({} bytes)"),
    ("移除对地图瓦片 {self.tile_name} 的全部修改，恢复原版？", "Remove all changes to map tile {}. Restore original?"),
    ("... (仅显示前 {limit} 字节，共 {len(data)} 字节)", "... (showing first {} bytes of {})"),
    ("已沿面法线拉伸 {cnt} 个所选面（距离 {dist}），生成顶面与侧面。", "Extruded {} selected faces (distance {}) along normals, generating top faces and sides."),
    ("ID: {w.actor}　·　类别: {w.category}{extra}", "ID: {}  ·  Category: {}{}"),
    ("未找到同名事件包 {existing_rel}，已仅写入 ModTask 事件包", "No same-name event pack {}; wrote ModTask pack only"),
    ("{self.tag}: 已构建 PFS0 ({self.pfs0_size} 字节)", "{}: PFS0 built ({} bytes)"),
    ("{lang} 中没有该任务的消息文件 QuestMsg/QL_{name}.msbt。", "{} has no QuestMsg/QL_{}.msbt for this quest."),
    ("── {f.name}: 解析失败 ({type(e).__name__}: {e})", "── {}: parse failed ({}: {})"),
    ("从容器中删除成员 {member}？\n（只影响工程覆盖数据，不会改动原始 RomFS）", "Delete member {} from container?\n(only affects project overlay; original RomFS untouched)"),
    ("步骤 {idx + 1}/{n}：{name}  {int(frac * 100)}%", "Step {}/{}: {}  {}%"),
    ("密钥文件缺少 key_area_key_application_{idx:f'02x'}", "Keys file missing key_area_key_application_{}"),
    ("用此模型替换 {self._model_rel}？\n（写入工程覆盖层，导出/打包时生效）", "Replace {} with this model?\n(written to overlay; applied on export/pack)"),
    (" 于 X {x:f'.1f'} / Y {y:f'.1f'} / Z {z:f'.1f'}。", " at X {} / Y {} / Z {}."),
    ("Control NCA 完成: {ctrl_id}.nca ({ctrl_size} 字节)", "Control NCA complete: {}.nca ({} bytes)"),
    ("Program NCA 完成: {prog_id}.nca ({prog_size} 字节)", "Program NCA complete: {}.nca ({} bytes)"),
    ("{base.name_zh or base.name_en or base_actor}·改", "{}·Custom"),
    ("在 {scope} 的当前可见类别中，区域内共找到 <b>{count}</b> 个生成点。", "In {} (visible categories) found <b>{}</b> spawn points in the region."),
    ("已为 {cnt} 个所选面覆盖贴图（预览显示）；OBJ/sbfres 导出不写入此预览贴图。", "Overlaid texture on {} selected faces (preview); preview textures are not written to OBJ/sbfres."),
    ("ID: {name}\n中文描述: {dzh[:80]}\nEnglish: {den[:90]}", "ID: {}\nDescription (ZH): {}\nEnglish: {}"),
    ("宝箱：{disp}。下方选择宝箱内容物（DropActor，即开启/破坏后获得的物品或武器）。", "Chest: {}. Choose contents below (DropActor = item/weapon obtained)."),
    ("已写入修改（{len(data):f','} 字节）。可在“修改清单”查看，导出或打包时生效。", "Changes written ({} bytes). See Changes / Project; effective on export or packing."),
    ("Meta NCA 完成: {meta_id}.cnmt.nca ({meta_size} 字节)", "Meta NCA complete: {}.cnmt.nca ({} bytes)"),
    ("RomFS 条目 {len(entries)} 个，ExeFS 条目 {len(items)} 个", "{} RomFS entries, {} ExeFS entries"),
    ("完成：{len(res['files'])} 个文件，输出目录 {res['base_dir']}", "Done: {} files, output folder {}"),
    ("（工程覆盖层已覆盖，{len(proj.romfs_overlay[rel]):f','} 字节）", " (overridden in overlay, {} bytes)"),
    ("步骤 1/{len(NB.STAGE_NAMES)}：{NB.STAGE_NAMES[0]}  0%", "Step 1/{}: {}  0%"),
    ("AAMP 参数（type={io_obj.type}）。以 YAML 形式编辑，修改后点击“应用并保存”。", "AAMP parameters (type={}). Edit as YAML, then click Apply & Save."),
    ("已在 {len(groups)} 个部件上为 {added} 个所选面添加中心网格点并各拆分为 3 个面。", "Added center grid points on {} part(s) for {} selected faces, each split into 3 faces."),
    ("已对 {name} 应用补丁：{len(data):f','} → {len(out):f','} 字节。", "Patched {}: {} → {} bytes."),
    ("当前瓦片: {self.tile_name}  ·  对象 {len(self.tile.objs)} 个", "Current tile: {}  ·  {} objects"),
    ("{M.CATEGORY_LABELS.get(cat, '')}：{disp}。生成后可在右侧编辑坐标与参数。", "{}: {}. Edit coordinates and parameters on the right after placing."),
    ("已保存任务 {q.get('Name', '')} 的修改到工程覆盖层（Pack/TitleBG.pack）。", "Saved quest {} to project overlay (Pack/TitleBG.pack)."),
    ("已用 {os.path.basename(path)} 覆盖 {rel}（写入工程覆盖层，导出/打包时生效）。", "Overrode {} with {} (project overlay; applied on export/pack)."),
    ("修改 {len(proj.romfs_overlay) + len(proj.exefs_overlay)} 项", "{} modified"),
    ("无法读取任务数据（Pack/TitleBG.pack → {QS.QUESTPACK_MEMBER}）:\n{e}", "Cannot read quest data (Pack/TitleBG.pack → {}):\n{}"),
    ("用此模型替换 {self._model_rel}？\n（写入工程覆盖层，导出/打包时生效；仅当该模型文件专属此武器时安全）", "Replace {} with this model?\n(overlay; applied on export/pack; safe only if this model belongs to this weapon alone)"),
    ("当前瓦片: {self.tile_name}  ·  对象 {len(self.tile.objs)} 个  ·  已修改", "Current tile: {}  ·  {} objects  ·  Modified"),
    ("已打开工程: {proj.name}\nRomFS: {proj.romfs_dir}\nExeFS: {proj.exefs_dir}", "Opened project: {}\nRomFS: {}\nExeFS: {}"),
    ("模块名: {nso['module_name']}    Module ID: {nso['module_id'][:32]}...", "Module name: {}    Module ID: {}..."),
    ("删除自定义武器 {self._cur}？\n（会移除它的 actor 包并更新 ActorInfo；已添加的名称文本会保留但不再被引用）", "Delete custom weapon {}?\n(removes its actor pack and updates ActorInfo; added name texts remain unused)"),
    ("用此模型替换 {self._model_rel}？\n注意：服装模型文件可能由同一套的多个部件（头/上/下身）共用，替换会影响整套外观。", "Replace {} with this model?\nNote: armor model files may be shared by head/upper/lower pieces; replacing affects the whole set."),
    ("\n已读取 {rel}: {len(raw):f','} 字节（解压后 {len(inner):f','}），魔数 {inner[:4]}", "\nRead {}: {} bytes (decompressed {}), magic {}"),
    ("当前模板: {os.path.basename(self._template_path)}\n对应贴图文件: {rel} {status}", "Current template: {}\nTexture file: {} {}"),
    ("   类型统计: Action={acts}, Fork={forks}, Join={joins}, Switch={switches}", "   Type stats: Action={}, Fork={}, Join={}, Switch={}"),
    ("YAML 文本编辑（BYML 版本 {ver}，{'大端' if be else '小端'}）。修改后点击“应用并保存”，写回时自动转回二进制。", "YAML text edit (BYML version {}, {}). Click Apply & Save; converted back to binary automatically."),
    ("{self._model_rel} · {model.vertex_count} 顶点 / {model.triangle_count} 三角形", "{} · {} vertices / {} triangles"),
    ("密钥文件不支持 keygen {keygen}（缺少 key_area_key_application_{keygen - 1:f'02x'}）", "Keys file does not support keygen {} (missing key_area_key_application_{})"),
    ("RomFS 镜像完成: {total_files} 个文件, 逻辑大小 {logical_size / 1024 ** 3:f'.2f'} GiB", "RomFS image complete: {} files, logical size {} GiB"),
    ("NSP 打包完成: {res['nsp_path']} ({res['nsp_size'] / (1024 * 1024):f'.2f'} MiB)", "NSP pack complete: {} ({} MiB)"),
    ("OK：header_key 可用，可用 keygen: {', '.join(map(str, avail)) if avail else '无'}", "OK: header_key available; keygens: {}"),
    ("<b>区域批量编辑</b>　范围: X [{x0:f'.0f'}, {x1:f'.0f'}]　Z [{z0:f'.0f'}, {z1:f'.0f'}]", "<b>Region Batch Edit</b>  Range: X [{}, {}]  Z [{}, {}]"),
    ("\n类别: {M.CATEGORY_LABELS.get(cat, cat)}\nX {x:f'.1f'}  Y {y:f'.1f'}  Z {z:f'.1f'}\n左键选择", "\nCategory: {}\nX {}  Y {}  Z {}\nLeft-click to select"),
    ("已在 {tile_name} 的 X {x:f'.1f'} / Y {y:f'.1f'}（自动取最近物体高度）/ Z {z:f'.1f'} 放置 {dlg.actor}", "Placed at {} X {} / Y {} (auto nearest object height) / Z {}: {}"),
    ("新武器 ID 必须以 {weapon_token(base_actor)}_ 类别前缀开头（如 Weapon_{weapon_token(base_actor)}_9xx）", "New weapon ID must start with {}_ category prefix (e.g. Weapon_{}_9xx)"),
    ("{res.get('desc', '操作完成')}：影响 {changed} 个生成点（涉及 {len({id(t) for t, _ in targets})} 个瓦片）。", "{}: affected {} spawn points ({} tiles)."),
    ("回读校验: 事件 {len(f2.flowchart.events)} 个，入口点 {[e.name for e in f2.flowchart.entry_points]}", "Readback verified: {} events, entry points {}"),
    ("\n类别: {M.CATEGORY_LABELS.get(cat, cat)}\nX {x:f'.1f'}  Y {y:f'.1f'}  Z {z:f'.1f'}\n左键选择（切换瓦片）", "\nCategory: {}\nX {}  Y {}  Z {}\nLeft-click to select (switch tile)"),
    ("{name}\n大小: {len(data):f','} 字节\n（非 NSO0 模块，例如 main.npdm 为 NPDM 元数据）\n前 32 字节: {data[:32].hex(' ')}", "{}\nSize: {} bytes\n(not an NSO0 module; e.g. main.npdm is NPDM metadata)\nFirst 32 bytes: {}"),
    ("已导入 OBJ: {os.path.basename(path)}\n部件: {len(m.parts)}　顶点: {m.vertex_count}　三角形: {m.triangle_count}", "Imported OBJ: {}\nParts: {}  Vertices: {}  Triangles: {}"),
    ("<b>以 {base_actor}</b> 为模板新增一把自定义武器。<br>新武器会复制原武器的模型/图标/攻击动作，使用新的 ID、名称与属性（实验性功能：未在内置测试环境验证实际游戏内显示）。", "<b>Template: {}</b> -> new custom weapon.<br>Copies the model/icon/attack actions with a new ID, names and stats (experimental: in-game display not verified)."),
    ("已创建新武器 {new_id}（{zh or en}）。\n可在武器列表中找到（类别同原型），也可用“在地图上生成此武器...”放到地图上。\n\n提示：该功能为实验性，实际游戏内效果未在真机/模拟器验证。", "Created new weapon {} ({}).\nFind it in the Weapons list (same category) or place it via \"Place This Weapon on Map...\".\n\nNote: experimental; in-game behavior not verified."),
    ("开始打包：模式={mode}, TitleID={title_id:f'016x'}, 版本={NB.format_version(version)} (0x{version:f'X'}), keygen={keygen}", "Packing: mode={}, TitleID={}, version={} (0x{}), keygen={}"),
    ("RomFS: {proj.romfs_dir}  ·  版本 {ver}  ·  RomFS 修改 {len(proj.romfs_overlay)}  ·  ExeFS 修改 {len(proj.exefs_overlay)}", "RomFS: {}  ·  Version {}  ·  RomFS changes {}  ·  ExeFS changes {}"),
    ("类型: {info.get('label', '?')}　·　存储大小: {len(raw):f','} 字节　·　解压后: {len(inner):f','} 字节　·　Yaz0: {'是' if was_yaz0 else '否'}", "Type: {}  ·  Stored: {} bytes  ·  Decompressed: {} bytes  ·  Yaz0: {}"),
    ("共 {len(proj.romfs_overlay)} 个 RomFS 修改，{len(proj.exefs_overlay)} 个 ExeFS 修改。RomFS: {proj.romfs_dir}  ·  ExeFS: {proj.exefs_dir}", "{} RomFS changes, {} ExeFS changes. RomFS: {}  ·  ExeFS: {}"),
    ("贴图文件: {rel}\n{self.lbl_tex.text()}{extra}\n\n说明：BotW 的贴图文件为 BFRES/内嵌 BNTX 压缩纹理，本工具暂不解码显示；可在“覆盖 .Tex.sbfres 贴图文件...”中整文件替换（写入工程覆盖层）。", "Texture file: {}\n{}{}\n\nNote: BotW textures are BFRES with embedded BNTX; preview unsupported. Replace whole files via \"Override .Tex.sbfres Texture...\" (project overlay)."),
    ("共 {len(self.table.crc32_map) + len(self.table.name_map)} 条记录（CRC32 表 {len(self.table.crc32_map)} + 名称表 {len(self.table.name_map)}）", "{} entries (CRC32 table {} + name table {})"),
    ("<b>MSBT 文本编辑</b>　<span style='color:#A8A8A8'>{file_name} · {len(self._pairs)} 个标签 · 编码 {'UTF-16' if msbt.encoding == 1 else 'UTF-8'}</span>", "<b>MSBT Text Editor</b>  <span style='color:#A8A8A8'>{} · {} labels · encoding {}</span>"),
    (".data   : file 0x{nso['data_file_offset']:f'X'} (压缩后 {nso['data_file_size']:f','})  mem 0x{nso['data_memory_offset']:f'X'} (大小 {nso['data_size']:f','})", ".data   : file 0x{} (compressed {})  mem 0x{} (size {})"),
    (".text   : file 0x{nso['text_file_offset']:f'X'} (压缩后 {nso['text_file_size']:f','})  mem 0x{nso['text_memory_offset']:f'X'} (大小 {nso['text_size']:f','})", ".text   : file 0x{} (compressed {})  mem 0x{} (size {})"),
    (".rodata : file 0x{nso['rodata_file_offset']:f'X'} (压缩后 {nso['rodata_file_size']:f','})  mem 0x{nso['rodata_memory_offset']:f'X'} (大小 {nso['rodata_size']:f','})", ".rodata : file 0x{} (compressed {})  mem 0x{} (size {})"),
    ("版本: {nso['version']}    Flags: 0x{nso['flags']:f'08X'}  (text压缩={nso['text_compressed']}, rodata压缩={nso['rodata_compressed']}, data压缩={nso['data_compressed']})", "Version: {}    Flags: 0x{}  (text compressed={}, rodata compressed={}, data compressed={})"),
    ("已创建新任务 {v['name']}（Type={v['qtype']}）。\n已写入任务定义与中英文任务文本。\n\n提示：游戏内任务触发取决于事件流程(EventFlow)/触发条件；本工具只补充定义与默认步骤标志（{v['name']}_Activated / {v['name']}_Finish），未验证游戏内触发。", "Created quest {} (Type={}).\nDefinition and CN/EN texts written.\n\nNote: in-game triggering depends on EventFlow/triggers; only definitions and default step flags ({}_Activated / {}_Finish) were added; not verified."),
    ("模型: {self.model.name}\n部件: {len(self.model.parts)}　顶点: {len(V)}　三角形: {len(F)}\n尺寸: {bmax[0] - bmin[0]:f'.2f'} × {bmax[1] - bmin[1]:f'.2f'} × {bmax[2] - bmin[2]:f'.2f'} m", "Model: {}\nParts: {}  Vertices: {}  Triangles: {}\nSize: {} × {} × {} m"),
    ("NSP 已生成:\n{res['nsp_path']}\n\n大小 {res['nsp_size'] / (1024 * 1024):f'.2f'} MiB\nTitle ID: {res['title_id']:f'016x'}\n版本: {NB.format_version(res['version'])}\n\n注意：未签名 NSP 需要 Atmosphere + 对应固件的 sigpatches 才能安装运行。", "NSP generated:\n{}\n\nSize {} MiB\nTitle ID: {}\nVersion: {}\n\nNote: unsigned NSP requires Atmosphere + matching firmware sigpatches."),
    ("已生成: {out_path}\n\n尺寸: {len(out):f','} 字节\n几何: {len(V)} 顶点 / {len(F)} 三角形（全模型合并为单个形状）\n模板: {os.path.basename(tpl)}\n说明：模板的材质/骨骼/贴图引用保留，几何重写入新内存池并修补指针与计数；已通过内置 BFRES 解析器校验。游戏内实际加载效果未在真机验证，请先备份原文件。\n可在「武器库 / 服装库 / 敌人库」中用“导入模型 (.sbfres)…”替换对应模型。", "Generated: {}\n\nSize: {} bytes\nGeometry: {} vertices / {} triangles (merged into one shape)\nTemplate: {}\nNote: template materials/skeleton/textures kept; geometry rewritten into a new memory pool with patched pointers/counts; validated by built-in BFRES parser. In-game loading not verified; back up originals.\nUse \"Import Model (.sbfres)...\" in Weapons / Armor / Enemies to replace the target model."),
]


def _build_fstr_rules():
    rules = []
    for zh, en in FSTR:
        parts = _PH.split(zh)
        n = len(parts) - 1
        if n == 0:
            continue
        pattern = "^" + "(.*?)".join(re.escape(p) for p in parts) + "$"
        rules.append((re.compile(pattern, re.S), n, en))
    return rules


_FSTR_RULES = _build_fstr_rules()
# fragment dictionary sorted by length (for fallback on concatenated dynamic text)
_FRAG = sorted(
    [(k, v) for k, v in EN.items() if len(k) >= 2 and any("\u4e00" <= ch <= "\u9fff" for ch in k) and k.strip() not in v],
    key=lambda kv: -len(kv[0]),
)


_CJK = re.compile(r"[\u4e00-\u9fff]")


def translate_text(s: str) -> str:
    if _CURRENT != "en" or not isinstance(s, str) or not s:
        return s
    if s in EN:
        return EN[s]
    if not _CJK.search(s):
        return s
    for rx, n, en in _FSTR_RULES:
        m = rx.match(s)
        if m:
            try:
                args = []
                for i in range(n):
                    a = m.group(i + 1)
                    args.append(EN.get(a, a))
                return en.format(*args)
            except Exception:
                return s
    out = s
    for k, v in _FRAG:
        if k in out:
            out = out.replace(k, v)
    return out


def _set_prop(obj, key, getter, setter):
    try:
        cur = getter()
    except Exception:
        return
    if not isinstance(cur, str):
        return
    d = _ORIG.get(obj)
    if d is None:
        d = {}
        _ORIG[obj] = d
    if key in d:
        orig, last = d[key]
        if cur != last:
            orig = cur
            last = cur
    else:
        orig = cur
        last = cur
    new = translate_text(orig) if _CURRENT == "en" else orig
    if new != cur:
        try:
            setter(new)
        except Exception:
            pass
    d[key] = (orig, new)


def _item_prop(item, getter, setter):
    try:
        cur = getter()
    except Exception:
        return
    if not isinstance(cur, str):
        return
    try:
        orig = item.data(0x0100_0F01)
        last = item.data(0x0100_0F02)
    except Exception:
        return
    if orig is None or cur != last:
        orig = cur
        last = cur
    new = translate_text(orig) if _CURRENT == "en" else orig
    if new != cur:
        try:
            setter(new)
        except Exception:
            pass
    try:
        item.setData(0x0100_0F01, orig)
        item.setData(0x0100_0F02, new)
    except Exception:
        pass


def apply_tree(root):
    """Translate (or restore) all texts in the widget tree rooted at root."""
    if root is None:
        return
    try:
        from PySide6.QtWidgets import (
            QWidget, QLabel, QAbstractButton, QGroupBox, QLineEdit, QComboBox, QTabWidget,
            QTableWidget, QTreeWidget, QListWidget, QDialog, QMainWindow, QWidget as _QW,
        )
    except Exception:
        return
    widgets = [root]
    if isinstance(root, QWidget):
        try:
            widgets += root.findChildren(QWidget)
        except Exception:
            pass
    for w in widgets:
        try:
            # TileButton (custom): translate _title/_subtitle via set_text
            if hasattr(w, "_title") and hasattr(w, "_subtitle") and hasattr(w, "set_text"):
                st = {}

                def _get_t():
                    return w._title

                def _set_t(v):
                    st["t"] = v
                    w.set_text(v, st.get("s", w._subtitle))

                def _get_s():
                    return w._subtitle

                def _set_s(v):
                    st["s"] = v
                    w.set_text(st.get("t", w._title), v)

                _set_prop(w, "tile_title", _get_t, _set_t)
                _set_prop(w, "tile_sub", _get_s, _set_s)
                continue
            if isinstance(w, (QLabel, QAbstractButton)):
                _set_prop(w, "text", w.text, w.setText)
            if isinstance(w, QGroupBox):
                _set_prop(w, "title", w.title, w.setTitle)
            if isinstance(w, QLineEdit):
                _set_prop(w, "placeholder", w.placeholderText, w.setPlaceholderText)
            if isinstance(w, (QDialog, QMainWindow)):
                _set_prop(w, "wintitle", w.windowTitle, w.setWindowTitle)
            if isinstance(w, QComboBox):
                try:
                    w.blockSignals(True)
                except Exception:
                    pass
                for i in range(w.count()):
                    _set_prop(w, f"item{i}", lambda i=i: w.itemText(i), lambda v, i=i: w.setItemText(i, v))
                try:
                    w.blockSignals(False)
                except Exception:
                    pass
                if w.isEditable() and w.lineEdit() is not None:
                    _set_prop(w, "edittext", w.lineEdit().text, w.lineEdit().setText)
            if isinstance(w, QTabWidget):
                for i in range(w.count()):
                    _set_prop(w, f"tab{i}", lambda i=i: w.tabText(i), lambda v, i=i: w.setTabText(i, v))
            if isinstance(w, QTableWidget):
                for c in range(w.columnCount()):
                    it = w.horizontalHeaderItem(c)
                    if it is not None:
                        _item_prop(it, it.text, it.setText)
                for r in range(w.rowCount()):
                    for c in range(w.columnCount()):
                        it = w.item(r, c)
                        if it is not None:
                            _item_prop(it, it.text, it.setText)
            if isinstance(w, QTreeWidget):
                try:
                    for c in range(w.columnCount()):
                        hi = w.headerItem()
                        if hi is not None:
                            _item_prop(hi, lambda c=c: hi.text(c), lambda v, c=c: hi.setText(c, v))
                except Exception:
                    pass

                def walk_items(node):
                    for i in range(node.childCount()):
                        ch = node.child(i)
                        for c in range(ch.columnCount()):
                            _item_prop(ch, lambda ch=ch, c=c: ch.text(c), lambda v, ch=ch, c=c: ch.setText(c, v))
                        walk_items(ch)

                walk_items(w.invisibleRootItem())
            if isinstance(w, QListWidget):
                for i in range(w.count()):
                    it = w.item(i)
                    if it is not None:
                        _item_prop(it, it.text, it.setText)
        except Exception:
            continue


_HOOKED = False


def install():
    """Monkeypatch QMessageBox/QFileDialog/QDialog entry points to translate texts."""
    global _HOOKED
    if _HOOKED:
        return
    _HOOKED = True
    try:
        from PySide6.QtWidgets import QMessageBox, QFileDialog, QDialog

        for name in ("information", "warning", "critical", "question"):
            orig = getattr(QMessageBox, name)

            def make(orig):
                def wrapper(*args, **kw):
                    args = list(args)
                    for i in (1, 2):
                        if len(args) > i and isinstance(args[i], str):
                            args[i] = translate_text(args[i])
                    return orig(*args, **kw)

                return wrapper

            try:
                setattr(QMessageBox, name, staticmethod(make(orig)))
            except Exception:
                pass
        for name in ("getOpenFileName", "getSaveFileName"):
            orig = getattr(QFileDialog, name)

            def make(orig):
                def wrapper(*args, **kw):
                    args = list(args)
                    for i in (0, 2):
                        if len(args) > i and isinstance(args[i], str):
                            args[i] = translate_text(args[i])
                    return orig(*args, **kw)

                return wrapper

            try:
                setattr(QFileDialog, name, staticmethod(make(orig)))
            except Exception:
                pass
        try:
            orig_dir = QFileDialog.getExistingDirectory

            def wrapper_dir(*args, **kw):
                args = list(args)
                for i in (0,):
                    if len(args) > i and isinstance(args[i], str):
                        args[i] = translate_text(args[i])
                return orig_dir(*args, **kw)

            QFileDialog.getExistingDirectory = staticmethod(wrapper_dir)
        except Exception:
            pass
        try:
            orig_exec = QDialog.exec

            def exec_wrapper(self):
                apply_tree(self)
                return orig_exec(self)

            QDialog.exec = exec_wrapper
        except Exception:
            pass
    except Exception:
        pass
