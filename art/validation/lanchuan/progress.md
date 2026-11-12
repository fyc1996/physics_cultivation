# Execution ledger — docs/development/plans/art/2026-11-12-lanchuan-modular-environment.md

2026-11-12 用户批准设计并要求执行。当前分支 art/lanchuan-modular-environment，起点 e4816d8。

Ruling: 当前目录包含尚未提交的 UE 工程与本机 MCP 配置，保留 live 工程并在专用分支制作，不另复制大型工作树。
Ruling: 用户已批准按设计执行，计划用于实施记录，不增加一次执行确认。
Pre-flight: Task 1 的规划坐标/资产接口供 Task 2–4 使用；Task 2 导出 FBX/PBR 供 Task 4；Task 3 的米制布局由 Task 4 统一转换厘米，不能重复乘 100。
Task 1: in progress. 原生 UE MCP 返回 Transport closed；直接本机请求在默认沙箱中遭 WinError 10013，正在用获授权的本机连接恢复。

Task 1: coordinate tests pass (3), UE calibration reads 200x100x150 cm with correct positive axes; direct local HTTP MCP recovered.
Task 2: 72 actual FBX meshes, 16 PBR materials and 48 texture images imported into UE; kit source saved. Roof ridge corrected and library roof skirts have openings.
Task 3: 118 building assemblies, 28,917 planning instances; 2017-square R16/RG height field, 2m spacing, Z scale600 to avoid clipping.
Task 4: actual WP map saved with 576 HISM groups, 29,574 instances and16 cameras. Native editable road/river splines retained. Terrain had template Flat Middle additive layer; disabling that layer corrected main court collision height162.8m->155.09m. Material ComponentMask/Clamp input pins are named None, not Input; corrected.
Current work: visual QA and polish. First UE screenshot was dark with invalid terrain shader; repaired graph/exposure and template layer, new screenshot requested. Pending: bridge pier ground reach, training circular platform, prefab building blueprints, local routes/lighting/terrain screenshots, interior traversal, native screenshot capture and final independent review.
