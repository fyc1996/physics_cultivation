# NPC 模型开发文件按版本索引

版本目录直接位于 [prototype](../../../prototype/README.md)。历史源码在版本目录内归档，同时保留原路径的兼容副本，供旧的 Python 入口和检查点校验使用。

## 当前交互决策开发

| 版本 | 开发入口 | 当前阶段 |
|---|---|---|
| v6.5 | [独立工程与运行入口](../../../prototype/npc_v6_5/README.md) | P0-02 至 P0-05 契约已冻结，G0 等待 P1 实测 |

## 独立人格模型

| 版本 | 开发入口 | 数据、权重与结果 |
|---|---|---|
| 人格候选排序 v1 | [版本说明](../../../prototype/npc_personality_ranking_v1/README.md) · [离线题库生成](../../../prototype/npc_personality_ranking_v1/personality_course.py) · [独立训练入口](../../../prototype/npc_personality_ranking_v1/train_personality.py) | 运行产物在 `prototype/npc_personality_ranking_v1/runs/`，`r1/` 是首轮正式训练，`smoke/` 是启动验证 |
| 人格决策 G1 | [原型入口与运行命令](../../../prototype/npc_personality_g1/prototype/personality_decision/README.md) · [数据](../../../prototype/npc_personality_g1/prototype/personality_decision/data.py) · [训练](../../../prototype/npc_personality_g1/prototype/personality_decision/learning.py) | [G1 实验报告](../../../prototype/npc_personality_g1/prototype/personality_decision/REPORT.md)，产物在该版本的 `prototype/personality_decision/runs/g1-final/` |

人格候选排序 v1 从随机权重开始训练，使用新题库。G1 是另一个独立实验，使用自己的世界和检查点。

## 历史 NPC 决策模型

