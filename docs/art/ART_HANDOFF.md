# 物理修仙沙盒 — 美术生产线进度与新对话交接

**更新：2026-11-10**  
**仓库：** `fyc1996/physics_cultivation`（私有），工作分支 `main`  
**本文件用途：** 作为美术资产自动化开发的**当前交接入口**，帮助新对话接手下一类资产。不替代正式产品范围、原始实测日志或最终艺术验收。

> **当前美术执行状态（2026-11-11，覆盖旧交接段落）：** 用户提供的**山谷坊市目标渲染图 A001**为质量基准，旧P0 40款只作为技术占位，不是成品。已经向GitHub提交 **同镜头 Hero Shot Blender 自动建场脚本、15个现有P0 ID的高细节候选组件/FBX导出、白盒/升级渲染与一次性审核ZIP**。**这些仅是代码，尚未在用户Windows Blender 5.2.3实跑，也未获质量批准**，不能宣称已经达到目标效果。下一步只跑新Hero Shot一键脚本，上传一份对照审核包；根据参考图优先修正构图、建筑、路面、桥、松树和山石。NPC继续暂停、P0仍40款、旧原型与QA不覆盖、不新建计划文档。

## 1. 项目定位与已经确认的约束

- 产品：`《物理修仙沙盒》`，**完全离线运行**的单人 UE5 3D 修仙沙盒；长期目标包括大量自主 NPC，但**当前 NPC 模型训练已暂停**，不要未经要求恢复。项目整体状态见 [阶段复盘](../product/STAGE_REVIEW.md)。
- 风格：**半写实国风 3D 修仙**，真实比例的传统木石结构，低至中饱和自然配色、青灰石、灰褐木、苔绿、柔和光照；不是二次元、艳丽手游或浮夸仙侠。以 [美术风格规范](STYLE_GUIDE.md) 为准。
- P0：第一批山谷坊市环境预算 **40 款独立模型/模块**，见 [场景资产清单](ENVIRONMENT_ASSETS.md)。其中大型山石 3 款、**石阶 2 款**、**木箱 2 款**、**货架 1 款**。测试用的三种石阶候选**不代表石阶预算从 2 增到 3**。
- 用户期望：**本地自动化优先、尽可能零人工 Blender 建模、无需付费生成服务**。助手通过已连接的 GitHub 仓库提交生成器、测试、文档；用户在 Windows 本地 `git pull --ff-only` 后**执行一条 PowerShell 命令**，发 PNG 或 `review.html` 截图供助手审核，继续迭代。
- 本地仓库：`D:\AI\physics_cultivation`。Blender **5.2.3 LTS**，用户确认可执行文件为 `D:\Blender Foundation\Blender 5.2\blender.exe`，Windows，GPU 为 AMD RX 6750 GRE 12GB。
- **当前主美术参照：** 用户于本轮对话上传的方形山谷坊市目标渲染图 A001。
  可见两层木瓦商铺、临街店铺与布棚、石板路、木栏桥和溪流、
  老松、石阶与岩壁洞府、远峰瀑布及谷雾。**图片尚未核实有仓库中的
  永久文件路径**；不能编造链接，也不能把普通程序化物品预览当作与参考图匹配。
- **交接文件修改规则：** 美术标准归 `STYLE_GUIDE.md`；
  镜头级 P0 资源优先级归 `ENVIRONMENT_ASSETS.md`；
  生产/验证门禁归 `ART_PIPELINE_DESIGN.md`；
  当前决策归**本交接文件**，品质差距记录仍更新已有
  `TARGET_QUALITY_GAP.md`。后续**不要再为同一阶段新建文档**。
- **本机产物不在 GitHub：** `art/workspace/rock_pilot_*`、`art/workspace/step_pilot_*` 下的截图、FBX、BLEND、贴图、日志与审核页是 Git 忽略的本地文件；代码提交不能被当成这些二进制产物已上传。最初的整体山谷坊市美术参考图亦未见已入库的文件，不要编造链接。
- 当前仓库没有可供验证的真正 UE5 `.uproject`，**Blender 导出 ≠ UE5 导入、碰撞或人物可走性验收**。参见 [UE5 集成边界](../../tools/art_pipeline/unreal/README.md)。

## 2. 两类资产的实际进度与证据级别

### 第一类：大型山石（三款）

| 资产 ID | 类型 | 尺寸目标 cm | 当前证据 |
|---|---|---|---|
| `ENV_ROCK_LARGE_A001` | `flat` 卧石 | 300×205×90 | 外形区别与 PBR v3 连续苔藓视觉原型通过 |
| `ENV_ROCK_LARGE_A002` | `block` 块石 | 235×215×195 | 三石集中截图视觉原型通过 |
| `ENV_ROCK_LARGE_A003` | `upright` 立石 | 165×185×330 | 三石集中截图视觉原型通过 |

- 原先三块形态像同一个椭圆；类型化配置修复后，已看到**卧 / 块 / 立**明显不同的三列集中预览。
- 材质 PBR v3 用 UV 栅格化与物体空间噪声生成连续 `MossMask`，解决 v2 的绿色多边形色片。三石合照中青灰石与苔绿统一，**达到原型搭景的视觉要求**。
- 仍有纹理偏软、部分侧面拉丝、缺少真实岩层细节、UV 接缝与 UE5 法线绿通道待核验的问题。不能标为最终 `HUMAN_APPROVED` / `UE_IMPORTED`。
- 关键入口：[山石配置](../../tools/art_pipeline/config/rock_profiles.json)、[山石生成器](../../tools/art_pipeline/blender/generate_rock.py)、[一键运行脚本](../../tools/art_pipeline/run_rock_pilot.ps1)。

### 第二类：石阶 / 山道石板（三种候选，P0 只选两款）

| 资产 ID | 类型 | 目标尺寸 cm | 当前证据 / 选型 |
|---|---|---|---|
| `ENV_STEP_STONE_A001` | `flat_step` 单级平石阶 | 140×80×22 | 已成功生成，单图造型审核通过；**P0 首选** |
| `ENV_STEP_STONE_A002` | `block_step` 厚重块石阶 | 160×90×38 | 曾有一轮批次成功输出；尚缺独立的外观截图审核，**备选** |
| `ENV_STEP_STONE_A003` | `broken_slab` 破损旧石板 | 150×85×18 | Blender 5.2.3 下得到预览；新版 V 形前沿缺口与不对称崩角**造型审核通过**；**P0 首选** |

