# 原型范围与接口契约

这里说明程序要执行什么、输入输出如何对应、哪些边界尚未接入。实际代码从[共享世界](../../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/README.md)、[专网与旧SP1](../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/README.md)、[领域成长](../../../prototype/cultivation_m3a/prototype/cultivation_core/README.md)等入口查阅；是否验证通过看[实测索引](../validation/README.md)。

2026-11-23定稿（训练／验收实际运行于2026-11-22）：最新为[v5.5工程／训练实验](NPC_DECISION_V55.md)，504维、先选目标再选动作，已接通实际教学／双人合作、三地点旅行、有限采集及组织加入／贡献／退出。七份GPU权重（4份R1、2份纠正、1份100次更新的新鲜经历重放）身份／加载有效；仅选中 **R1/64/619** 作实验观察模型，旧默认保留。100次回放候选退步，两份成功模仿纠正模型均退化为全等待，均未采用。已执行验收但能力／性能未达标：真实Edge、同一8人终档在两个全新进程中的精确接续，以及500人终档跨进程精确接续通过；500人预算内仅推进8模拟秒，8天目标失败；人格反事实0/56对改变语义选择，本次预算内自主教学／合作完成均为0。500人终档恢复在预算测试后另行核验通过，不计入600秒测试耗时。训练／工程检查有效不等于产品能力通过；完整治理、战斗与高阶技能未实现。具体证据见[v5.5训练与验收结果](../validation/MIND_V55_TRAINING_REPORT.md)。

| 契约 | 范围 |
|---|---|
| [v5.5目标、经历与持续社会](NPC_DECISION_V55.md) | 目标先行504维接口、有限教学／合作及持续世界；[验收结果](../validation/MIND_V55_TRAINING_REPORT.md)另列。R1/64/619仅作实验观察，已执行验收但能力／性能未达标，旧默认保留 |
| [v5.4多类交互与个人处境](NPC_DECISION_V54.md) | 类型化方案、独立应答、真实义务、共享处境及继承训练；[执行契约](SOCIAL_V54_CONTRACT.md)和[实测边界](../validation/MIND_V54_TRAINING_REPORT.md)分别维护 |
| [NPC 决策架构与 511 迁移](NPC_DECISION_V5.md) | v0.5.4-design；v5.3统一目标、13项预测、连续课程GPU继承训练及目标经历已实现，[实际范围与限制](../validation/MIND_V53_TRAINING_REPORT.md)另列，非设计全集验收 |
| [长期领域原型：首个运行范围与实现顺序](LONG_TERM_CORE_SCOPE.md) | 首个领域实现范围和阶段依赖 |
| [人物交互验证版：详细设计](INTERACTION_DESIGN.md) | 秒级人物交互原型、行动/认识/责任 |
| [人物交互验证版：UE 接入设计草案](UE_INTERACTION_IMPLEMENTATION.md) | UE桥接和第三人称接入草案 |
| [专用策略网络首版接口与语义审计](NPC_POLICY_INTERFACE.md) | 旧SP1候选评分接口，非最新148维协议 |
| [G1持续筹备与成套采购契约](G1_PROCUREMENT_CONTRACT.md) | 持续筹备和成套采购 |
| [G1专用策略网络首版契约](G1_POLICY_CONTRACT.md) | G1领域神经网接口及课程 |
| [D6批次认识与明确投入契约](G1_INFORMATION_CONTRACT.md) | 个人批次认识、查验与明确投入 |
| [D7.1 单World接续与书卷学习契约](CONTINUATION_CONTRACT.md) | 同World突破后借阅和理论学习 |
| [D7.2A 实际消息与自主筹备契约](RESPONSIVE_CONTINUATION_CONTRACT.md) | 消息、自有书和筹备后的重评 |
| [D7.2B 筑基卷练习与持续授权契约](FOUNDATION_PRACTICE_CONTRACT.md) | 理论、实践、持续授权与检验 |
| [D7.3 统一多目标策略契约](UNIFIED_POLICY_CONTRACT.md) | 统一策略候选、目标、预算/授权协议沿革 |
| [D7 已有能力语义映射与统一课程边界](D7_CAPABILITY_MAPPING.md) | 已接与未接能力逐项区分 |

v5.5与历史511的0.4/148维身份、代码入口及恢复边界见[模型总结](../models/NPC_POLICY_MODEL_SUMMARY.md)。上面的旧接口按原版本查阅，不把旧ONNX/C++结果自动转记给最新模型。新增契约先对应[系统规则](../../product/systems/README.md)，再说明已实现与待接行为。

返回[技术导航](../README.md)。
