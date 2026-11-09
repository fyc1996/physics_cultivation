# AI 3D 游戏资产自动化生产线设计

> **当前执行状态（2026-11-10）：** 本文档中的 v1.1 状态及部分「下一步」属于当时的历史里程碑。此后山石三型、石阶 A001/A003 已完成视觉原型审核，Blender 5.2.3 已用于新石阶试点，下一类为木箱。请优先以 [最新交接文档](ART_HANDOFF.md) 和 [逐次验证记录](PIPELINE_VALIDATION.md) 判断现状；正式 UE5 集成仍未验证。


**版本：** v1.1（2026-11-06本地校准修正）  
**状态：** 登记/语法7项检查通过；Blender 5.0.0 OBJ校准链实测完成，AI/UE未接入  
**关联规范：** [美术风格规范](STYLE_GUIDE.md)、[第一批场景资产清单](ENVIRONMENT_ASSETS.md)

## 1. 目标与边界

建立可追踪、可替换、逐步自动化的生产链：资产需求登记 → AI 概念设计 → AI 3D 初稿 → Blender 自动加工 → 质量检查 → 人工审核 → UE5 导入 → 游戏内验证。

这是开发期内容生产工具，不是游戏运行时依赖。游戏保持离线；外部 AI 服务仅在开发阶段生成素材，审核后进入本地资源库。

原则：
- 生成服务与后处理解耦，允许替换供应商。
- 每款资产有唯一 ID、风格版本、来源记录和状态历史。
- 原始生成结果不被加工结果覆盖。
- 自动检查只判断机器可验证的问题；风格与游戏内效果仍由人工确认。
- 先验证山石和模块化商铺，再批量生产 40 款 P0 资产。
- 不将未验证的脚本或引擎接口标记为端到端完成。

## 2. 仓库现状与技术边界

现有 UE 接入设计说明明确记录：正式 UE 工程尚未建立。因此首轮先实现独立 Python 注册表与 Blender 处理器；UE5 侧只定义导入契约，待工程与版本锁定后实现和验证。AI 服务仅用于开发期，不成为游戏运行时依赖。API 凭据不能进入 Git。

## 3. 架构

```text
STYLE_GUIDE + 基准图 + ENVIRONMENT_ASSETS
                  |
          Asset Manager / Registry
                  |
          AI Concept Generator
                  |
             人工概念审核
                  |
          3D Provider Adapter
                  |
           Raw Model Workspace
                  |
        Blender Static Processor
                  |
           QA Report + Preview
                  |
              人工审核
                  |
           Approved FBX
                  |
        Unreal Editor Importer
                  |
          In-game Verification
```

| 模块 | v1 状态 |
|---|---|
| Asset Manager | 已实现基础 CLI、JSONL 注册表和状态迁移 |
| Concept Generator | 由现有图像工具人工生成，自动接口待接入 |
| 3D Provider Adapter | 定义接口要求，尚未选定供应商 |
| Blender Processor | 脚本已提交，待 Blender 实机验证 |
| QA | 已实现基础几何检查与报告 |
| Human Review | 状态机支持 |
| Unreal Integrator | 仅定义边界；当前没有正式 UE 工程 |

## 4. 目录、命名与资产登记

建议目录：

```text
art/
├── references/
├── generated/concepts/
├── generated/raw_3d/
├── source/blender/
├── export/
├── previews/
├── reports/
└── manifests/asset_registry.jsonl
tools/art_pipeline/
├── cli.py
├── config/
├── providers/
├── blender/
├── unreal/
└── tests/
```

ID 格式为 DOMAIN_TYPE_VARIANT_NNN，使用大写字母、数字、下划线和连字符，长度 3–64。示例：ENV_ROCK_LARGE_A001、ARCH_MARKET_SHOP_A001。ID 创建后不因文件改名而改变；UE 静态网格可加 SM_ 前缀。

注册表路径：art/manifests/asset_registry.jsonl。每行是一份完整快照；创建和状态变化均追加，不回写旧记录。相同 asset_id 最后一行是当前状态。核心字段包括 schema_version、asset_id、category、asset_type、style_version、status、revision、dimensions_cm、references、source、output、review 和 history。

仓库 .gitignore 已排除部分模型格式；确定 Git LFS 或外部资源存储前，不应把大量原始网格、BLEND 和 FBX 直接写入普通 Git 历史。小型参考图、提示词、manifest 和必要报告可以版本管理。

## 5. 状态机与人工审核

