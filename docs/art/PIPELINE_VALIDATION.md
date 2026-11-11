# 资源生产工具本地验证

2026-11-06。本次从origin/main同步tools/art_pipeline的7份原始文件，再修复实测阻断；没有调用收费生成服务，没有启动NPC训练。验证设备为本机Blender 5.0.0（a37564c4df7a）。

## 能否用于生产

**目前可以用来登记资产需求，并将已有静态网格加工为可供审查的预览、FBX与BLEND；尚不能从一句描述自动生产并交付UE游戏资产。** 本轮只用校准立方体证明基础流程，山石、模块化商铺和复杂材质尚未验收。

| 环节 | 实测或现状 |
|---|---|
| 资产登记与状态机 | 原6项测试通过；使用独立测试注册表，不污染正式资产登记 |
| Blender入口 | 原文件混入Markdown说明导致SyntaxError，提取为合法Python并增加语法回归检查；共7项测试通过 |
| OBJ→处理→预览/导出 | 100 cm校准立方体在Blender 5.0.0成功输出PNG、FBX、BLEND和JSON报告 |
| 渲染兼容性 | 原BLENDER_EEVEE_NEXT在本机5.0无效，改为查询可用Eevee引擎 |
| 尺寸 | 原导出回读为100米，修正默认几何倍率和单位设置后，FBX独立回读为1×1×1米 |
| 碰撞命名 | 原UCX_SM_ASSET_00与实际网格名称不符，现为UCX_SM_TEST_CALIBRATION_100CM_00，尺寸回读一致 |
| UV和材质 | 回读均存在；生成Smart UV产生REVIEW_REQUIRED，仍需人工检查 |
| AI概念图与3D初稿 | Provider接口说明，无实际适配器/生成调用 |
| UE导入与场景使用 | 本地未找到.uproject，未作UE内尺寸/碰撞/材质测试 |

## 本机产物与复核

目录：`art/validation/pipeline-smoke/`，由局部忽略规则保存为本机验证材料。

- 输入：`calibration_cube.obj`，明确为程序构造的一米立方体，未冒充AI生成资产。
- 修复后输出：`cube-fixed/SM_TEST_CALIBRATION_100CM.fbx`、同名`.blend`、`cube-fixed/previews/TEST_CALIBRATION_100CM.png`。
- 处理报告：`cube-fixed/reports/TEST_CALIBRATION_100CM.json`；回读结果：`fbx_roundtrip_fixed.json`。
- 原错误输出保留于`cube/`和`fbx_roundtrip.json`，用于对照100倍偏差。
- PNG已打开检查，显示正常立方体；不作为风格或正式资源验收。

[工具README](../../tools/art_pipeline/README.md)列出运行命令。[独立FBX验证脚本](../../tools/art_pipeline/tests/verify_calibration_export.py)通过实际重新导入验证尺寸、UCX命名、UV/材质与原点；这不替代UE里的100 cm校准。

最初登记测试受沙箱系统临时目录权限影响，将TEMP/TMP指向项目验证目录后6项通过；这是测试环境问题。Blender需要可启动本机图形程序的运行权限。旧语法及尺寸/碰撞问题均先复现失败再修复验证。

## 继续制作前的缺口

1. 准备真实输入：可人工建模，或另行选定并接入AI概念/3D服务。现有Provider目录只有协议说明。
2. 完成山石与商铺试点：逐项检查造型、比例、UV、贴图、碰撞和面数。立方体验证不能覆盖GLB/GLTF/FBX输入、复杂多物体/材质及动画。
3. 例子配置尚未自动接入处理器；面数阈值未形成实际阻断，LOD、贴图烘焙和严重拓扑修复未实现。CLI状态登记与产物没有自动关联，状态名不等于质量证明。
4. 建立并锁定UE工程与版本，再实现导入流程，验证一米立方体与一件实际静态网格的尺寸、碰撞、材质和运行表现。

模型当前保持暂停。下一步可以先用人工或已有静态模型做小型灰盒；是否接入生成服务、选择供应商或批量生产需要另外确定，不由本次验证自动执行。

## 2026-11-09 — 用户本机程序化山石试点（新增记录）

用户从 Windows PowerShell、仓库目录 `D:\AI\physics_cultivation` 实际执行：

```powershell
git pull --ff-only
.\tools\art_pipeline\run_rock_pilot.ps1 -Count 1
```

提供的终端日志显示 Blender 5.0.0，山石任务 `ENV_ROCK_LARGE_A001`，seed=42；输出 `Completed 1/1; failed 0`，状态 `Ready for manual review`。批次目录：

```text
art/workspace/rock_pilot_20261109_212241_d16c9e/
```

脚本已校验原始 OBJ、处理后 FBX/BLEND、PNG 预览及 JSON 质量报告的存在，进程返回成功。此前的校准立方体验证与本次用户报告的山石完整链路运行是不同测试，不应混淆。

**证据级别：用户提供的控制台日志。** 当前对话没有直接访问该 Windows 文件夹，也没有打开用户的 PNG、JSON 报告或 FBX，因此**不能确认外观、拓扑数值、法线、UV 观感、材质质量、碰撞适用性和 UE 导入结果**。本次自动化生成的是程序化灰盒山石，而非 AI 3D 服务生成的最终美术资产；正式注册表审核状态没有变更。

**下一检查点：** 用户预览 PNG 与报告 JSON，确认视觉/技术问题；随后运行 `run_rock_pilot.ps1 -Count 3 -Seed 42` 验证三种变体的批处理、失败隔离和集中审核。若接入正式资产注册表，应在质量门禁通过后再由人工显式批准，不得由脚本自动标记 `HUMAN_APPROVED`。

## 2026-11-09 — 山石预览首次人工反馈与修订

用户提供了程序化山石 `ENV_ROCK_LARGE_A001.png` 截图。可见：造型圆润且细碎、颜色泛白、模型在画面中偏小，缺乏青灰石材与苔藓层次。**本轮美术审核不通过，需要修改**。这是外观判定，不代表 Blender 生成/导出的技术链失败。

针对这一反馈，提交以下静态代码修订：

1. `blender/generate_rock.py`：降低高频噪声、加强整体宽大体块与倾斜岩面轮廓，使用灰青/苔绿参考色。
2. `blender/process_static_asset.py`：降低预览灯光能量、增大模型画面比例、加入仅用于预览的中性地面；新增仅限试点的 `--prototype-rock-material` 显式材质覆盖以排除 OBJ/MTL 重导入后色彩丢失的影响，并在报告中记录材质槽名称。
3. `run_rock_pilot.ps1`：试点自动开启上述材质开关；生产资产默认不覆盖材质。

**验证状态：待用户本机重新运行。** 本轮只是依据截图进行代码修正；未获得新版 PNG、报告及 FBX 复核，不将新版标记为已通过。材质仍为简单灰盒占位，不是最终 PBR 纹理；UE5 校准仍待进行。

## 2026-11-09 — 三块山石批量预览审核与 v3 类型化调整

用户提供了分别标记为 `ENV_ROCK_LARGE_A001`、`A002`、`A003` 的三张 v2 预览图片。三张图外观均为低矮、圆钝、表面覆盖较多绿色的同一类石块；虽能作为程序化灰盒原型，但不足以作为三款互相区别的 P0 大型岩石正式资产。现有证据是三张 PNG，本轮没有附带这批的完整进程日志、FBX 回读报告。

决定：**批量展示能力可作为试点验证；独立造型辨识度与正式美术验收不通过。** 不再仅增加 seed 继续批量生产。

本轮 v3 仓库改动：

- `tools/art_pipeline/config/rock_profiles.json`：分别定义 `flat` 卧石、`block` 块石、`upright` 立石的外形比例、断面剪裁、目标尺寸和用途。
- `tools/art_pipeline/blender/generate_rock.py`：新增 `--rock-type`，根据类型决定主体结构，seed 仅用于次要细节；在来源 JSON 记录类型与配置。
- `tools/art_pipeline/run_rock_pilot.ps1`：`-Count 3` 固定按卧石/块石/立石生成，读取同一份 JSON 尺寸配置；产出一页离线 `review.html` 供集中审核。
- `tools/art_pipeline/blender/process_static_asset.py`：把试点苔藓阈值收紧，避免过度覆盖。仅作用于显式启用的原型山石材质选项。
- `tools/art_pipeline/tests/test_rock_profiles.py`：新增纯 Python 的配置边界与不同基本外形比例检查。

**验证边界：** 三类配置结构与脚本调用关系已进行静态检查；本轮没有本地 Blender 5.0 运行机会。新增测试文件需要由用户本机运行，v3 输出需要重新审核。必须区分形态上的三类设计与实际最终模型，不能仅凭配置认定美术合格。UE5 仍未开始。

## 2026-11-09 — v3 三种岩石集中预览：轮廓审核通过

用户提交了一张 v3 `review.html` 的三列浏览器截图：`A001 flat`、`A002 block`、`A003 upright` 同时可见，报告链接下方均显示 `REVIEW_REQUIRED`。可直接从截图确认：

- A001 卧石：低矮、横向延伸；适合溪边、路边。
- A002 块石：体积厚实、棱面更明显；适合坡地、岩堆。
- A003 立石：高瘦、竖向轮廓明确；适合山道和洞府入口。

**结论：v3 三种类型的轮廓辨识度通过；此前仅换 seed 导致的同质化问题得到改善。** 截图能证明集中预览页面可使用，但没有随图提供新版完整进程日志、FBX 回读文件或 QA JSON，因此不能从 `REVIEW_REQUIRED` 字样推断具体各项检查通过；也不等于 P0 正式美术资产获批。

**仍未通过正式美术标准：** 面片感明显、缺真实石材纹理与裂隙、苔藓仍为色块，材质不是经过烘焙和 UE5 验证的完整 PBR 资源。正式资产登记表尚未授权标记 `HUMAN_APPROVED`。

