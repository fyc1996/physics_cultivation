# P1-05 R07～R08 最终发布验收

**验收通过。** P1-05 纯规则阶段维持已关闭状态。本次在 Windows CPython 3.12.4 使用 R07 后的当前配置重建可发布证据。R01～R06 保留原始版本。以本目录为最新发布归档。

## R08-01 评分记录与独立复算

使用历史 [verify_scores.py](../p1_05_r05_verification/verify_scores.py) 的原始验证流程，从当前配置生成 8 次真实运行决策、22 条候选评分和 3 组黄金样本。输出重定向到本目录。随后读取生成的 JSON，逐候选重算严重伤害概率、K、C、U₀、A 和运行总分，并核对执行回执。8 份评分日志的配置指纹全部与当前配置的规范化 JSON 哈希一致。

严重风险样本的有效概率为 0.459600，K 为 0.21490000，C 为 0.1109600000。

| 黄金样本 | U₀ | A | 运行总分 |
| --- | ---: | ---: | ---: |
| submit | 0.2675 | 0.2475 | 0.2575 |
| continue | -0.0300 | -0.0300 | -0.0070 |
| switch | -0.0150 | -0.0150 | -0.0250 |

[实际评分及执行记录](scored_execution_audits.json) · [重建日志](score_recalculation.json) · [配置绑定及读回复算](score_config_binding.txt) · [黄金样本](golden_samples.json)

## R08-02 源码归档与指纹

发布源码清单共 87 个条目。工作区与 ZIP 内同名文件均逐项匹配。与 R05/R06 快照相比，变化来自规则配置的说明文字、设计文档和历史索引。评分实现及基础权重沿用验收版本。

| 项目 | SHA-256 |
| --- | --- |
| 源码清单聚合 | `a687cf8b2eb7a021cfa3c6dc12a3192ef71919490b39b0669e584f99f2c6e455` |
| source.zip | `a93cb825d14df97d2dd8b7f7745a130da8c72d20326c7cc836b42d3a6016f072` |
| 规则配置规范化 JSON，评分日志使用 | `717dbf21fef495a06cf11a674df918d5b0522069829e95165b0fe991032dda0f` |
| 规则配置原始文件 | `51708357652105c96458d30e13116b8c99c94a5afb2d0212229b5a6f5f2634b1` |
| P0-02 冻结指纹 | `8055c92e598cf0a64cc309c7769b4589df458503974498c4073e164d53dbda5b` |

[发布源码 ZIP](source.zip) · [87 个源码文件的 SHA-256](SOURCE_SHA256SUMS.txt) · [发布清单](manifest.json)

## R08-03 回归与兼容性

| 检查 | 通过 | 失败 | 实际日志 |
| --- | ---: | ---: | --- |
| 效用专项 | 27 | 0 | [p1_05_utility.txt](p1_05_utility.txt) |
| 调查专项 | 7 | 0 | [r03_investigation.txt](r03_investigation.txt) |
| P1 全量 | 220 | 0 | [p1_full.txt](p1_full.txt) |
| P0 全量 | 154 | 0 | [p0_full.txt](p0_full.txt) |
| Schema | 1 | 0 | [schema.txt](schema.txt) |
| World | 1 | 0 | [world.txt](world.txt) |
| Scenario | 1 | 0 | [scenario.txt](scenario.txt) |
| Acceptance | 1 | 0 | [acceptance.txt](acceptance.txt) |
| 20 人无渲染效用运行 | 1 | 0 | [utility_headless_20.json](utility_headless_20.json) |
| P1-01 世界接口 | 36 | 0 | [p1_01.txt](p1_01.txt) |
| P1-02 事务接口 | 65 | 0 | [p1_02.txt](p1_02.txt) |
| P1-03 心智接口 | 43 | 0 | [p1_03.txt](p1_03.txt) |
| P1-04 自主接口 | 31 | 0 | [p1_04.txt](p1_04.txt) |
| P1-04 组织接口 | 11 | 0 | [organization.txt](organization.txt) |
| 原有 17 项效用 | 17 | 0 | [utility_original_17.txt](utility_original_17.txt) |
| R01 缺失值 | 2 | 0 | [r01_missing.txt](r01_missing.txt) |
| R02 规则先验 | 2 | 0 | [r02_provenance.txt](r02_provenance.txt) |
| R05 证据专项 | 10 | 0 | [r05_evidence.txt](r05_evidence.txt) |
| 评分记录与黄金样本重建 | 1 | 0 | [score_recalculation.json](score_recalculation.json) |
| 读回复算与配置指纹 | 1 | 0 | [score_config_binding.txt](score_config_binding.txt) |
| P0-02 冻结指纹 | 1 | 0 | [frozen_contract.json](frozen_contract.json) |

20 名 NPC 全部通过效用评分入口完成活动，其中 10 次研习、10 次练功，产生 61 个权威事件。所有要求的检查均在当前环境实际执行。

首轮归档脚本截取历史命令参数时多保留了一个 `utf8`，受影响的命令未进入测试。修正后完整重跑，最终运行记录均为通过。[首轮启动失败样本](setup_attempt/p1_full.txt)

### 实际命令

以下命令从 NPC 项目根目录执行。包含多行 Python 的命令以原始参数数组保存在 [manifest.json](manifest.json)。

```text
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_utility -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_autonomy.InvestigationTest p1_tests.test_organization.OrganizationContextTest.test_investigation_does_not_disclose_protected_topic_location -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s tests -v
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_schema
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_world
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_scenarios
D:\anaconda3\python.exe -B -X utf8 -m npc_training.acceptance
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -p test_world*.py -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -p test_transaction*.py -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_actor_mind -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_autonomy.AutonomousPlannerTest p1_tests.test_autonomy.ResearchLocationRiskTest -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_organization -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_utility.UtilityGoldenTest p1_tests.test_utility.UtilityRuntimeTest p1_tests.test_utility.UtilityEvidenceTest -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_utility.UtilityEvidenceTest -k test_r01_ -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_utility.UtilityEvidenceTest -k test_r02_ -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_utility.SevereRiskEvidenceTest -v
```

## R08-04 发布与历史记录

[设计与发布状态](../../P1_05_UTILITY.md) · [历史索引](../README.md) · [R01～R04 原始报告](../p1_05_final_verification/report.md) · [R05/R06 原始报告](../p1_05_r05_verification/report.md) · [归档文件校验和](SHA256SUMS.txt)

[归档复建脚本](rebuild.py) 可以从 NPC 项目根目录运行。

```powershell
python -B -X utf8 -c "from runpy import run_path; run_path('history/p1_05_r08_verification/rebuild.py', run_name='__main__')"
```
