[English](README.md) | **简体中文**

# BotW_Helper

一个友好、一体化的 **《塞尔达传说：旷野之息》（Nintendo Switch，1.6.0 / 1.8.0 / 1.9.0）图形化 MOD 编辑器** —— Windows 桌面工具（Python + PySide6），界面为 Windows 10 磁贴风格的纯色磁贴。

> **你需要自备游戏文件。** BotW_Helper **不包含任何游戏数据、密钥或受版权保护的资源**。请将它指向你自己合法导出的 `romFS` 与 `exeFS` 文件夹（打包 NSP 时还需你自己的 `prod.keys`）。
**本编辑器尚未经实践验证，使用本编辑器产生的任何消耗等作者及其AI概不负责**

---

## 功能

### RomFS 浏览器与编辑器
- 浏览 RomFS 目录树和**嵌套 SARC 归档**（`Bootup_<lang>.pack → Message/...ssarc → *.msbt`、actor 包等）。
- 内置常见 BotW 格式的图形化/文本编辑器：
  - **MSBT** v3 文本（标签列表 + 文本编辑，保留控制码；新增标签时正确重建标签哈希表）
  - **BYML**（YAML 文本编辑，保留原字节序/版本）
  - **AAMP** 参数（`.bgparamlist`、`.bxml`、`.baiprog` 等，以 YAML 编辑）
  - **RSTB** 资源大小表（导出/打包时自动更新）
- 替换 / 新增 / 删除（仅容器内）/ 恢复原版；原始十六进制预览与导出到本地。所有修改都在**工程覆盖层**中，原版文件永不被改动。

### ExeFS 工具
- NSO0 头信息查看（模块名、Module ID、段、压缩后大小、BSS）。
- **IPS / IPS32** 补丁应用（支持 RLE），替换/导出/恢复文件。

### 导出与打包
- **LayeredFS 导出**：生成 `atmosphere/contents/01007ef00011e000/{romfs,exefs}`，适用于 Atmosphere / 模拟器；自动更新 `ResourceSizeTable`；可选复制完整 RomFS；支持 ZIP 打包。
- **内置 NSP 打包器**（纯 Python）：Program / Control / Meta NCA、ExeFS PFS0 + RomFS IVFC 哈希、AES-CTR 段加密、AES-XTS 头加密、key area、CNMT（Application 与 Patch）、common ticket + cert。
  - 本体 NSP（`01007EF00011E000`）与更新包/补丁 NSP（`01007EF00011E800`）两种模式。
  - **实时步骤列表 + 百分比进度条**（7 个阶段：准备 → RomFS 镜像 → Program NCA → Control NCA → CNMT/Meta → ticket/cert → 写入 NSP）。
  - 需要 `prod.keys`；生成的 NSP 为**未签名** → 安装/运行需要 Atmosphere + 与固件匹配的 sigpatches（或配置好 keys/固件的模拟器）。

### 地图编辑器
- 高清**海拉鲁世界地图**底图（4800×4000，对齐游戏世界坐标 `img = (x/2+3000, z/2+2500)`），80 个 MainField 瓦片（A-1 … J-8），黄色当前瓦片框。
- 屏幕上标点固定大小（放大时不膨胀、不重叠），类别筛选（宝箱 / 武器 / 物品 / 矿石 / 敌人 / 其他），搜索，全图标记模式（80 瓦片约 1.3 万个点，点击可跳到对应瓦片并选中），**中/英文本地化对象名**（`Item_Plant_O` → 速速紫罗兰 / Silent Princess …）。
- 放置 / 编辑 / 删除生成点：**在地图上直接点击添加**（自动世界 X/Z、自动识别瓦片、Y = 最近物体高度），在地图上点选位置，宝箱内容（`DropActor`），自动生成唯一 HashId + 排序 `Objs` + SRTHash，恢复原版瓦片。
- **区域批量编辑**：框选两个对角点 → 批量删除 / 平移（ΔX,ΔY,ΔZ）/ 更换对象 Actor / 设置宝箱 DropActor（作用于可见类别的生成点；当前瓦片或全图）。

### 武器库
- 193 件武器/盾牌及中英文名、类别、攻击、耐久；可改 8 项数值（Power, Life, IsLifeInfinite, Speed, Range, GuardBreakPower, GuardPower, Rank）+ 完整 AAMP 文本；恢复原版。
- **3D 预览**（内置 BFRES 读取器 + 软件渲染器；拖动旋转、滚轮缩放），导出 `.sbfres` / `.obj`，**导入模型（`.sbfres`）** 到工程覆盖层。
- **复制为新武器**（复制 actor 包、重命名内部 user、在排序的 `ActorInfo` `Hashes` 中注册、在 USen/CNzh MSBT 新增名称/描述标签）以及删除自定义武器（实验性）。
- 「在地图上生成此武器…」快捷联动。