**预览/审核页的小问题：** 块石和立石画面背景出现大面积深色三角边界，预计由预览地面平面尺寸不足造成；页面岩石类型分隔符疑似 Windows PowerShell 5.1 文本编码显示异常。已将预览地面扩大、将审核页中非 ASCII 字符转为 HTML 字符实体；**仅为代码修正，尚待下次批处理实测**。不要求用户为了这两项展示问题立刻重跑已通过的 v3 轮廓审核。

下一阶段优先建设可导出的石材 PBR 材质（Base Color、Roughness、Normal，必要时 AO）及相应质量检查，再做 UE5 导入尺寸、材质、碰撞验收。单纯提升 Blender 预览着色不能算 UE 可交付材质。

## 2026-11-09 — 山石 PBR 贴图 v1 开发，待本机验证

上一轮用户截图已经证明 v3 卧石、块石、立石的轮廓区分达到灰盒要求。其表面尚缺石材纹理和真实凹凸细节。本轮在 GitHub 新增程序化 PBR 贴图生成模块，并接入现有 Blender 加工器、Windows 批处理及离线审核页面。

输出约定：每块石头生成 **4 张独立 PNG**（Stone/Moss Base Color、Roughness、Normal_OpenGL）；在 Blender 材质节点中关联贴图并记录路径至报告。批处理必须确认四个纹理文件存在且非空，否则判任务失败。使用 Blender 自带 NumPy，不接入云服务、不消耗 AI API 额度。旧灰盒材质开关保留，但与新 PBR 开关互斥。

**当前证据：仅仓库代码提交与接口/配置静态核对，尚无 Windows Blender 5.0 的 PBR PNG、预览或 FBX 回读。** 新生成贴图只是 UV 空间程序化合成，不是几何烘焙 AO、没有置换或真实高模裂纹，也不能单凭生成贴图就判定为半写实成品。后续必须检查颜色空间、UV 接缝、法线绿通道方向以及 UE5 正式材质重建。

下一检查：用户先运行 `run_rock_pilot.ps1 -Count 1 -RunTests`，审核新输出预览与质量报告，确认单块 PBR 表现后再批量三款。

## 2026-11-09 — 首张 PBR 卧石预览审核及材质 v2 代码修正

用户提交 `ENV_ROCK_LARGE_A001 flat` 的本地 PBR `review.html` 预览截图。模型轮廓仍为已接受的宽矮卧石，表面相比纯灰盒出现了更多明暗纹理，但图中**石材整体偏暗、纹理混浊、苔藓呈深色斑块，主体占画面比例略小**。

**判定：程序化 PBR 预览产生成功（来自用户截图）；美术效果暂不通过；未检查实际四张 PNG 像素、FBX 材质连接、JSON QA 内容或 UE5 导入，因此不能视为资产最终验收。**

经代码分析，v1 生成的石材 Base Color 以较低的 sRGB 数值（约 0.25–0.29）为中心，可能是材质变暗的主要原因之一。这不能只通过提高 Blender 灯光修复，因为输出 PNG 在 UE5 中仍会较暗。改进版修改：

- `rock_pbr.py`：青灰色 stone Base Color 提高到以约 0.44/0.49/0.48 为中心；苔藓材质颜色提亮；添加有限的扭曲沉积层纹理并降低大块深色噪声对颜色的影响；法线细节略加强；苔藓分布阈值适当放宽；在 QA JSON 记录各张贴图的 RGB 均值、范围与 `procedural_uv_maps_v2` 版本。
- `process_static_asset.py`：仅在 `--rock-pbr` 预览下稍微收紧正交镜头、调整瞄准高度，并增加柔和补光，灰盒和通用模型的原有预览设置不变。
- `run_rock_pilot.ps1` 与测试：同步期待的生成器版本，避免新版本 PNG 被旧检查规则拒绝。

**验证边界：本次提交只针对上述视觉审核进行代码修正；新版还未在用户 Blender 5.0 上运行。** 这些纹理仍是 UV 空间合成的示意 PBR，并非高模烘焙、照片材质、扫描素材；石面是否达到半写实标准，需要再次检查新预览与材质细节。暂不批量重做另外两块，也不更新正式资产验收标记。

## 2026-11-09 — PBR v2 卧石预览：石材亮度通过，苔藓面片感未通过

用户提交新的 `ENV_ROCK_LARGE_A001 flat` 离线审核页截图。石材从上一版过暗状态恢复为可读的青灰色，卧石外形保持稳定；但表面苔藓呈明显三角形、多边形绿色色片，与半写实国风山石不符。此截图可以证明 PBR 预览曾成功生成，却不能证明 FBX、贴图和 UE5 材质验收已通过。

**本轮造型通过、石材明暗基本通过；苔藓覆盖方式和正式美术验收不通过。** 根因是原 `rock_pbr.py` 对每一个 mesh polygon 的 `material_index` 整片选择石材或苔藓材质。调色无法消除沿三角面产生的硬边。

### PBR v3 代码修复（待实机）

1. 使用 UV 三角形栅格化，把根据顶点平滑坡度、离地高度和连续三维噪声计算的苔藓覆盖写入独立 `MossMask.png`，不再按整个多边形选择绿色材质。
2. 输出六张 PNG：`Stone_BaseColor`、`Moss_BaseColor`、`MossMask`、`BaseColor`（已混合的最终颜色）、`Roughness`、`Normal_OpenGL`。一个 Blender PBR 材质引用合成的 BaseColor、Roughness、Normal；原石材/苔藓分层和遮罩保留以备后续 UE 材质迭代。
3. 批量 PowerShell 脚本检查六张纹理均存在、非空，打开 `review.html` 可以单独查看遮罩和合成颜色。
4. 更新静态契约测试，生成器版本标记为 `procedural_uv_maps_v3`，记录 `moss_uv_pixel_fraction` 和遮罩算法。

**验证边界：本次仅提交了代码与接口静态检查，还没有用户本机 Blender 5.0 的 PBR v3 PNG、预览或 FBX 复核。** UV 栅格化边缘和接缝暂未做充分的 gutter/dilation 处理，仍需审查；该版本不是自动烘焙高模 AO 或正式 UE5 材质。下一步只重跑卧石一个任务，先确认绿色不再呈三角形。

## 2026-11-09 — PBR v3 连续苔藓遮罩：卧石截图审核

用户上传了 `ENV_ROCK_LARGE_A001` 的新 Blender 预览 PNG。图像显示：此前沿多边形面的硬边绿色苔藓区域已大幅减少，当前为过渡较柔和的不规则绿色斑驳，青灰色主石材亮度也比 PBR v1 可读。卧石的轮廓没有明显改变。

**阶段结论：** 对“苔藓不再按整面三角形涂色”这一单项验收目标，**根据预览截图基本通过**；可作为后续块石/立石测试的 PBR 材质原型。**正式美术资产仍未通过：** 石纹略模糊、苔藓存在云雾状涂抹感，部分岩面大面片感明显，尚无 UE5 材质/导入、UV 接缝、贴图像素或完整 QA JSON 的独立核验。截图证明视觉效果变化，不能等同于所有输出文件和技术质量项验收。

**下一检查点：** 在用户本机执行 `run_rock_pilot.ps1 -Count 3 -Seed 42 -RunTests`，确认 flat/block/upright 三种轮廓都能使用同一 PBR v3 生成流程；提交三列 `review.html` 截图做集中材质一致性审核。不要在正式资产注册表中自动标注 `HUMAN_APPROVED`。

## 2026-11-09 — 第二类资产：石阶 / 山道石板 v1（代码阶段）

在首批三款山石的造型及材质集中预览通过原型阶段审核之后，建设第二类资产生产流程。继承已有的一键 Windows → Blender 5.0 → OBJ → 通用处理器 → PBR → FBX/BLEND → 质量报告 → 离线预览流程。

**新资源：** `tools/art_pipeline/config/stone_step_profiles.json`、`blender/generate_stone_step.py`、`run_step_pilot.ps1`、`tests/test_stone_step_profiles.py`。定义 A001 平石阶 140×80×22cm、A002 厚块石阶 160×90×38cm、A003 破损石板 150×85×18cm。参数化环带建模确保水平顶部与完整闭合网格，材料复用六张 PNG PBR，苔藓强度较山石降低。

**P0 数量边界：** 原 `ENVIRONMENT_ASSETS.md` 的石阶正式名额是 2 款、总 P0 40 款；A003 暂仅为实验性备选，不自动进入第三个石阶名额，也不改原有总数。

**验收状态：** 本次为仓库源码和运行接口交付，不代表已经有 A001 的真实 PNG/FBX/BLEND、质量报告，或 Blender / UE5 实测。下一步在用户本机执行 `run_step_pilot.ps1 -Count 1 -Seed 42 -RunTests`，根据真实预览检查顶面平整、踏步厚度、边角自然度、贴图及碰撞代理。不可提前标记正式美术审核通过。

## 2026-11-09 — 石阶首跑阻断：单元测试字符串断言过时

用户在 Windows PowerShell 运行 `run_step_pilot.ps1 -Count 1 -Seed 42 -RunTests`，环境显示 Blender 5.0.0，但单元测试阶段 `Ran 20 tests`、`FAILED (failures=1)`，脚本在运行 Blender 石阶生成之前退出。当前没有任何石阶渲染或导出成功的证据。

从提交版本中的测试源码核对，`test_rock_pbr_contract.py` 仍要求文本 `make_surface_moss_mask(obj, size, seed)`，但共享材质生成器已因石阶低苔藓预设将该调用升级为传入 `moss_strength=moss_strength`。这属于**测试过时、并非模型构建失败**。本轮将断言改为 Python AST 语义检查，确认真实调用与 `moss_strength` 关键字；并调整 `run_step_pilot.ps1` 的错误摘要输出，防止长段源码挤满终端。保留完整 `registry-tests.log` 供核查。