- A001 审核看见顶面平、厚度合理、材质统一；A003 v1 的缺损不明显，修改为更易识别的轮廓后，**最新 A003 v2 截图的视觉审核已通过**。现阶段无需再反复修改两者形状。
- 三种石阶都还未经过完整 UE5 导入、角色踏步/碰撞、真实拼接、最终材质精修。
- **质量证据必须区分：** 用户曾在 Blender 5.2.3 执行 A003，处理器已经写出 `QA_REPORT_WRITTEN`，但 PowerShell 最终检查发现 Y 轴尺寸偏差超过 7%，判为 `FAILED`；之后源码增加了**最终网格按 X/Y/Z 逐轴精确校准**，最新 A003 v2 预览已收到，**但没有收到与这张截图对应的最终 `run_summary.json` / QA JSON / 完整终端日志**，因此不能断言最新版 A003 全部 QA 通过。
- **版本排障沿革：** 旧 Blender 5.0.0 有过 `EXCEPTION_ACCESS_VIOLATION`，偶尔也能生成 A001；5.2.3 版本已被用户通过 `--version` 验证并用于 A003 的较新流程，不能认为 5.0 崩溃的根因已完全锁定。新流水线增加阶段检查点、崩溃日志保留、错误诊断工具。
- **决策：** 在不改变 P0 40 款预算的前提下，暂选 A001+A003 作为两款石阶，A002 保存为候选。**这是选型建议，不是资产状态机中的正式批准。**
- 入口：[石阶配置](../../tools/art_pipeline/config/stone_step_profiles.json)、[石阶生成器](../../tools/art_pipeline/blender/generate_stone_step.py)、[一键脚本](../../tools/art_pipeline/run_step_pilot.ps1)、[测试](../../tools/art_pipeline/tests/test_stone_step_profiles.py)。

### 关于当前状态的准确表述

| 阶段 | 现状 |
|---|---|
| 概念与形态样板 | 山谷坊市整体风格及山石、石阶视觉原型已评审 |
| Blender 程序化建模 | 岩石和石阶已有真实本地生成成功记录 |
| 纹理与材质 | 程序 PBR v3 原型已接通；未达扫描材质/高模烘焙 |
| 自动导出/审核 | 已接通本地 OBJ→FBX/BLEND、PNG、JSON、离线 HTML；并非每次运行都全部成功 |
| 外观原型审核 | 山石三型、石阶 A001/A003 的现有截图阶段通过 |
| 正式 `HUMAN_APPROVED` | 未自动签发 |
| UE5 实际导入/行走/碰撞 | 未验证 |
| 40 款 P0 场景素材整体交付 | **尚未完成** |

## 3. 当前代码与操作入口

| 文件 | 用途 |
|---|---|
| [美术导航](README.md) | 风格、清单、交接文档入口 |
| [美术风格](STYLE_GUIDE.md) | 所有类型遵守的国风半写实要求 |
| [40 款资产清单](ENVIRONMENT_ASSETS.md) | P0 类别数量与范围 |
| [管线设计](ART_PIPELINE_DESIGN.md) | 状态、生成、加工、QA、UE 接入边界 |
| [实机验证沿革](PIPELINE_VALIDATION.md) | 早期错误、修复、实际截图验收；部分历史章节的“下一步”已过时 |
| [工具说明](../../tools/art_pipeline/README.md) | 一键脚本与具体文件结构 |
| [通用 Blender 加工器](../../tools/art_pipeline/blender/process_static_asset.py) | 通用导入、UV、碰撞代理、PBR、预览、FBX/BLEND、报告 |
| [石材 PBR v3](../../tools/art_pipeline/blender/rock_pbr.py) | 六张 PNG 纹理和连续苔藓遮罩；石阶预设苔藓强度较低 |
| [注册表 CLI](../../tools/art_pipeline/cli.py) | `REQUESTED` → … → `HUMAN_APPROVED` → `UE_IMPORTED` → `IN_GAME_VERIFIED`，不得凭预览跳级 |
| [失败诊断脚本](../../tools/art_pipeline/diagnose_step_failure.ps1) | 不启动 Blender，分析旧批次报告与日志 |
| [UE 接入说明](../../tools/art_pipeline/unreal/README.md) | 有 `.uproject` 后才做真实引擎集成 |

**每个石材资产的程序贴图当前为六份：** `Stone_BaseColor`、`Moss_BaseColor`、`MossMask`、合成 `BaseColor`、`Roughness`、`Normal_OpenGL`。UE5 中的 Normal 绿通道方向未实测，不要声称可直接无误接入。材质贴图数据与 `.fbx` 的真实导入连接关系也需 UE5 复核。

Windows 本地已用的运行方式示例：

```powershell
cd D:\AI\physics_cultivation
git pull --ff-only

# 首次单款运行（根据目标可替换类型）
.\tools\art_pipeline\run_step_pilot.ps1 -Count 1 -Seed 42 -RunTests -BlenderPath "D:\Blender Foundation\Blender 5.2\blender.exe"

# 仅测试第三种破损石板（需要时才运行，切忌无目的反复重造）
.\tools\art_pipeline\run_step_pilot.ps1 -Count 3 -Seed 42 -OnlyTypes broken_slab -RunTests -BlenderPath "D:\Blender Foundation\Blender 5.2\blender.exe"
```

新批次输出在 `art/workspace/step_pilot_<timestamp>_<suffix>/`，包含 `review.html` 与每个资产各自的日志和产物。新种类的脚本应照此约定实现，减少用户操作步骤。

## 4. 下一阶段明确任务：木箱 / 坊市杂物（第三类）

**为什么做：** P0 资产清单中的坊市装饰需要 **2 款木箱**，可以和已有山石/石阶共同构成生活化的坊市场景；同时检验自动化能否从石材扩展到**人工制造的木结构资产**。

