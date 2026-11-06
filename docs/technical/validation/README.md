# 实测与验收资料索引

2026-11-05：**模型训练暂停，当前说明统一见[模型阶段总结](../models/NPC_POLICY_MODEL_SUMMARY.md)。** 本页按内容查证据，不把历史“下一步”当当前指令。

最新实验模型是148维511，旧统一网411、SP1默认、独立领域网络及Qwen分别记录。报告中的成功/不足、模型/规则、新自主/重放、不同窗口不能合并成一份最好成绩。原报告和紧凑JSON原地保留，未移动或改写其证据字节。

## 当前模型及直接前置

| 报告 | 查阅用途与边界 |
|---|---|
| [148维策略网络实际GPU训练与真实执行](ACCESS_POLICY_TRAINING_REPORT.md) | 最新148维511：三次实际GPU训练、8组旧/新实际配对、16/32到160日、500仅3日与250切点恢复；完整成长未过 |
| [书卷使用的个人认识与决策标签审核](LEARNING_ACCESS_REPORT.md) | 训练前书卷认识审核：标签与本人K的纠错依据，单一订用上下文不当独立世界 |
| [预算与授权纠错训练及实际世界验证](BUDGET_POLICY_TRAINING_REPORT.md) | 旧144维411预算/授权纠错：与最新511分开，不覆盖后续短窗的能力边界 |
| [学习预算判断首片与实际轨迹审计](LEARNING_BUDGET_REPORT.md) | 训练前预算估计与旧轨迹审计，非新网行为结果 |

## 共享运行、状态性能与接续

| 报告 | 查阅用途与边界 |
|---|---|
| [个人投影提速与145日原档接续](PERSONAL_PROJECTION_REPORT.md) | 旧411个人投影等价与500人接续到150日；不是新版511长期验收 |
| [邮箱状态提速、核验前缀缓存与原档接续实测](MESSAGE_THROUGHPUT_REPORT.md) | 消息/邮箱等价提速与旧档接续；保留当时性能未过结果 |
| [统一网络中期真实事件接续](UNIFIED_MIDTERM_REPORT.md) | 旧统一网中期实际交易、稳定与学习，初轮150日/性能未达标 |
| [统一网络500人短窗口预检](UNIFIED_PREFLIGHT_REPORT.md) | 旧统一网500人3日及首轮换进程恢复，非完整成长 |
| [状态处理等价提速与同世界600日观察](STATE_THROUGHPUT_REPORT.md) | 状态处理等价提速及旧16人600日；不能外推新版长期500 |

## 修行、资源与统一策略沿革

| 报告 | 查阅用途与边界 |
|---|---|
| [D7.3 统一决策网络、小规模闭环与纠错实测](UNIFIED_POLICY_REPORT.md) | D7.3统一多目标网首轮与纠错、小世界GPU和实际学习；保留预算不足等负面结果 |
| [D7.2B 筑基卷实操与持续授权验证](FOUNDATION_PRACTICE_REPORT.md) | D7.2B完整练习、持续授权与恢复；规则、原缺源与配套夹具分列 |
| [D7.2A 消息、自学与筹备验证](RESPONSIVE_CONTINUATION_REPORT.md) | D7.2A消息、自学、筹费与反馈接续；新增分支的规则来源明确 |
| [D7.1 单World接续验证](CONTINUATION_REPORT.md) | D7.1同一世界突破后借阅/理论学习、16/32实际接续与恢复 |
| [D6材料认识与明确投入实测](G1_INFORMATION_REPORT.md) | D6个人材料认识、查验与明确投入、实际GPU和500人领域验证 |
| [v1.4 D5：G1专用策略网络与共享世界联验](G1_POLICY_REPORT.md) | D5首版G1神经网与500人领域配对；未知材料候选不足保留 |
| [v1.4 D4：持续筹备与成套采购](G1_PROCUREMENT_REPORT.md) | D4持续筹备、成套交易与恢复；规则证据不当神经能力 |
| [v1.4 D3：真实供应与再次尝试](G1_SUPPLY_REPORT.md) | D3真实有限供应与加工/交易，保留筹备未过结果 |
| [v1.4 D2：统一状态、原生成长与准备课程](G1_PREPARATION_REPORT.md) | D2准备与共享原生算子，仍是限定领域/规则子集 |
| [v1.4 D1：G1领域执行首片](G1_EXECUTION_REPORT.md) | D1突破执行与16/32因果，非完整原生500人神经世界 |

## 早期SP1与行为纠错实验

| 报告 | 查阅用途与边界 |
|---|---|
| [v1.4 C：独立开局、反馈GPU训练与500人联合验证](NPC_POLICY_GENERATION_TRAINING_REPORT.md) | 合法T0、正式反馈GPU训练和500人有界配对；收益不稳定，旧默认保留 |
| [v1.4 B：个人受阻回执、隔离与训练准备](NPC_POLICY_FEEDBACK_REPORT.md) | 个人受阻回执与因果截点，训练准备和实际消费分开 |
| [v1.4重评与精确同分选择实测](NPC_POLICY_TIE_REPORT.md) | 精确同分选择配对与恢复，未稳定优于默认 |
| [N4有限候选覆盖：三组500人配对对照](NPC_POLICY_SHORTLIST_REPORT.md) | 候选覆盖与材料/价格消融；候选更多不保证更好 |
| [必要恢复边界与N4首轮行为诊断](NPC_POLICY_N4_REPORT.md) | N4行为诊断，不将执行接受等同长期收益 |
| [N0测量与N1首个历史流程实施记录](NPC_POLICY_N0_N1_REPORT.md) | 早期运行及必要边界工程记录，不等于全部长期容量通过 |
| [NPC三个运行问题：修复方法与实际进展](NPC_POLICY_REPAIR_REPORT.md) | 早期越跑越慢、恢复与受阻改路修复，保留适用版本 |
| [共享世界专用决策网络 SP1 实施与实测](NPC_POLICY_REPORT.md) | SP1首版GPU训练/回接与500人日级行为；接口/默认不同于统一网 |

## 验收定义与早期模型负载

| 报告 | 查阅用途与边界 |
|---|---|
| [专用策略网络能力登记、标签准则与独立验收](NPC_POLICY_EVALUATION.md) | 专网能力验收定义；要求不是完成证据 |
| [共享世界中至少500名自主NPC：验证契约](SHARED_NPC_AUTONOMY.md) | 共享500人自主、个人信息、相互往来和整机验证目标 |
| [共享自主世界首轮联测记录](SHARED_NPC_REPORT.md) | 初期共享世界与Qwen实测；不能当当前小网完整产品成绩 |
| [本地 NPC 推理：首轮验证记录](LOCAL_INFERENCE_VALIDATION.md) | 当时本地推理与缓存/硬件条件，非完整游戏容量 |

## 数据与其他资料

[紧凑证据数据](data/README.md)是相关原件的摘要或字节副本，不能替代本机完整训练数据、权重、轨迹和存档。模型总结列明原件目录、身份摘要及恢复要求；只保存本页或克隆仓库不保证完整复现。

跨阶段模型说明归[models](../models/NPC_POLICY_MODEL_SUMMARY.md)，接口契约归[prototype](../README.md)，游戏规则归[product](../../product/systems/README.md)，具体数值/实例归[game_content](../../game_content/README.md)，实施沿革归[历史计划](../../superpowers/plans/README.md)。本索引只整理阅读路径，不再次执行实验。
