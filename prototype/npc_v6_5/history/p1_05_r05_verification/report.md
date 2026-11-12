# P1-05 R05～R06 正式验收

**P1-05 纯规则效用阶段验收通过并关闭。** 运行环境为 Windows CPython 3.12.4。保留 [R01～R04 原始验收](../p1_05_final_verification/report.md)。

## R05 实现与文件

- [utility.py](../../npc_training/utility.py) 按本人可见证据、来源、新鲜度、状态和可信度处理严重风险。每个来源投一票，跨来源保留最高的折算风险。日志可独立重算严重风险及 K。
- [p1_05_rules.json](../../configs/p1_05_rules.json) 登记 `p1-05-rule-prior/3` 的来源权重、缺省置信度 0.45、独立确认增权、86400 秒有效期、降低风险储备的可信度门槛及聚合方法。原有基础系数逐项与上一轮配置核对。
- [test_utility.py](../../p1_tests/test_utility.py) 增加 10 项自动化测试。原有 17 项效用测试继续执行。
- [P1_05_UTILITY.md](../../P1_05_UTILITY.md) 和 [历史索引](../README.md) 记录公式、证据边界及阶段状态。
- [verify_scores.py](verify_scores.py) 与 [run_verification.py](run_verification.py) 分别用于独立复算评分和生成验收归档。

## R06 回归结果

| 检查 | 通过 | 失败 | 原始证据 |
| --- | ---: | ---: | --- |
| 原有 Utility | 17 | 0 | [utility_original_17.txt](utility_original_17.txt) |
| R01 缺失值 | 2 | 0 | [r01_missing.txt](r01_missing.txt) |
| R02 规则先验 | 2 | 0 | [r02_provenance.txt](r02_provenance.txt) |
| R03 调查 | 7 | 0 | [r03_investigation.txt](r03_investigation.txt) |
| R05 严重风险证据 | 10 | 0 | [r05_evidence.txt](r05_evidence.txt) |
| P1-01 世界兼容 | 36 | 0 | [p1_01.txt](p1_01.txt) |
| P1-02 事务兼容 | 65 | 0 | [p1_02.txt](p1_02.txt) |
| P1-03 心智兼容 | 43 | 0 | [p1_03.txt](p1_03.txt) |
| P1-04 自主兼容 | 31 | 0 | [p1_04.txt](p1_04.txt) |
| P1-04 组织兼容 | 11 | 0 | [organization.txt](organization.txt) |
| P1 全量 | 220 | 0 | [p1_full.txt](p1_full.txt) |
| P0 全量 | 154 | 0 | [p0_full.txt](p0_full.txt) |
| Schema | 1 | 0 | [schema.txt](schema.txt) |
| World | 1 | 0 | [world.txt](world.txt) |
| Scenario | 1 | 0 | [scenario.txt](scenario.txt) |
| Acceptance | 1 | 0 | [acceptance.txt](acceptance.txt) |
| 20 人无渲染效用运行 | 1 | 0 | [utility_headless_20.json](utility_headless_20.json) |
| 实际评分与黄金样本复算 | 1 | 0 | [score_recalculation.json](score_recalculation.json) |
| P0-02 冻结指纹 | 1 | 0 | [frozen_contract.json](frozen_contract.json) |

20 名 NPC 均通过评分入口实际执行并完成活动。其中 10 次研习、10 次练功，总计 61 个权威事件。

### 新增测试

- `test_r05_confidence_scales_risk_and_can_raise_k`
- `test_r05_conflict_is_independent_of_message_refs_and_input_order`
- `test_r05_evidence_configuration_requires_complete_bounded_parameters`
- `test_r05_expiry_invalid_probability_and_future_visibility`
- `test_r05_hidden_location_and_private_risk_evidence_do_not_change_scores`
- `test_r05_independent_confirmation_changes_weight_and_can_lower_reserve`
- `test_r05_latest_claim_per_source_and_same_time_ties`
- `test_r05_latest_refuted_retires_prior_and_unresolved_cannot_reduce_risk`
- `test_r05_null_confidence_and_low_rumor_preserve_reserve`
- `test_r05_trace_is_complete_and_recomputes_k`