```text
REQUESTED -> CONCEPT_READY -> CONCEPT_APPROVED
                                  |
                                  v
MODEL_READY -> PROCESSING -> QA_PASSED -> HUMAN_APPROVED
                                              |
                                              v
                                      UE_IMPORTED -> IN_GAME_VERIFIED
```

异常/返工状态：NEEDS_REVISION、FAILED、REJECTED。CLI 拒绝未定义的跨级跳转。REJECTED 为终态；重新制作时建立新资产版本或新 ID。

| 状态 | 含义 |
|---|---|
| REQUESTED | 需求登记 |
| CONCEPT_READY | 概念产物生成 |
| CONCEPT_APPROVED | 人工确认概念 |
| MODEL_READY | AI 3D 初稿就绪 |
| PROCESSING | Blender 加工中 |
| QA_PASSED | 机器检查无阻断项，仍待人工审核 |
| HUMAN_APPROVED | 人工批准进入引擎 |
| UE_IMPORTED | 已导入目标 UE 工程 |
| IN_GAME_VERIFIED | 已通过游戏内验证 |

审核点：概念图、3D 模型、UE 场景内效果。机器 QA 通过不能代替人工批准。

## 6. 分类生产策略

| 类型 | 生产方式 |
|---|---|
| 岩石、碎石、灵草、简单摆件 | AI 图片/文本转 3D + Blender 清理 |
| 商铺、民居、亭台 | AI 概念/多视图 + Blender 模块化组合 |
| 松树、竹、草丛 | AI 设计形态 + Blender/Geometry Nodes 变体，UE 使用实例化 |
| 地形、溪流、雾气 | UE Landscape、水体和环境系统，不强行转成独立 AI 网格 |
| 洞府、修炼平台 | AI 概念 + 模块化建模与结构修整 |

## 7. Blender 静态资产处理器

入口：tools/art_pipeline/blender/process_static_asset.py。支持 GLB、GLTF、FBX、OBJ（取决于 Blender 安装的 importer）。流程：检查文件；导入并拒绝骨架/非网格对象；应用旋转和缩放、合并静态网格；按目标最长轴等比缩放并保留比例；原点设为底面中心；合并极近顶点并重算法线；缺 UV 时 Smart UV Project；缺材质时创建中性占位材质；可选生成包围盒碰撞代理；渲染预览、导出 FBX、保存 BLEND 和 JSON 报告。

单位约定：处理器将源坐标解释为米，场景单位明确为METRIC、scale_length=1；FBX默认global_scale=1、apply_unit_scale=True，保留单位元数据。原100倍几何放大在回读中导致一米变百米，已修正。--fbx-scale仅为额外几何倍率。提供目标尺寸时只按最长轴匹配，不做非等比拉伸。**批量使用前必须在目标 UE 版本中通过 100 cm 校准立方体验证。**

限制：不支持骨骼、动画和复杂多部件装配；自动 UV 仅是初稿；盒状碰撞是粗略代理；v1 不生成 LOD、不烘焙贴图、不自动修复严重拓扑问题；已在Blender 5.0.0完成OBJ校准立方体导入/预览/导出/FBX独立回读；其他输入格式、复杂模型和UE内效果仍待验证。

## 8. 质量检查

自动检查：输入文件和格式、网格存在、尺寸非零、顶点/边/面数量、UV 层、材质槽、非流形边、碰撞代理和输出文件。

人工检查：风格一致性、造型比例、UV 接缝与贴图拉伸、材质观感、碰撞对玩法的影响、UE 光照和性能。

报告状态为 PASS 或 REVIEW_REQUIRED。有警告时仍可导出供审查，但不得视为已批准资产。

## 9. AI Provider 接口

v1 不绑定 Meshy、Tripo、Hunyuan3D 或其他供应商。未来适配器应提供概念生成、3D 生成、异步任务查询，并记录 provider/model、参数、提示词、文件路径、时间和许可信息。选型需比较商业授权、导出格式、纹理能力、限额、数据保留政策和 API 稳定性。

凭据仅从环境变量或本机密钥管理读取，不进入配置、manifest、日志或 Git。游戏运行时不调用这些服务。接口细则见 tools/art_pipeline/providers/README.md。

## 10. UE5 集成边界

当前没有正式 .uproject，v1 不提交未经验证的 UE Python 导入脚本。待工程和版本锁定后，使用 Editor Asset Import Task / Asset Tools 实现。首次验证必须包括 100 cm 校准立方体和带碰撞代理的静态网格，核对尺寸、材质、碰撞后再开放批量导入。细则见 tools/art_pipeline/unreal/README.md。

## 11. 两个试点