### 服装库
- 413 个服装部件（头部/上身/下身）及名称、防御、特殊效果/等级、价格；可修改并恢复。
- 按 `mainModel` 过滤的 **3D 外观预览**、模型导入/导出、OBJ 导出。

### 敌人库
- 195 种敌人及名称、13 项可编辑战斗数值；恢复原版；**3D 模型预览** + 模型导入/导出 + 「在地图上生成此敌人…」。

### 任务编辑器
- 读取 `Pack/TitleBG.pack` 内的 `QuestProduct.sbquestpack`（170 个任务）和 CN/EN `QuestMsg/QL_*.msbt`。
- 修改 Type / Location / Orderer / NotPostNote、**StepDependencyFlags** 表、**前置任务**自动填 `QuestDependencyFlag` + 类型、任务 Steps 表（增/删/改）、通过 MSBT 编辑器修改中/英文任务文本。
- **新增任务（高级）**：中/英文名称、描述、完成文本、前置标志、步骤标志。
- **任务事件（高级编写）**：由真实 `EventSystemActor` 动作组成的有序动作链预设 —— 给予物品/武器/装备（`Demo_IncreasePorchItem`）、给予卢比、设置/清除标志（`Demo_FlagON/OFF`）、推进任务步骤（`Demo_AdvanceQuest`）、回复生命、传送玩家、召唤关联敌人/物件（`Demo_XLinkEventCreate`）。生成有效的 `.bfevfl` EventFlow 到 `Event/ModTask_<QuestID>.sbeventpack`（入口 `ModEvent`），可选地向同名事件包追加新入口点；用 `evfl` 回读校验。
- 只读**事件流程查看器**：解析 `Event/*.sbeventpack` 内的 `.bfevfl`（入口点、事件、类型统计）。

### 独立 3D 编辑器
- **内置程序化基础模型**：单手剑、双手剑、弓、盾、衣物、小型敌人（波克布林型）、大型敌人（莫力布林型）、守护者型、Boss 型。
- **导入 Blender 兼容的 OBJ** / 导出 OBJ（分组、v/vn/f）。
- 基于部件的编辑：平移/旋转/缩放、颜色、复制/删除、添加基本体（立方体 / 圆柱 / 球 / 圆锥）。
- **面级网格编辑**：面选择模式（屏幕空间重心测试点击拾取、Shift 多选）、**细分所选面（添加中心网格点，1→3 面）**、**沿法线拉伸所选面**（顶面 + 侧面）、删除面。
- **逐面贴图覆盖**（PNG/JPG 在预览中以裁切方式显示在所选面上；仅预览，不写入 OBJ/sbfres）、部件颜色表、调色板 PNG 导出、图片平均色取色、**`.Tex.sbfres` 整文件覆盖**。
- **通过模板移植导出 sbfres**：选择游戏原版 `.sbfres` 模板，保留其材质/骨骼/贴图引用，将几何重写入新的 GPU 内存池并修补指针/计数/步长/包围盒；用内置 BFRES 解析器校验（游戏内加载为实验性，未在真机验证）。

### 本地化与体验
- 首次启动的**语言选择窗口**，以及主页的 **Language / 语言** 磁贴（实时切换 中文 ⇄ English；游戏内对象名跟随界面语言）。
- 字体：宋体（SimSun）。Windows 10 开始菜单风格的纯色磁贴。

---

## 环境要求

- Windows 10/11 (x64)
- Python 3.14 及虚拟环境（本仓库使用 `E:\Program files\Python\Python314` 开发）
- 依赖包：`PySide6`、`oead`、`pycryptodome`、`rstb`、`Pillow`、`numpy`、`evfl`
- 你自己导出的游戏文件：
  - `romFS/`（约 14 GB）与 `exeFS/`（`main`、`main.npdm`、`rtld`、`sdk`、`subsdk0`）
  - 打包 NSP 时可选但必需的 `prod.keys`
- 打包 NSP：输出盘需约 50 GB 可用空间，耗时数分钟到十几分钟。

## 快速开始

```powershell
# 一次性准备（建议在 C: 盘以外的任意位置进行）
python -m venv venv
.\venv\Scripts\python.exe -m pip install PySide6 oead pycryptodome rstb Pillow numpy evfl

# 运行
.\run_editor.bat            # 或：.\venv\Scripts\python.exe app.py
```

