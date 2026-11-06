# 技术研究、原型契约与实测

2026-11-05：**模型训练已按用户要求暂停，先完善游戏其他方面。** [模型阶段总结与恢复训练说明](models/NPC_POLICY_MODEL_SUMMARY.md)是当前模型入口；[分类实测记录](validation/README.md)保存各版本证据。旧计划中的“下一步”保留历史语境，不自动继续训练。

## 先按用途查阅

| 用途 | 入口与边界 |
|---|---|
| 当前模型与恢复训练 | [模型阶段总结](models/NPC_POLICY_MODEL_SUMMARY.md)；优先阅读，区别最新511、旧411及SP1默认 |
| 最新实际训练与验证 | [148维模型报告](validation/ACCESS_POLICY_TRAINING_REPORT.md)；500人仅3日，完整成长与长期承载未通过 |
| 查历史数字和失败原因 | [分类实测记录](validation/README.md)；各版本、窗口、规则/模型分别判断 |
| 查游戏整体范围 | [阶段复盘](../product/STAGE_REVIEW.md)、[系统设计](../product/systems/README.md)、[具体内容](../game_content/README.md) |
| 查计划与执行账本 | [计划索引](../superpowers/plans/README.md)、[阶段技术方案](../superpowers/specs/README.md)；主计划第27节记录暂停，旧下一步不自动执行 |

## 研究与方案

| 文档 | 用途 |
|---|---|
| [NPC决策研究](research/NPC_DECISION_RESEARCH.md) | 离线决策、模型路线及比较依据，不等于当前模型全部实现 |
| [500人架构研究](research/NPC_500_ARCHITECTURE.md) | 调度与规模方案，实际容量以对应版本实测为准 |

## 原型和接口契约

[完整契约索引](prototype/README.md)按领域和协议列出全部12份文件，下面保留常用入口。

| 资料 | 用途与边界 |
|---|---|
| [交互契约](prototype/INTERACTION_DESIGN.md)、[原型入口](../../prototype/interaction_core/README.md) | 旧秒级交互、借炉、责任和存档切片 |
| [长期领域范围](prototype/LONG_TERM_CORE_SCOPE.md)、[成长模块](../../prototype/cultivation_core/README.md) | 正常积累/时间/中断等领域子集，不等于完整成长世界 |
| [共享世界入口](../../prototype/shared_world/README.md) | 当前与历史共享执行入口，实际模式/模型来源明确分列 |
| [专网入口](../../prototype/npc_policy/README.md)、[SP1接口](prototype/NPC_POLICY_INTERFACE.md) | 早期SP1与旧默认使用说明；不是新148维接口 |
| [统一多目标策略契约](prototype/UNIFIED_POLICY_CONTRACT.md) | 统一网的候选、个人K、预算/授权及早期协议沿革；最新0.4查模型总结与版本化代码 |
| [能力逐项映射](prototype/D7_CAPABILITY_MAPPING.md) | 已接能力与待接分支，防止将普通交易当完整委托、短段学习当掌握 |
| [学习接续](prototype/CONTINUATION_CONTRACT.md)、[消息与筹备](prototype/RESPONSIVE_CONTINUATION_CONTRACT.md)、[完整练习](prototype/FOUNDATION_PRACTICE_CONTRACT.md) | D7分阶段执行边界；规则、配套夹具与实际模型覆盖分别看 |
| [UE接入草案](prototype/UE_INTERACTION_IMPLEMENTATION.md) | 领域核心、桥接与3D呈现的工程方案，不是已全部接通的证明 |

## 独立早期模型实验

| 入口 | 范围 |
|---|---|
| [PL1说明](../../prototype/policy_learning/README.md)、[报告](../../prototype/policy_learning/REPORT.md) | 冻结借炉切片、MLP、ONNX/C++回接；不是通用自主世界 |
| [PL2说明](../../prototype/policy_learning/round2/README.md)、[报告](../../prototype/policy_learning/round2/REPORT.md) | 冲突数据、容量比较与AMD显卡训练；500个独立World不能替代共享500人 |

已经验证的路线是“个人可知信息→结构化编码→候选评分网络→程序执行和反馈”。当前模型不是自由文本大模型，也尚未满足全部产品能力。训练继续采用GPU优先约定，但目前暂停；未来推理选CPU或GPU仍需以游戏端到端测试决定，不能根据训练设备直接推断。

本目录分类保持：research为研究、prototype为接口契约、models为跨阶段模型说明、validation为当时证据及紧凑数据。历史报告不移动、不重写数字，避免破坏既有引用和来源绑定。

场景风格、资产清单和生产流程归[美术资料](../art/README.md)；UE接入契约和原型接口继续由本技术区维护。