建议首批**两种原型（待新对话执行时确定最终 ID 和尺寸）**：

1. **普通木制货箱**：真实板材厚度、箱体拼缝、木纹、适度磨损，工艺朴素。
2. **加固储物箱**：角部/表面木条加固、少量低调金属件或绳扣，轮廓不同于普通货箱。

**实施顺序：**

1. 在 GitHub 先检查已有配置/生成器，避免重复造轮子；再新增两型木箱配置与 Blender 5.2.3 程序化生成器（木板拼接为主，不能把石头球体改形当木箱）。
2. 复用通用静态资产加工器，但新增**木材专属材质**（低饱和褐色、沿板方向清晰木纹，适度旧化），不直接用青灰石材 PBR 冒充木头；按需输出独立 BaseColor、Roughness、Normal 等可移植 PNG。
3. 新增与岩石/石阶同等级的一键 PowerShell 脚本、标准库契约测试、尺寸/UV/碰撞/文件非空检查、错误日志和离线审核页面。
4. **先只生成一个普通木箱**，审查轮廓、板材工艺、纹理和场景匹配；通过后批量审查两型，再考虑摊位、木桩、货架、石板路等后续资产。
5. 继续维护本文件和 [验证记录](PIPELINE_VALIDATION.md)。严格区分“代码已提交”“本机实际运行成功”“视觉原型通过”“UE5 内通过”，不要自动标记正式批准。

**开发与沟通原则：** 优先在已连接的私有 GitHub 仓库中直接实现并提交，最后只给用户一条本地命令以及需要提交的一张截图；不要把编写代码或 Blender 手工操作转嫁给用户，不引入付费 SaaS，不擅自重启 NPC 训练。若无法接入仓库，明确说明并让用户提供必要文件，**不可虚构 commit、截图或成功记录**。

## 5. 新对话建议直接粘贴的开场说明

> 我们继续《物理修仙沙盒》的本地 3D 美术自动化生产。仓库是私有 GitHub `fyc1996/physics_cultivation`、分支 `main`。请先读取 `docs/art/ART_HANDOFF.md`、`docs/art/README.md`、`tools/art_pipeline/README.md` 与 `docs/art/PIPELINE_VALIDATION.md`。此前山石三型及石阶 A001/A003 的形态原型已通过视觉审核；不要从头重做它们，也不要误认为已经完成 UE5 正式验收。当前 Windows 本地仓库 `D:\AI\physics_cultivation`，Blender 5.2.3 LTS 路径 `D:\Blender Foundation\Blender 5.2\blender.exe`。现在直接进入**第三类资产：木箱/坊市杂物**，先实现两种木箱参数和第一款的自动生成脚本、木材 PBR、QA、离线 review 页与一键 PowerShell，优先提交 GitHub。用户希望尽可能零手工 Blender 操作，零付费服务，一次运行一条命令，生成成功后只需发截图。原 P0 保持 40 款、木箱 2 款；NPC 训练继续暂停。

---

**阅读建议：** 新对话先看本文件的当前状态与下一步；技术争议或历史失败再查 [PIPELINE_VALIDATION.md](PIPELINE_VALIDATION.md)，不要将历史章节中当时的计划当作尚未完成的当前任务。


## 6. 2026-11-10 实施补记：普通木箱 A001 源码已开始接入（待实机）

遵照本交接文档的下一阶段决策，第三类木箱试点已增加如下代码入口：
[两款配置](../../tools/art_pipeline/config/wood_crate_profiles.json)、
[普通木箱生成器](../../tools/art_pipeline/blender/generate_wood_crate.py)、
[木材 PBR](../../tools/art_pipeline/blender/wood_pbr.py)、
[一键脚本](../../tools/art_pipeline/run_crate_pilot.ps1) 和
[标准库契约测试](../../tools/art_pipeline/tests/test_wood_crate_profiles.py)。
`process_static_asset.py` 新增 `--wood-crate-pbr`，复用此前加工、
预览、碰撞代理、FBX/BLEND 和 QA 结构。

P0 两款木箱固定为 `ENV_CRATE_WOOD_A001`（普通货箱，92×68×72 cm，
本次**唯一启用**）和 `ENV_CRATE_WOOD_A002`（加固箱，仅保留暂定参数，
不可当作已产出）。40 款预算不变。先按 README 运行普通 A001，提供
最新 `crate_pilot_*/review.html` 预览截图；审核后再决定 A002。

**目前只证实 GitHub 代码提交，不证实用户本地 Blender 实跑或截图、
QA、FBX/材质、UE5 通过。** 旧山石/石阶外形原型无需重复建模；NPC
训练仍暂停。技术细节详见
[流水线运行说明](../../tools/art_pipeline/README.md)
与 [验证记录](PIPELINE_VALIDATION.md)。


**A001 2026-11-10 首次本机运行补充：** 用户在 Blender 5.2.3 LTS 下
已通过单元测试且生成/加工抵达 `QA_REPORT_WRITTEN`，但木箱的
“网格拓扑/碰撞/UV/材质”聚合质量门禁报 `FAILED`，目前尚无
本地 QA JSON 的实际数值。不要根据预览文件存在就标记通过，也不应
再盲跑生成器。已新增
[木箱失败诊断工具](../../tools/art_pipeline/diagnose_crate_failure.ps1)
供读取原批次并逐项查看指标。原批次：
`crate_pilot_20261110_132306_c3fbb3`；先提交诊断输出，再定点修复。


**A001 后续诊断与低成本复加工（2026-11-10）：** 旧批次读取到具体
QA 数值：生成阶段非流形边 0、加工后 12；尺寸、材质、UV、
箱碰撞均通过，OBJ/PNG/FBX/BLEND/木材三纹理非空。源码中
全局 `remove_doubles` 是可能把独立接触木板误焊为非流形网格的
原因。已在 `--wood-crate-pbr` 路径取消跨木板焊接，
保留严格非流形门禁和清理前后指标，石材路径不变；
`run_crate_pilot.ps1` 新增 `-ReuseRawRunDir` 可复用旧 OBJ，
仅重新 Blender 加工一次、生成新目录与审核页。
**此修复尚无本机新 QA 回报，不可标记已成功。** 详见
[验证记录](PIPELINE_VALIDATION.md) 和
[工具说明](../../tools/art_pipeline/README.md)。