首次启动会弹出**语言**选择窗口（中文 / English）。然后使用主页磁贴：
1. **打开 RomFS 目录**（选择 `romFS` 文件夹，或同时包含 `romFS` + `exeFS` 的 BotW 根目录），必要时再**打开 ExeFS 目录**。
2. 用任意库/编辑器修改；所有内容都保存在工程覆盖层中，直到你导出。
3. **导出 LayeredFS**（Atmosphere/模拟器）或**打包 NSP**（需要 `prod.keys`）。

完整说明见随附文档：

| 文件 | 语言 | 内容 |
|---|---|---|
| `教程.md` / `Tutorial_EN.md` | 中文 / English | 完整用户教程（17 章、FAQ、已验证项） |
| `AI交接文档.md` / `AI_HANDOFF.md` | 中文 / English | 开发者/AI 交接：架构、全部格式规范与踩坑点、测试方法、待办点 |
| `验证步骤清单.md` / `VERIFICATION_CHECKLIST.md` | 中文 / English | 逐项手动验证步骤清单 |
| `README.md` / `README.zh-CN.md` | English / 中文 | 项目简介（英/中双语） |

## 仓库结构

```
app.py                     入口（字体、QApplication、语言选择）
run_editor.bat             启动器（pythonw）
config.json                本地路径 / 语言（运行时创建/修改）
botwmod/
  project.py, vfs.py, formats.py, exefs.py, layering.py
  messages.py, weapons.py, armor.py, enemies.py, quests.py
  mapedit.py, bfres.py, sbfres_write.py, model3d.py
  i18n.py, i18n_en.py
  assets/hyrule_map.jpg
  gui/                     theme, widgets, dialogs, model_view, pages_*, main_window,
                           model_editor_window.py, language_dialog.py
  nsp/                     内置 NSP 打包器（keys, pfs0, romfs, ivfc, nca, cnmt, ticket, nacp, builder）
教程.md  Tutorial_EN.md  AI交接文档.md  AI_HANDOFF.md  验证步骤清单.md  VERIFICATION_CHECKLIST.md
README.md  README.zh-CN.md
```

## 状态与限制（如实列出）

**本仓库已验证（解析器、写出器、往返测试、GUI 交互）：**
- 真实 1.9.0 数据上的 Yaz0/SARC/BYML/AAMP/MSBT/RSTB 往返；嵌套 SARC 编辑；IPS 补丁；工程保存/加载。
- LayeredFS 导出；用 `hactool` 验证 NSP 结构（NCA 解密、ExeFS/RomFS 提取、IVFC 1–5 层、本体与补丁的 CNMT/Title ID）。
- 全部 80 个瓦片的地图编辑器（增/改/删/批量/撤销，13374 个全图标记）。
- 武器/服装/敌人库（193 / 413 / 195 条），3D 预览（真实 BFRES 解析与软件渲染），OBJ 导出。
- sbfres 模板移植写出器生成的文件可被内置 BFRES 读取器重新解析（Weapon sword/bow、Armor_012、Enemy_Bokoblin/Lynel 模板）。
- 3D 编辑器内置模型、OBJ 往返、面拾取、细分/拉伸/删除、面贴图预览。
- 任务编辑、新增任务、EventFlow 生成（evfl 回读）。

**实验性 / 未在真机或模拟器验证：**
- 在真实 Switch（需要 Atmosphere + 匹配 sigpatches）或模拟器上安装并运行生成的（未签名）NSP。
- 地图新增生成点的游戏内表现（SRTHash 使用社区 FNV-1a 兜底）、克隆的自定义武器、新任务与任务事件（触发接入）、3D 编辑器 / 模板移植生成的 sbfres。
- 游戏 BNTX 贴图（`.Tex.sbfres`）不解码预览，仅支持整文件替换。
- 3D 编辑器的面贴图与部件颜色仅用于预览（不导出）。
- sbfres 导出只保留模板的第一个形状/材质。

## 免责声明

BotW_Helper 是非官方的同人 MOD 制作工具，与 Nintendo 无关联，也不受其认可。*The Legend of Zelda: Breath of the Wild* 是 Nintendo 的商标。请仅用于你自己合法拥有的游戏文件；不要分发游戏文件、密钥或生成的 NSP。随附的背景地图图片源自社区项目 [mrcheeze/botw-waypoint-map](https://github.com/mrcheeze/botw-waypoint-map) 的缩略图；感谢原作者。

内置开源库：[oead](https://github.com/zeldamods/oead)、[rstb](https://github.com/NiceneNerd/rstb)、[evfl](https://github.com/leoetlino/evfl)、PySide6、PyCryptodome、Pillow、NumPy。格式研究致谢：zeldamods wiki、hacBrewPack、LibHac/hactoolnet、hactool、Wexos Wiki（BFRES）。