| 版本目录 | 模型、课程与训练入口 | 设计、验证与产物入口 |
|---|---|---|
| [v6.4](../../../prototype/npc_v6_4/) | [训练](../../../prototype/npc_v6_4/policy/train_v64.py) · [联合训练](../../../prototype/npc_v6_4/tools/train_joint_policy_v64.py) · [旧版从零试验](../../../prototype/npc_v6_4/tools/train_scratch_policy_v64.py) | [开发计划](../../development/plans/npc/2026-11-30-npc-v64-interaction-roadmap.md) · [历史从零训练计划](../../development/plans/training/2026-12-03-npc-v64-scratch-training-plan.md) · [首轮继承训练](../validation/interaction/INTERACTION_V64_FIRST_TRAINING.md) |
| [v6.3](../../../prototype/npc_v6_3/) | [决策策略](../../../prototype/npc_v6_3/policy/policy_v63.py) · [世界调用](../../../prototype/npc_v6_3/runtime/cultivation_runtime_v63.py) | [开发计划](../../development/plans/npc/2026-11-29-npc-v63.md) · [验收](../validation/interaction/INTERACTION_V63_REPORT.md)，沿用 v6.2 权重 |
| [v6.2](../../../prototype/npc_v6_2/) | [网络](../../../prototype/npc_v6_2/policy/brain_v62.py) · [训练](../../../prototype/npc_v6_2/policy/train_v62.py) | [开发计划](../../development/plans/npc/2026-11-29-npc-v62.md) · [验收](../validation/interaction/INTERACTION_V62_REPORT.md) |
| [v6.1](../../../prototype/npc_v6_1/) | [网络](../../../prototype/npc_v6_1/policy/brain_v61.py) · [训练](../../../prototype/npc_v6_1/policy/train_v61.py) | [开发计划](../../development/plans/npc/2026-11-28-npc-v61.md) · [验收](../validation/interaction/INTERACTION_V61_REPORT.md) |
| [v6.0](../../../prototype/npc_v6_0/) | [网络](../../../prototype/npc_v6_0/policy/brain_v60.py) · [训练](../../../prototype/npc_v6_0/policy/train_v60.py) | [验收](../validation/interaction/INTERACTION_V60_REPORT.md) |
| [v5.9](../../../prototype/npc_v5_9/) | [网络](../../../prototype/npc_v5_9/policy/brain_v59.py) · [训练](../../../prototype/npc_v5_9/policy/train_v59.py) | [验收](../validation/interaction/INTERACTION_V59_REPORT.md) |
| [v5.8](../../../prototype/npc_v5_8/) | [计划决策](../../../prototype/npc_v5_8/policy/planning_v58.py) · [世界调用](../../../prototype/npc_v5_8/runtime/cultivation_runtime_v58.py) | [验收](../validation/interaction/PLANNING_V58_REPORT.md) |
| [v5.7](../../../prototype/npc_v5_7/) | [网络](../../../prototype/npc_v5_7/policy/brain_v57.py) · [采集](../../../prototype/npc_v5_7/tools/collect_controlled_v57.py) | [验收](../validation/interaction/CULTIVATION_V57_REPORT.md) |
| [v5.6](../../../prototype/npc_v5_6/) | [网络](../../../prototype/npc_v5_6/policy/brain_v56.py) · [特征](../../../prototype/npc_v5_6/policy/brain_features_v56.py) | [架构与实测入口](../prototype/NPC_DECISION_V56.md) |
| [v5.5](../../../prototype/npc_v5_5/) | [网络](../../../prototype/npc_v5_5/policy/model_v55.py) · [课程](../../../prototype/npc_v5_5/policy/course_v55.py) · [训练](../../../prototype/npc_v5_5/policy/train_v55.py) | [设计](../prototype/NPC_DECISION_V55.md) · [训练及验收](../validation/MIND_V55_TRAINING_REPORT.md) |
| [v5.4](../../../prototype/npc_v5_4/) | [网络](../../../prototype/npc_v5_4/policy/model_v54.py) · [课程](../../../prototype/npc_v5_4/policy/course_v54.py) · [训练](../../../prototype/npc_v5_4/policy/train_v54.py) | [设计](../prototype/NPC_DECISION_V54.md) · [训练及验收](../validation/MIND_V54_TRAINING_REPORT.md) |
| [v5.3](../../../prototype/npc_v5_3/) | [网络](../../../prototype/npc_v5_3/policy/model_v53.py) · [课程](../../../prototype/npc_v5_3/policy/course_v53.py) · [训练](../../../prototype/npc_v5_3/policy/train_v53.py) | [开发计划](../../development/plans/npc/2026-11-20-mind-v53.md) · [训练及验收](../validation/MIND_V53_TRAINING_REPORT.md) |
| [v5.2](../../../prototype/npc_v5_2/) | [网络](../../../prototype/npc_v5_2/policy/model_v52.py) · [课程](../../../prototype/npc_v5_2/policy/course_v52.py) · [训练](../../../prototype/npc_v5_2/policy/train_v52.py) | [开发计划](../../development/plans/npc/2026-11-20-mind-v52.md) · [训练及验收](../validation/MIND_V52_TRAINING_REPORT.md) |
| [v5.1](../../../prototype/npc_v5_1/) | [网络](../../../prototype/npc_v5_1/policy/model_v51.py) · [课程](../../../prototype/npc_v5_1/policy/course_v51.py) · [训练](../../../prototype/npc_v5_1/policy/train_v51.py) | [开发计划](../../development/plans/npc/2026-11-20-mind-v51.md) · [训练及验收](../validation/MIND_V51_TRAINING_REPORT.md) |
| [v5](../../../prototype/npc_v5/) | [网络](../../../prototype/npc_v5/policy/model_v5.py) · [训练](../../../prototype/npc_v5/policy/train_v5.py) | [架构](../prototype/NPC_DECISION_V5.md) · [实施与训练登记](../../development/plans/training/2026-11-19-mind-v5-training.md) |
| [511](../../../prototype/npc_511/) | [统一策略](../../../prototype/npc_511/policy/unified_policy_v4.py) · [课程](../../../prototype/npc_511/policy/unified_dataset_v4.py) · [训练](../../../prototype/npc_511/policy/unified_train_v4.py) | [历史文件与权重登记](NPC_POLICY_MODEL_SUMMARY.md#8-文件在哪里暂停时保留什么) · [训练及验收](../validation/ACCESS_POLICY_TRAINING_REPORT.md) |
| [411](../../../prototype/npc_411/) | [统一策略](../../../prototype/npc_411/policy/unified_policy_v3.py) · [课程](../../../prototype/npc_411/policy/unified_dataset_v3.py) · [训练](../../../prototype/npc_411/policy/unified_train_v3.py) | [历史权重与路径](NPC_POLICY_MODEL_SUMMARY.md#8-文件在哪里暂停时保留什么) |

完整训练数据、检查点和运行日志通常保存在本机的 `datasets/`、`checkpoints/` 和 `runs/`。历史版本的实际路径以对应报告和检查点清单为准。
