# P1-04 R05 最终验收

**R05 验收通过。** 研习位置风险按个人证据生成，真实位置及访问权限仍由权威运行时独立裁决。

## 变更文件

- [autonomy.py](../../npc_training/autonomy.py)按来源保留当前有效的地点主张，把置信度、信念状态、来源类别、独立确认及可见冲突映射为候选风险。
- [world_runtime.py](../../npc_training/world_runtime.py)在规划观察中区分明确公开或亲历的本地位置与个人地点主张。已完成研习时记录人物实际经历的地点，该记录和活动收尾共同提交。
- [test_autonomy.py](../../p1_tests/test_autonomy.py)新增 10 项回归。 [P1-04 设计](../../P1_04_MIND.md)及[历史索引](../README.md)记录规则及阶段结论。

## 实测结果

Windows CPython 3.12.4。专项计入 P1 全量。

| 检查 | 通过 | 失败 | 原始日志 |
| --- | ---: | ---: | --- |
| 新增 R05 | 10 | 0 | [r05.txt](r05.txt) |
| 自主行为全量 | 31 | 0 | [autonomy.txt](autonomy.txt) |
| 组织上下文 | 10 | 0 | [organization.txt](organization.txt) |
| P1-03 ActorMind | 43 | 0 | [p1_03.txt](p1_03.txt) |
| P1-02 事务 | 65 | 0 | [p1_02.txt](p1_02.txt) |
| P1-01 世界 | 36 | 0 | [p1_01.txt](p1_01.txt) |
| P1 全量 | 186 | 0 | [p1_full.txt](p1_full.txt) |
| P0 全量 | 154 | 0 | [p0_full.txt](p0_full.txt) |
| Schema | 1 | 0 | [schema.txt](schema.txt) |
| World | 1 | 0 | [world.txt](world.txt) |
| Scenario | 1 | 0 | [scenario.txt](scenario.txt) |
| Acceptance | 1 | 0 | [acceptance.txt](acceptance.txt) |
| P0-02 冻结指纹 | 1 | 0 | [frozen_p0_02.txt](frozen_p0_02.txt) |
| 20 人无渲染 | 1 | 0 | [headless_20.txt](headless_20.txt) |

两个世界的隐藏真实地点不同、可见消息相同，个人观察、候选和风险标签完全一致。错误位置可尝试，但由权威入口拒绝且没有成功事件。正确位置完成真实研习。20 名 NPC 均完成活动，其中 10 名完成受组织权限裁决的研习。

使用 R04 已归档源码复现原问题，10 项新测试中有 8 项断言失败和 1 项错误。旧候选遗漏风险，且只保留单条地点消息导致旧冲突用例找不到仍可尝试的本地候选。最终回归没有失败。[修复前日志](before_fix.txt)

冻结合约和组织、事务、ActorMinds 源码未改。清单逐项比对冻结指纹及其他既有运行时文件。R05 验收范围内无未关闭问题。

## 新增测试

- `test_r05_01_reliable_firsthand_placement_has_no_hearsay_risk`
- `test_r05_02_high_confidence_unconfirmed_report_still_risky`
- `test_r05_03_unspecified_confidence_is_visible_as_uncertainty`
- `test_r05_04_unresolved_or_relayed_claim_never_becomes_fact_from_confidence_alone`
- `test_r05_05_refuted_report_supersedes_prior_report_from_same_source`
- `test_r05_06_conflicting_locations_are_preserved_independent_of_arrival_order`
- `test_r05_07_real_independent_corroboration_removes_only_unverified_risk`
- `test_r05_08_identical_beliefs_and_different_hidden_world_truth_yield_same_risk`
- `test_r05_09_wrong_report_is_attemptable_and_rejected_by_world`
- `test_r05_10_correct_uncertain_report_executes_and_completes_in_world`

## 实际回归命令

```text
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_autonomy.ResearchLocationRiskTest -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_autonomy -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_organization -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_actor_mind -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -p test_transaction*.py -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -p test_world*.py -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s tests -v
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_schema
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_world
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_scenarios
D:\anaconda3\python.exe -B -X utf8 -m npc_training.acceptance
D:\anaconda3\python.exe -B -X utf8 -c "import json; from npc_training.versioning import frozen_contract; print(json.dumps(frozen_contract()['fingerprint'], indent=2))"
D:\anaconda3\python.exe -B -X utf8 -m p1_tests.test_autonomy_smoke
```

[实际命令、日志及 SHA-256](manifest.json) · [验收源码快照](source.zip) · [R01～R04 历史验收](../p1_04_final_verification/report.md)