**修复已提交，尚待用户重新运行完整测试。** 若仍出现失败，应查看最新 `registry-tests.log` 的 `FAIL:` 或 `ERROR:` 段，不应越过失败直接将石阶标记为完成。

## 2026-11-09 — A001 单级平石阶首次预览审核

用户提交本地 Blender 5.0 生成的 `ENV_STEP_STONE_A001.png` 预览：一块青灰色长方形石质踏步模块，顶面基本水平、厚度比例可读，侧面有较明显竖向风化纹理，四周边缘略有切角与磨损。

**阶段结论：A001 作为规则型石阶原型，外观造型审核通过，保留现有顶面和大体比例。** 当前侧面纹理略密、略像垂直刻纹，边缘依然偏规整，后续可在材质/磨损阶段优化。此图仅支持视觉审核；没有本轮独立完整的 PowerShell 日志、JSON QA 文件或 UE5 导入及角色行走测试，因此**不得据此标记技术全项通过或正式 P0 美术定稿**。

下一检查点：在本机运行 `run_step_pilot.ps1 -Count 3 -Seed 42 -RunTests`，集中查看 A001、A002、A003 三种石阶原型的厚度/破损差异及材质一致性；之后从实验性三款中选定原资产清单预算的两款 P0 石阶。真实行走碰撞、模块拼接高差及 UE5 灯光效果留到正式引擎验证。

## 2026-11-09 — 三石阶批次：Blender 5.0.0 原生崩溃与失败项定向重跑

用户本机执行 `run_step_pilot.ps1 -Count 3 -Seed 42 -RunTests`；日志显示 **Registry tests passed**，但 A001 `flat_step` 与 A003 `broken_slab` 在 Blender 原生进程以退出码 11 终止，输出 `EXCEPTION_ACCESS_VIOLATION`，栈附近为 `mat.use_nodes = True`。A002 `block_step` 输出 `Ready for manual review`，整批 **1/3 完成，2/3 失败**。本次不能宣称批量全通过。崩溃报告记录于用户 Windows 临时目录 `blender.crash.txt`；当前未直接访问该文件。

查阅 Blender 官方 5.0 Python API：`material.use_nodes` 从 5.0 起被弃用，设置它已不再产生效果；新材质创建时默认已有节点树。**没有证据确认此弃用属性就是原生崩溃的唯一根因**，但既然日志指向该行，删除相应写入是有效的兼容性改造。

本轮修改：

- `blender/generate_stone_step.py` 删除仅作占位的材质创建，不再导出无用的 MTL；后续共用处理器生成真正的 PBR 材质。
- 从 `blender/process_static_asset.py`、`blender/rock_pbr.py`、`blender/generate_rock.py` 删除无效的 `mat.use_nodes = True` 写入，不改变节点连接或原岩石材质预设。
- `run_step_pilot.ps1` 新增可选 `-OnlyTypes`，可在 `-Count 3` 的原始类型/序号/种子映射基础上**仅重试失败的 A001 和 A003**，不重复生成已完成的 A002；保留独立输出目录及原有报告检查。
- 新增纯 Python 静态测试，校验生成器不再写弃用属性、选择性运行保持索引映射。

**本次修改尚未经用户 Windows Blender 5.0.0 实机验证。** 建议：

```powershell
cd D:\AI\physics_cultivation
git pull --ff-only
.\tools\art_pipeline\run_step_pilot.ps1 -Count 3 -Seed 42 -OnlyTypes flat_step,broken_slab -RunTests
```

若仍出现代码 11 / `EXCEPTION_ACCESS_VIOLATION`，不要以普通 Python 错误处理；保留本次 `generation.log`、`blender.crash.txt`，并考虑官方 Blender **5.0.1**（5.0 系列后续维护版本）或其它受支持版本再验证。

## 2026-11-09 — 第二次石阶定向重跑失败；切换为无重跑诊断

用户再次执行 `run_step_pilot.ps1 -Count 3 -Seed 42 -OnlyTypes flat_step,broken_slab -RunTests`，Blender 5.0.0，单元测试 `Registry tests passed`，选中两种类型，批次结果 `Completed 0/2; failed 2`。其中 A001 的日志显示 `EXCEPTION_ACCESS_VIOLATION`（exit code 11），A003 只显示 `Failed` 而没有具体错误内容。**不能直接把 A003 的失败也断言为 Blender 原生崩溃**；A003 还可能在输出检查或尺寸验证环节失败。此前移除 `material.use_nodes` 没有解决 A001 崩溃，因此不能继续声称已锁定根因。

**证据边界：** 目前仅有用户提供的 PowerShell 终端输出，尚未看到 `step_pilot_20261109_233945_efe578/run_summary.json`、两个子目录中的 `generation.log` / `processing.log` 或原生 `blender.crash.txt`。已成功的 A002 资产不受影响。

为避免无效重跑，本次新增 `tools/art_pipeline/diagnose_step_failure.ps1`，从已有批次目录汇总错误与生成/加工阶段证据，不启动 Blender；用户先执行：

```powershell
cd D:\AI\physics_cultivation
git pull --ff-only
.\tools\art_pipeline\diagnose_step_failure.ps1 -RunDir "D:\AI\physics_cultivation\art\workspace\step_pilot_20261109_233945_efe578"
```

输出同目录 `diagnostic_summary.txt`，用于下一轮精准定位。另为未来的本地 Blender 调用加入独立 `generation.stage.log` 与 `processing.stage.log`，分阶段写入并同步刷新；原生崩溃时记录最后到达的脚本阶段、尽可能拷贝最新的 crash report 到本次资产子目录。新增测试锁定诊断入口、关键标记与参数连接。

**新诊断及标记代码尚未经用户 Windows 实测**。考虑到 Blender 5.0.0 已不是 5.0 最后维护版，后续可优先在 Blender 5.0.1 或当前受支持的 Blender LTS 上验证，但版本升级不保证消除这一具体崩溃。

## 2026-11-09 — 本地 Blender 已升级到 5.2.3，等待首个复测结果

用户明确报告本机 Blender 从 5.0.0 升级至 **5.2.3**。旧版 5.0.0 曾在石阶 A001 生成中发生多次原生 `EXCEPTION_ACCESS_VIOLATION`，A003 失败原因仍需详细日志确认，A002 历史成功输出应保留。

更新 `run_step_pilot.ps1` 和 `run_rock_pilot.ps1`：在未显式指定 `-BlenderPath` 或 `BLENDER_EXE` 时，优先选择标准安装位置的 Blender 5.2，然后再查 PATH，最后才回退旧 5.0 安装；终端打印实际使用的可执行文件路径和版本。新增离线字符串契约测试防止自动检测回退。

**下一次只运行 A001：** `run_step_pilot.ps1 -Count 1 -Seed 42 -OnlyTypes flat_step -RunTests`。必须确认首行显示真实 Blender **5.2.3**，而不是残留的旧版本。当前尚无 5.2.3 实机生成或崩溃修复成功证据，仍不得将 A001/A003 标记为正式生产成功。若仍崩溃，先分析新的阶段标记日志，必要时比较原生 crash 报告。

## 2026-11-09 — 明确 5.2 安装路径并修复自动发现

用户反馈新的 Blender 5.2 安装在 `D:\Blender Foundation\Blender 5.2`；此前 A001 实际运行输出 `Using Blender: D:\Blender Foundation\Blender 5.0\blender.exe`、`Blender 5.0.0`，虽然该次 A001 生成成功，却**不能算 Blender 5.2.3 测试通过**。现已更新石阶/山石 PowerShell 启动脚本：显式路径与 `BLENDER_EXE` 仍具有最高优先级，否则先找 D 盘 5.2，再找 C 盘标准 5.2，最后找 PATH 或旧版；保留 `Using Blender` 和版本号输出。新增回归静态测试检查 D 盘路径优先级。

**尚未得到新版本实机日志**，必须由用户本地打印 `Blender 5.2.3` 才算验证切换成功。已生成的 A001、A002 不必因路径纠正而自动覆盖。

## 2026-11-09 — Blender 5.2.3 首次 A003 测试：不再崩溃，但尺寸检查失败

用户本地显式使用 `D:\Blender Foundation\Blender 5.2\blender.exe`，终端确认为 `Blender 5.2.3 LTS`，执行 `run_step_pilot.ps1 -Count 3 -Seed 42 -OnlyTypes broken_slab -RunTests`。日志显示单元测试通过，`ENV_STEP_STONE_A003` 运行到 `QA_REPORT_WRITTEN`，**没有发生原生崩溃**。然而最终 PowerShell 质量门禁在 **Y 轴（axis 1）** 报告 `Step dimension drift exceeds 7 percent`，该试点因此仍为 `FAILED`。不能仅凭脚本完成和报告输出认为资产正式通过；源报告尚未从用户本机回传。

从代码确认：原石阶生成器会对边缘施加随机磨损，导致网格的实际 bounding box 不一定等于目标尺寸；`run_step_pilot.ps1` 未传入通用处理器的目标尺寸参数，而通用处理器默认保留源 OBJ 尺寸。**技术修复：** 新增仅用于石阶的 `fit_mesh_dimensions`，在生成器构建完风化网格后按 X/Y/Z 独立比例校准每轴边界，并将 XY 中心置于原点、底面 Z 置于 0；保留水平顶面与磨损外形；原生来源 JSON 记录原始尺寸、轴向校准系数和校准后尺寸。脚本同时在生成报告中先检查三轴精度（0.1 cm），然后继续保持原来的**7% 输出尺寸 QA**，并在报错中显示实际值与目标值，不通过放宽容差掩盖偏差。保留山石生产线原有逻辑。

