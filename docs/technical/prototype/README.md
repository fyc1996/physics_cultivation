# 原型范围与接口契约

这里说明程序要执行什么、输入输出如何对应、哪些边界尚未接入。实际代码从[共享世界](../../../prototype/shared_world/README.md)、[专网与旧SP1](../../../prototype/npc_policy/README.md)、[领域成长](../../../prototype/cultivation_core/README.md)等入口查阅；是否验证通过看[实测索引](../validation/README.md)。

| 契约 | 范围 |
|---|---|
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

最新511的0.4/148维身份、代码入口与恢复条件见[模型总结](../models/NPC_POLICY_MODEL_SUMMARY.md)。上面的旧接口按原版本查阅，不把旧ONNX/C++结果自动转记给最新模型。新增契约先对应[系统规则](../../product/systems/README.md)，再说明已实现与待接行为。

返回[技术导航](../README.md)。
