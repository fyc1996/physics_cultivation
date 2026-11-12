# SDD ledger — plan: docs/development/plans/world/2026-10-28-interaction-core.md

- Base: `5bb69c76011e3667be96b35a85d271682e106fdb`, current branch `codex/repository-cleanup`.
- Ruling: 在当前功能分支的新建 `prototype/interaction_core/` 子目录实现，不搬动工作区或恢复已删除文件；当前设计未提交且 Git 元数据受只读限制。代价是未取得独立 worktree 隔离，需要按新增路径审查改动。
- Ruling: 用户已要求继续实现第一里程碑，采用本会话直接执行；不额外要求逐项批准开发方式。保留本日志与未提交文件，避免把既有清理改动混入提交。
- Pre-flight: Tasks 1—4 共用 `Core::submit/advance_to/state/snapshot` 和 World 数据；保存返回新 World，再由 Core 校验；未发现接口冲突。
- Task 1: 测试与接口占位已写，下一步运行 RED 并核实 Windows SDK。
- Task 1: complete — 首次真实编译成功；观察 0/2 RED，补实现后 2/2 GREEN。
- Task 2: complete — 新增测试先 2/9 RED，借还与退款实现后 9/9 GREEN。命令：`prototype/interaction_core/build.ps1`。
- Task 3: 已补加工、研习及迟退款历史测试，待运行 RED。
- Task 3: complete — 新增行为先 10/16 RED，补实现后 16/16 GREEN；S01 演示得到余额 18、研习 1/10、工具 99、借约完成。真实模拟耗时 48 秒。
- Task 3: 修正迟退款历史丢失：付款结清后旧检查跳过零余额，因此在实际退款完成时先记录是否逾期；对应测试 RED→GREEN。
- Task 4: 已写中途恢复、去重、损坏文件、备份与活动资源引用测试，待 RED。
- Task 4: 快照测试先 16/21 RED，实现后 21/21 GREEN；另以无 ID 命令和缺失到期事件快照复现两处输入边界（22/24），修正为拒绝持久化无 ID 输入、拒绝会让调度回拨的状态。

- 2026-10-29 Task 4: 复验 24/24 GREEN，含无 ID 输入及到期状态校验；演示 S01 PASS，实际包含加工第 15 秒保存恢复，结尾余额18/研习1次10进度/工具99/借约结清。独立最终审阅进行中。
- Final review: 独立只读审阅确认现有 24/24，通过静态路径指出两项 Important，无 Critical、无 Minor。
- Final: fixed 写端与读端限制不一致 — `command_id_boundaries_remain_loadable`、`oversized_unused_command_fields_are_rejected`、`oversized_collection_preserves_good_save` RED→GREEN；命令检查派生 ID 空间，保存前按同一解码器验证精确内容。
- Final: fixed 活动动作占用与时长结构不完整 — `processing_reservations_must_be_complete`、`transfer_participants_must_be_complete`、`transfer_money_reservations_must_match`、`running_action_duration_must_match` RED→GREEN；启动与恢复共用动作结构定义，不重放可能已经变化的全部完成前提。
- Final verification: 31/31 GREEN，`build.ps1 -Demo` S01 PASS，退出码 0；所有七条新增回归先在旧实现失败，统一修正后全套通过。
- Final: Ruling: 个人认知、自主 NPC、模型和 UE 属于 M2—M5，本次不将它们计为 M1 缺陷；代价是该原型仅证明固定命令流程，完整玩法仍需后续实现与验证。
- Final: Ruling: 校验用于可恢复性与结构一致性，不阻止单机玩家修改自己存档；代价是该格式不提供防篡改认证，符合自由存读档方向。
- Task 4: complete — 测试、演示、独立审阅及问题修正完成；计划和说明已更新。
- Delivery: 当前功能分支中的改动保留未提交状态，无合并或推送；没有独立 worktree，后续提交须按原型和本轮文档路径选择，保留用户已有清理改动。