**验证边界：** 修复仅已提交 GitHub，尚未得到新版 A003 的 Blender 5.2.3 实际模型和尺寸报告。下一步继续仅运行 `-Count 3 -Seed 42 -OnlyTypes broken_slab -RunTests`；成功后再审查 A003 美术及剩余两款石阶。

## 2026-11-10 — A003 破损旧石板首张预览：基础造型可用，破损识别不足

用户上传本地输出的 `ENV_STEP_STONE_A003.png`：青灰色、低矮的石板模块，顶面在预览中看起来近似水平，侧面风化细纹与此前 A001 相近，端头有轻微角部磨损。**图像审核：材质体系/顶面可读性基本通过，但作为“破损旧石板”与 A001 普通平石阶的类型区分不足**：轮廓仍像一块边缘轻度磨损的长方板，前缘缺口不明显。此图只能证明模型生成了预览，**不能替代本次完整的 `run_summary.json`、尺寸 QA 或 UE5 碰撞验证**；未擅自标记 `HUMAN_APPROVED`。

### A003 小范围造型修订（待用户重跑）

仅修改 `blender/generate_stone_step.py` 中 `outline(..., broken=True)` 的独立破损分支：保留 A001/A002 的原 16 点矩形轮廓，A003 采用 20 点有缺角石板轮廓，增加前沿 V 形浅缺口、明显的右前角斜向崩缺、后侧不对称风化。**全部顶面点仍使用统一 Z 水平高度**，四层环带、拓扑、尺寸校准、PBR 材质和原 7% 尺寸门禁不变。纯参数几何检查：新轮廓逆时针、无非相邻边交叉，平面外轮廓约保留完整长方形面积的 88%（几何脚本单元测试也新增该契约）。

**代码变更不等于实机通过。** 下一步仅对 A003 使用 Blender 5.2.3 LTS 重新执行 `run_step_pilot.ps1 -Count 3 -Seed 42 -OnlyTypes broken_slab -RunTests`，核对真实外观、顶面完整性、尺寸、PNG 和 QA；不重复生产 A001/A002。待 A003 轮廓审查通过后，最终从三种实验型石阶中选正式 P0 两款，不增加 `ENVIRONMENT_ASSETS.md` 的 40 款总预算。

## 2026-11-10 — A003 破损旧石板 v2：截图外观审核通过，石阶形态试点收口

用户提交调整后的 `ENV_STEP_STONE_A003` 单图预览（新版前缘缺口及崩角），较首次截图明显改进：板状顶面仍可辨识为平坦踩踏面，前缘出现可识别的凹入缺口，前右角和末端呈不对称切削/风化轮廓，主色继续与 A001 保持一致的青灰石材。**A003「破损型轮廓能独立于 A001 平石阶识别」的视觉原型审核通过，暂不继续单独打磨几何。**

**尚待后续美术改进：** 顶面岩层细节稍软、侧面有较规律的纵向刮纹；正式 UE5 资源仍需 UV、材质、碰撞、角色行走、拼接场景等独立验收。此轮只收到预览 PNG，未收到最新 `run_summary.json`、QA JSON 或运行终端日志，所以**不据此断言 Blender 5.2.3 最新完整批处理已通过，亦不把 A003 自动标为 `HUMAN_APPROVED`**。

**P0 两款石阶暂定推荐：** `ENV_STEP_STONE_A001`（基础平石阶）与 `ENV_STEP_STONE_A003`（破损旧石板）形成视觉差异明显、容易混用的两种地表模块；`ENV_STEP_STONE_A002` 已有历史单次生成成功记录，但当前会话中没有其独立外观预览，先保留为厚重过渡石阶的候选，不擅自提升为正式批准资产。原 `ENVIRONMENT_ASSETS.md` 的石阶预算为 2 款，P0 总量仍是 40 款，不更改统计。

**工作安排：** 造型原型阶段可以转向下一种场景类别——木箱/坊市杂物（清单中木箱预算 2 款）；石阶不再反复生成，完整 QA 记录可在进入 UE5 场景装配之前补充核验。


## 2026-11-10 — 第三类坊市资产：普通木箱 A001 源码交付（待本地实测）

根据 [当前交接](ART_HANDOFF.md)，本轮不重造已完成外形审核的山石三型/石阶
A001、A003，也不恢复 NPC 训练。在既有 OBJ → 通用 Blender 静态加工器 →
离线 PBR PNG → FBX/BLEND → QA → `review.html` 试点基础上增加木箱类型：

- 两款 P0 ID：`ENV_CRATE_WOOD_A001` 普通货箱，92×68×72 cm；
  `ENV_CRATE_WOOD_A002` 加固箱暂为**禁用的设计配置**，待普通款截图审核；
  原 40 款总预算不变。
- 普通木箱真正由角立柱、水平侧板、顶面/底面分板的闭合实体木构件拼装，
  带 0.55 cm 板缝、小倒角；手工规则 UV 使木纹主要沿板长方向，而非
  将山石球面变形冒充木材。
- 独立木纹合成器使用 Blender 自带 NumPy，输出
  `T_ENV_CRATE_WOOD_A001_BaseColor.png`、
  `_Roughness.png`、`_Normal_OpenGL.png`；
  复用石材模块的图像写盘/节点辅助函数，**不复用石材纹理本身**。
- 一键 PowerShell `run_crate_pilot.ps1` 调用 5.2 Blender，保留阶段
  日志和崩溃诊断，检查 OBJ、PNG、FBX、BLEND、纹理和报告非空，
  检查几何非流形边、目标尺寸、UV、箱形碰撞、材质和 PBR 元数据，
  产出本地 `run_summary.json` 与无需网络的 `review.html`。
  新增纯标准库测试检查配置、UV 方向、参数接入与源码语法。

**证据级别：仅 GitHub 源码实现。** 本轮未在用户 Windows Blender 5.2.3 上
执行，尚无普通木箱真实预览截图、FBX 回导或对应 QA JSON，也没有
任何 UE5 项目内检验。离线 UV 复用图集不能充当光照贴图 UV；碰撞代理
尚不代表物理可用性。下一步：用户本机运行**一款普通木箱**并发
`review.html` 截图，审核板材工艺、木纹方向、色彩和体积。


## 2026-11-10 13:23 — 普通木箱 A001 首次 Blender 5.2.3 实跑，最终 QA 未通过

用户已在 Windows `D:\\AI\\physics_cultivation` 将 GitHub main 同步至
`ab9357d`，终端确认 Blender `5.2.3 LTS`，标准库/木箱契约测试通过。
单款 `ENV_CRATE_WOOD_A001` 运行进入 `QA_REPORT_WRITTEN`，说明
生成器及通用加工器至少执行到 QA 报告写盘阶段，没有看到本次原生崩溃。
**但批处理门禁明确失败**，终端只显示
`Processed crate mesh topology, collision, UV or material QA failed`。

本次本机目录：
`art/workspace/crate_pilot_20261110_132306_c3fbb3/`。
**尚未取得该目录的 QA JSON 正文或真实预览截图**，因此不能断言
是哪一个指标失败，更不能通过降低条件把其标成成功。
`review.html` 虽已生成，当前状态为 `FAILED`，不是原型审核通过。

针对这一诊断盲点，已新增**不启动 Blender、不重复加工**的
`tools/art_pipeline/diagnose_crate_failure.ps1`，从已有 batch
`run_summary.json` 和 `processed/reports/*.json` 逐项打印网格非流形边数、
UV 层数、材质数、碰撞代理布尔值、尺寸及产物体积；同目录写出
`diagnostic_summary.txt`。未来 `run_crate_pilot.ps1` 也将逐项抛出
具体失败值，而不是合并错误，保持原门禁严格性。

**下一步先诊断这次已有失败批次，勿重复启动 Blender：**

```powershell
.\tools\art_pipeline\diagnose_crate_failure.ps1 -RunDir 'D:\AI\physics_cultivation\art\workspace\crate_pilot_20261110_132306_c3fbb3'
```

根据真正失败的字段再决定对生成器、通用处理器还是 QA 契约做定点修复。
保留此次日志和模型，以免丢失第一轮技术证据。UE5 验收和正式人工
美术状态均未改变。


## 2026-11-10 — 木箱失败批次诊断结果与定点修复（等待复加工）

用户执行 `diagnose_crate_failure.ps1` 读取旧批次
`crate_pilot_20261110_132306_c3fbb3` 的实际报告，定位结果：

| 项 | 生成器 | 通用加工器 | 判断 |
|---|---:|---:|---|
| 非流形边 | **0** | **12** | 唯一明确失败门禁 |
| UV 层 | 1 | 1 | 通过 |
| 箱形碰撞 | — | true | 通过 |
| 材质数 | — | 1 | 通过 |
| X/Y/Z 尺寸 | 92/68/72 cm | 92/68/72 cm | 通过 |
| 木材 PBR | — | procedural_wood_uv_atlas_v1 | 已接入，未做视觉审核 |
| 文件 | OBJ | PNG、FBX、BLEND、三张纹理 | 均非空 |

25 件木板和角柱在生成阶段构成独立闭合实体，`generate_wood_crate.py`
已经报告 0 条非流形边；通用 `process_static_asset.py` 原先在
`clean_mesh` 中不区分独立部件对**所有**顶点做
`bmesh.ops.remove_doubles(dist=1e-5)`。因此存在一个有代码依据的
**高概率根因**：相接的独立木板/角柱被错误焊在一起，产生边界大于
两个面的边。尚缺处理前后精确计数，故不能宣称已经在本机证明根因。

**定点代码变更：** 仅在 `--wood-crate-pbr` 模式关闭全局焊接，
保留法线重算与**0 条非流形边**门禁；山石/石阶继续原焊接逻辑。
加工报告新增 `metrics.mesh_cleanup` 记录清理前后非流形边、
顶点数量和是否执行焊接，以便下一轮核对。契约测试验证木箱
跳过焊接且石材保留默认行为。

