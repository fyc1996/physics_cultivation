# v1.2 计划与 P0 交付追踪

[原始 v1.2 方案全文](NPC_PERSONALITY_VALUE_TRAINING_PLAN_V1_2.md) 按用户附件原字节归档，SHA-256 为 `68a0fb681328418b2f3982e3f1c33d054597136622020c579fc0cf7720322f14`。下表对应原文 §12.3 第 713 至 717 行。

| 原任务 | 工程交付与验收证据 | 指纹及后续归属 |
| --- | --- | --- |
| P0-01 工程、语言、依赖和种子 | [工程说明](../../README.md)、[CPU 锁](../../requirements-cpu.lock)、[DirectML 锁](../../requirements-directml.lock)、[配置](../../configs/p0.json)、[烟测清单](../p0_01_smoke/669c68628bf34fe7a511889908c5e901/manifest.json) | 独立烟测记录保存源码和依赖锁摘要。真实训练运行归 P2/P3 |
| P0-02 心智与特征 | [心智 Schema](../../contracts/mind_schema.json)、[特征清单](../../contracts/feature_manifest.json)、[特征语义](../../FEATURE_SEMANTICS.md)、[冻结记录](../../contracts/p0_02_freeze.json) | `8055c92e598cf0a64cc309c7769b4589df458503974498c4073e164d53dbda5b`。P1 心智投影、P2 模型实现引用该口径 |
| P0-03 世界与事务 | [权威世界](../../contracts/world_contract.json)、[世界 Schema](../../contracts/world_schema.json)、[待决规则](../../WORLD_CONTRACT.md)、[验收清单](../p0_03_v7_verification/manifest.json)、[冻结记录](../../contracts/p0_03_freeze.json) | `9dd9625f6a68796b0e1711d48eb68e77735ffe6c4f069888587e88713c4f26b5`。F24 主体注册及实际执行归 P1 |
| P0-04 情境与分区 | [情境清单](../../contracts/scenario_catalog.json)、[分区协议](../../contracts/scenario_split.json)、[验收清单](../p0_04_v5_verification/manifest.json)、[冻结记录](../../contracts/p0_04_freeze.json) | `2c740faf378ed3838ab23f0ae876bf676ef8cb7b01a597fc03c4892456fb8817`。F27–F29、F34 实际回放归 P1，F30、F37、F38 真实数据审计归 P2 |
| P0-05 指标、硬件、预算与风险 | [指标字典](../../contracts/acceptance_metrics.json)、[验收协议](../../contracts/acceptance_protocol.json)、[开发机记录](../../configs/p0_05_benchmark_host.json)、[预算及风险](../../ACCEPTANCE.md)、[当前冻结记录](../../contracts/p0_05_freeze.json)、[历史验收](../README.md) | F52 逐维独立评价用于 P3/G2，F53 实际模型和世界证据产出归 P3/P4，F45-03 正式恢复日志归 P4/G3，F43-07 正式批准与外部摘要保管归发布管理 |

P0 冻结表示契约及自动复验通过。各阶段的真实运行结果和后续发布证据按验收清单独立登记。
