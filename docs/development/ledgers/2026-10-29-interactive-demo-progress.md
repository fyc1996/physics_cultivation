# SDD ledger — plan: docs/development/plans/world/2026-10-29-interactive-demo.md

- Scope: 用户要求在运行 M1 后能逐步操作、看懂行为与后果；本次为 M1.1 控制台适配器，固定场景回应，不宣称完成自主 NPC。
- Ruling: 沿用当前功能分支的新目录，保持本轮改动可按路径审阅；无新 worktree 或 Git 提交，代价是集成前须检查当前未提交变更。
- Pre-flight: Core 接口、存档 schema、原 31 项测试保持为适配器依赖；控制台只通过 submit/advance_to 与保存加载改变状态。
- Task 1 RED: 原 31/31 通过，交互占位实现 1/8 通过，7 个缺失行为用例失败。初次占位测试发现一处空集合测试保护缺失，补检查后用明确断言复现，未以崩溃作为 RED 证据。
- Task 1: 实现菜单、玩家状态与变化、借还、加工/研习启动、等待、中止与存读档；待 GREEN 验证。
- Task 2: 已接 main 的 --interactive、build.ps1 的 -Play/-BuildOnly，以及 play.cmd。默认命令运行两组测试，-Demo 保留原回归演示。
- Task 1: 首次真实实现得到核心 31/31、交互 7/8；取消后等待 60 秒恰好到期，测试却期待已逾期。测试改为加工 15 秒后中止、再等待 60 秒，覆盖真正的中途取消和到期之后；领域的到期秒仍按时规则保持。
- Task 1: complete — 核心 31/31、交互 8/8 GREEN；完整借还、加工取消、EOF、菜单输入及保存恢复均由真实 Core 状态断言。
- Task 2: 实际 Windows PowerShell -Play 入口接收完整数字输入，中文输出可按 UTF-8 解码，玩家最终18灵石/1次10进度/借约结清；旧自动 S01 仍 PASS。
- Final review: 独立只读审阅无 Critical、无 Minor；发现一项 Important：研习中主动催退绕过忙碌。测试先 8/9 RED，修正控制台主动请求入口；Core 被动收款不占接收者动作位的规则保持。待最终 GREEN。
- Final: Ruling: 本次交付固定林岚场景与逐步操作，不把完整认知、自主决策、模型和 UE 计为遗漏；代价是人物自由决策体验仍须 M2 实现。
- Final: Ruling: 资源管理器双击和具体终端字体由用户环境呈现；已检查启动入口并验证真实 PowerShell 进程输入/中文输出，审阅没有开启可见窗口。代价是未对用户当前终端字体进行可视化检查。
- Final: fixed 主动催退绕过忙碌 — `requesting_refund_while_busy_has_no_side_effects` 先 8/9 RED，入口加玩家动作检查后 9/9 GREEN；拒绝时不退款、不推进时间，研习剩余 10 秒保持。
- Final verification: 核心 31/31、交互 9/9，命令 `build.ps1`；`build.ps1 -Demo` S01 PASS。最终 `interaction_demo.exe --interactive` 真实 stdin 完成 S01，中文 UTF-8 转录位于忽略的 build/interactive-transcript.txt。
- Task 2: complete — main、构建/启动、玩法说明、真实进程验证与独立审阅完成；所有已发现 Important 已修正，无延期 Minor。
- Delivery: 本轮代码与说明保留在当前工作区，未提交或合并；Core 及存档 schema 本轮未改。
