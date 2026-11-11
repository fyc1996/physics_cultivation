# AI 3D 游戏资产自动化生产线设计

> **当前执行方向（2026-11-10）：** 用户已经提供并确认山谷坊市目标渲染图 A001。此前 P0 40 款只达到**技术占位/基本轮廓原型**，与目标画面差距明显，最终美术品质**未通过**。现在优先建立参考图驱动的 Hero Shot 场景和同镜头质量验收，不再继续单件灰背景模型的无目标批量迭代。本文 v1.1 技术历史记录保留，不再代表当前生产优先级；最新依据见 [美术风格规范](STYLE_GUIDE.md)、[场景资产清单](ENVIRONMENT_ASSETS.md) 与 [交接](ART_HANDOFF.md)。尚无正式 UE5 集成验收。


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

## 19. 山谷坊市目标图 A001：Hero Shot 优先的生产闭环（2026-11-10 更新）

**本章节覆盖本文件较早“优先批量生成40款”与“单件512预览通过即可结束美术原型制作”的历史流程描述。**
用户已在对话中提交目标渲染图，具体构图与美术标准见
[STYLE_GUIDE.md](STYLE_GUIDE.md)；参考图**尚未确认已作为仓库文件保存**，
不能使用虚构的引用路径。现有 P0 共 40 款不增不减，
31 款批次零非流形等技术 QA 的实证保留，但**美术品质与目标图之间的落差仍需补齐**。

### 19.1 设计输入与资产分工

从这张目标图逆向拆解**可复用的模块和独立环境任务**，不直接按图像一键转成
一整张不可编辑的 3D 板片。主要可见元素按镜头拆为：

| 镜头位置 | 重点对象与预期改进 | 制作层级 | 可复用的 P0 原型 |
|---|---|---|---|
| 左前景 | 两层木结构商铺门面、深瓦檐/瓦脊、窗格、灰泥、店招、灯笼、木架 | Hero | 墙/屋顶/门窗/柱梁与招牌的尺寸占位 |
| 中景街道 | 多栋店铺立面、布棚摊位、台面陶罐、篮筐与货物、错缝石板路 | Hero/Mid | 木摊位、货架、木箱与石板路模块基础 |
| 右侧临溪 | 栏桥与桥台、流动溪面、湿润岸石、草与苔藓、连通的台阶 | Hero/Mid | 木桥、溪石、台阶占位；水面需场景系统 |
| 右侧山坡 | 顺坡石阶、嵌入岩壁的可见洞府开口、自然老松/竹丛 | Mid/Hero | 洞府开口、山石和植物外形占位 |
| 远景 | 连绵高峰、峭壁、瀑布、山谷云雾与较暗远林 | Background | 低成本山体占位；地形/雾/瀑布需场景系统 |

**非 P0 新静态资产的表现元素**（灯笼、陶罐、竹篮等）先作为镜头级
dress-up 需求记录；若需要独立可交付模型，应显式评估原 P1/新增预算，
不得偷偷改写 P0 40 款额度。多次实例化既有模型不计为新增款式。

### 19.2 生产顺序：先对齐画面，再批量推广

1. **参考镜头锁定：** 对目标图标注消失线、相机大致高度、视角、
   前中远景对象分层、道路与溪流动线、建筑与松树位置。
   将这些相机和可见性约束作为概念图/模型的实际制作输入。
2. **白盒相机和尺度：** 先在 Blender/可用的 UE 场景里用已做的
   占位资产摆出同构图的街道、桥、建筑、山石、远山轮廓；
   拍一张同相机基线图。这里**允许继续使用旧模型作占位**，
   不将其误称成最终美术。
3. **Hero 资产升级：** 首先处理近景建筑立面/屋瓦檐口、
   石板路与路边岩石、木桥、主老松；其次为山体洞府/中景建筑、
   竹林与摊位补充可信的结构和手工制作痕迹。
   近景允许半自动建模/Geometry Nodes/授权纹理或人工调整，
   不强求仅用原始立方体/圆锥程序造型，不默认采购付费外部服务。
4. **材质与场景合成：** 按镜头距离改善瓦、旧木、青灰石、苔藓、
   灰泥、布料、植物；加入道路污渍/石缝与溪水湿润边界。
   配自然柔光、山谷雾、远山和适度的人文摆件，避免
   用偏暗灯光掩饰简单模型。
5. **同镜头 A/B 审核：** 将参考图和新渲染**并排**，检查
   轮廓/比例、古建筑工艺、自然植物与山石、材质旧化、生活化密度、
   光照、空间层次及画面气质。把最明显的差距按画面影响排序，
   一轮集中修复，而非每完成一款就截图或为40款盲目重复生成。
6. **推广条件：** 只有用户确认**至少一个具有代表性的山谷坊市镜头**
   已显著接近参考图后，才把经验证的模块、材质与生成方式推广到
   其他 P0 资产，且按 Hero/Mid/Background 级别分配细节。

