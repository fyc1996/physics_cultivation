# P1-04 R01～R04 最终验收

**P1-04 当前验收通过。** 组织上下文的最小执行接入覆盖研习。完整宗门政治及其他动作的组织规则扩展留待后续工作。

## 实现与变更

- R01 在 [候选生成](../../npc_training/autonomy.py)和[权威运行时](../../npc_training/world_runtime.py)中接入本人炉具及预约区间。原炉具转出时，即使本人有另一座炉具，针对原标的的接受候选仍不可执行。已预留时对重叠区间拒绝，相邻区间按权威既有规则处理。
- R02 新增 [OrganizationBook](../../npc_training/organization.py)和 [npc-org-context/1 Schema](../../contracts/organization_context.schema.json)。组织修改通过权威事件提交。权限绑定成员关系和范围，历史回验按事件顺序核验当时的门规、授权及研习进度。[世界事件](../../npc_training/world_events.py)和[世界状态](../../npc_training/world_state.py)接入独立组织扩展。个人观察只读本人回执和定向披露，展示标签独立。
- R03 区分研究注册、公开初始化与个人披露。 [ActorMinds](../../npc_training/actor_mind.py)供运行时读取已送达的个人信念。规划与目标绑定均受已知信息约束。权威执行检查实际位置与访问。
- R04 更新[阶段设计及接口](../../P1_04_MIND.md)和[历史索引](../README.md)。回归文件为 [自主测试](../../p1_tests/test_autonomy.py)、[组织测试](../../p1_tests/test_organization.py)、[20 人测试](../../p1_tests/test_autonomy_smoke.py)、[ActorMind 兼容配置](../../p1_tests/test_actor_mind.py)和[P1-01 兼容配置](../../p1_tests/test_world_runtime.py)。旧研习场景显式声明本地公开主题并保留原断言。

## 验证结果

Windows CPython 3.12.4，jsonschema 4.19.2。各专项包含在 P1 全量内。

| 检查 | 通过 | 失败 | 原始日志 |
| --- | ---: | ---: | --- |
| 原自主专项 | 16 | 0 | [original_autonomy.txt](original_autonomy.txt) |
| R01 炉具 | 3 | 0 | [r01_facilities.txt](r01_facilities.txt) |
| R02 组织 | 10 | 0 | [r02_organization.txt](r02_organization.txt) |
| R03 研习可见性 | 2 | 0 | [r03_research_visibility.txt](r03_research_visibility.txt) |
| P1-01 兼容 | 36 | 0 | [p1_01.txt](p1_01.txt) |
| P1-02 兼容 | 65 | 0 | [p1_02.txt](p1_02.txt) |
| P1-03 兼容 | 43 | 0 | [p1_03.txt](p1_03.txt) |
| P1 全量 | 176 | 0 | [p1_full.txt](p1_full.txt) |
| P0 全量 | 154 | 0 | [p0_full.txt](p0_full.txt) |
| Schema | 1 | 0 | [schema.txt](schema.txt) |
| World | 1 | 0 | [world.txt](world.txt) |
| Scenario | 1 | 0 | [scenario.txt](scenario.txt) |
| Acceptance | 1 | 0 | [acceptance.txt](acceptance.txt) |
| P0-02 冻结指纹 | 1 | 0 | [frozen_p0_02.txt](frozen_p0_02.txt) |
| 20 人无渲染实跑 | 1 | 0 | [headless_20.txt](headless_20.txt) |

20 人实际提交并完成 20 次活动，包含 10 次受组织权限约束的研习和 10 次练功。世界推进到第 3 模拟秒，61 条权威事件通过完整性验证。

使用上一轮已验证源码复现两个历史缺陷。出借方失去炉具后旧候选仍显示可执行，实际提交被账本拒绝；未公开研习主题也曾直接进入候选。[历史复现日志](prior_defects.txt) · [复现命令与哈希](prior_defects.json)

本轮正式运行均通过。P0-02 冻结指纹、既有契约及 P1-02 结算源码均与首批验收一致。验收范围内没有未关闭的阻断问题。

## 实际执行命令

```text
D:\anaconda3\python.exe -B -X utf8 -c "import unittest; from p1_tests.test_autonomy import AutonomousPlannerTest as T; names=unittest.defaultTestLoader.getTestCaseNames(T); tests=unittest.TestSuite(T(n) for n in names if not n.startswith(('test_r01_', 'test_r03_'))); raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(tests).wasSuccessful())"
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_autonomy -k test_r01_ -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_organization -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_autonomy -k test_r03_ -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -p test_world*.py -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -p test_transaction*.py -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_actor_mind -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s tests -v
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_schema
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_world
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_scenarios
D:\anaconda3\python.exe -B -X utf8 -m npc_training.acceptance
D:\anaconda3\python.exe -B -X utf8 -c "import json; from npc_training.versioning import frozen_contract; print(json.dumps(frozen_contract()['fingerprint'], indent=2))"
D:\anaconda3\python.exe -B -X utf8 -m p1_tests.test_autonomy_smoke
```

## 新增测试

### R01 出借设施

- `test_r01_lender_checks_owned_furnace_before_accepting_and_after_transfer`
- `test_r01_lender_reservation_matches_half_open_borrow_window`
- `test_r01_other_owned_furnace_cannot_fill_a_quote_for_missing_facility`

### R02 组织上下文

- `test_actor_command_cannot_mutate_registry_and_same_second_rule_revision_is_auditable`
- `test_affiliation_appointment_and_label_are_independent`
- `test_failed_journal_append_rolls_back_authority_and_retry_is_idempotent`
- `test_forged_terms_and_historical_witness_are_rejected`
- `test_leaving_ends_effective_grants_and_rejoining_requires_a_new_grant`
- `test_membership_history_and_multiple_organizations`
- `test_permission_grant_revoke_scope_and_expiry_control_authority`
- `test_reputation_is_independent_per_group_and_private_without_disclosure`
- `test_rule_revision_remains_private_until_directed_disclosure`
- `test_tradition_awareness_learning_and_mastery_are_distinct`

### R03 研习可见性

- `test_r03_only_explicitly_public_and_personally_disclosed_topics_are_plannable`
- `test_r03_registry_is_private_by_default_and_authority_checks_real_location`

### R04 无渲染

- `test_twenty_people_act_and_finish_headlessly`

[运行清单及 SHA-256](manifest.json) · [验收源码快照](source.zip) · [首批工作包记录](../p1_04_autonomy_verification/report.md)