新增 `run_crate_pilot.ps1 -ReuseRawRunDir <old-run-folder>`：先验证
旧 OBJ 的资产 ID、生成器版本、种子、UV、尺寸和生成时非流形数，
复制并 SHA256 校验原 OBJ 到**新的**唯一输出目录；**跳过整个生成器
Blender 调用**，只调用一次通用加工器，检查原全部 QA 门禁并生成
新的 `review.html`，不修改旧批次。

建议本机仅复加工旧 OBJ（仍需 Blender 5.2.3 真正执行，代码不代替
实机结果）。如报告 `non_manifold_before_cleanup` 非零，则需要
继续隔离 OBJ 导入阶段，而不是放宽质量条件。只有 QA 通过后才可
邀请提交木箱 A001 预览页截图进行**视觉原型审核**；UE5 正式
材质、碰撞、模型验收仍未进行。


## 2026-11-10 13:39 — 普通木箱 A001 复用 OBJ 的 Blender 5.2.3 自动 QA 成功

用户在 Windows PowerShell 执行 `run_crate_pilot.ps1 -Seed 42 -RunTests
-ReuseRawRunDir 'D:\AI\physics_cultivation\art\workspace\crate_pilot_20261110_132306_c3fbb3'
-BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'`，
实机输出确认：

- 已同步 `main` 至 `a009919`，实际运行 **Blender 5.2.3 LTS**；
- `Registry and wood-crate contract tests passed`；
- `Reusing validated source OBJ; only Blender processing runs`，
  已从旧失败批次复用普通木箱 A001 的原始 OBJ，未再次生成木板；
- `Wood crate generated; automated QA checked`，没有再触发加工后
  非流形边、尺寸、UV、箱形碰撞、材质或必备文件门禁；
- 新批次输出位置：
  `art/workspace/crate_pilot_20261110_133959_a08f43/`，
  含 `run_summary.json`、`review.html` 及 A001 的预览/加工文件。

**证据级别：** 用户提供了最终退出后的完整 PowerShell 终端文字，
足以确认本次自动 QA 跑通（结合 runner 的严格质量门禁），**尚未收到**
本批次完整 QA JSON 正文或预览截图，因此不进一步宣称 FBX 导入结果、
纹理肉眼质量、正式美术状态或 UE5 引擎内碰撞/材质通过。

**下一检查点：** 用户打开
`art/workspace/crate_pilot_20261110_133959_a08f43/review.html`，
发送一张含普通木箱全貌的截图供视觉原型审核。暂不生成加固箱 A002，
不重做山石/石阶、不恢复 NPC 训练。


## 2026-11-10 — A001 首张预览图视觉审核与仅材质 v2 调整（待实机复核）

用户提供了 `ENV_CRATE_WOOD_A001.png`（上轮
`crate_pilot_20261110_133959_a08f43` 的普通木箱等距预览）；
图中箱体为方正的无五金普通木箱，四角有立柱、四周横向木板、
上盖纵向木板，未看到破面、浮空、极端比例错误。

**视觉结论（非正式美术批准）：**

- **基本结构/用途辨识：可用。** 无需重造箱体或重新生成 25 个木构件；
- **需要材质微调：** v1 侧板木纹过密且规则波浪纹过强，容易像水波或
  压制纹；纹理抢过真实木板接缝；木色偏浅偏新，不够古朴；
- P0 普通木箱保持质朴，不引入复杂装饰/金属配件；不启动 A002；
  这张单角度图也不能证明隐藏面、UE5 碰撞、光照/材质连接无误。

**已提交的仅材质定点变更**（`wood_pbr.py`，v2）：
降低木纹波浪摆幅与高频条纹密度、压低合成高度法线起伏，
默认木材法线强度专属调至 `0.55`（石材共享材质辅助函数默认不变），
木色改为稍深低饱和褐色并加入小幅图块明暗变化，
生成器标识升级 `procedural_wood_uv_atlas_v2`；
`run_crate_pilot.ps1` 强制检查材质新版本，静态契约测试同步更新。
**不改 Blender 木箱几何/UV、OBJ、QA 非流形门禁、石材生成、NPC 或 UE5。**

接下来只复用上一成功批次的原始 OBJ、重新执行一次通用 Blender
加工器并审核新预览：

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_crate_pilot.ps1 -Seed 42 -RunTests -ReuseRawRunDir 'D:\AI\physics_cultivation\art\workspace\crate_pilot_20261110_133959_a08f43' -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

当前这次 v2 提交**尚未在用户的 Blender 5.2.3 实机执行**，仍只确认
v1 技术 QA 通过、v1 造型轮廓可用、v1 材质需复审。只待 v2 截图，
不把未看到的结果当成功。


## 2026-11-10 — 普通木箱 A001 v2 视觉原型通过；A002 加固箱生成链路已接入（待实跑）

用户上传了 A001 第二张等距渲染截图 `ENV_CRATE_WOOD_A001(1).png`。
与上一版相比，侧板波浪状木纹减轻，棕色更沉稳，横向侧板与四角
立柱及上盖板材结构明确；确认 **A001 视觉原型通过（结构/材质方向）**，
终止无意义的纹理微调与重复建模。对该截图的单角度观察不等于检查
所有隐藏面，且目前没有本轮 v2 的完整运行终端/QA JSON；**没有**
设置注册表 `HUMAN_APPROVED`、`UE_IMPORTED`、`IN_GAME_VERIFIED`。

开始第二款 P0 木箱 `ENV_CRATE_WOOD_A002`（**110 x 76 x 83 cm**）：
启用 `wood_crate_profiles.json` 的 `reinforced` 类型，角柱 7 cm，
五排侧板、四块上盖板及三块底板；与 A001 的朴素结构显著区分：

- 前后各两根交叉木质斜撑（4 件），左右侧面各一根对角撑（2 件），
  上盖两根沿深度方向的压条（2 件）；
- 墙面木板向内退 2 cm、上盖下移 2.4 cm，斜撑和上盖压条凸起至原
  目标外廓，**不扩大** 110×76×83 cm 外形；
- 加固条保持独立闭合木实体、沿自身长度设置木纹 U 方向，不跨
  木板焊接顶点；预计 **39 件独立木材构件**；
- 继续使用 A001 已审核的 `procedural_wood_uv_atlas_v2` 木材 PBR，
  复用碰撞/UV/零非流形/FBX/BLEND/独立贴图/日志与离线审核页。

`run_crate_pilot.ps1` 新增 `-CrateType ordinary|reinforced`，默认值仍
为 `ordinary`、不会默认生成 A002；每次只运行用户选中的**一款**。
新 QA 校验该款独立资产 ID、生成报告 crate_type、
预计构件数（A001 25，A002 39）、加固构件数（0、8）、
尺寸、0 条非流形、碰撞、UV、木材 v2 PBR 三张贴图及非空产物。
`-ReuseRawRunDir` 也检查资产类型，不会把 A001 OBJ 混入 A002。

已在连接的私有 GitHub `main` 提交配置、生成器、一键脚本及
Blender-free 契约测试。通过源码静态核对：A002 XZ/YZ 斜撑截面不超出
角柱范围；未实际在用户 Windows Blender 5.2.3 生成 A002，
**不可据此宣称模型 QA 或视觉通过**。

首次只运行 A002 一款：

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_crate_pilot.ps1 -CrateType reinforced -Seed 42 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

终端通过后打开**新批次** `art/workspace/crate_pilot_*/review.html`
并提供 A002 预览截图，审核交叉撑结构、侧面变化、顶盖压条及古朴风格；
失败则保留当批日志和 QA，不盲目重复生成。P0 总数仍为 40，
普通木箱 A001 原 OBJ、山石、石阶与 NPC 训练均不改。



## 2026-11-10 — A002 加固木箱视觉原型通过；货架 A001 自动化代码已提交（待实跑）

用户提供了 ENV_CRATE_WOOD_A002 的 Blender 等距预览。正面 X 撑、
可见侧面斜撑和顶盖压条均可辨认，木色与 A001 v2 统一；确认
**A002 视觉原型通过**，停止加固箱迭代。该轮没有随图提供最终终端
或 QA JSON，故没有新增 A002 自动 QA 通过证据；不自动写入
HUMAN_APPROVED、UE_IMPORTED 或 IN_GAME_VERIFIED。

接续 P0 已预算的 1 款货架，实现 ENV_SHELF_MARKET_A001
（120×45×165 cm）程序化三层开放式陈列架。33 件闭合木构件包括：
4 立柱、12 层板承重梁、9 层板、4 顶框梁、2 背部 X 撑及 2 侧斜撑。
采用木箱已审核的木材 PBR v2，但把 PBR 用途标记为 wood_prop；
通用 processor 新增 --wood-pbr 别名与材质用途参数，旧
--wood-crate-pbr 仍保留，默认 wood_crate 不变。

新文件：
- tools/art_pipeline/config/wood_shelf_profiles.json
- tools/art_pipeline/blender/generate_wood_shelf.py
- tools/art_pipeline/run_shelf_pilot.ps1
- tools/art_pipeline/tests/test_wood_shelf_profiles.py

runner 单款运行、保留生成/加工日志与阶段检查点，验证资产 ID、
生成器版本、33 件部件计数、三轴尺寸、零非流形、UV、材质、盒形
碰撞、PBR v2 的 wood_prop 元数据、三张贴图及 FBX/BLEND/预览文件
非空，并产出正/背双角度预览及独立离线 review.html。若本机 JSONL 注册表存在同 ID，
只读取并核对尺寸，不改变任何注册表状态。测试是 Blender-free 契约
检查；代码已提交，但**尚未在用户 Blender 5.2.3 上运行**。

下一步仅运行货架 A001 一款并提供预览截图：

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_shelf_pilot.ps1 -Seed 42 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

