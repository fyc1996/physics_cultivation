# 技术研究、原型契约与实测

2026-11-21：最新实验 **v5.4** 已实现共享个人处境、版本化方案与真实社会义务，完成两容量×三种子GPU继承训练、2D浏览器及500人验收执行。旧能力保留通过；借还循环、后果预测与持续性能仍有未通过项，旧默认保留。[本轮报告](validation/MIND_V54_TRAINING_REPORT.md)为最新实验和运行入口；[模型总结](models/NPC_POLICY_MODEL_SUMMARY.md)保留历史边界。旧计划不自动触发训练。

## 先按用途查阅

| 用途 | 入口与边界 |
|---|---|
| NPC 的功能与架构 | [个体心智设计](../product/systems/NPC_MIND.md)、[511 演进架构](prototype/NPC_DECISION_V5.md)；首片已实现训练，完整目标仍待验收 |
| 当前模型与恢复训练 | [模型阶段总结](models/NPC_POLICY_MODEL_SUMMARY.md)；优先阅读，区别最新511、旧411及SP1默认 |
| 最新实际训练与验证 | [408维个体心智v5.4](validation/MIND_V54_TRAINING_REPORT.md)；保留[v5.2](validation/MIND_V52_TRAINING_REPORT.md)、[v5.1](validation/MIND_V51_TRAINING_REPORT.md)、[v5](validation/MIND_V5_TRAINING_REPORT.md)和[511](validation/ACCESS_POLICY_TRAINING_REPORT.md)，不同窗口和模型分别判断 |
| 查历史数字和失败原因 | [分类实测记录](validation/README.md)；各版本、窗口、规则/模型分别判断 |
| 查游戏整体范围 | [产品定义](../product/PRODUCT_DEFINITION.md)、[系统设计](../product/systems/README.md)、[具体内容](../game_content/README.md) |
| 查开发进度与历史 | [开发记录索引](../development/README.md) |
| 查计划与执行账本 | [计划索引](../development/plans/README.md)、[阶段技术方案](../development/specs/README.md)；主计划第27节记录暂停，旧下一步不自动执行 |

## 研究与方案

| 文档 | 用途 |
|---|---|
| [NPC决策研究](research/NPC_DECISION_RESEARCH.md) | 离线决策、模型路线及比较依据，不等于当前模型全部实现 |
| [500人架构研究](research/NPC_500_ARCHITECTURE.md) | 调度与规模方案，实际容量以对应版本实测为准 |

## 原型和接口契约

[完整契约索引](prototype/README.md)按领域和协议列出契约，下面保留常用入口。

| 资料 | 用途与边界 |
|---|---|
| [交互契约](prototype/INTERACTION_DESIGN.md)、[原型入口](../../prototype/interaction_m1_m2a/prototype/interaction_core/README.md) | 旧秒级交互、借炉、责任和存档切片 |
| [长期领域范围](prototype/LONG_TERM_CORE_SCOPE.md)、[成长模块](../../prototype/cultivation_m3a/prototype/cultivation_core/README.md) | 正常积累/时间/中断等领域子集，不等于完整成长世界 |
| [共享世界入口](../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/README.md) | 当前与历史共享执行入口，实际模式/模型来源明确分列 |
| [专网入口](../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/README.md)、[SP1接口](prototype/NPC_POLICY_INTERFACE.md) | 早期SP1与旧默认使用说明；不是新148维接口 |
| [统一多目标策略契约](prototype/UNIFIED_POLICY_CONTRACT.md) | 统一网的候选、个人K、预算/授权及早期协议沿革；最新0.4查模型总结与版本化代码 |
| [能力逐项映射](prototype/D7_CAPABILITY_MAPPING.md) | 已接能力与待接分支，防止将普通交易当完整委托、短段学习当掌握 |
| [学习接续](prototype/CONTINUATION_CONTRACT.md)、[消息与筹备](prototype/RESPONSIVE_CONTINUATION_CONTRACT.md)、[完整练习](prototype/FOUNDATION_PRACTICE_CONTRACT.md) | D7分阶段执行边界；规则、配套夹具与实际模型覆盖分别看 |
| [UE接入草案](prototype/UE_INTERACTION_IMPLEMENTATION.md) | 领域核心、桥接与3D呈现的工程方案，不是已全部接通的证明 |

## 独立早期模型实验

| 入口 | 范围 |
|---|---|
| [PL1说明](../../prototype/policy_sf0_pl1_pl2/prototype/policy_learning/README.md)、[报告](../../prototype/policy_sf0_pl1_pl2/prototype/policy_learning/REPORT.md) | 冻结借炉切片、MLP、ONNX/C++回接；不是通用自主世界 |
| [PL2说明](../../prototype/policy_sf0_pl1_pl2/prototype/policy_learning/round2/README.md)、[报告](../../prototype/policy_sf0_pl1_pl2/prototype/policy_learning/round2/REPORT.md) | 冲突数据、容量比较与AMD显卡训练；500个独立World不能替代共享500人 |

已经验证的路线是“个人可知信息→结构化编码→候选评分网络→程序执行和反馈”，v5 新增分步构造选择。当前模型尚未满足全部产品能力。训练采用 GPU 优先约定；本轮已获授权并完成独立训练。推理选 CPU 或 GPU 仍以游戏端到端测试决定，不能根据训练设备直接推断。

本目录分类保持：research为研究、prototype为接口契约、models为跨阶段模型说明、validation为当时证据及紧凑数据。历史报告不移动、不重写数字，避免破坏既有引用和来源绑定。

场景视觉要求见[美术风格规范](../art/STYLE_GUIDE.md)，资产制作目录见[美术资料](../../art/README.md)。
