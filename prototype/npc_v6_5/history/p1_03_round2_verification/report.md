# P1-03 第二轮最终验收

**R06～R08 全部通过。** P1-03 当前版本验收完成。本轮使用 Windows CPython 3.12.4，保留原 R01～R05 验收清单及源码快照。

## 实现与文件

- `npc_training/actor_mind.py` 统一初始和自主更新的个人目标引用校验，按收件人和可用时点限定消息可见性，管理普通资源及交付物的个人别名。
- `npc_training/world_runtime.py` 从本人的初始持有、已提交持有记录及本人事务提供个人知识。可信端可以解析个人资源引用，NPC 目标依旧使用个人标识。
- `p1_tests/test_actor_mind.py` 新增 9 项回归。R01 原有合法目标用例通过登记消息提供外部对象知识，保留原断言。原有 25 项专项已单独复验。
- `P1_03_MIND.md`、`history/README.md` 及本目录记录两轮验收和权限边界。

## 结果

| 检查 | 通过 | 失败 | 原始日志 |
| --- | ---: | ---: | --- |
| 原有 ActorMind | 25 | 0 | [actor_mind_original.txt](actor_mind_original.txt) |
| 新增 R06/R07 | 9 | 0 | [r06_r07.txt](r06_r07.txt) |
| ActorMind 全量 | 34 | 0 | [actor_mind_full.txt](actor_mind_full.txt) |
| P1 全量 | 135 | 0 | [p1_full.txt](p1_full.txt) |
| P0 全量 | 154 | 0 | [p0_full.txt](p0_full.txt) |
| P1-01 | 36 | 0 | [p1_01.txt](p1_01.txt) |
| P1-02 | 65 | 0 | [p1_02.txt](p1_02.txt) |
| Schema | 1 | 0 | [schema.txt](schema.txt) |
| World | 1 | 0 | [world.txt](world.txt) |
| Scenario | 1 | 0 | [scenario.txt](scenario.txt) |
| Acceptance | 1 | 0 | [acceptance.txt](acceptance.txt) |
| P0-02 冻结指纹 | 1 | 0 | [frozen_p0_02.txt](frozen_p0_02.txt) |

各专项是全量测试的子集。开发前新增用例复现了隐藏资源及从未披露人物被接受、资源消息无法注册和解析接口缺失。正式复验无失败，P1-03 范围内无未关闭问题。

P0-02 的两个冻结文件与上轮一致。

- `mind_schema.json` SHA-256 `d205f043bf6786703ab07e955fea27fbc2210bbf81dfcd053ba1ae56b0ca128c`
- `feature_manifest.json` SHA-256 `37ba6a2fb59fb0c6c294ed616bb1917626acfe47ef358cd2c60af4951b145b6a`

源码快照及其清单与验收时工作区逐文件核对。上轮源码包也按上轮清单重新计算 SHA-256。

## 实际执行命令

```text
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_actor_mind.ActorMindTest p1_tests.test_actor_mind.MindReferenceTest p1_tests.test_actor_mind.CompleteMindProfileTest p1_tests.test_actor_mind.ExactMindFeedbackTest -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_actor_mind.GoalVisibilityTest p1_tests.test_actor_mind.PersonalResourceReferenceTest -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_actor_mind -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s tests -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -p test_world*.py -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -p test_transaction*.py -v
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_schema
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_world
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_scenarios
D:\anaconda3\python.exe -B -X utf8 -m npc_training.acceptance
D:\anaconda3\python.exe -B -X utf8 -c "import json; from npc_training.versioning import frozen_contract; print(json.dumps(frozen_contract()['fingerprint'], indent=2))"
```

## 新增测试

- `test_r06_authorized_disclosure_is_local_timed_and_survives_secret_destruction`
- `test_r06_hidden_resource_and_nonexistent_object_have_identical_rejection`
- `test_r06_own_resources_and_registered_initial_knowledge_can_be_targets`
- `test_r06_registered_nonresource_requires_a_personal_source`
- `test_r07_authority_names_cannot_occupy_the_personal_alias_namespace`
- `test_r07_host_can_disclose_a_delivery_without_exposing_its_global_number`
- `test_r07_indirect_delivery_alias_is_not_reassigned_after_transfer`
- `test_r07_resolves_observed_alias_and_rejects_unknown_or_private_alias`
- `test_r07_visible_delivery_alias_is_independent_of_hidden_transaction_number`

## 信息边界

目标更新使用本人的知识，未知与未披露对象返回同一拒绝。消息在指定时点仅向收件人可见。已获知但失去控制权的资源保留身份引用。可信适配端可解析身份，资源的当前状态、权限和可用量由权威执行入口核验。当前实现从已提交的事件派生持有历史，长期运行的索引优化属于后续性能验收。

[完整运行清单](manifest.json) · [源码快照](source.zip) · [上轮验收](../p1_03_final_verification/report.md)