不改 A001/A002 木箱、山石、石阶，不增加 P0 总数，不恢复 NPC 训练。


## 2026-11-10 20:31 — 货架 A001 Blender/QA 通过；仅离线 HTML 在 PowerShell 5.1 失败

用户本机 Windows PowerShell 执行首轮货架，记录：
- `main` 同步到 `8e1b9cb`，Blender **5.2.3 LTS**；
- `Registry, crate and wood-shelf contract tests passed.`；
- `Generating ENV_SHELF_MARKET_A001 three-tier market shelf (seed 42)...`；
- `Wood shelf generated; automated QA gates passed.`，报告的正面预览文件：
  `art/workspace/shelf_pilot_20261110_203118_e13b6d/ENV_SHELF_MARKET_A001/processed/previews/ENV_SHELF_MARKET_A001.png`。
- 随后 runner 构造 `review.html` 的可插值 PowerShell here-string 时，
  报 `VariableIsUndefined`，错误变量 `$dimensionText锛夈`。
  该文字是中文标点被 Windows PowerShell 5.1 的非 UTF-8 解析误读后的
  变量片段，属于**HTML 生成阶段的编码/插值故障**，不代表 Blender 或 QA 失败。
  由于成功信号已由严格 QA 分支打印，且 `run_summary.json` 写入在
  HTML 构建之前，本次不应再运行 Blender，也不应删除/覆盖旧批次。

已定点修复 `run_shelf_pilot.ps1`：所有源文件内中文文案改为 HTML
数字实体（仅供浏览器解码），脚本保持 ASCII；对
`$dimensionText` 用 `$($dimensionText)` 明确分隔变量，兼容
Windows PowerShell 5.1/PowerShell 7。

新增**仅审核页恢复脚本**
`tools/art_pipeline/repair_shelf_review.ps1 -RunDir <旧批次目录>`：
读取既有 `run_summary.json`、生成报告和加工 QA，复核
`READY_FOR_REVIEW`、资产 ID、33 件木构件、0 非流形、碰撞、UV、
木材 v2 的 `wood_prop` 与尺寸，并检查正/背两张预览、OBJ、FBX、
BLEND、三张贴图非空。**仅新建缺失的 `review.html`**，
不启动 Blender、不重新生成模型、不修改贴图、报告或资产注册表；
若批次未通过 QA 或 HTML 已存在则拒绝覆盖。新增标准库回归测试，
校验 PS1 文件 ASCII-only 和已有证据恢复门禁。

