# P1-05 纯规则效用验收

**P1-05 规则评分工作包验收通过。** 运行环境为 Windows CPython 3.12.4。

- [评分实现](../../npc_training/utility.py)计算 V/D/P/R/C、道义硬软约束 B、惯性 H、重复与切换惩罚 F。固定公式沿用 v1.2，个人输入按冻结语义归一化。
- [配置](../../configs/p1_05_rules.json)登记规则版本、按子类型的先验与系数、稳定性参数和紧急豁免。先验适用性、未知状态和来源逐项记录。
- [运行时接入](../../npc_training/world_runtime.py)提供 `score_actions`、`utility_step` 和 `utility_log`。基准 A 与运行分数同时保留。按得分选择后提交原始 P1-04 候选，记录权威回执。既有 P1-04 策略入口继续可用。
- [黄金样本与回归](../../p1_tests/test_utility.py)验证手算、分项、权限、历史状态、执行、幂等与隔离。[阶段文档](../../P1_05_UTILITY.md)和[历史索引](../README.md)保存接入规则及范围。

## 验证结果

| 检查 | 通过 | 失败 | 原始证据 |
| --- | ---: | ---: | --- |
| P1-05 评分专项 | 13 | 0 | [utility.txt](utility.txt) |
| P1 全量 | 199 | 0 | [p1_full.txt](p1_full.txt) |
| P0 全量 | 154 | 0 | [p0_full.txt](p0_full.txt) |
| Schema | 1 | 0 | [schema.txt](schema.txt) |
| World | 1 | 0 | [world.txt](world.txt) |
| Scenario | 1 | 0 | [scenario.txt](scenario.txt) |
| Acceptance | 1 | 0 | [acceptance.txt](acceptance.txt) |
| 20 人评分无渲染实跑 | 1 | 0 | [utility_headless_20.json](utility_headless_20.json) |
| 真实评分交易及日志 | 1 | 0 | [scored_trade_audit.json](scored_trade_audit.json) |

两名 NPC 使用效用评分完成了报价、接受、等待、开始和结算。已从评分交易原始日志独立重算各候选的 U₀、A、运行分及入选结果。20 人实跑使用 P1-05 评分入口，20 人均完成活动，包含 10 次研习和 10 次练功。

P0-02 指纹一致。经清单逐项核对，保留 74 个既有运行时代码、契约和测试文件的原始哈希。评分日志使用进程内状态并可导出。P1-06 承接保存与恢复。

## 实际命令

```text
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_utility -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s tests -v
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_schema
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_world
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_scenarios
D:\anaconda3\python.exe -B -X utf8 -m npc_training.acceptance
D:\anaconda3\python.exe -B -X utf8 -c "import json
from unittest.mock import patch
from npc_training.world_runtime import WorldRuntime
from p1_tests.test_autonomy_smoke import smoke
with patch.object(WorldRuntime,'autonomous_step',WorldRuntime.utility_step):
    print(json.dumps(smoke(),indent=2))
"
D:\anaconda3\python.exe -B -X utf8 -c "import json
from p1_tests.test_autonomy import scenario, goal, disclose_trade
sim=scenario(goals=[goal('resources')],seller_goals=[goal('resources')])
disclose_trade(sim,'herbs','b')
steps=[('a','trade.offer'),('b','transaction.accept'),('a','time.wait'),('a','transaction.start'),('a','trade.complete')]
audits=[]
for index,(actor,template) in enumerate(steps):
    key=f'utility.{index}'
    receipt=sim.utility_step(actor,key)
    assert receipt['candidate']['template']==template and receipt['receipt']['decision']=='accepted'
    audits.append(sim.utility_log(actor,key))
sim.validate_integrity()
print(json.dumps(audits,indent=2,ensure_ascii=False))
"
```

## 新增测试

- `test_handoff_arithmetic`
- `test_baseline_a_and_runtime_scores_use_the_same_candidates`
- `test_blocked_rows_and_ties_are_explicit_and_order_independent`
- `test_goal_progress_uses_all_active_goals_and_does_not_reward_completed_ones`
- `test_memory_uses_past_personal_results_and_rules_preserve_unknown_masks`
- `test_moral_absolute_and_conditional_gates_require_personal_evidence`
- `test_raw_value_personality_and_relationship_inputs_change_the_correct_components`
- `test_runtime_scores_and_replay_audit_bind_before_world_execution`
- `test_same_personal_view_gives_same_ranking_with_hidden_location_and_stock`
- `test_scored_runtime_completes_trade_end_to_end`
- `test_stability_rewards_current_action_and_records_rejected_attempt`
- `test_stability_switch_penalty_is_bounded_and_emergency_bypasses_it`
- `test_twenty_actor_smoke_runs_with_utility_as_the_decision_entry_point`

[运行清单与 SHA-256](manifest.json) · [验收源码快照](source.zip)
