# 实施计划与历史进度

当前按 v6.4 改善计划和验收结果推进功能开发及模型训练。2026-11-21 的 [v5.4 六步实施](npc/2026-11-20-mind-v54.md)及 [验收报告](../../technical/validation/MIND_V54_TRAINING_REPORT.md)保留当时的质量失败和未跑满窗口。

## 按主题查阅

| 类别 | 入口 |
|---|---|
| 早期交互、修行与共享世界 | [玩法及领域计划](world/README.md) |
| NPC 交互与个体决策 | [NPC 开发计划](npc/README.md) |
| 模型训练与评估 | [训练计划](training/README.md) |
| 共享运行与性能 | [运行与性能计划](runtime/README.md) |
| 美术和生成工具 | [美术制作计划](art/README.md) |

实施前的工程方案见[阶段方案](../specs/README.md)，实际执行记录见[执行账本](../ledgers/README.md)。

## 当前状态与恢复入口

| 文档 | 当前效力 |
|---|---|
| [v6.4 人物交互改善计划](npc/2026-11-30-npc-v64-interaction-roadmap.md) | 当前执行入口，按教学留出退化、知识与互助、组织长期世界和联合验收推进 |
| [v6.4 NPC 从零训练实施计划](training/2026-12-03-npc-v64-scratch-training-plan.md) | 离线人物决策题库、随机初始化训练与多人世界验收 |
| [v5.4多类交互、个人处境和真实义务](npc/2026-11-20-mind-v54.md) | 六项开发与实际训练、2D、人口验证已执行；完成执行不等于通过全部能力／性能验收 |
| [v5.3统一目标、连续课程和批评分](npc/2026-11-20-mind-v53.md) | 八目标、13项标签、两容量GPU继承、开发行为选型、目标经历、串行／批评分等价已执行；模型质量与性能结论查实际报告 |
| [v5.2多目标事务、后果学习和等价提速](npc/2026-11-20-mind-v52.md) | 三项开发、实际GPU训练、12组配对世界、Edge与500人快慢等价已执行；学习／实操退步和1秒预算未过，保留实验版 |
| [v5.1个人判断、人格课程和继承训练](npc/2026-11-20-mind-v51.md) | 三项已执行，真实GPU／新世界／Edge／500人证据已保存；自然资源闭环与1秒预算未通过 |
| [个体心智 v5 实施登记](training/2026-11-19-mind-v5-training.md) | 本轮已获授权，架构首片、新课程、两容量训练和行为验证已执行；完整设计未验收 |
| [模型阶段总结](../../technical/models/NPC_POLICY_MODEL_SUMMARY.md) | 各版本能力、缺口和本地原件索引 |
| [历史训练主计划](training/2026-11-01-npc-policy-training-master.md) | 保留当时的实施路线和第 27 节历史决定 |
| [历史执行账本](../ledgers/2026-11-01-npc-policy-training-progress.md) | 记录早期执行、证据和当时决策 |
| [511 训练包](training/2026-11-05-access-training.md) | 旧版能力与边界见[实测报告](../../technical/validation/ACCESS_POLICY_TRAINING_REPORT.md) |
| [产品阶段复盘](../STAGE_REVIEW.md) | 整体游戏状态和设计/内容分类；当前不另外启动游戏功能任务 |

对应的实施前方案见[阶段技术设计索引](../specs/README.md)。

## 历史计划索引

以下保留各阶段的原文件和执行记录；未勾选项或原文中的“当前/下一步”不自动授权继续。先按主题找计划，实际结论查[实测资料](../../technical/validation/README.md)。

### 交互与共享世界起步