### 19.3 将自动 QA 与视觉目标分开，避免重复错误

| 门禁 | 输入 / 证据 | 能确认 | 不能确认 |
|---|---|---|---|
| 技术 QA | 网格/UV/材质/FBX/BLEND/尺寸/零非流形/JSON报告 | 可用于下一步复核的网格产物 | 是否像目标渲染图 |
| 单资产外观 | 三视图/转台/材质局部放大图 | 资产工艺、轮廓、贴图细节 | 场景构图与整体氛围 |
| Hero Shot 场景 | 参考图 + **同机位、近似构图**的场景渲染图 | 建筑、树石、水体、街道的整体画面质量 | UE5 性能/可走/实际操作 |
| 引擎验收 | UE5 实际项目中的导入、碰撞、UV2、LOD、材质检查 | 能用于引擎与关卡的技术状态 | 用户是否满意最终美术品质 |

**硬性退出条件：** 缺目标图的同镜头对比或用户明确认为差距仍大，
就不能写“美术达到最终质量”“40款 Hero 品质通过”或自动推进
`HUMAN_APPROVED`。用户确认的参考图品质优先于孤立的 P0
`READY_FOR_REVIEW` 记录。

### 19.4 当前边界与下一交付

当前只有**目标图 + 已有占位模型/历史QA**，
尚未生成经过审核的同镜头高质量 Hero 场景；
不声称已完成建模升级、材质旧化、风格一致性验证或 UE5 引擎通过。
下一可交付应是**同一场景机位的布局图与重点资产差距清单**，
随后是实际的首版高质量 A/B 场景渲染，而不是新写一堆独立文档。
本章、`STYLE_GUIDE.md`、`ENVIRONMENT_ASSETS.md` 和 `ART_HANDOFF.md`
作为唯一持续更新的执行依据；旧验证报告保留历史事实。

### 19.5 首轮实现进度：A001 可编辑 Hero Shot 场景代码（2026-11-11）

已新增**生产代码**而没有增加阶段文档：`tools/art_pipeline/blender/valley_hero_shot.py`
会在同一相机/同一画幅先生成空间白盒，再用新的手铺瓦片屋顶、
灰泥木构/门窗、前景破旧石板路、木桥、溪流与湿石、真正的洞府拱口、
不规则松枝/竹子和远峰谷雾构建首版场景。
它不覆盖旧P0源原型；输出的**15个既有P0 ID** 的独立
`SM_<ID>_HERO_CANDIDATE.fbx` 是可替换的**几何候选**，
不等于经烘焙 UE5 PBR/UV2 或正式注册表批准。
脚本同场景导出`scene_hero.blend`、两张同机位PNG、
`review.html`和`valley_hero_a001_review_bundle.zip`。
命令为：

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_valley_hero_shot.ps1 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

可选 `-ReferenceImage '<本地用户原始参考图路径>'` 将真实参考图
**复制到该批次目录**并在 review.html 同屏展示，不指定也能完成
模型和双阶段预览。参考图片目前仍来自对话附件，不能称已入库。
出错只影响本次隔离的`art/workspace/valley_hero_shot_a001/<批次>`，
不会污染旧批次或状态机；`-RunTests`调用无需 Blender 的代码与P0预算测试。

**当前证据仅为GitHub代码、Blender5.2 API核对与静态契约检查。**
真实模型、材质观感、同镜头相似度、全部15个FBX、可走碰撞及UE5
仍需用户Blender运行后查看ZIP才能判断。场景里陶罐/灯笼等只是
局部布景几何，没有被默默计入新的P0资产款数；如果日后独立交付
这些道具仍应按原P1预算管理。后续先审核**一镜头**，再扩大到40款；
不承诺仅靠本轮程序几何已达到原图的半写实电影级品质。

## 2026-11-11 半写实 Hero 样板实现约束

现有参考图驱动 Hero Shot 继续作为首轮风格验证入口，不另建平行流水线。
当前实现把“造型”和“材质”分开控制：建筑结构与屋瓦沿用可追溯的 P0 模组；
道路使用变化的独立石板；树冠使用方向性收尖叶簇；山体使用分层岩脊；
材质按木、灰泥、瓦、干石、湿石、苔藓、布、植物和水分别定义粗糙度、
微表面强度与尺度，再叠加大/中/小三档纹理变化。

生成器必须保留原 P0 ID、尺寸/来源证据和非破坏输出；Hero 场景装配 FBX
仍是带原 ID 来源标签的候选，不能冒充按原模块尺寸归一的 drop-in 资产。
自动 QA、静态契约和运行成功只证明技术执行，不证明半写实艺术品质；
必须在用户本机渲染后与目标图同镜头对照，再决定是否推广到其余资产。
