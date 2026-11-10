# P0 40 款美术资产 — 剩余 31 款集中生成与一次性审核

**范围：** `docs/art/ENVIRONMENT_ASSETS.md` 已确定的 40 款环境资产，
不包含 NPC、P1 或额外游戏背包/武器/道具。原有 9 款已看图的原型
**不重复生成**；剩下 31 款通过一个配置表、一套 Blender 生成器、
一份多材质 PBR 生成器及一个批量脚本完成第一次原型制作。

本页说明“代码已覆盖”不等于“31 款模型已经生成/验收”。只有在
Windows Blender 5.2.3 本机执行批处理后才能核对实际 FBX/BLEND、
纹理、UV、非流形边和渲染结果。游戏引擎中碰撞/可行走性与材质
需要单独验收。

## 资产预算

| 类别 | 剩余款数 | 脚本造型方向 |
|---|---:|---|
| 中小型岩石 | 3 | 卧石、立石、溪边散石 |
| 松树 | 2 | 老松与紧凑松冠 |
| 竹类 | 1 | 多竿竹丛 |
| 灌木 | 3 | 阔叶、疏枝、匍匐形 |
| 草丛 | 3 | 普通草、长草、溪畔草 |
| 墙体模块 | 3 | 灰泥木框、石砌、木栅 |
| 屋顶模块 | 2 | 双坡瓦顶、单坡屋顶 |
| 门窗模块 | 2 | 木门、木格窗 |
| 柱梁模块 | 2 | 柱础与柱、木梁支架 |
| 石板路模块 | 3 | 直路、转角、过渡 |
| 木桥 | 1 | 简易有护栏木桥 |
| 摊位 | 1 | A002 布棚交易摊 |
| 招牌 | 1 | 木制挂招牌 |
| 洞府入口 | 1 | 石门洞口与暗色后景 |
| 修炼平台 | 1 | 分层圆形石台、克制玉青阵纹 |
| 灵草 | 2 | 双类型化厚叶灵植 |
| **合计** | **31** | 已有视觉原型 9 + 新款 31 = **40** |

原有九款：山石 A001/A002/A003、石阶 A001/A003、普通/加固木箱
A001/A002、坊市货架 A001、木制交易摊位 A001。请勿把
历史测试候选 `ENV_STEP_STONE_A002` 算成新的 P0 模型。

## 代码入口

- `tools/art_pipeline/config/p0_remaining_assets.json`：31 款唯一 ID、
  家族/变体/尺寸以及严格 40 款预算。
- `tools/art_pipeline/blender/generate_p0_remaining.py`：
  16 个家族共用闭合基础几何、木材 UV helper、OBJ+MTL。
- `tools/art_pipeline/blender/p0_multi_pbr.py`：
  每类表面颜色与粗糙度/法线生成，材质通过 OBJ 的
  `P0_SURFACE_*` 标签保留；输出 BaseColor、Roughness、
  Normal_OpenGL 三张 PNG / 实际使用的每一类材质。
- `tools/art_pipeline/run_p0_batch.py`：
  顺序生成与加工，检查真实 QA，**不因单款失败中断其他资产**；
  每款独立日志、阶段检查点和尝试目录。
- `tools/art_pipeline/run_p0_remaining_batch.ps1`：
  Windows PowerShell 5.1/7 的一键入口（纯 ASCII）；默认打开
  全部资产的离线审核页面。
- `tools/art_pipeline/tests/test_p0_remaining_batch.py`：
  核对 ID/数量、16 类生成器、严谨的物理/材质 QA 契约、
  失败隔离、离线页面及一键入口。其他既有测试继续执行。

## 本地只需一次运行

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_p0_remaining_batch.ps1 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

输出统一保存在（gitignored）：

```text
art/workspace/p0_remaining_batch_v1/
  run_summary.json
  contract-tests.log
  review.html
  p0_remaining_review_bundle.zip
  assets/
    ENV_* / latest.json
    ENV_* / attempt_001/
      raw/                   # OBJ + MTL + generation JSON
      processed/             # front/back PNG, FBX, BLEND, QA JSON, PBR PNG
      generation.log
      processing.log
      *.stage.log
```

