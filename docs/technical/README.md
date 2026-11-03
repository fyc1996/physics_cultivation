# 技术研究、原型契约与实测

2026-11-04最新收口：[D6信息行动与真实材料投入实测](validation/G1_INFORMATION_REPORT.md)。三次GPU训练、三组500人400日旧/新网配对及实际恢复均完成；下一包接SP1/G1单World多目标。下方旧日期的“进行中/下一步”保留历史语境。

当前D6材料认识与明确投入：[执行契约](prototype/G1_INFORMATION_CONTRACT.md)、[实测报告](validation/G1_INFORMATION_REPORT.md)、[实施细目](../superpowers/plans/2026-11-03-g1-information.md)。数据/执行/知识来源、GPU拟合、真实500行为和全产品验收分别判断。

2026-11-03 D5已交付：[G1专用网络/实测](validation/G1_POLICY_REPORT.md)、[版本化K与策略契约](prototype/G1_POLICY_CONTRACT.md)。GPU三初始化、三组新500世界/实际恢复通过，175032新模型选择；信息缺失仍暴露99人缺行动，D6先信息/材料选择闭环。旧SP1默认不替换，全产品未过。

2026-11-03 D4已交付：[持续筹备与成套采购](validation/G1_PROCUREMENT_REPORT.md)、[个人K/计划及行动契约](prototype/G1_PROCUREMENT_CONTRACT.md)。同D3资源初态/产量，500规则组12次新来源重试，九OS/恢复/K审计通过；当前下一包D5正式模型接口与课程准入再GPU训练，尚非神经G1。

2026-11-03 D3阶段记录：[真实供应与再次尝试](validation/G1_SUPPLY_REPORT.md)，同World药圃/有限投入/加工/交易，16/32可真实重试；当时500生产销售60份但未集齐4份，持续筹备未过，后续由D4继续验证。

2026-11-03 D2阶段记录：[统一状态与原生准备算子](validation/G1_PREPARATION_REPORT.md)，同人物接普通积累/控制练习/调息/真实交易，规则共享课程与神经G1分开验收；当时供应链及神经训练未接入，后续以D3/D4报告为准。

2026-11-03：[G1领域执行首片](validation/G1_EXECUTION_REPORT.md)，采用内容绑定、真实资源/占位/辅助/凝成稳固/失败恢复与16/32人换进程因果；Python参考后端，未接原生500人或模型G1，D未整体完成。

返回[全部文档](../README.md)。这些资料服务工程和研究；当前核心世界设计见[系统索引](../product/systems/README.md)。

**当前优先验证：[至少500名NPC共享世界的持续自主、个人计划与NPC间往来](validation/SHARED_NPC_AUTONOMY.md)。**已有[首轮共享实测](validation/SHARED_NPC_REPORT.md)，仍须改进覆盖、行为与容量，尚未整体通过；借炉、独立候选评分和M3a成长证据继续保持各自边界。

## 研究与方案比较

| 文档 | 状态与用途 |
|---|---|
| [NPC决策研究](research/NPC_DECISION_RESEARCH.md) | 有来源的研究与设计建议；语言模型方案保留作比较，不自动确定最终后端 |
| [500人架构评估](research/NPC_500_ARCHITECTURE.md) | 历史调度/个人策略/专用模型方案；当前有限实测及未过项以首轮报告为准 |

## 现有原型与接入

| 文档 | 状态与用途 |
|---|---|
| [交互原型详细契约](prototype/INTERACTION_DESIGN.md) | 秒级交互、借炉、候选、认识与存档的原型契约；不直接覆盖长期系统数值 |
| [共享自主世界运行入口](../../prototype/shared_world/README.md) | 新的单一C++世界、个人K/目标/计划、规则对照与真实本地模型联测；实测进展与限制见其执行记录，不以旧借炉成绩替代 |
| [专用策略网络接口](prototype/NPC_POLICY_INTERFACE.md)、[能力与独立验收](validation/NPC_POLICY_EVALUATION.md) | SP1已实现K编码、15种策略、GPU训练/纠错及真实批量回接；证据/限制见[专网报告](validation/NPC_POLICY_REPORT.md)，完整产品仍待扩训 |
| [UE接入方案](prototype/UE_INTERACTION_IMPLEMENTATION.md) | C++领域核心、桥接和第三人称呈现的工程草案；不是全部已接入的证明 |
| [原型目录说明](../../prototype/interaction_core/README.md) | 实际运行入口和已有实现记录；具体覆盖以该目录和对应验证为准 |
| [长期领域首运行范围](prototype/LONG_TERM_CORE_SCOPE.md)、[M3a模块](../../prototype/cultivation_core/README.md) | M3a成长与M3b/M4必要共享子集已运行；G1、完整资源/学习/人口及3D继续分段，不将有限共享实测外推成全部完成 |

## 实测证据与计划

[本地推理验证](validation/LOCAL_INFERENCE_VALIDATION.md)记录当时硬件、模型、缓存条件和有限请求结果。新的共享500人证据见[首轮实测](validation/SHARED_NPC_REPORT.md)，二者范围分开。[实施计划导航](../superpowers/plans/README.md)保留当前执行及历史计划，阅读旧计划不会自动扩展工程范围。

