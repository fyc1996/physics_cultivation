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
