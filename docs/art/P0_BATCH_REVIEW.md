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