2026-11-01已补[决策模型完整训练主计划](../superpowers/plans/2026-11-01-npc-policy-training-master.md)：说明怎样从产品能力生成真实轨迹、多解标注、模仿/连续纠错/有条件的长期强化学习，逐步扩训到修行、社会、地图、战术与长期世界，再做500人和3D联合验收。原[SP1计划](../superpowers/plans/2026-11-01-npc-policy-training.md)定位为首版工程附件；[账本](../superpowers/plans/2026-11-01-npc-policy-training-progress.md)记录实际实施。用户已授权执行，现已完成首版数据/GPU训练/两轮纠错/回接，500人及长窗口结论见[专网报告](validation/NPC_POLICY_REPORT.md)。

## 独立策略网络实验

训练设备约定（2026-11-01）：用户确定**GPU优先训练**；正式模仿/复训/增量训练及必要时的强化学习遵循[主计划§6.1](../superpowers/plans/2026-11-01-npc-policy-training-master.md#61-gpu训练的执行口径)，CPU保留短程数值对照/基准/显式回退。游戏运行时的CPU/GPU推理后端通过独立对照确定。

| 资料 | 已有记录与边界 |
|---|---|
| [PL1说明](../../prototype/policy_learning/README.md)、[报告](../../prototype/policy_learning/REPORT.md) | 冻结借炉切片的真实MLP训练、ONNX导出、C++回接及对照记录；网络只选有限候选，后续相遇含脚本，不是通用规划 |
| [PL2说明](../../prototype/policy_learning/round2/README.md)、[报告](../../prototype/policy_learning/round2/REPORT.md) | 冲突数据、容量/样本比较、独立AMD显卡训练及回接记录；建议优先审核目标/标签。500个独立World不等于共享500名NPC |

因此不再概括为“尚未开始训练”。已验证的实验路线是个人可知信息→结构化编码→候选评分网络→程序执行，但其编码和规则教师不能直接当正式游戏协议或唯一合理行为。PL实验没有载入当前长期设计JSON；新增共享原型已接成长/资源子集、个人计划/受阻重评和实际500人模型负载，完整内容与长期/3D联合承载仍待验证。本轮没有复跑或覆盖PL实验；新共享专网独立训练，具体范围和剩余能力以专网报告为准。

当前阶段和任务优先级见[阶段复盘](../product/STAGE_REVIEW.md)；历史架构/升级计划中的“尚未训练”或后端选型保留当时语境，不自动覆盖这些独立实验进展。


2026-11-01修复推进：[三个运行问题的修复报告](validation/NPC_POLICY_REPAIR_REPORT.md)与[原计划R1—R6](../superpowers/plans/2026-11-01-npc-policy-training.md#8-sp1修复包长期吞吐可靠恢复受阻后改路用户授权执行)。默认sp1-v2，GPU纠错、500人新留测与真实中断恢复均独立记录；月/年仍按实际完成跨度分项，不回写v1失败。

2026-11-02计划修订：[主计划v1.2](../superpowers/plans/2026-11-01-npc-policy-training-master.md)与[SP1当前N0—N6](../superpowers/plans/2026-11-01-npc-policy-training.md#9-2026-11-02后续实施队列当前采用)将长期执行、行为/数据和联合复验分开；[新验收定义](validation/NPC_POLICY_EVALUATION.md#8-下一轮验收口径与n0实现)已由N0实现基础字段；行为审计/完整产品判定仍未完成。当前优先级只见阶段复盘，旧报告保留当时边界。

2026-11-02后续实施：[N0测量与N1首个历史流程](validation/NPC_POLICY_N0_N1_REPORT.md)记录已实现的计时/判定、不可变成长状态与共享历史封存、实际换进程交易/取消；N1整体及年度容量仍未完成，未新增GPU训练。

2026-11-02后续：[必要恢复边界与N4首轮行为诊断](validation/NPC_POLICY_N4_REPORT.md)分析原三组500人材料，分接受步骤/完成结果、个人K/W解释及最终K候选截取；没有新训练或500人推进。深入提速放后，当前优先级按主计划v1.3和阶段复盘。

2026-11-02继续：[N4候选覆盖实际配对](validation/NPC_POLICY_SHORTLIST_REPORT.md)完成三组×两方案×500人24h及完整审计，结果混合，默认legacy不变。新增逐次个人候选上下文、恢复profile绑定和失败来源交叉统计；尚未做新训练/月年/3D。

同轮继续N4：又完成六段500人24h材料/价格消融，旧六段经17255条候选复算后复用；价格单项与原实际轨迹相同，材料结果混合，仍不切默认。原求教选择有最高分并列现象，下一项查同分选择/受阻反馈；[报告§5](validation/NPC_POLICY_SHORTLIST_REPORT.md#5-同轮继续拆分材料与价格)。

2026-11-02 v1.4：[重评与精确同分选择实测](validation/NPC_POLICY_TIE_REPORT.md)，三组六段500人24h／17467次新选择，完整审计无错，500人实际换进程接续一致；保留原默认与权重，下一包受阻反馈。年度未过，深度性能工作后置。

2026-11-02 v1.4 B：[个人失败回执实测](validation/NPC_POLICY_FEEDBACK_REPORT.md)，精确本人回执/截点、训练准备编码和未审建议，500人配对与实际换进程；旧网输入不变、新通道模型覆盖0。GPU接网和行为收益留C验证。

2026-11-03 v1.4 C：[独立开局与正式反馈模型实测](validation/NPC_POLICY_GENERATION_TRAINING_REPORT.md)，3个实际GPU候选、529部署/消费、12段500人24h及真实换进程；行为不稳定，保留旧默认。源、输入、资源因果与阶段边界分项，不冒称全年/3D通过。
