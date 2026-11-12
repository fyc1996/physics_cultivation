# v6.4 材料委托与分批结算

已接入材料委托的世界命令、个人视图、NPC 决策及本地玩家入口。参与者可以报价、改价、接受或拒绝。已接受订单允许分批交付，每批使用原有原子交易结算，扣款失败时整批回退。重复命令复用第一次回执，旧版本提交被拒。到期未完成的部分可以提出追索，再由双方决定延期或结案。已交付的数量和已付金额随存档恢复。[改善计划](../../../development/plans/npc/2026-11-30-npc-v64-interaction-roadmap.md)

NPC 可以用亲自收到的库存报告发起委托，从自己的库存生成交付批次，根据义务状态提供追索和回应选项。另行训练了委托的即时回执和偏好，144 次更新候选通过重新加载。三组训练、开发、留出分别有 7848、2617、2614 条命令样本，其中新增委托样本分别为 84、28、28 条。偏好由受控分支标注，仍需开放运行验证。[训练结果](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-commission-release-training/report.json) · [权重](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-commission-release-training/144/manifest.json)

首次到期诊断中，一方忙碌时的 30 次交付被拒，导致原约定的延期提议一直未得到回答。已将同一委托和版本内不同批次的此类拒绝纳入本人短期记忆，避免换数量重复尝试。[失败轨迹和配对数据](../../../../logs/evaluate-v64-remedy-expired-partial/report.json)

已接受的委托允许买方在旅行或其他工作中接收合规批次并付款。卖方必须能执行交付，真实库存、买方现金、阅读已预留的资金以及订单版本始终校验。回归检查了买方在途状态保持不变。

23 项回归通过。Edge 在分批交付的玩家初态选择了真实交付命令，验证了支付金额和加密存档恢复。[Edge 实测](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-commission-release-browser/report.json)

## 配对自主运行

四个诊断初态各运行 1200 模拟秒，每组四人。未训练、训练两臂各自完整跑满，八条运行臂全部通过中途恢复后的行动序列和终态校验。测量开始后两臂均无外部行动。未训练臂本组没有执行委托动作。

| 初态 | 训练版实际结果 |
| --- | --- |
| 只知道对方库存、尚无约定 | 自行提出、接受并完成两单，各转移 2 单位物资及 2 单位款项 |
| 对方已收到报价 | 自主接受并完成原订单，另外自行发起并完成一单 |
| 已交付一半 | 自主交付剩余部分，原订单累计交付 4 单位、支付 8 单位 |
| 已交付一半且到期 | 自主提出追索、协商延期并完成原订单，累计交付 4 单位、支付 8 单位 |

四组使用同一地图和种子，改变的是初态阶段。普通无任务开局、角色与价格泛化，以及跨领域迁移仍需独立验证。[已知库存](../../../../logs/evaluate-v64-release-known-stock/report.json) · [已有报价](../../../../logs/evaluate-v64-release-open-offer/report.json) · [部分交付](../../../../logs/evaluate-v64-release-partial/report.json) · [到期余量](../../../../logs/evaluate-v64-release-expired-partial/report.json)
