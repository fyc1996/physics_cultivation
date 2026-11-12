# P1-04 正式关闭

**P1-04 已验收关闭。** 当前正式验收版本为 `npc_v6_5（20261206-054539）`。原始自主行为工作包与 R01～R05 均满足阶段交付要求。

| 版本凭据 | SHA-256 |
| --- | --- |
| R05 验收源码清单 | `614556b3cceba93bab6f3fc12b265a1c32757e136c7e4b1c3ebb265c2fc62ec2` |
| R05 验收源码 ZIP | `987b2462d821696b6df2ab55be07af492dfd982a318385f8251a60953580d8fd` |
| R05 运行清单 | `1c0c2b65e0dff9a5fa0fc55ea268563e82ea1b250f2f7fe8f17fc679d19c7826` |
| R01～R04 运行清单 | `98edc381428611ab341cb254576caab4541d4fbeea49a636b860acecd120a0f6` |
| P0-02 冻结组合指纹 | `8055c92e598cf0a64cc309c7769b4589df458503974498c4073e164d53dbda5b` |

本次关闭核对了两个历史验收清单、29 份正式运行日志及各自源码 ZIP，并确认 R05 工作区在登记前逐文件匹配验收清单。历史预期失败复现日志另按原清单核对。验收源码版本以 R05 原始归档为准。关闭后的新增文档从此记录起追踪。

## 实现与测试核对

| 工作项 | 代码与实际证据 |
| --- | --- |
| 原始工作包 | [autonomy.py](../../npc_training/autonomy.py#L286)生成个人候选，[world_runtime.py](../../npc_training/world_runtime.py#L570)绑定观察并提交权威接口。[双人自主交易](../../p1_tests/test_autonomy.py#L235)验证实际动作和结算。 |
| R01 炉具 | [候选检查](../../npc_training/autonomy.py#L199)与[个人设施和预约](../../npc_training/world_runtime.py#L382)按炉具及时间窗检查。[转出、恢复和重叠预约测试](../../p1_tests/test_autonomy.py#L277)。 |
| R02 组织 | [组织权威规则](../../npc_training/organization.py#L245)和[世界组织事件](../../npc_training/world_runtime.py#L455)处理记录、披露及权限裁决。[授权撤销、历史记录和隐藏规则回归](../../p1_tests/test_organization.py#L70)。 |
| R03 研习可见性 | [本地研习筛选](../../npc_training/world_runtime.py#L374)使用公开主题和个人已知位置。[私有注册和定向披露回归](../../p1_tests/test_autonomy.py#L317)。 |
| R04 验收归档 | [原始命令、测试及 20 人运行证据](../p1_04_final_verification/manifest.json)。 |
| R05 研习风险 | [地点风险计算](../../npc_training/autonomy.py#L72)基于个人主张和公开或亲历依据。[独立确认、双世界以及实际执行回归](../../p1_tests/test_autonomy.py#L429)。 |

完整运行范围与组织接入边界见 [P1-04 阶段文档](../../P1_04_MIND.md)。

## 最终 Windows 验收

| 检查 | 结果 |
| --- | --- |
| R05 专项 | [10/10](../p1_04_r05_verification/r05.txt) |
| 自主行为 | [31/31](../p1_04_r05_verification/autonomy.txt) |
| 组织上下文 | [10/10](../p1_04_r05_verification/organization.txt) |
| ActorMind | [43/43](../p1_04_r05_verification/p1_03.txt) |
| P1 全量 | [186/186](../p1_04_r05_verification/p1_full.txt) |
| P0 全量 | [154/154](../p1_04_r05_verification/p0_full.txt) |
| 四项契约验证 | [全部通过](../p1_04_r05_verification/manifest.json) |
| 20 人无渲染 | [20 人均完成活动](../p1_04_r05_verification/headless_20.txt) |
| P0-02 指纹 | [与当前冻结一致](../p1_04_r05_verification/frozen_p0_02.txt) |

[R01～R04 独立验收](../p1_04_final_verification/report.md) · [R05 独立验收](../p1_04_r05_verification/report.md) · [正式源码快照](../p1_04_r05_verification/source.zip) · [P1-05 设计交接](../../P1_05_UTILITY.md)