只需运行下列命令修复旧批次（不重复生成）：

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\repair_shelf_review.ps1 -RunDir 'D:\AI\physics_cultivation\art\workspace\shelf_pilot_20261110_203118_e13b6d'
```

成功后打开**旧批次** `review.html`，提交同时包含正/背双角度预览的
截图，继续仅做视觉原型检查。**尚无货架的视觉原型或 UE5 验收证据。**

## 2026-11-10 20:50 — 货架 A001 正背双角度视觉原型通过；开始摊位 A001

用户本轮上传两张 Blender 本地预览：ENV_SHELF_MARKET_A001.png（开放式正面）
和 ENV_SHELF_MARKET_A001_Back.png（带背面 X 撑）。结合前一轮 Blender 5.2.3
终端的 Wood shelf generated; automated QA gates passed，足以确认**货架 A001
自动技术 QA 已通过，双角度外观原型也通过**：三层承板可辨认，正面上货
空间开放，背面 X 撑/侧撑自然，木纹及色调与已审核木箱一致。
此处仅记作 VISUAL_PROTOTYPE_PASSED，**没有修改注册表中的 HUMAN_APPROVED**；
也没有 UE5 导入/材质/碰撞实测，尤其货架及摊位的通用盒碰撞仍是粗略代理。
两张图片由用户上传供审核，未作为可直接交付的 UE 模型文件写入 GitHub。

按 P0 ENVIRONMENT_ASSETS.md 既定 2 款摊位预算，下一类仅启动
ENV_STALL_MARKET_A001 木制交易摊位（230×140×230 cm），A002 cloth_awning_reserved
保留不可生成。A001 造型：高低前后木柱、96 cm 木制柜台及其下面的储物层、
前方挡板、前后横梁、侧面檩条、10 块从前向后斜下的木棚顶板；
采用 18 cm 单坡屋面落差。共 **37 件闭合木构件**：
4 柱 + 8 柜台/低层承重梁 + 6 柜台板 + 4 下层板 + 1 挡板 +
2 顶部横梁 + 2 侧檩条 + 10 棚顶板。木棚顶不使用布料
或额外付费资源，木纹沿每块木材局部长轴。

实现路径：tools/art_pipeline/config/wood_stall_profiles.json、
tools/art_pipeline/blender/generate_wood_stall.py、
tools/art_pipeline/run_stall_pilot.ps1、
tools/art_pipeline/tests/test_wood_stall_profiles.py。
沿用现有 wood_prop PBR v2、Blender 静态资产处理器、箱形碰撞、
严格零非流形/UV/尺寸/材质门禁、FBX/BLEND、三张 PBR 纹理和
正背双预览、独立 review.html。PowerShell 脚本特意保持纯 ASCII，
用 HTML 数字实体显示中文，并以 $($dimensionText) 显式界定变量，
防止货架初轮遇到的 PowerShell 5.1 编码错误。

仅进行过配置、几何数学及源码静态检查（屋檐最大 Z=230cm、
Y 半幅仅约 62.73cm，目标外形 Y 半幅 70cm，檩条顶高低于 230cm）；
**尚未在用户的 Blender 中生成摊位，未通过摊位的真实自动 QA 或视觉审核**。
一键命令：
```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_stall_pilot.ps1 -Seed 42 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```
实跑后优先提供新批次 art/workspace/stall_pilot_*/review.html 正背双角度截图；
不再启动木箱、货架、石材的二次生成或 NPC 训练，P0 总计仍为 40 款。

## 2026-11-10 21:06 — 摊位 A001 首次本机尝试：仅被既有货架测试误拦截

用户在 Windows PowerShell 同步 `main` 到 `9387524` 后运行
`run_stall_pilot.ps1 -Seed 42 -RunTests`，启动的 Blender 版本为
**5.2.3 LTS**。新批次目录：
`art/workspace/stall_pilot_20261110_210646_9ea440/`。

`-RunTests` 阶段出现 **2 个断言失败**，均出自已有的
`test_wood_shelf_profiles.WoodShelfContracts.test_windows_ps51_review_html_is_ascii_safe`，
针对货架 `run_shelf_pilot.ps1` 与货架
`repair_shelf_review.ps1` 两个脚本。原错误断言是
`self.assertIn('encoding="utf-8"', script)`：它将一个从未约定的
字符串误当作 PowerShell 的 UTF-8 写盘契约。两份脚本实际上
已具备浏览器 `<meta charset="utf-8">`、PowerShell
`[System.Text.Encoding]::UTF8`、ASCII-only 源码、
`$($dimensionText)` 安全插值和 HTML 数字实体。因此是
**测试用例错误**，不影响已审核的木箱/货架模型。

已直接修正该测试为分别验证
`<meta charset="utf-8">` 和
`[System.Text.Encoding]::UTF8`，同时保留其原先的
ASCII、插值、数字实体检查，**未移除/跳过测试、未放宽任何 Blender
模型 QA 门禁**。通过 GitHub 连接复核了两份货架 PS1 和摊位 PS1 的
实际字符串；本环境未在用户的 Windows Python 下执行完整
unittest 套件，需下一轮本机 -RunTests 验证。

**本次失败发生在 Blender 生成摊位之前**：只有空白批次目录和
`registry-tests.log`，没有可复用的 A001 摊位 OBJ/FBX/BLEND，
故修复后需正常重新运行第一轮摊位生产命令；不用再碰货架原型，
不用运行货架修复脚本。摊位 A002 仍禁用，其他 P0/UE5/NPC 状态不变。

## 2026-11-10 — 摊位 A001 首轮正反预览：视觉暂缓通过；局部结构 v2 待验证

用户提交了 `ENV_STALL_MARKET_A001.png` 与
`ENV_STALL_MARKET_A001_Back.png` 的正反两角度截图；木材质感、
四角木柱、柜台与下层储物板和简单木棚顶在图中可见。
**但交易摊位的识别度不够：** 柜台前沿 12 cm 挡板大部分隐于
8 cm 的承重横梁附近，正视像开放货架；原屋面近乎和木柱齐平，
缺乏实际遮雨出檐。结论是 **A001 v1 造型保留基本方向，
视觉原型暂缓通过，仅局部改进**。两张截图不能替代此轮的 QA
终端/JSON，尤其不宣称 UE5 已验收。

已在私有仓库 `main` 为 **A001 单款** 提交 v2 参数和生成器修改：

- 保留总体 **230×140×230 cm**、台面 96 cm、下层 34 cm、
  木材 PBR v2、接缝与倒角基线；
- 柱框向内各缩 9 cm，屋顶木板向外扩至原定完整宽深，出檐
  9 cm；前后柱高按坡顶下表面精确求解，不穿出顶棚；
- 顾客侧挡板加深为 24 cm 并前移至横梁朝外面；
- 增加前檐 14 cm 素木沿板与后檐 6 cm 滴水收边，不加文字、复杂装饰
  或第二材质；预计构件 **39 件**，而非首轮的 37 件；
- 屋顶保持柱间 **18 cm** 落差，屋面旋转的净长、厚度投影、檐口
  边界均按纯几何公式计算；静态数值复核：约 -8.93° 坡角，
  最高 Z=230 cm、Y 半宽=70 cm，前柱顶约 224.83 cm、
  后柱顶约 206.83 cm，顶部无遮挡的高度余量合理；
- runner 继续严格核对资产 ID、39 件各类构件、0 非流形边、
  UV、材质、碰撞代理、三个轴向尺寸、PBR v2、FBX/BLEND/贴图与
  正背两张预览；并新增檐口/挡板配置数值和外廓的 QA 门禁；
- `test_wood_stall_profiles.py` 执行从真实生成器 AST 抽出的
  `canopy_geometry` 与 `canopy_underside_height` 纯函数，
  检查屋顶边界、柱子高度、39 件数等；回归测试不需 Blender。

**验证边界：** 当前仅完成 GitHub 源码和几何公式检查，**v2 尚无
用户本地 Blender 5.2.3 自动 QA 或新截图**。请用户只运行原
`run_stall_pilot.ps1 -Seed 42 -RunTests` 单款脚本（含 git pull），
然后发送新目录的 `review.html` 正背截图。旧 v1 图片已检查，
但**不能**自动代表 v2 成功。A002 暂缓，货架、木箱、石材及暂停的
NPC 保持不动；P0 仍 40 款，不作正式美术/UE5 批准。

## 2026-11-10 21:23 — 摊位 A001 v2 首次运行被脆弱文案测试拦截；已修复

用户本机同步到 `48147f3`，检测到 Blender **5.2.3 LTS**，创建
`art/workspace/stall_pilot_20261110_212305_0b0b00/`，但
`run_stall_pilot.ps1 -RunTests` 在进入 Blender 生成器之前退出。
唯一报告的失败用例是
`test_wood_stall_profiles.MarketStallContracts.test_unchanged_two_stall_p0_budget`。
该测试错误地要求自由文本 `p0_scope_note` 包含精确短语
`"two market stalls"`，而 v2 更新后配置为 `"exactly two stalls"`；
**资产预算和配置本身没有发生变化**：只有 A001
`wooden_counter`、A002 `cloth_awning_reserved` 两个槽位，
且仅 A001 启用生成。

已将该条脆弱断言改成基于 JSON **结构** 的强制检查：
`len(profiles)==2`，且唯一启用类型为 `wooden_counter`；
原先的资产 ID、A002 禁用、230×140×230 cm 尺寸以及 v2 的
39 件、屋檐/柜台、材质和拓扑门禁完全保留。通过连接的 GitHub
源码独立复核了所有本轮契约字符串、两槽预算和配置数据；
未在用户 Windows 上执行回归套件，因此仍需再次运行 `-RunTests`。

**本次没有开始 Blender 生成 A001 v2**，失败批次只有测试日志，
没有 v2 OBJ 可以复用。下轮运行原脚本即可，先执行测试，再生成；
不改木材 PBR、已经审核的木箱/货架/石材，不启动 A002 或 NPC，
不升级任何 `HUMAN_APPROVED` / UE5 状态。


## 2026-11-10 — 坊市木制交易摊位 A001 v2 双角度视觉原型通过

收到用户上传新版正反视图
`ENV_STALL_MARKET_A001(2).png` 与
`ENV_STALL_MARKET_A001_Back(2).png`，观察到：
前后屋面从立柱外缘伸出明显的朴素木檐，柜台正面加高加深的木质
挡板更可辨认，双层储物/交易台面与上下空间连贯；
整体仍是简单的四柱木交易摊位，材质色系与已经视觉审核的货架、
木箱一致，没有看到当前视角下明显破面或悬浮组件。

**视觉原型判定：`VISUAL_PROTOTYPE_PASSED`**。
A001 不再反复调整模型/木纹。用户此回合只给出截图，
**没有新版 Windows Blender 终端输出和 QA JSON**，
因此本记录**不宣称新版自动 QA 通过**，也不自动确认 39 件实际
网格、Collision、Lightmap UV、FBX UE5 导入、游戏内体验或正式
`HUMAN_APPROVED`。此前代码的严格门禁仍保持，但静态代码门禁
不能替代本机真实报告。

阶段边界：结束本款 A001 的截图视觉评审；P0 木制摊位 A002 是
预留的第二款，当前 `cloth_awning_reserved.enabled_for_pilot=false`。
只有真正启动 A002 开发时才新增其生成与 QA；不更改已通过视觉
原型的木箱、货架、山石和石阶，不启动 NPC 训练，
不扩大 P0 40 款预算。


## 2026-11-10 — 剩余 P0 31 款批量生成代码实现，等待一次性 Windows 验证

用户将审核方式调整为**先编码所有剩余场景资产，再统一审核**。
基于 P0 40 款预算统计：已有9款视觉原型，未制作31款。
[集中审核/交付约定](P0_BATCH_REVIEW.md)已记录逐项清单与边界。

本次代码实现：
- 数据源 `p0_remaining_assets.json`：31个互不重复资产ID，
  分布于16类（自然、建筑、道路、坊市和修炼设施），
  9个历史视觉原型不会生成。
- `generate_p0_remaining.py`：按 variant 调用封闭木材、
  石块、圆柱、椭球、石板、薄布及植被等组合；每款独立模型，
  OBJ+MTL 传递 `P0_SURFACE_*` 材质标签；生成器检测
  0非流形边、UV、尺寸、面数预算，并写 JSON 证据。
- `p0_multi_pbr.py`：每种真实使用材质都生成可携带的
  BaseColor/Roughness/OpenGL Normal PNG；木材复用此前
  `make_wood_maps` 的已审核 v2 算法，其他自然材质使用低饱和
  自主程序纹理。处理器通过新显式 `--p0-multi-pbr` 开关启用；
  木材/山石/石阶原有参数不改变，跨闭合构件不误焊顶点。
- `run_p0_batch.py` + `run_p0_remaining_batch.ps1`：
  一条命令先运行全部旧测试与新测试，再为31个资产顺序执行
  Blender生成→通用处理→单款QA；有失败继续其他资产。
  每款两张512px正反视图、FBX、BLEND、QA JSON、材质图；
  集中输出 `review.html` 和
  `p0_remaining_review_bundle.zip`，支持失败日志追踪。
  以输入源SHA256和实物输出QA校验复用成功尝试，失败项
  不覆盖旧日志/模型，进入单独 attempt_NNN。

**已做的检查：** 清点31+9=40、ID无重复、16类别分配、
旧单款生成代码不修改、材质开关互斥并保留旧PBR路径、
PS1为ASCII-only及新静态测试契约。**本机Blender批次尚未运行，
实际几何/MTL导入/纹理/尺寸/完整测试执行均待用户验证**；
不能声称31款已通过QA或外观、不能确认UE5导入或游戏内物理。

下一步仅需用户同步GitHub并运行
`run_p0_remaining_batch.ps1 -RunTests`；运行后**一次性上传**
`art/workspace/p0_remaining_batch_v1/p0_remaining_review_bundle.zip`
而非31次截图。若生成失败，ZIP同样会包含失败日志，优先
只修受影响的资产。旧9款保持冻结、NPC暂停、UE5验收另行进行。


## 2026-11-10 — P0 31款首轮实际 ZIP 证据与批量 V2 代码修正

用户按一次性审核约定提供
`p0_remaining_review_bundle.zip`（28.31 MB）。
归档包含283项：31份生成 JSON、31份加工 JSON、
62张正背预览图、程序化PBR贴图、HTML审核页及
`run_summary.json`。总结标记 `attempted=31`、
`READY_FOR_REVIEW=31`、`FAILED=0`；
逐份核对31张处理报告：`non_manifold_edges=0`、
`uv_layers=1`、`materials>=1`、
`mesh_cleanup.merge_by_distance_applied=false`，
31/31采用 `p0_surface_pbr_v1`；仍全部标记
`quality_status=REVIEW_REQUIRED`，有 UV2/UE5
通道警告。**不包含OBJ/FBX/BLEND实物或UE5项目**，
因此不能独立复验网格物理数据或宣布引擎通过。

62张图集中视觉审核结论：**12款原型保留、19款需修改**；
具体列表及优先级：
[P0_BATCH_VISUAL_REVIEW_2026-11-10.md](P0_BATCH_VISUAL_REVIEW_2026-11-10.md)。
关键问题包括双坡屋顶中央反凹、洞府实体封口、松树/灌木球团、
竹草叶形机械、布棚硬板感、招牌十字图案与灵草变体不够区分。

本轮直接更新通用 `generate_p0_remaining.py`，新增
`closed_ring_faces` 与 `closed_sheet_faces` 两个
可单元测试的封闭面索引生成函数、弯曲薄叶/分叉枝/厚度很薄的
布片闭合网格、植被和洞府与屋檐定点修复。
`p0_remaining_assets.json` 把已审12款标记V1保留、
19款标记V2修改；`run_p0_batch.py` 增加实际几何部件
与屋顶坡向语义 QA，检验新叶/布片拓扑，并通过已上传ZIP的
V1源指纹与旧处理器/PBR Git blob SHA 固定校验，决定是否复用
旧12款。**新代码仅通过仓库源码/几何索引审查，
尚未获得 Windows Blender 新批次验证。**
下一步只运行原一键命令（支持断点），再上传新的
`p0_remaining_review_bundle.zip` 一次性复核；
不改旧9款、不运行NPC、不自动升级资产状态机。


## 2026-11-10 — 第二轮P0 ZIP：31/31 自动QA，26款留用与5款 V3 定点迭代

用户第二次集中提交 `p0_remaining_review_bundle(1).zip`；
完整核对：
- `run_summary.json` 为31款`READY_FOR_REVIEW`、
  0失败，12项旧 `attempt_001` 与19项新版
  `attempt_002`，基线指纹
  `74a7a982f73fe28c9320a7acce7384f48f1d6a8971cc3540359cd2b74a71c27e`。
- 31份处理 QA `quality_status=REVIEW_REQUIRED`，
  `non_manifold_edges=0`、`uv_layers=1`、
  `collision_generated=true`、
  `mesh_cleanup.merge_by_distance_applied=false`。
  两张预览/款均存在，仍未收到 FBX/BLEND 和 UE5 实测。
- 两角度视觉审核结果 **26款保留、5款暂不通过**。
  5款仅是 `ENV_PINE_A001`、`ENV_PINE_A002`、
  `ENV_BAMBOO_A001`、`ENV_SPIRIT_HERB_A001`、
  `ENV_SPIRIT_HERB_A002`。逐项依据见
  [V2报告](P0_BATCH_VISUAL_REVIEW_V2_2026-11-10.md)。

已更新共用生成器中 `tree`、`bamboo` 和 `herb`
三个函数，将松树改宽阔非对称云冠、竹子改密集有节分枝、
灵草改贴地阔叶和拱形蕨叶；旧材质、共享
`process_static_asset.py`、PBR及26款视觉可留用资产
均不修改。更新
`p0_remaining_assets.json` 将视觉版本定义为12(V1)+
14(V2)+5(V3)；`run_p0_batch.py` 增加已上传
V2批次指纹和实际旧QA及依赖SHA一致性检查，
只允许26款历史原型复用，新5款强制重新生成。
V3 QA 另验证松冠次级枝/云冠叶、竹节/竹叶与两类灵草
新构件计数，并测试旧造型不可能冒充新版本。

**验证边界：** 旧V2自动QA实际通过且视觉复核已完成；
但V3未在用户本地 Blender 5.2.3 执行，
不宣称 V3 5款已具备技术或视觉批准。下一步仍
只运行相同的一键脚本，上传更新的单个 ZIP；
不改变原 P0 40款预算，旧9款不重做，NPC暂停。


## 2026-11-10 — P0 V3 真实ZIP审查：31款QA通过、31款视觉原型通过

用户上传 `p0_remaining_review_bundle(2).zip` 后逐项验证
31份 `generation.json`、31份处理QA、62张正背预览和
实际PBR图，记录 **31 READY_FOR_REVIEW / 0 FAILED**。
指纹 `858b3cc047dc822953018814e61e81a2569a1868049382b3753a5ce929583ea7`，
版本配比为 **12个 attempt_001 + 14个 attempt_002 +
5个 attempt_003**。所有31份：
`quality_status=REVIEW_REQUIRED`、0非流形、
UV层>=1、碰撞代理存在、清理未误焊、面数与生成记录一致、
材质槽/Surface/PBR贴图完整且非空；完整证据检查0项不一致。

五款V3正反面图像与上轮V2并排观察：两款松树从密集重复
叶冠到疏朗云状松针簇，竹子由稀疏到8竿/48竹节/
240叶片，两款灵草从圆土盘展示式模型改为贴地阔叶/玉芽、
拱形蕨状羽叶且轮廓有明显区别。技术数据：
松A001 157件/5510面、松A002 193件/6750面、
竹A001 336件/4544面、灵草A001 39件/882面、
灵草A002 129件/1932面；五款零非流形、外形尺寸符合配置。

**V3五款视觉原型可保留**，与之前26款合计
31/31本批视觉原型达标；加上历史9款P0视觉原型，
**40/40款已有可用于后续引擎整合的视觉原型方向**。
不等价于 `HUMAN_APPROVED` / `UE_IMPORTED`
/`IN_GAME_VERIFIED`。31份QA仍是
`REVIEW_REQUIRED`，无OBJ/FBX/BLEND或UE5工程随ZIP；
缺单独Lightmap UV2、桥梁/洞府专用碰撞、
真实植被风摆与布料物理、引擎性能验收。

完整报告：
[P0_BATCH_VISUAL_REVIEW_V3_2026-11-10.md](P0_BATCH_VISUAL_REVIEW_V3_2026-11-10.md)。
阶段切换：冻结P0全部原型，**不要第四轮重跑Blender**；
后续从UE5 FBX资产导入/材质/LOD/UV2/碰撞技术验证开展。
NPC训练继续暂停，P0不增量。


## 2026-11-10 — 用户推翻此前“视觉原型足够接近目标图”的结论

用户反馈：**所有这些资产离期望渲染图差距依然明显**。
前文三轮的31款机器QA实证仍然成立，
但“视觉原型通过”仅指程序化基本形体可以作为白盒
/技术占位，不代表《STYLE_GUIDE.md》中“与项目美术
基准图统一”的验收要求已经实现，也不代表最终美术质量合格。
正式质量状态为**未得到用户批准**。
需重新建立用户指定渲染图与同镜头实际场景的对比，
先提升最影响画面的大资产和材质，再考虑量产。
详细更正规格见 [TARGET_QUALITY_GAP.md](TARGET_QUALITY_GAP.md)。
保持现有 QA/FBX 数据可复用，不重新随机生成40个形体；
NPC继续暂停，UE5正式视觉验收仍未进行。

## 2026-11-11 — A001目标参考驱动的Hero Shot生成代码首版

按用户指定顺序实施第一阶段：先同镜头白盒、后高细节候选、
再对照审核。提交
`blender/valley_hero_shot.py`：
相机焦距32mm两阶段严格一致；组合独立瓦片和檐梁的木构商铺、
门窗格子、旧石板路、结构木桥、溪岸岩石、真实洞口、
松树/竹子、布棚及远峰/薄雾；用既有15款P0 ID分组并可导出
`*_HERO_CANDIDATE.fbx`、编辑场景 `scene_hero.blend`、
白盒/高细节两张 PNG 与单文件 `valley_hero_a001_review_bundle.zip`。
`run_valley_hero_shot.ps1` 为Windows 5.1/7 ASCII-only单条命令、
独立批次目录、错误日志与结果校验；附无Blender的
`test_valley_hero_shot.py` 用于语法/预算/相机/流程契约。
本轮不修改原P0 40项资产登记、不覆写旧Blender批次、不改NPC状态。

**验证边界：只完成GitHub源码和静态结构检查，未在用户本地
Blender 5.2.3真正执行。** 此次程序材质属于Blender程序节点，
并未烘焙成可在UE5直接重建的每材质PBR PNG；原有资产测试证据
不等于新Hero组件测试成功。自动化图像产物、实际15个FBX、
与目标512px渲染图的同机位画面观感仍待用户本机实跑提交ZIP，
不自动签发`HUMAN_APPROVED`或引擎状态。

## 2026-11-11 — 修复 Hero Shot 测试在 Windows PowerShell 5.1 的 stderr 中断

用户实际运行时，Python unittest 第一项已显示 `... ok`，但 verbose
进度写入原生 stderr；在 `$ErrorActionPreference = "Stop"` 下，
PowerShell 5.1 把它提升为 `NativeCommandError`，导致 Blender 尚未启动。
这是 PowerShell 进程流处理问题，不是测试失败或 Blender 模型 QA 失败。

修复已直接提交到 `main`：
- `run_valley_hero_shot.ps1` 使用 `Start-Process` 启动 Python；
- stdout/stderr 分别保存为 `contracts.stdout.log` 与
  `contracts.stderr.log`，合并副本为 `contracts.log`；
- 根据 `$testProcess.ExitCode` 判断成功/失败，不再让 PowerShell
  原生 stderr 适配器误判；
- `test_valley_hero_shot.py` 增加回归契约，确保不恢复直接 native
  pipeline 调用，并检查两路日志及退出码门禁。

代码已提交，尚未在用户 Windows 主机实跑。下一次执行同一条 Hero
Shot 命令即可验证静态测试是否通过并继续启动 Blender；不得将本次
修复误报为已经成功渲染或通过美术验收。

## 2026-11-11 — Blender 原生 stderr 捕获及日志目录门禁修复

第二次用户实跑已通过全部静态契约测试，进入 Blender 启动后，
PowerShell 5.1 再次将 Blender 的 Python traceback stderr 提升为
`NativeCommandError`，在控制台仅留下 traceback 开头，遮蔽了真实
Python 异常。现已修正与 Python unittest 相同的进程流问题：
- PowerShell 用 `Start-Process` 启动 Blender，不再直接调用
  `& $BlenderPath @cmd`；
- `blender.stdout.log` 和 `blender.stderr.log` 分开捕获，
  合并为 `blender.log`，根据 `$blenderProcess.ExitCode` 判定；
- 错误时打印日志最后80行，保留完整 traceback 路径；
- Blender 场景脚本的“新输出目录必须为空”检查允许启动器创建的
  六种日志文件，避免修复 stderr 后把这些日志误判成已有美术产物；
- 静态契约增加 Blender 两路日志、真实退出码及日志白名单回归测试。

**仍未声称本机 Blender 成功。** 本次修复的目的就是让下一次用户实跑
可以看到真实异常；若 Blender 仍有 Python/API/FBX 问题，将依据完整
`blender.log` 的最后80行继续修复，而不是猜测或要求用户手改代码。

## 2026-11-11 — 半写实样板源码与运行进度可观测性

已直接修改原 Hero Shot 生成器和现有静态测试：
- 多尺度材质层、逐材质粗糙度/凹凸配置；
- 收尖立体松针簇、分层岩脊、非规则石板、窗格凹入；
- 柔和暖色方向光和分阶段 Blender 日志；
- PowerShell 改为实时转发 stdout/stderr 新增行，并每15秒输出进程 CPU/RAM 心跳。

静态契约现为10项，覆盖风格 profile、材料键/参数一一对应、
几何形态与 PowerShell 实时日志。**尚未在用户本机执行**；
下次实际运行需观察10项测试、Blender完成日志、两张同镜头预览及
review ZIP。只有收到真实输出后，才能判断几何、材质、光照是否符合目标。

后续增量：商铺立面由整块灰泥板改为门窗开口周围的分块墙板，
深色窗洞位于墙体后方；FBX 仍按原 P0 来源 ID 分组。
导出阶段增加逐 ID 进度输出。该增量尚未经过 Blender 5.2.3 实机验证。
