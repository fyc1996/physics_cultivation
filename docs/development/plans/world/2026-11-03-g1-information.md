# D6批次认识与明确投入 Implementation Plan

> 使用superpowers:executing-plans，原地/.git只读授权持续；测试先行、一次最终独立审查。旧World/权重/数据/实验不覆盖。

**Goal:** 让未知材料者能读声明、明确选料并承担实际代价，连接个人认识→选择→消耗/失败→再规划，再审核课程/GPU训练与新500联验。

**Architecture:** 新InformationWorld扩展现有ProcurementWorld，单一钱物/时间/人物；新信息策略适配器和独立模型版本，复用已验证训练与运行工具，旧D5不改。

**Tech Stack:** Python标准库/Numpy、现有DirectML/TensorAdamW/CandidateScorer、原生成长算子。

**Spec:** [D6信息契约](../../../technical/prototype/G1_INFORMATION_CONTRACT.md)。

## Global Constraints

- 标签声明≠鲜度检验≠真实药效；不得扩察药术检测范围或自动读取W真值。
- 显式恰4份物理投入，无隐藏筛料；非法请求原子拒绝，合法坏料实际消耗/耗时失败。
- 读标识60s是明确本片校准，长行动/中断/失物/死亡/恢复同一时钟；普通生活仍背景。
- 新版本/来源绑定，旧默认不替换；GPU优先训练，CPU/GPU推理按已有实测。
- 新54xxx联验，旧53xxx不回灌为盲测，49001不动；不靠增加资源让行为通过。

## Review Focus

- 读标识前/未完成/无权接触时不得泄露日期或真实属性；假标签仍是假声明。
- 转售/拆分不得洗来源、将卖方声明变成直接真证据，失物后不能远程读取。
- 选料必须实际消费指定批次，不自动跳坏货/重复扣/失败部分转移。
- 失败组合不能暴露罪魁/概率/隐藏效力；读取旧档不能篡质量洗白或制造已知标签。
- 模型前数据/计划不混入事后结果，旧策略适配/新网络/规则/终态严格区分。

## Task1 同World信息与材料执行

Files: 新建`prototype/shared_world/g1_information.py`、`information_profile.json`、`tests/test_g1_information.py`。
Interfaces: read_label(lot)、start_with_lots(inputs,assistance?)；observe只投影有来源的认识，输入快照仅W审计。禁止新World旧start旁路。

- [x] 写读取代价/中断/权限/假标/信息隔离、显式选料/坏料失败/幂等/原子性/篡档负例，缺实现FAIL。
- [x] 实现新World/知识来源验证、同一身体/时间/消耗；对应GREEN及完整共享回归。

## Task2 策略与新课程/GPU

Files: 新建`prototype/npc_policy/g1_information_policy.py`及独立数据/模型入口；复用旧工具但不改其冻结源码。
Interfaces: 增加读标识及明确选料候选、认识摘要；新manifest/源码/数据绑定；合法分组和工程多方案标签。

- [x] 候选/信息反事实/旧版本拒绝/无未来泄漏先FAIL后GREEN；16/32真实闭环、同刻事件恢复回归。
- [x] 课程必须含未知/无标/伪标/失效/混合批次与真实失败反馈，完整回放/逐条输入审核后GPU三初始化；不复制旧验证答案。

## Task3 独立审查与新500联验

Files: 新信息验证入口、报告、计划/阶段/索引更新。
Interfaces: 共享World入口、实际每人K/计划/模型选择/指定消耗及来源/反馈、实际OS恢复。

- [x] 一次最终独立审查，重要项单轮RED→GREEN修复，完整回归。
- [x] 冻结新54xxx有界500模型/基线与实际恢复，检查未知者能否选择、有无盲试损失/循环及生产交易后果。
- [x] 世界/K/选择/指定消耗/个人认识及恢复核验；报告净收益与边界，不以更多重试替代质量或全产品验收。

Pre-flight: Task1的知识来源/输入快照供Task2候选、编码与Task3审计；素材portion=110g不改成1g，察药术样品/试剂与半天效力核验均不偷接万能介质鉴定。本包新增准备失败结算只作用新显式投入接口，旧合格G1数学不变。先闭环后训练，多目标整合不扩进当前包。

执行：信息World0.2、策略0.1/78维、21共享＋8策略/数据新增检查，完整118共享/228策略GREEN。课程g1-information-d6-v3（6144/1536）；实际GPU131/137/139三初始化；新模型16/32各400日完整审计通过。正式矩阵d6-information-joint-v1已完成：54101/54102/54103、产能1/2/4、unknown/unknown/mixed、旧D5网/新信息网同初态对照，另54101实际200日cut及接续；8OS路径全部预登记，最多两CPU工作进程。结果见[信息实测报告](../../../technical/validation/cultivation/G1_INFORMATION_REPORT.md)。

2026-11-04最终收口：三组500人完整400日配对、实际恢复、全量World/K/模型/计划/指定消耗重放通过；两条中断轨迹保留后补审，丢失生成计时明确null。见实测报告/最终证据，当前包完成，下一包单World多目标整合，非全产品通过。