**集中审核方式：** 默认浏览器打开 `review.html`，按 16 类排列
31 款正反双图，直接展示失败项目；另外将同目录
**`p0_remaining_review_bundle.zip` 一次性上传到对话**，可连同
62 张预览、QA JSON、生成记录及失败日志一起集中分析。
ZIP 仅面向视觉/报告审核，不打包较大的 FBX 和 BLEND，后者仍在本机；
若希望审核引擎用模型，须在单独 UE5 环境验证。

若某款失败，**不调整其他已成功模型**；相同命令重跑时会按
流水线指纹及 QA 证据复用所有成功项，失败项进入新的
`attempt_NNN` 文件夹，不覆盖旧证据。只在完成或报告
失败后统一发回 ZIP，避免过去逐款截图—改代码—重跑的循环。

## 技术与艺术边界

- 这 31 款是 Blender 程序化首轮原型，而非扫描级精细模型。
  植被目前是封闭网格叶片/草叶，布棚是刚性薄布片原型；
  尚未制作双面透明叶片、风摆、布料模拟、独立 Lightmap UV、
  LOD、真实 PBR 烘焙或专用复杂碰撞。
- Blender 自动 QA 保证零非流形边、UV、尺寸、材质、基本
  碰撞代理及输出文件存在；不声称木桥能通行、洞府入口能穿过、
  灵草有采集互动或 UE5 里所有材质自动连线。
- 用户一次性完成视觉审核后，按**差异清单**做批量第二轮，
  不对不需要修改的模型继续反复雕琢。
- 不更改旧 9 款视觉通过原型，也不自动写资产注册表的
  `HUMAN_APPROVED`、`UE_IMPORTED` 或 `IN_GAME_VERIFIED`。
  不启动 NPC 训练，不使用付费模型服务。

**当前真实状态：** 31 款代码与配置已在仓库中；
尚未获得 Windows Blender 实跑、31 款真实产物或一次性美术审核结果。


## 集中审图 V1 结果与 V2 定点修复（2026-11-10）

已收到用户本地一次性生成的
`p0_remaining_review_bundle.zip`，内含31份生成/QA JSON和62张
正/反预览图；`run_summary.json` 中31项全部为
`READY_FOR_REVIEW`（0 FAILED）。独立检查每份 QA：
31/31 `non_manifold_edges=0`、`uv_layers=1`、
`mesh_cleanup.merge_by_distance_applied=false`；
31/31 `quality_status=REVIEW_REQUIRED`，仍有 UE5
Lightmap UV2、粗盒碰撞及材质通道待验证的统一警告。
完整逐款审图结论见
[P0_BATCH_VISUAL_REVIEW_2026-11-10.md](P0_BATCH_VISUAL_REVIEW_2026-11-10.md)：
**12款保留原型、19款需要修改**。原有9款历史视觉原型继续冻结。

**V2 已在 GitHub main 代码中定点修正19款：**

- 小型岩石3：更密但低面数的自然风化外形与非对称扁石比例；
- 松树2：偏枝和扁平针叶簇，不再叠三四个绿球；
- 竹1：竹节、分叉短枝、细长披针叶；
- 灌木3、草3：贴地多枝、单独薄叶与有弧度的草片；
- 双坡屋顶1：反转错误坡向，真实屋脊中央高于两侧屋檐；
- 石板过渡路1：由整齐矩形板变为收窄边缘配散石；
- 布棚摊位A002：由硬条形顶板换为有褶皱下垂的封闭薄布网格；
- 招牌1：去除不符合古朴坊市风格的十字符号，保留木匾及小八角章；
- 洞府入口1：移除堵门黑色实体、保留可见的开口轮廓；
- 灵草2：月叶草与羽叶灵草叶脉轮廓区别更明显，去盆栽式圆盘。

**V2 断点复用安全边界：** 此次明确标记12个已保留的资产
`visual_revision=1`，其余19个 `visual_revision=2`；
只在原 V1 指纹匹配、原处理器/PBR/木构件 helper 的五份 Git
blob SHA 完全匹配、且该款已有实际完整 QA 证据通过时，
复用那12款 `attempt_001`。任一条件失败则重新生成，
**绝不会将19款的旧 V1 视觉结果误判为 V2**。
新增闭合叶片/布片的纯 Python 边邻接拓扑测试，
以及洞府通口、双坡屋面、植物叶形、布棚材质结构的语义 QA。
这部分仍是 **GitHub 代码级/拓扑数学检查，尚待用户在 Blender 5.2.3 实测 V2**。

