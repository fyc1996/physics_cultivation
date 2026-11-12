# 岚川山宗 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在已有 Blender 与 UE5 工程中交付可复用构件及完整宗门环境。

**Architecture:** 资产清单约束模块接口，Blender 制作可导出网格与 PBR 贴图，装配清单驱动 UE 导入及区域组合。空间母版冻结坐标与道路，技术检查和真实镜头视觉检查分开记录。

**Tech Stack:** Blender 5.2.3 LTS / Python，UE 5.8 / Python，FBX，PNG，JSON。

**Spec:** `docs/development/specs/2026-11-12-lanchuan-modular-environment-design.md`（用户已批准执行）。

## Global Constraints

- 控制范围为东西 2800 m、南北 3600 m。
- 北为 UE +Y，东为 UE +X，位置数据使用厘米。
- 主桥两端 (1780,1690)、(1900,1690)，仅一座主要跨河木桥。
- 藏经阁严格三层，主殿主要厅堂及藏经阁三层公共空间可进入。
- 项目自有 UE 内容只写入 `/Game/PhysicsCultivation/`；保留现有用户文件与模板。
- 未获用户视觉认可时只能标为待审核。

## Review Focus

- FBX 轴向与单位：用不对称校准件测量，避免整个宗门镜像或放大百倍。
- 重复执行：仅更新本次命名对象，不能复制叠放整个场景或清空其他地图。
- 曲面屋顶与门窗：检查真实几何、收口、开洞与接缝，不能只看清单数量。
- 全域与局部：原尺度世界不能用单院落或远景遮挡冒充完整十区。
- 编辑器状态：先读当前项目及未保存状态，恢复连接不结束用户编辑器进程。

## Task 1: 恢复连接与资产接口

**Files:** `tools/art_pipeline/ue_bridge.py`、`tools/art_pipeline/lanchuan_config.py`、`tools/art_pipeline/tests/test_layout.py`、`art/manifests/lanchuan_assets.json`。

**Interfaces:** `world_to_ue(x_m, y_m, z_m) -> tuple[float,float,float]`；`LANDMARKS`、`ROUTES`；`ue_bridge.py` 提供只读发现和批准范围内的调用。

- [ ] 验证 UE 本机 MCP 握手、当前项目和编辑器状态；记录原生连接与本机回退方式。
- [ ] 测试规划西南/中心/东北转换，以及 A–J 和 R1–R4 的冻结值；先观察失败再实现。
- [ ] 输出 56 原型清单及接口，恢复连接后在新资源中验证非对称校准件。

**Verification:** `python -m unittest discover -s tools/art_pipeline/tests -v`；UE 实际尺寸与方位读回。

## Task 2: Blender 构件库与材质

**Files:** `tools/art_pipeline/build_lanchuan_kit.py`、`tools/art_pipeline/bake_lanchuan_materials.py`；设计指定的 `.blend`、FBX、贴图目录。

**Interfaces:** 输入资产清单；输出同名 FBX、材质映射及网格尺寸/面数报告。

- [ ] 先检查柱梁、开洞窗墙、瓦檐接头的小样，验证源文件和单件导出。
- [ ] 制作全部构件及必要变体；自然资产有真实非对称剪影；近景屋檐包含瓦垄、滴水、椽头。
- [ ] 生成/烘焙可进入 UE 的材料贴图，区分颜色空间、法线方向及材料粗糙度。
- [ ] 保存母库与自然/陈设源文件；出真实接缝和材质预览，检查尺度、法线、UV。

**Verification:** Blender 网格及文件读回检查，真实渲染检查，小样 UE 导入。

## Task 3: 原尺度地形、道路及区域装配

**Files:** `tools/art_pipeline/build_lanchuan_layout.py`、`art/manifests/lanchuan_layout.json`、地形高度数据；`tools/art_pipeline/tests/test_layout.py`。

**Interfaces:** 输入 `LANDMARKS`、`ROUTES`、资产尺寸；输出带区域、稳定 ID、资产、变换的装配清单，以及地形/河道/道路数据。

- [ ] 测试唯一主桥、十区、全部道路节点、三层阁楼及门窗净空；先观察缺失/错误数据失败。
- [ ] 生成适应台地的南低北高地形和连续运输/步行道路，固定桥位，保留山林缓冲。
- [ ] 组合山门、主殿、藏经阁、住宅院落、药田、工坊、演武、生态与洞府；主殿及阁楼内部真实连通。
- [ ] 构件按实例和建筑组合组织，导出布局检查及镜头定义。

**Verification:** 上述 unittest；读回全域范围、桥数量、坐标及楼层；俯视布局检查。

## Task 4: UE 实际导入、场景保存与视觉修整

**Files:** `tools/art_pipeline/assemble_lanchuan_ue.py`；`ue5/我的项目/Content/PhysicsCultivation/` 下实际 `.uasset` 与地图。

**Interfaces:** 消费 FBX、材料和装配清单；生成 `L_Lanchuan_Sect`，读取实际资源与 Actor/实例结果。

- [ ] 校准件确认后导入完整构件库，建立 UE 材质及纹理映射。
- [ ] 在新地图建立原生地形与区域组织，实际装配十区、桥、水体、植被及公共室内。
- [ ] 设置柔和日光、天空和薄雾，放置所有验收摄影机；保存地图和资源。
- [ ] 同方向截图审查瓦檐、材质频率、门窗深度、松树剪影与道路接地；修正实际暴露的问题。
- [ ] 读回资源和实例数量，重复运行验证不重叠；检查楼梯、门洞与桥面通行。

**Verification:** UE 读回地图路径、资产尺寸、材质和实例，截图与参考对照；运行时或碰撞查询检查关键路线。

## Task 5: 验证、独立审阅与交付记录

**Files:** `art/validation/lanchuan/validation.json`、`art/validation/lanchuan/README.md`、真实预览与 UE 截图。

- [ ] 运行针对本制作工具和场景的检查，分别记录技术、视觉和用户批准状态。
- [ ] 独立审阅本轮修改与交付，修复影响要求的缺陷。
- [ ] 将实际完成项、未解决问题、打开方法与证据写入验收记录；不得将未验证项标成已完成。

**Verification:** 最终资产/地图存在性及读回、检查输出、真实图像；`VISUAL_REVIEW_PENDING` 保留到用户审核。

## Execution Rulings

- 用户已明确“可以按这个执行”；直接实施，不重复请求方案或执行方式批准。
- 在当前 live 工程目录工作，使用 `art/lanchuan-modular-environment` 专用分支；现有未提交工程与本机连接不能移入另一工作树。
- 美术几何和贴图以实际导出/渲染检查为主要验证；有空间语义和幂等行为的工具代码使用有意义的测试。
- 不自动提交用户先前的修改，不推送到远端。