**A：大型山石**，ID：ENV_ROCK_LARGE_A001。验证 AI 单体网格、Blender 导入、尺寸归一、法线、UV、碰撞、预览和 FBX 导出。

**B：坊市商铺**，ID：ARCH_MARKET_SHOP_A001。先生成整体概念和正/侧/背视图，再拆屋顶、墙体、柱梁、门窗等模块；使用 Blender 组合，不直接把单张图转换成最终建筑。

两个试点通过风格审核、Blender 检查和 UE 校准后，才批量生产 P0 资产。

## 12. 本地入口与完成边界

从仓库根目录运行：

```bash
python tools/art_pipeline/cli.py --help
python -m unittest discover -s tools/art_pipeline/tests -v
```

Blender 命令见 tools/art_pipeline/README.md。v1 基础交付为资产注册 CLI、状态机、标准库测试、Blender 静态网格处理脚本。AI provider 待选型接入；UE importer 待正式工程和引擎版本确定后实现。不得将接口设计误报为端到端完成。

## 13. 本地验证记录

当前实测、产物位置、四项修复及剩余生产缺口见[资源生产验证](PIPELINE_VALIDATION.md)。校准立方体是技术样例，不是已批准的美术资产；未替代山石/商铺试点或UE校准。

## 14. 程序化山石本地试点（2026-11-09）

新增 `tools/art_pipeline/blender/generate_rock.py`：Blender 5.0 原生 ico sphere + 噪声形变，按固定 seed 生成可重复的山石 OBJ/MTL 与来源 JSON。它是免费的程序化灰盒，而非 AI 模型生成或已验收的正式资产。

新增 `tools/art_pipeline/run_rock_pilot.ps1`：Windows PowerShell 单命令批量生成 1–3 个山石，逐个调用旧 Blender 静态处理器，生成 FBX、BLEND、PNG 预览、JSON 报告、独立日志和批次汇总。输出独立存放到被 Git 忽略的 `art/workspace/`；不覆盖旧结果、不自动修改正式资产状态。

**尚未验收**：新山石脚本和 PowerShell runner 未在用户的 Windows/Blender 5.0 环境实际运行。以本地试点成功生成真实文件并人工检查为下一检查点。现有校准立方体的验证记录不能视为山石通过。

## 15. 类型化山石生成器 v3

第一批三款大型山石固定为：`ENV_ROCK_LARGE_A001` 卧石（flat）、`A002` 块石（block）、`A003` 立石（upright）。它们是不同用途的设计，不是单一椭圆岩石的 seed 微变体。

结构参数统一定义于 `tools/art_pipeline/config/rock_profiles.json`，由 Blender 生成器和 Windows runner 同时读取。数据明确包含各类型轴向比例、棱角度、上/下断面、倾斜量及目标尺寸。v3 runner 在同一次批处理中生成三个类别并创建离线 `review.html` 审核页面；未依赖云端服务。

审核门槛：三种预览轮廓一眼可区分，卧石矮而宽、块石厚而有断面、立石明显竖直；若任何两个类别视觉同质，退回参数设计。只有通过人工审核和后续 UE5 实机验证的模型才成为正式资产。目前 v3 未完成 Blender 5.0 实机运行，正式状态仍为试点待审。

## 16. 可移植程序化石材 PBR 初稿

山石 v3 造型辨识度已通过用户三列预览截图的人工检查；正式材质仍待验收。新增 `tools/art_pipeline/blender/rock_pbr.py`，以 Blender 5.0 自带 Python/NumPy 在 UV 平面生成四张可单独导出的 PNG：青灰石材 Base Color、局部苔藓 Base Color、Roughness、OpenGL 法线贴图。材质在 Blender 中映射到 Principled BSDF；按向上的面法线和噪声，少量面使用苔藓材质。输出贴图和质量元数据写入本地运行目录，附在 JSON 检查报告中。

**这些是程序化 PBR 输入贴图，不是高模烘焙后的工业级 PBR 扫描材质。** 目前没有真实几何 AO、置换和高质量裂隙细节；三维网格的低面数观感也不能单靠法线贴图完全修复。

`process_static_asset.py` 的 `--rock-pbr --texture-size 512 --texture-seed <整数>` 仅在山石生产阶段显式调用。Windows `run_rock_pilot.ps1` 自动验证四张纹理文件存在且不为空，并将预览与贴图链接集中放进 `review.html`。原有 `--prototype-rock-material` 继续为历史灰盒流程保留，两种材质选项不得同时使用。