| 文件 | 当时主题 |
|---|---|
| [2026-10-28-interaction-core-progress.md](../ledgers/2026-10-28-interaction-core-progress.md) | SDD ledger — plan: docs/development/plans/world/2026-10-28-interaction-core.md |
| [2026-10-28-interaction-core.md](world/2026-10-28-interaction-core.md) | 人物交互核心首个里程碑 Implementation Plan |
| [2026-10-29-interactive-demo-progress.md](../ledgers/2026-10-29-interactive-demo-progress.md) | SDD ledger — plan: docs/development/plans/world/2026-10-29-interactive-demo.md |
| [2026-10-29-interactive-demo.md](world/2026-10-29-interactive-demo.md) | 逐步操作演示 Implementation Plan |
| [2026-10-29-npc-500-upgrade.md](runtime/2026-10-29-npc-500-upgrade.md) | 500 人自主 NPC 原型升级 Implementation Plan |
| [2026-10-29-npc-lending-progress.md](../ledgers/2026-10-29-npc-lending-progress.md) | SDD ledger — plan: docs/development/plans/world/2026-10-29-npc-lending.md |
| [2026-10-29-npc-lending.md](world/2026-10-29-npc-lending.md) | NPC 用炉安排与借用协商 Implementation Plan |
| [2026-10-31-long-term-growth-core-progress.md](../ledgers/2026-10-31-long-term-growth-core-progress.md) | SDD ledger — plan: docs/development/plans/world/2026-10-31-long-term-growth-core.md |
| [2026-10-31-long-term-growth-core.md](world/2026-10-31-long-term-growth-core.md) | M3a 长时成长领域基座 Implementation Plan |
| [2026-10-31-shared-autonomy-progress.md](../ledgers/2026-10-31-shared-autonomy-progress.md) | SDD ledger — plan: docs/development/plans/world/2026-10-31-shared-autonomy.md |
| [2026-10-31-shared-autonomy.md](world/2026-10-31-shared-autonomy.md) | 共享世界自主NPC Implementation Plan |

### 首版专网与长期训练路线

| 文件 | 当时主题 |
|---|---|
| [2026-11-01-npc-policy-training.md](training/2026-11-01-npc-policy-training.md) | 面向修仙沙盒产品的专用决策网络 Implementation Plan |

### 修行资源与G1领域

| 文件 | 当时主题 |
|---|---|
| [2026-11-03-g1-execution.md](world/2026-11-03-g1-execution.md) | v1.4 D1：采用内容的G1执行内核 |
| [2026-11-03-g1-information.md](world/2026-11-03-g1-information.md) | D6批次认识与明确投入 Implementation Plan |
| [2026-11-03-g1-policy.md](training/2026-11-03-g1-policy.md) | D5 G1策略网络 Implementation Plan |
| [2026-11-03-g1-preparation.md](world/2026-11-03-g1-preparation.md) | v1.4 D2：统一状态的修行准备与原生成长接口 |
| [2026-11-03-g1-procurement.md](world/2026-11-03-g1-procurement.md) | D4持续筹备与成套采购 Implementation Plan |
| [2026-11-03-g1-supply.md](world/2026-11-03-g1-supply.md) | v1.4 D3：真实新鲜介质供应与再次尝试 |

### D7学习、实践与统一策略

| 文件 | 当时主题 |
|---|---|
| [2026-11-04-continuation.md](world/2026-11-04-continuation.md) | D7.1 Single World Continuation Implementation Plan |
| [2026-11-04-foundation-practice.md](world/2026-11-04-foundation-practice.md) | D7.2B 完整筑基卷练习与持续借阅实施计划 |
| [2026-11-04-responsive-continuation.md](world/2026-11-04-responsive-continuation.md) | D7.2A 实际消息、自有书卷与筹备执行计划 |
| [2026-11-04-unified-policy.md](training/2026-11-04-unified-policy.md) | D7.3 统一多目标策略接口与首批课程实施计划 |

### 预算、性能及书卷认识纠错

| 文件 | 当时主题 |
|---|---|
| [2026-11-05-access-knowledge.md](training/2026-11-05-access-knowledge.md) | 个人书卷认识与标签审核实施计划 |
| [2026-11-05-budget-training.md](training/2026-11-05-budget-training.md) | 预算与授权课程、GPU纠错和新世界验证 |
| [2026-11-05-learning-budget.md](training/2026-11-05-learning-budget.md) | D7.3后续：学习预算判断首片 |
| [2026-11-05-message-throughput.md](runtime/2026-11-05-message-throughput.md) | 邮箱提速、核验前缀缓存与原档接150实施计划 |
| [2026-11-05-personal-projection.md](runtime/2026-11-05-personal-projection.md) | 个人投影与145→150接续实施计划 |
| [2026-11-05-state-throughput.md](runtime/2026-11-05-state-throughput.md) | 状态处理等价提速与600日接续验证 |
| [2026-11-05-unified-midterm.md](runtime/2026-11-05-unified-midterm.md) | 统一网络中期真实事件接续实施计划 |
| [2026-11-05-unified-preflight.md](runtime/2026-11-05-unified-preflight.md) | 统一网络500人入口与短窗口预检实施计划 |

训练M0—M8、领域M3a—M5和D阶段包分别解释。历史计划保留各阶段的 GPU 训练约定，执行状态见对应计划和报告。