原批量命令不变：

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_p0_remaining_batch.ps1 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

该命令将在同一目录 `p0_remaining_batch_v1` 继续，
保留旧成果，原则上只为19个修改目标生成
`attempt_002`，完毕后自动更新统一 `review.html`
与单文件 `p0_remaining_review_bundle.zip`。
下一步仍只需**上传一个 V2 ZIP**。不得把代码修复当作
第二轮技术/外观自动成功或 UE5 验收。


## V2 一次性上传后第二次集中审核及5款 V3 定点修复（2026-11-10）

收到第二份 `p0_remaining_review_bundle(1).zip`。该包含
31份生成/加工 QA JSON、62张正反预览及逐材质 PBR，机器报告
31/31 `READY_FOR_REVIEW`、0 `FAILED`，恰有
12项 `attempt_001` 与19项 `attempt_002`；
每份 QA `non_manifold_edges=0`、`uv_layers=1`、
`collision_generated=true`，而且全部仍是
`quality_status=REVIEW_REQUIRED`。
**未附带 FBX/BLEND/UE5 工程，仍不能签发正式引擎验收。**

按图片视觉评审：**26款原型可保留（12款V1+14款V2），
5款需再改：两款松树、一款竹丛、两款灵草**。它们仍然有规整
分层、竹叶稀疏、灵草茎杆过直和土盘过显的问题。
具体逐款理由见
[P0 V2 视觉审核报告](P0_BATCH_VISUAL_REVIEW_V2_2026-11-10.md)。

已对 **仅此5款** 的生成器进行 V3 局部调整：
不规则松枝及宽针叶云冠、8根粗细错落带节竹杆与成簇叶片、
贴地阔叶/玉芽月叶草、外拱羽状蕨类，去掉大土盘。
将 31 款 `visual_revision` 固定为 V1 12、V2 14、V3 5，
加入真正的 V3 构件数量 QA 和旧 V2 文件指纹锁
`74a7a982f73fe28c9320a7acce7384f48f1d6a8971cc3540359cd2b74a71c27e`。
旧 V1 的SHA锁、五份加工/PBR依赖的Git blob SHA锁
以及已经存储的实际 QA 复核仍保留；只对V3 5款跑 Blender，
证据过期时才重新生成受影响款。

**唯一一键命令不变：**

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_p0_remaining_batch.ps1 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

本地固定目录 `art/workspace/p0_remaining_batch_v1/`；
脚本重新汇总全部31款的 `review.html` 和
`p0_remaining_review_bundle.zip`，统一上传一个 ZIP，
只需审核 **5款 V3**。V3 目前只有代码和静态/数学检查，
**尚未在用户 Blender 实跑**。现有26款视觉可保留，
仍不得自动改 `HUMAN_APPROVED`、`UE_IMPORTED`
或 `IN_GAME_VERIFIED`，NPC继续暂停。


## 三次集中审核后的阶段结论（2026-11-10）

第三轮 `p0_remaining_review_bundle(2).zip` 的
`run_summary.json` 确认31/31自动QA待审核、0失败，
且成功复用12款V1、14款V2，仅五个V3植物重生成。
逐份验证零非流形、UV、材质通道、盒形碰撞代理、
PBR PNG和正背图片均齐全。

五个V3植物在比较V2与V3正反面预览后，
**已达到程序化游戏场景原型级的视觉标准**；
V1保留12款 + V2保留14款 + V3通过5款 =
本批**31/31视觉原型可保留**。加已有9款历史原型，
P0 40款全部完成视觉原型覆盖；无需继续逐款
Blender 造型打磨。详细依据及未验收事项见
[P0 V3 最终视觉审核](P0_BATCH_VISUAL_REVIEW_V3_2026-11-10.md)。

**下一阶段不是美术出图：** 仍要对UE5资产导入、材质接线、
UV2/LOD、专用碰撞、桥梁/洞府穿行、植被风摆/性能另行
制定验收用例。不得将此视觉审核纪录当作正式
`HUMAN_APPROVED`、`UE_IMPORTED`、
`IN_GAME_VERIFIED`；玩家可用性与关卡场景整合尚未测试。
旧资产保持冻结；NPC继续暂停。