**A001 技术 QA 成功更新（2026-11-10 13:39）：** 用户通过 Blender
5.2.3 LTS 执行 `run_crate_pilot.ps1 -Seed 42 -RunTests -ReuseRawRunDir ...`，
契约测试通过、复用旧 OBJ 成功、加工流程与最终自动 QA 门禁通过，
新批次 `crate_pilot_20261110_133959_a08f43` 已生成 `review.html`。
此前生成器 0 / 加工器 12 条非流形边的失败不再阻断此次流水线。
**现阶段仅 READY_FOR_REVIEW；尚无新批次截图或完整 QA JSON 回传，
没有视觉原型批准、正式 HUMAN_APPROVED 或 UE5 验收。**
下一步先请用户提供该批次的 `review.html` 截图评审普通木箱 A001；
A002 仍为未生成的保留配置，P0 40 款总数不变。


**A001 首图视觉审核及木材 v2（2026-11-10）：** 用户提交上轮
成功批次 `crate_pilot_20261110_133959_a08f43` 的
`ENV_CRATE_WOOD_A001.png` 预览。结论：**箱体结构及基础轮廓可用，
v1 木纹过密且规则波浪明显、木板接缝识别偏弱、颜色稍浅，
应进行一次轻量材质复审。** 为避免无意义返工，不重造 25 木构件，
不改箱体尺寸；已在 `wood_pbr.py` 引入
`procedural_wood_uv_atlas_v2`（更低木纹波动/法线起伏、稍深低饱和
褐色、轻微板材色差），更新脚本门禁与测试。下一步用
`run_crate_pilot.ps1 -ReuseRawRunDir
'D:\AI\physics_cultivation\art\workspace\crate_pilot_20261110_133959_a08f43'`
只复加工旧 OBJ，并让用户发**新批次截图**。
**v1 技术 QA 通过；v2 尚未本机运行，也没有 HUMAN_APPROVED / UE5 验收。**
A002 暂缓；石材与 NPC 保持原状态。


**A001 v2 视觉原型通过（2026-11-10 用户截图）：** 收到第二张
`ENV_CRATE_WOOD_A001(1).png` 预览。比 v1 木纹波动减弱、颜色更沉稳，
四角立柱/侧面木板/上盖结构合理，符合质朴坊市用途。
**决定结束 A001 视觉原型调参，不再重造或反复微调。**
本结论仅 `VISUAL_PROTOTYPE_PASSED`，不是资产注册表中的
`HUMAN_APPROVED`；用户尚未回传 v2 运行的 QA 报告/终端，不凭截图
断言该版本完整自动 QA 或 UE5 导入成功。接下来可启动 P0 第二款
`ENV_CRATE_WOOD_A002` 加固储物木箱的首轮程序化原型开发。
A001 原文件及全部石材保持不动，NPC 不重启，P0 总数 40 款。


**A002 加固木箱自动化就绪、等待首轮实跑（2026-11-10）：**
A001 v2 已由截图确认 *视觉原型* 可用，停止其纹理迭代；
A002 `ENV_CRATE_WOOD_A002` 启用独立配置（110×76×83 cm，角柱
7 cm），`generate_wood_crate.py` 保留普通 A001 既有路径，
增加前后 4 根交叉 X 撑、侧面 2 根斜撑、顶盖 2 根压条；
和基础木箱一起共 **39 件独立闭合木构件**。
`run_crate_pilot.ps1` 可通过 `-CrateType reinforced` 选择 A002，
默认仍 ordinary；QA 强制校验 A002 ID、39 件/8 件加强条、三轴尺寸、
非流形 0、UV、箱碰撞、PBR v2 与产物。用户随后已提交 A002 预览截图并
确认**视觉原型通过**；但未收到对应终端/QA JSON，自动 QA 状态尚未证实。
不要把 A001 的视觉原型通过当作正式 `HUMAN_APPROVED` 或 UE5 审核，
P0 40 款、石材与暂停中的 NPC 都不改变。



## 7. 当前阶段：坊市木货架 A001（2026-11-10）

**前置审核状态：** 用户已提交 A002 加固木箱截图，确认交叉撑、侧面斜撑、
顶盖压条及低饱和木色达到视觉原型要求；A001 普通木箱也已通过视觉
原型审核。两款木箱停止迭代。A002 本轮没有附自动 QA 终端/JSON，
因此截图只证明视觉原型，不替代其技术 QA 或 UE5 验收。

**下一款 P0 资产：** ENV_SHELF_MARKET_A001，坊市三层开放式木制陈列架，
目标尺寸 **120×45×165 cm**。该款已包含在 P0 货架 1 款预算中，
P0 总数仍为 **40 款**，没有增加新预算。结构采用：

- 四根 6 cm 角柱，顶部四边框梁；
- 三层承板，每层三块沿宽度方向的木板；
- 每层四根承重横梁；
- 背部 X 形交叉撑，左右侧各一根斜向膝撑；前面保持开放，便于摆货与取放；
- 共 **33 件独立闭合木构件**（4 立柱 + 12 层板支撑梁 + 9 承板 +
  4 顶框梁 + 4 斜撑），木纹 UV 沿每件木材自身长轴方向。

**已提交的代码入口：** wood_shelf_profiles.json、
generate_wood_shelf.py、run_shelf_pilot.ps1、
test_wood_shelf_profiles.py。生成器复用木箱生成器中已经验证的闭合
木构件、倒角与长轴 UV helper；通用加工器保留木材 PBR v2，增加
--wood-pbr 别名及 wood_prop 材质用途标记，不改变木箱 runner
默认的 wood_crate preset。处理器仍关闭木构件跨壳焊接、要求
0 非流形边，输出盒形碰撞代理、正/背双角度 512 预览、FBX、BLEND、三张独立
BaseColor/Roughness/Normal PNG、JSON QA 与离线审核页。