正式导入 UE5 前必须将 FBX 与 PNG 作为独立资源导入，人工或经验证的 Editor 自动化负责正确连接 Base Color/Roughness/Normal；法线颜色空间使用 OpenGL 约定，与 UE 的绿通道方向要在点光源和斜面上校验。自动贴图生成、FBX 导出、材质重建和 UE5 导入验收是四个独立检查点，不能互相代替。

本阶段仅提交基础生成代码与静态契约测试，**尚无本地 Blender 5.0 PBR 实机输出及 UE5 集成证据**。先用一块卧石做外观审核，再扩展到块石和立石。

## 17. 连续苔藓遮罩与可移植合成贴图（PBR v3）

单块卧石的 PBR v2 预览确认了岩石颜色亮度明显改善，但苔藓出现整片三角形绿色硬边，未通过正式美术审核。根因是对多边形面整体分配 moss 材质，而不是在 UV 空间进行连续覆盖。

v3 增加基于 UV 三角形栅格化的遮罩。以共享顶点平滑法线估计坡面朝向，以归一化高度与三维空间噪声估计苔藓生长区域，生成一张 `MossMask` PNG。石材与苔藓 BaseColor 根据此遮罩合成最终 `BaseColor` PNG，因此 Blender 只需要一个 PBR 材质，降低 UE5 后续导入门槛。原石材/苔藓单独贴图、粗糙度和法线贴图均保留，共六张 PNG。

工程检查：本地批处理必须验证六张贴图存在且不为空，报告附 `moss_uv_pixel_fraction`。该值指有 UV 的纹理像素覆盖比例，非实物表面积，不能用于代替视觉验收。仍需验证贴图接缝、UV 海岛间 padding、法线方向和 PBR 视觉效果；不产生烘焙 AO、高模裂纹或 UE5 编辑器自动导入。先用卧石单任务审查 v3 苔藓，再扩展到块石和立石。

## 18. 第二类场景资产试点：模块化石阶 / 山道石板 v1

**目标：** 在山石的自动化生成、PBR、审核流程基础上，新增“有实际行走用途”的石阶生成器，验证模块化地表资源生产是否可以复用同一条流水线。

正式 P0 清单 `ENVIRONMENT_ASSETS.md` 的石阶预算为 **2 款**（整批 P0 总数 40），而这里先进行 **3 款实验性原型**：

| 资产 ID | 原型 | 目标尺寸 (cm) | 生产目的 |
|---|---|---|---|
| `ENV_STEP_STONE_A001` | `flat_step` 单级平石阶 | 140×80×22 | 验证顶部可踩踏、边缘磨损 |
| `ENV_STEP_STONE_A002` | `block_step` 厚重块石阶 | 160×90×38 | 验证高差和厚度 |
| `ENV_STEP_STONE_A003` | `broken_slab` 破损旧石板 | 150×85×18 | 验证角部破损，暂作为可选原型 |

待样品评审后再选定进入 **2 个正式 P0 名额**的模型，第三款不会自动提高 P0 数量。

**程序化建模思路：** 使用 16 点切角矩形轮廓的四层闭合环带构建静态网格；顶层为整体水平面（游戏可行走面积），仅让顶缘倒角、石块侧面和破损角产生随机风化。所有几何参数由 `config/stone_step_profiles.json` 提供，确保高宽深和朝向一致（X 宽、Y 深、Z 高，前缘为 -Y）。新脚本 `blender/generate_stone_step.py` 保存 OBJ/MTL 与记录顶面法线、面积、非流形边等的 JSON 元数据。

**材质复用：** 旧 `rock_pbr.py` 新增 `surface_preset=stone_step`，保留岩石 PBR 6 贴图输出与原始 `rock` 预设默认行为，石阶将苔藓强度压至原来的约 28%，避免整片覆盖可走石面。复用通用 `process_static_asset.py` 的 Blender 导入、法线、UV、碰撞代理、预览及 FBX/BLEND 导出。

**一键脚本与验收：** `run_step_pilot.ps1 -Count 1 -Seed 42 -RunTests` 首先只生成 A001；脚本检查输出文件、模型拓扑、水平顶面、目标尺寸偏差、UV、碰撞、6 张 PBR PNG 和生成器版本，输出独立审核页。人工检查：能一眼认出石阶，顶面平坦，前缘明确，侧面自然风化，拼接边界不过度变化；后续 UE5 需要实测角色踏步、坡差及实际碰撞，不能将 Blender 表面水平等同于游戏通行成功。

**当前状态：** 已提交代码、参数及静态测试，**未在用户 Blender 5.0 实机运行**，也未将任何石阶注册为 `HUMAN_APPROVED`。第一检查点是 A001 本地运行与单图审核。