### 评分与执行回执

逐候选独立复算 8 次实际决策的 22 条评分，并与执行回执关联。普通练功样本含来自不同来源的高低风险报告。独立确认的公告给出严重伤害概率 0.60，置信度 0.80。来源基本权重 0.80，确认后的有效可信度为 `0.64 + 0.25 × (1 − 0.64) = 0.73`。低风险转述的置信度为空，用 0.45 处理。它的未决状态和来源权重限制下调，保留 p₀ = 0.08。最终 `p = 0.08 + 0.73 × (0.60 − 0.08) = 0.4596`，`K = 0.10 + 0.25 × 0.4596 = 0.2149`，`C = 0.11096`。权威世界接受了该练功命令。[完整评分证据及回执](scored_execution_audits.json)

双世界测试改变研习的权威位置及第三方私有风险记录，并保持待验 NPC 的可见证据相同。评分一致。当前世界没有专用的严重伤害概率真值字段，风险参数的统计校准属于后续实验。

### 黄金样本独立复算

| 样本 | U₀ | A | 运行总分 |
| --- | ---: | ---: | ---: |
| `submit` | 0.2675 | 0.2475 | 0.2575 |
| `continue` | -0.0300 | -0.0300 | -0.0070 |
| `switch` | -0.0150 | -0.0150 | -0.0250 |

三个原始样本的十进制复算值均与冻结期望及评分实现一致。[黄金样本](golden_samples.json)

## 实际命令

以 NPC 项目根目录运行。完整参数及日志哈希见 [运行清单](manifest.json)。

```text
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_utility.UtilityGoldenTest p1_tests.test_utility.UtilityRuntimeTest p1_tests.test_utility.UtilityEvidenceTest -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_utility.UtilityEvidenceTest -k test_r01_ -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_utility.UtilityEvidenceTest -k test_r02_ -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_autonomy.InvestigationTest p1_tests.test_organization.OrganizationContextTest.test_investigation_does_not_disclose_protected_topic_location -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_utility.SevereRiskEvidenceTest -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -p test_world*.py -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -p test_transaction*.py -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_actor_mind -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_autonomy.AutonomousPlannerTest p1_tests.test_autonomy.ResearchLocationRiskTest -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_organization -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s tests -v
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_schema
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_world
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_scenarios
D:\anaconda3\python.exe -B -X utf8 -m npc_training.acceptance
```

20 人运行、复算和冻结核验的完整 Python 命令均以 `command` 数组保存在运行清单。可从项目根目录执行以下命令复现本次归档。

```powershell
python -B -X utf8 -c "from runpy import run_path; run_path('history/p1_05_r05_verification/run_verification.py', run_name='__main__')"
```

## 冻结与归档

- P0-02 冻结指纹为 `8055c92e598cf0a64cc309c7769b4589df458503974498c4073e164d53dbda5b`，与上一轮逐文件一致。
- 本轮源码清单的聚合 SHA-256 为 `ce1bf2765014ce0a55f47da0d9a2897e4839924ff459988f393ce38f1c7ad8dd`。
- 源码 ZIP 的 SHA-256 为 `173fab3842be033ef4e3aeecfd6d811ecbb21f7eea20d45056420ae992aa1f0b`。
- [源码 ZIP](source.zip) · [逐文件指纹和日志哈希](manifest.json) · [归档 SHA-256](SHA256SUMS.txt)

开发中的专项失败复现了旧算法忽略可信度、时效与审计的问题。归档脚本首轮还发现预期改动清单遗漏了本轮更新的历史索引，补录后已执行完整复验。最终运行没有失败测试，当前阶段内无未关闭项。
