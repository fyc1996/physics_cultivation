# D4持续筹备与成套采购 Implementation Plan

> 使用superpowers:executing-plans原地逐项实施、测试先行、一次最终独立审查。沿用用户授权的.git只读/原地执行，旧实验、默认权重和DLL不覆盖；本包不提交或清理他人文件。

**Goal:** 在D3有限供给世界让NPC保存筹备目标、累计预算、期限与受阻反馈，验证500人真实新材料再次尝试。

**Architecture:** 新ProcurementWorld继承SupplyWorld，仅增加原子多报价成交；独立K规则控制器保存个人计划。新入口复用已有worker及原生成长算子，旧D3源码/实验保持。

**Tech Stack:** Python标准库、现有C++无状态成长DLL；不新增依赖或GPU训练。

**Spec:** [筹备契约](../../../technical/prototype/G1_PROCUREMENT_CONTRACT.md)。

## Global Constraints

- 同一World，有限钱物、真实源批次与双方同意；未知品质/药效不入K。
- 规则来源显式记为RULE_PROCUREMENT_BASELINE；G1网络选择0，不把规则当金标。
- 16/32/500、400日、200日实际OS恢复；不改D3初态、库存、产量或场所。
- 完成工程机制和500行为分别判定；保留多个合理选择与失败后果。

## Review Focus

- 一组报价中后项失效时，前项不得留下半交割或重复交易事件。
- 预算回执重复消费/JSON恢复不得多扣或重置，失败反馈应能改选。
- 买方不得利用隐藏过期/效力或其他人的现金库存决定名单。
- 转售不得洗新日期/来源，计划期限退出不等于退款或找到买家。
- 新批次跨卖方/转售进入再次尝试，仍须能追溯真实生产和同意。

## Task1 执行与个人计划

Files: 新建`prototype/shared_world/g1_procurement.py`、`procurement_policy.py`及`tests/test_g1_procurement.py`。

Interfaces: World.fixture与D3相同；新增`accept_set(offers)`。`choose(view,pref,plan,day)`与现有runner兼容，plan.procurement版本化且可JSON保存。

- [x] 写原子成交、预算/期限/回执、信息反事实与转售来源负例；运行`python -X utf8 -m unittest prototype.shared_world.tests.test_g1_procurement -v`，缺实现9项FAIL。
- [x] 实现最小新World动作与K控制器，保持D3默认不变；对应单测GREEN。
- [x] 运行共享完整回归，记录结果/偏离。首轮95，终审修复后97。

## Task2 实际课程与训练接口准备

Files: 新建`prototype/shared_world/tools/validate_procurement.py`、`audit_procurement.py`及`docs/technical/validation/cultivation/G1_PROCUREMENT_REPORT.md`；更新计划/进度/索引。

Interfaces: 消费Task1 World/choose；产生冻结protocol/source_snapshot、逐条K/选择/执行、checkpoint和最终来源链。复用D3参数，计数不重复恢复前缀。

- [x] 新入口小规模预检，实际完整执行与回放一致；16人三OS与独立K核验通过。
- [x] 一次最终独立审查，两项重要问题单轮RED→GREEN修复；203策略及97共享全套回归。采购见证未逐份绑定消耗的Minor暂缓并明确证据范围。
- [x] 冻结源码并执行16/32/500九OS路径；无资源/K/恢复错；500实际12次新来源再次尝试，5稳定7失败，产量仍60。
- [x] 独立重算控制器/计划、九断点读回和生产/买卖/重试采购来源链；写[最终核验](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/d4-g1-procurement-v1/final-verification.json)及[报告](../../../technical/validation/cultivation/G1_PROCUREMENT_REPORT.md)。定义K/行动契约；G1网络选择/新GPU训练均0。

Task2 complete：3950条实际新增规则命令（不重复恢复旧前缀）、三个逻辑世界/九OS、完整与恢复完全一致、203策略＋97共享GREEN；本组规则筹备通过。下一包D5注册模型接口与审核课程后优先GPU训练，不把D4规则当唯一金标，不宣称年度/工业永续/完整产品通过。单轮审查两项P2已修，逐份消耗绑定Minor暂缓并限定采购来源证据。

Pre-flight: Task1产生的World动作/计划格式由Task2 runner与独立审计器消费；共用原有choose返回形状及checkpoint，不改旧worker协议。原子成交批次只有一个买方请求，但各卖方报价与Traded逐项保存，审计须同时检查两层同意。