**质量门禁：** 资产 ID/生成器版本/seed、33 件构件分类计数、三轴目标
尺寸（生成阶段 ±0.1 cm）、0 非流形边、至少一层 UV、至少一个材质、
碰撞代理、清理前后非流形数据、木 PBR v2 的 wood_prop 标记与三张
贴图非空。脚本若检测到本地 JSONL 注册表存在该 ID，会读取最新状态并
核对尺寸，但**不会创建、迁移或批准注册表状态**。

**唯一一次本机运行命令（代码提交后仍待用户 Blender 5.2.3 实测）：**

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_shelf_pilot.ps1 -Seed 42 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

成功后提交新目录 art/workspace/shelf_pilot_*/review.html 的货架全貌
截图，检查三层比例、前方开放度、侧面斜撑是否抢眼、背部结构、木纹
方向与坊市风格。当前**没有**用户本机 Blender 执行记录、生成 QA、
预览图或 UE5 验收；不得把代码静态核对说成实机成功。A001/A002 木箱、
山石、石阶保持不动，NPC 训练继续暂停。



**货架 A001 20:31 实机补记（2026-11-10）：** 用户已在 Windows
Blender 5.2.3 LTS 成功执行契约测试、货架生成与自动 QA，终端显示
`Wood shelf generated; automated QA gates passed.`。批次为
`shelf_pilot_20261110_203118_e13b6d`。最后写入 `review.html`
时，PowerShell 5.1 将中文标点按错误编码并入 `$dimensionText`，
导致 `VariableIsUndefined`；**不是模型加工 QA 失败**。
已修复 runner（ASCII HTML 数字实体与括号化变量），并新增
`repair_shelf_review.ps1`：只读验证旧批次 QA/图片/三张贴图，
仅创建缺失的 `review.html`，不再消耗 Blender 生成时间。
用户下一步运行：

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\repair_shelf_review.ps1 -RunDir 'D:\AI\physics_cultivation\art\workspace\shelf_pilot_20261110_203118_e13b6d'
```

然后发旧批次 `review.html` 正面/背面截图；货架**自动 QA 成功**，
但尚未视觉审核或 UE5 验收，注册表状态未升级。木箱、山石、石阶、
NPC 均不改变。

## 8. 当前制作阶段：坊市木制摊位 A001（2026-11-10）

货架 ENV_SHELF_MARKET_A001 用户本次提供正面与背面两张实机渲染，结合此前
Blender 5.2.3 的 QA 成功日志，**技术 QA 成功且视觉原型通过**，结束该货架
的形态/材质微调。未同步正式 HUMAN_APPROVED 或 UE5 验收。

下一资产是 P0 已预算的两款摊位中的第一款 ENV_STALL_MARKET_A001，
尺寸 230×140×230cm，37 件独立闭合木构件。前面为 96cm 高的交易
柜台和挡板，下方为储物层，上方 18cm 单坡木屋面由前高后低的木柱、
横梁及侧檩条支撑。木纹、质感直接沿用已过视觉审核的 wood_prop
木材 PBR v2。A002 只保留禁用配置，等待 A001 截图通过再开发。

GitHub main 已新增 wood_stall_profiles.json、generate_wood_stall.py、
run_stall_pilot.ps1、test_wood_stall_profiles.py。runner 一次只跑 A001，
严格核对源 OBJ、37 件数、尺寸/UV/非流形、PBR、碰撞代理、两角度预览、
FBX/BLEND/独立纹理与 QA，保留日志和阶段记录；不写入资产注册表。
PowerShell 源文件为 ASCII-only，HTML 中文用实体转码避免 PS5.1 乱码。

下一步用户本机只需执行：
```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_stall_pilot.ps1 -Seed 42 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```
之后把 stall_pilot_*/review.html 中正背两角度截图发来。
新摊位 Blender 实跑尚未验证，不可宣布 QA 或外观批准。
木箱 A001/A002、货架 A001、石材原型保持冻结，NPC 训练继续暂停。

**摊位 A001 21:06 首次运行修复（2026-11-10）：**
用户执行一键脚本时 Blender 5.2.3 可启动，但 -RunTests 在调用
生成器**之前**失败，且仅有货架旧用例
`test_windows_ps51_review_html_is_ascii_safe` 中 2 个
`encoding="utf-8"` 误断言失败。实际货架两个 PS1 已采用
`<meta charset="utf-8">`、`[System.Text.Encoding]::UTF8`、
ASCII-only 源码及安全 HTML 插值；已改为验证真实格式，保留原
QA 严格性。首次摊位输出目录
`stall_pilot_20261110_210646_9ea440` 只有测试日志，
**未生成任何摊位模型**。下一步用户运行原单条
`run_stall_pilot.ps1 -Seed 42 -RunTests`（先 git pull），
取得本机测试和模型结果后才可开展摊位视觉审核；无需重跑货架。

**摊位 A001 首图审查及 v2 小改（2026-11-10）：**
用户已上传 `ENV_STALL_MARKET_A001.png` 和
`ENV_STALL_MARKET_A001_Back.png`，保留木色/比例但
**v1 视觉原型暂缓通过**：前挡板被承重梁遮住，摊位读起来像带
顶棚的双层货架；棚顶没明显出檐。已在
`wood_stall_profiles.json`、`generate_wood_stall.py`、
`run_stall_pilot.ps1` 和 `test_wood_stall_profiles.py`
仅修改 A001：四角木柱向内缩 9 cm、屋顶保持外廓总宽深并出檐；
挡板加高到 24 cm 且向顾客面前移；顶棚前后加两块朴素檐板；
**总构件数 37→39**、外廓仍 **230×140×230 cm**，木材 PBR
不变。屋顶数学边界已检查、runner 增加专项 QA、
契约测试同步调整；**尚未在 Blender 实测新模型**。
下一步仅再次运行 `run_stall_pilot.ps1 -Seed 42 -RunTests`，
提交新 `review.html` 双角度截图，不启动 A002、不改货架、木箱、
石材、不恢复 NPC 训练。不把图片/代码自动当作 UE5 正式通过。

**A001 v2 21:23 单测阻断修复（2026-11-10）：** 用户运行
`run_stall_pilot.ps1 -Seed 42 -RunTests` 时，Blender 5.2.3 LTS
启动版本检测正常，但失败于
`test_unchanged_two_stall_p0_budget`；
测试错误绑定 `p0_scope_note` 文案 `"two market stalls"`，
v2 配置写为 `"exactly two stalls"`。已将断言改成真实结构校验
**恰有两个摊位配置、只启用 A001、A002 保留禁用**；
不改生成器、PBR 或 QA 阈值。失败批次：
`stall_pilot_20261110_212305_0b0b00`（仅测试日志），尚无
A001 v2 实际模型。下一步先 `git pull --ff-only`，再原命令
`run_stall_pilot.ps1 -Seed 42 -RunTests`；真实 Blender / QA
仍待用户回报，视觉原型也尚未通过。


**摊位 A001 v2 双角度视觉原型通过（2026-11-10）：** 用户提交新版
`ENV_STALL_MARKET_A001(2).png`、`ENV_STALL_MARKET_A001_Back(2).png`。
与旧版相比，**木棚顶有明显出檐**，前柜台的 **24 cm 挡板更可见**，
由“带棚货架”改善为具有顾客侧交易台面的朴素坊市摊位。
四柱、下层储物、棚顶比例、低饱和木材 PBR 风格与前述木箱/货架相容；
本轮**视觉原型结论 `VISUAL_PROTOTYPE_PASSED`**，冻结 A001
结构与材质，不再为细微木纹/榫接反复返工。

**证据边界：** 只收到两张图片，**没有**新版
`run_stall_pilot.ps1` 完整终端或 `run_summary.json`、QA JSON。
图片说明新模型已能被渲染，但不能代替 39 件构件计数、
非流形边、UV、碰撞、纹理导出等技术门禁；这些指标仍待报告确认。
不改资产注册表，未达到正式 `HUMAN_APPROVED` 或 UE5
`UE_IMPORTED`/`IN_GAME_VERIFIED`。本轮不需要再生成 A001；
下一独立资产候选是既有 P0 第二款摊位
`ENV_STALL_MARKET_A002`（原配置 `cloth_awning_reserved`，仍为禁用），
应在开始该款时独立设计验证布棚/材质，不将其误标为已完成。
货架、木箱、石材保持冻结，NPC 不重启，P0 总量 40 款不变。


## 2026-11-10 — 用户改为 P0 剩余资产一次性编码、集中审核

用户明确希望**先补齐物品生成代码，最后一次性审核**，不再每一款
需要截图和单独执行 Blender。经过核对
[40 款资产预算](ENVIRONMENT_ASSETS.md)，其中已有**9 款视觉原型**
（大型山石 3、候选石阶 A001/A003、木箱 2、货架 1、木摊位 A001），
现为其余 **31 款**实现一次性生成/审核入口。9 款不重复加工，也不
把历史备用石阶 A002 列入 40 款。

**已提交代码：**
[31 款配置](../../tools/art_pipeline/config/p0_remaining_assets.json)、
[16 类共用 Blender 生成器](../../tools/art_pipeline/blender/generate_p0_remaining.py)、
[多材质 PBR](../../tools/art_pipeline/blender/p0_multi_pbr.py)、
[批量调度/逐款严格 QA/断点复用/离线审核](../../tools/art_pipeline/run_p0_batch.py)、
[单条 Windows PowerShell](../../tools/art_pipeline/run_p0_remaining_batch.ps1)、
[标准库契约测试](../../tools/art_pipeline/tests/test_p0_remaining_batch.py)。
详见 [一次性审核计划](P0_BATCH_REVIEW.md)。

**覆盖范围：** 中小岩石 3、松树 2、竹 1、灌木 3、草丛 3、
建筑模块 9、石板路 3、木桥 1、布棚摊位 A002 1、招牌 1、
洞府入口 1、修炼平台 1、灵草 2，共 31 款。新增 A002 布棚
仅在新 P0 批量生成器中开放，旧单款木摊位试验配置仍保留禁用；
不会影响已通过视觉原型的 A001 木摊位。

**命令（本地只需一次，之后只有失败项需定点复跑）：**

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_p0_remaining_batch.ps1 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

固定本地输出 `art/workspace/p0_remaining_batch_v1/`，其
`review.html` 将31款按16类集中列出正背预览及各资产 QA，
`p0_remaining_review_bundle.zip` 包含所有预览和对应生成/QA
JSON、材质 PNG、失败日志，可**一次性上传供集中审核**，
避免单独发31组截图。已成功的资产由流水线 SHA256 指纹和真实
QA 校验后复用；失败资产写入新的 attempt_NNN，不覆盖已有模型，
某一款失败不阻断其他31款。

**验证边界：** 目前只确认代码、预算表和静态契约检查。
31 款**尚未在用户 Blender 5.2.3 上实际执行**，没有真实
渲染、FBX/BLEND、QA 或最终美术验收证据。草木是封闭网格原型，
布棚是刚性片材，桥梁/平台碰撞仍为盒形粗代理；UV2/LOD/UE5
材质与可行走性没有验证。切勿将其写成正式
`HUMAN_APPROVED`、`UE_IMPORTED`、`IN_GAME_VERIFIED`。
保持木箱、货架、石材等9款原有结果冻结，NPC 训练暂停，
P0严格保持40款。


## 2026-11-10 最新交接 — 31款首轮实际出图与集中视觉审核

用户已上传 V1 `p0_remaining_review_bundle.zip` 进行统一审核。
`run_summary.json` 为31/31 `READY_FOR_REVIEW`、0失败；
逐份QA中的非流形均为0、UV1层、材质标签匹配。
本轮审核**12款可保留原型、19款需要修改造型**：
具体31项名单见
[P0_BATCH_VISUAL_REVIEW_2026-11-10.md](P0_BATCH_VISUAL_REVIEW_2026-11-10.md)。
这是首次批量真实本机输出的证据，原 P0 40款预算仍严格不变。

**代码层面的 V2 定点修复现已直接提交 main：**
自然石3/松2/竹1/灌木3/草3，双坡屋顶1，
过渡路1，布棚摊位A002、招牌、洞府、灵草2。
植物网格有闭合薄叶/弯曲草片并配套无Blender拓扑测试；
双坡屋顶验证侧面坡向，洞府和招牌检查原封堵/十字构件消失。
12个已审视觉原型以原 ZIP 的指纹+5份支持代码 blob SHA
安全复用（并重新读QA），19个修改项独立重新生成，
旧结果与失败日志不被覆盖。

**下一步用户只需再次运行同一条 P0 批量命令并上传一个新 ZIP**：

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_p0_remaining_batch.ps1 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

输出目录 `art/workspace/p0_remaining_batch_v1`，
`p0_remaining_review_bundle.zip` 会重新汇总V1保留项和V2新预览。
当前**尚未执行 V2 用户本机 Blender**，
不可将源码修改宣称为19款技术/视觉验收通过；
木箱、货架、旧摊位和石材仍冻结，NPC暂停，
UE5导入、专用桥梁碰撞/洞府通行及UV2另行验收。


## 2026-11-10 最新：P0第二次集中审核完毕，5款 V3 生成代码待本机复核

第二份 `p0_remaining_review_bundle(1).zip` 已实际核对：
31/31 `READY_FOR_REVIEW`、0失败，
12款来自 `attempt_001`、19款来自 `attempt_002`；
所有处理报告零非流形、UV有效、碰撞代理存在，
`quality_status=REVIEW_REQUIRED`。
62张正/背预览中**26款达到当前视觉原型可留用标准**；
仅两款松树、一款竹丛、两款灵草**尚需局部改进**。
详情：
[P0 V2 集中审图报告](P0_BATCH_VISUAL_REVIEW_V2_2026-11-10.md)。

新 V3 代码已在 GitHub main 定点修改 `tree`、
`bamboo`、`herb`，增加松冠不规则侧枝、密集竹节/披针叶、
灵草贴地阔叶丛与自然蕨形（去大土盘）。
新 manifest版本分组明确为**V1 12款、V2 14款、V3 5款**；
批次脚本对前26款仅在依赖 Git SHA、
上一批次源指纹、每项已保存的 QA 全部匹配时复用，
5款 V3 不使用 V2 旧预览。NPC继续暂停，
P0仍为40款，不改旧9款视觉原型。

下一步**只运行原批次命令一次**：

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_p0_remaining_batch.ps1 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

然后一次性上传 `art/workspace/p0_remaining_batch_v1/p0_remaining_review_bundle.zip`，
仅需复核5款 V3。**尚未收到 V3 Blender QA/预览**
不可将静态代码检查误写为已经视觉通过。
UE5引擎、Lightmap UV2、布棚/植被透明与风摆、
洞府/桥梁专用碰撞均未正式验收。


## 2026-11-10 最新阶段交接 — P0 40款视觉原型齐备，停止 Blender 单款迭代

用户第三次一次性上传 `p0_remaining_review_bundle(2).zip`：
`run_summary.json` 确认31/31 `READY_FOR_REVIEW`、0失败；
批次由12款V1(`attempt_001`)、14款V2(`attempt_002`)、
5款V3(`attempt_003`)构成。全部31份生成与处理报告已逐项
核对：0非流形、UV>=1、材质/PBR完整、
`mesh_cleanup.merge_by_distance_applied=false`、
盒形碰撞代理存在、两角度512px预览存在；证据与源参数相符。

五个V3资产（松树A001/A002、竹丛A001、灵草A001/A002）
均检查了正反图及与V2的对比。松冠从重复层叠变成疏朗云冠，
竹竿更密且有节叶，灵草从大土盘移至贴地莲座/外展羽叶；
**五款达到当前游戏原型美术的最低可用外观标准，视觉原型通过**。
仍有枝叶团块较规则、竹竿偏细、灵草叶形风格化的粗糙度，
但**不要再把时间用在这些原型细枝末节**。
完整审查证据与逐资产结论见
[P0 V3 最终集中视觉审核](P0_BATCH_VISUAL_REVIEW_V3_2026-11-10.md)。

**项目层结论：** 剩余31款已31/31自动QA通过、
31/31视觉原型可保留；加上之前9款历史视觉原型，
**P0 40款原型覆盖完成**。这是视觉原型阶段收尾，
**不是**正式 `HUMAN_APPROVED`、UE5导入或游戏内验收。
没有UE5工程或实际资产导入证据，ZIP也不包含FBX/BLEND，
不能确认引擎材质、LOD、UV2、光照或碰撞。

**下一步应转为技术整合，而非第四轮 Blender 出图**：
若有UE5项目，优先试点FBX/BLEND导入、PBR材质通道、
法线/缩放、Lightmap UV2，之后按木桥/洞府入口/
修炼平台特殊碰撞和可行走性开展UE测试；植被风摆、
草木材质和运行时性能另立技术任务。
NPC训练不重启，P0仍40款，旧9款与本轮31款原型暂时冻结。


## 2026-11-10 用户最终品质反馈：此前“40款视觉通过”仅为占位原型，不能当渲染图品质达标

用户明确反对之前“已经达到视觉目标”的表述：**这些程序化资产离
期待的渲染图仍很远**。该反馈**覆盖**此前三轮审核中“视觉原型
可保留”引申出的任何“美术已完成/应立即正式进入UE”的结论。

目前真实状态改为：
- 已完成技术占位原型40款、其中31款本地Blender QA有三轮批次实证；
- **最终美术品质未获用户接受**，目标渲染图的同镜头对照与材质/
  场景整体审查尚未进行；
- 既有原型和审核证据全部保留，供场景白盒搭建和以后替换使用，
  但不能自动签发正式资产`HUMAN_APPROVED`或UE5美术验收；
- 不要继续盲目写更多球、柱、板的随机变体，也不以“更强打光”
  代替真实建模/材质改进。

以 [渲染目标差距与验收口径修订](TARGET_QUALITY_GAP.md)
为新的美术执行依据：先确认用户认可的**具体渲染参考图**，
抽取相机、比例、主要资产、材质和氛围，在一个代表性场景/重点
资产上验证造型与材料品质，再按近中远景分级升级。
此前“冻结”仅指避免无目标的微调，不表示美术达到最终质量。
NPC仍暂停，40款预算不变。


## 2026-11-10 当前执行指令：目标图 A001 驱动的 Hero Shot，原型不是最终美术

**触发原因：** 用户认为现有40款程序化模型与所提供山谷坊市渲染图
相差太远，并进一步要求“在现有文档上修改，没有再新建文档”。
该决定**覆盖本文件先前所有“下一步直接 UE5 批量导入 / 冻结全部
美术已完成 / 再做几十款单件模型”的过时建议**。
历史 Blender 运行与QA证据不删除，但不当作最终风格达标证明。

**本轮已确认的参考画面：** 左侧木石商铺与复杂瓦檐、灰泥/窗棂/
灯笼，前方不规则风化石板路，中景商铺、布棚和生活杂物；
右侧木桥跨流水、石阶上山、松树/竹丛和嵌岩洞府，
远景瀑布、群峰与轻雾。柔和自然光，低饱和青灰岩/
褐木/灰绿植被，结构与地形融合。
参考图来自当前对话附件，**仓库中尚无已核实的图像文件链接**。

**下一次真正的生产任务：**
1. **同镜头白盒：** 用旧模型只摆大结构，定相机位置、街道/桥/
   山道尺度、前中远景体块，输出与参考图成对的第一版画面。
2. **Hero 升级：** 按可见度先做左侧木瓦商铺立面，再做旧石板路/
   桥与溪岸岩石、老松与岩壁洞府，补中景屋舍/布棚及真实旧化材质；
   不继续靠叠立方体/均匀球体生成40个所谓最终资产。
3. **成对艺术验收：** 提交原参考图和相机尽量一致的场景渲染，
   补 Hero 资产近景细节；按比例、结构、材质、细节密度、
   层次和光照逐项比较，**用户明确认可前不算目标美术通过**。
4. **资产/预算边界：** 原 P0 40 款仍作白盒和替换用占位；
   灯笼、陶罐、竹篮等新独立静态资产需求须评估P1/预算，
   不擅自挤入40款；没有UE5正式工程验收，先不宣称导入成功。
5. **工作方式：** 仅继续维护本交接、风格规范、资产清单、
   原生产线设计与已有质量差距文档；**不再新建文档**。
   NPC训练保持暂停，不调用未经用户批准的收费生成服务。

**本轮更新仅为既有文档内容，尚未创建 Hero Shot 场景、
没有新 3D 模型或同镜头渲染产物。**

## 2026-11-11 — Hero Shot PowerShell 测试流修复

用户第一次实际执行 Hero Shot 时，unittest 已输出首项 `... ok`，
但 PowerShell 5.1 将 Python verbose stderr 误处理成终止性
`NativeCommandError`，因此 Blender 未启动。已在现有
`run_valley_hero_shot.ps1` 中改为 `Start-Process` 独立捕获
stdout/stderr，并按进程 ExitCode 判断；静态测试新增回归保护。
修复已提交至 `main`，不要求用户手动编辑本地脚本。
**下一步：** `git pull --ff-only` 后重跑原 Hero Shot 命令；
只有用户主机实际测试和 Blender 渲染成功后，才能更新真实验证状态。

## 2026-11-11 — Blender traceback 完整捕获及输出目录日志白名单

用户第二次运行时，8项静态契约全部通过；随后 Blender 启动，
但其 stderr traceback 被 Windows PowerShell 5.1 误识别为
`NativeCommandError`，实际 Python 异常没有完整显示。
现已在现有启动器内改为 `Start-Process`，分别保存
`blender.stdout.log` / `blender.stderr.log`，合并
`blender.log` 并检查真实进程退出码。场景输出目录守卫同时允许
启动器创建的六类日志文件；回归契约增加到9项。下一次 pull 后
重跑同一命令：若还有 Blender 内部问题，脚本会给出完整 traceback
最后80行和日志路径，随后直接在仓库修复。尚未生成可审核渲染，
不能更新美术验收状态。

## 2026-11-11 — 半写实国风第一轮样板代码已提交，等待本机出图

用户确认采用“真实结构 + 艺术化自然剪影 + 半写实多尺度材质 +
国风低中饱和配色 + 柔和自然光”的执行方向。已在现有生产线内直接
修改，不新建美术方案文档、不改变P0资产清单/40款预算：

- `valley_hero_shot.py` 增加 `SEMI_REALISTIC_CHINESE_FANTASY`
  profile；木、石、瓦、灰泥、湿石、苔藓、布、植物和水使用独立
  roughness/bump/scale 配置；材质采用大/中/小三层变化；
- 松树叶簇从扁平 ico 球垫改为沿枝条方向的收尖立体叶簇；
- 山体近景轮廓改为不对称分层岩脊，石板路改为变宽、变长、
  变行距并嵌入地面的铺装，窗格加入深色凹入层；
- 日光加入克制暖色方向光，场景构建按阶段输出日志；
- `run_valley_hero_shot.ps1` 实时转发 Blender 新日志行，
  每15秒报告进程 CPU/RAM/运行时长，避免只显示启动提示而无反馈；
- 静态契约测试增至10项，覆盖风格 profile、材质键/参数对应、
  松针/山体形体和 Blender 实时进度日志。

本次是源码和静态契约升级，**尚未在用户 Windows/Blender 5.2.3
主机实跑**，不宣称目标图相似度通过、P0正式批准或UE5验收。
旧输出和旧模型不覆盖；P0 ID/40款预算不变；NPC训练仍暂停。

**下一步唯一命令：**

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_valley_hero_shot.ps1 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

输出会在 `art/workspace/valley_hero_shot_a001/<时间戳>_<短ID>/`，
集中包为 `valley_hero_a001_review_bundle.zip`。请一次性上传该 ZIP；
先检查两张同镜头图和场景审核页，再决定是否把该风格方法推广至其余P0资产。

**追加修订（同一轮样板）：** 商铺立面已由整块灰泥板改为门窗开口周围
独立墙板，窗洞阴影层后移至墙体凹入位置；近景岩体改为分层多边面岩脊；
FBX 导出按15个既有 ID 逐项打印进度。所有变更仍是未渲染候选。
