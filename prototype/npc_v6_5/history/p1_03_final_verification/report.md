# P1-03 最终验收报告

**R01～R05 全部通过，P1-03 阶段验收完成。** 验证环境为 Windows CPython 3.12.4，Draft 2020-12 验证使用 jsonschema 4.19.2。

## 实现与变更

- `npc_training/actor_mind.py` 统一校验初始及更新目标，管理消息披露时间、收件人和每人独立的确认状态，校验道义例外。
- `npc_training/world_runtime.py` 将目标绑定到权威对象登记，提供主持端消息登记、确认及个人道义检查接口。
- `p1_tests/test_actor_mind.py` 和 `p1_tests/requirements.txt` 新增 14 项回归，覆盖引用校验、完整档案、关系与情绪精确值、重复披露和 Schema。
- `P1_03_MIND.md`、`history/README.md` 及本目录记录阶段边界及证据。P0 情境校验仍使用已冻结的 `npc_training/scenarios.py`，其既有规则已纳入复验。

## 复验结果

| 检查 | 通过 | 失败 | 日志 |
| --- | ---: | ---: | --- |
| ActorMind 专项 | 25 | 0 | [actor_mind.txt](actor_mind.txt) |
| P1 全量 | 126 | 0 | [p1_full.txt](p1_full.txt) |
| P0 全量 | 154 | 0 | [p0_full.txt](p0_full.txt) |
| P1-01 接口回归 | 36 | 0 | [p1_01_discovery.txt](p1_01_discovery.txt) |
| P1-02 接口回归 | 65 | 0 | [p1_02_discovery.txt](p1_02_discovery.txt) |
| Schema | 1 | 0 | [schema.txt](schema.txt) |
| World | 1 | 0 | [world.txt](world.txt) |
| Scenario | 1 | 0 | [scenario.txt](scenario.txt) |
| Acceptance | 1 | 0 | [acceptance.txt](acceptance.txt) |
| P0-02 指纹复验 | 1 | 0 | [frozen_p0_02.txt](frozen_p0_02.txt) |

P1 全量包含 ActorMind 专项和两组接口兼容回归。P0-02 冻结组合 SHA-256 为 `8055c92e598cf0a64cc309c7769b4589df458503974498c4073e164d53dbda5b`。两个冻结文件的独立指纹见对应日志，源码和归档哈希见 [最终清单](manifest.json)。

初次开发验证捕获了旧版本允许未知引用的问题。首次独立兼容测试使用包路径调用旧用例，3 个模块因同目录辅助模块无法解析而导入失败。改用原有的 `unittest discover` 目录发现方式后，36 项 P1-01 和 65 项 P1-02 用例全部通过。首次兼容日志保留在清单的 `superseded_runs` 中。最终运行无失败。

## 实际执行命令

```text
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

- `test_r03_complete_profile_is_detached_personal_and_draft_2020_12_valid`
- `test_r03_rejects_invalid_duplicate_and_self_relationships`
- `test_r04_breach_penalty_is_exact_and_only_applies_to_victim`
- `test_r04_fulfillment_accumulates_at_event_time_with_exact_half_life_and_dedup`
- `test_r04_no_fault_trade_interruption_preserves_trust_and_failure_count`
- `test_r01_immediately_visible_evidence_works_for_initial_and_updated_goals`
- `test_r01_private_and_future_preconditions_rejected_until_disclosure`
- `test_r01_registered_targets_and_unspecified_target`
- `test_r01_scheduled_notice_cannot_be_backdated_or_replayed_early`
- `test_r01_unknown_target_and_evidence_rejected_at_both_entry_points`
- `test_r02_absolute_and_permissive_modes`
- `test_r02_conditional_requires_all_visible_confirmed_affirmative_claims`
- `test_r02_confirmed_negative_claim_does_not_enable_exception`
- `test_r02_unknown_private_and_undelivered_exception_evidence_rejected`

## 阶段边界

P1-03 验收范围内没有未关闭项。候选生成、评分、跨进程存档、长期学习和训练继续按原计划分阶段实现。

[运行清单和 SHA-256](manifest.json) · [已验收源码快照](source.zip)
