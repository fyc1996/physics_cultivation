# P1-03 R12 最终验收

**R12 验收通过，P1-03 当前版本验收完成。** 测试环境为 Windows CPython 3.12.4。

## 修改与语义

- [world_runtime.py](../../npc_training/world_runtime.py)从主持端初始资源清单的相对位置建立个人初始库存。从 `resource_changed.postings` 与事务事件的 `resource_deltas` 按权威分录顺序读取本人正向 `owned` 入账。已知资源保留首次绑定，转出后的历史别名和再次取得后的映射仍有效。
- [actor_mind.py](../../npc_training/actor_mind.py)移除按隐藏事务号排序的工具。间接取得的资源沿用 `received_delivery.N`，部分成交的直接交付物仍使用 `commitment.N.delivery`。
- [专项测试](../../p1_tests/test_actor_mind.py)新增 8 项自动回归。[P1-03 文档](../../P1_03_MIND.md)记录初始化顺序及后续存档边界。[历史索引](../README.md)链接本轮证据与既有记录。

## 实测结果

| 检查 | 通过 | 失败 | 原始日志 |
| --- | ---: | ---: | --- |
| 原有 ActorMind | 35 | 0 | [actor_mind_original.txt](actor_mind_original.txt) |
| 新增 R12 | 8 | 0 | [r12.txt](r12.txt) |
| ActorMind 全量 | 43 | 0 | [actor_mind_full.txt](actor_mind_full.txt) |
| P1 全量 | 144 | 0 | [p1_full.txt](p1_full.txt) |
| P0 全量 | 154 | 0 | [p0_full.txt](p0_full.txt) |
| P1-01 | 36 | 0 | [p1_01.txt](p1_01.txt) |
| P1-02 | 65 | 0 | [p1_02.txt](p1_02.txt) |
| Schema | 1 | 0 | [schema.txt](schema.txt) |
| World | 1 | 0 | [world.txt](world.txt) |
| Scenario | 1 | 0 | [scenario.txt](scenario.txt) |
| Acceptance | 1 | 0 | [acceptance.txt](acceptance.txt) |
| P0-02 冻结指纹 | 1 | 0 | [frozen_p0_02.txt](frozen_p0_02.txt) |

专项计入全量。使用 R11 源码快照中的两个旧模块运行本轮用例，复现初始和批量转移的别名错位。8 项中有 7 项按预期失败，原交易直交用例通过。[修复前日志](before_fix.txt) · [复现命令与哈希](before_fix_run.json)

冻结 `mind_schema.json`、特征清单、资源账本及事务结算代码的 SHA-256 与 R11 一致。当前验收范围内无未关闭问题。后续存档接入需保留明确的初始化顺序或等价的获取记录。

## 实际执行命令

```text
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_actor_mind.ActorMindTest p1_tests.test_actor_mind.MindReferenceTest p1_tests.test_actor_mind.CompleteMindProfileTest p1_tests.test_actor_mind.ExactMindFeedbackTest p1_tests.test_actor_mind.GoalVisibilityTest p1_tests.test_actor_mind.PersonalResourceReferenceTest -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_actor_mind.ResourceAcquisitionOrderTest -v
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

- `test_r12_initial_inventory_order_is_host_order_across_worlds`
- `test_r12_replay_does_not_append_event_or_allocate_an_alias`
- `test_r12_retransfer_uses_separate_personal_maps_and_keeps_sender_history`
- `test_r12_reversed_global_numbers_keep_location_quantity_and_kind`
- `test_r12_reversed_hidden_numbers_do_not_swap_personal_identities`
- `test_r12_same_event_batch_uses_posting_order_across_worlds`
- `test_r12_successive_batches_keep_old_aliases_and_number_new_ones`
- `test_r12_trade_settlements_keep_owned_postings_and_direct_delivery_local`

[运行清单与 SHA-256](manifest.json) · [验收源码快照](source.zip) · [R11 验收](../p1_03_closeout_verification/report.md)
