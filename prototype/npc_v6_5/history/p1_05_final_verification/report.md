# P1-05 R01～R04 最终验收

**P1-05 补齐工作验收通过。** 测试及运行环境为 Windows CPython 3.12.4。

## 修改与结果

- R01、R02 更新[评分实现](../../npc_training/utility.py)与[版本化配置](../../configs/p1_05_rules.json)。Q、Tc、K 的输入、适用先验及观察置信度记录三态、实际值和回退依据。规则注册表检查子类型覆盖，风险和道义聚合以配置明确。黄金样本采用原组合公式，基础、道义和稳定性权重保持原口径。
- R03 更新[候选生成](../../npc_training/autonomy.py)、[权威运行时](../../npc_training/world_runtime.py)及[事件核验](../../npc_training/world_events.py)。调查只针对本人已知但未核实的研习主题。权威证据只向本人投递，并驱动下一轮规划和经验分项。失败保留失败经验，资料在他处与地点受保护返回相同的不可核实结果。
- R04 增加[评分回归](../../p1_tests/test_utility.py)、[调查回归](../../p1_tests/test_autonomy.py)及[组织隔离回归](../../p1_tests/test_organization.py)。更新[评分设计与配置口径](../../P1_05_UTILITY.md)及[历史索引](../README.md)，保留首批验收材料。

## 实际运行

| 检查 | 通过 | 失败 | 原始证据 |
| --- | ---: | ---: | --- |
| 原有 P1-05 专项 | 13 | 0 | [original_utility.txt](original_utility.txt) |
| R01 缺失值 | 2 | 0 | [r01_missing.txt](r01_missing.txt) |
| R02 规则先验 | 2 | 0 | [r02_provenance.txt](r02_provenance.txt) |
| R03 调查 | 7 | 0 | [r03_investigation.txt](r03_investigation.txt) |
| P1-01 兼容 | 36 | 0 | [p1_01.txt](p1_01.txt) |
| P1-02 兼容 | 65 | 0 | [p1_02.txt](p1_02.txt) |
| P1-03 兼容 | 43 | 0 | [p1_03.txt](p1_03.txt) |
| P1-04 兼容 | 31 | 0 | [p1_04.txt](p1_04.txt) |
| 组织专项 | 11 | 0 | [organization.txt](organization.txt) |
| P1 全量 | 210 | 0 | [p1_full.txt](p1_full.txt) |
| P0 全量 | 154 | 0 | [p0_full.txt](p0_full.txt) |
| Schema | 1 | 0 | [schema.txt](schema.txt) |
| World | 1 | 0 | [world.txt](world.txt) |
| Scenario | 1 | 0 | [scenario.txt](scenario.txt) |
| Acceptance | 1 | 0 | [acceptance.txt](acceptance.txt) |
| 20 人无渲染评分 | 1 | 0 | [utility_headless_20.json](utility_headless_20.json) |
| 实际执行及评分日志 | 1 | 0 | [scored_execution_audits.json](scored_execution_audits.json) |
| 黄金样本重算 | 1 | 0 | [golden_samples.json](golden_samples.json) |

开发前 R01/R02 新用例复现了日志无缺失状态、回退追溯接口缺失；R03 用例复现了没有调查候选。正式运行没有失败。20 人通过评分入口完成 20 次活动，其中 10 次研习、10 次练功。

逐候选重算了实际交易和调查中的 7 次决策、20 条评分记录，核实 Q/Tc/K、U₀、A、运行分及入选顺序。所有日志中的未知回退均按配置路径核对。登记的 3 份手算黄金样本用十进制独立复算。两次调查分别核实成功和未核实，均有权威回执。

P0-02 冻结指纹一致。首批验收的 `npc-mind/3`、世界契约及组织、账本、事务结算代码哈希一致。调查的已有即时证据动作采用 2 模拟秒的预计时间预算，用于资格检查和评分。实际权威证据在当前世界时点记录。P1-05 当前验收范围内无未关闭问题。

## 新增测试

- `test_r01_missing_losses_hazards_and_confidence_have_logged_fallbacks`
- `test_r01_resource_and_time_known_unknown_and_inapplicable`
- `test_r02_config_version_coverage_and_aggregation`
- `test_r02_unknown_accept_and_fulfillment_keep_separate_fallbacks`
- `test_r03_actual_inspection_is_private_and_enables_research`
- `test_r03_direct_inspection_cannot_discover_an_unseen_subject`
- `test_r03_double_world_inspection_candidates_and_scores_before_execution`
- `test_r03_failed_inspection_record_is_private_and_does_not_reveal_actual_site`
- `test_r03_inspect_only_when_known_but_unverified`
- `test_r03_utility_selects_inspection_and_journal_rejects_forged_disclosure`
- `test_investigation_does_not_disclose_protected_topic_location`

## 实际命令

```text
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_utility.UtilityGoldenTest p1_tests.test_utility.UtilityRuntimeTest -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_utility.UtilityEvidenceTest -k test_r01_ -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_utility.UtilityEvidenceTest -k test_r02_ -v
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_autonomy.InvestigationTest p1_tests.test_organization.OrganizationContextTest.test_investigation_does_not_disclose_protected_topic_location -v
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
D:\anaconda3\python.exe -B -X utf8 -c "import json
from unittest.mock import patch
from npc_training.world_runtime import WorldRuntime
from p1_tests.test_autonomy_smoke import smoke
with patch.object(WorldRuntime,'autonomous_step',WorldRuntime.utility_step):
    print(json.dumps(smoke(),indent=2))
"
D:\anaconda3\python.exe -B -X utf8 -c "import json
from p1_tests.test_autonomy import scenario, goal, disclose_trade, fact
sim=scenario(goals=[goal('resources')],seller_goals=[goal('resources')])
disclose_trade(sim,'herbs','b')
trade=[]
for index,(actor,kind) in enumerate([('a','trade.offer'),('b','transaction.accept'),('a','time.wait'),('a','transaction.start'),('a','trade.complete')]):
    key=f'audit.trade.{index}'
    result=sim.utility_step(actor,key)
    assert result['candidate']['template']==kind and result['receipt']['decision']=='accepted'
    trade.append(sim.utility_log(actor,key))
sim.validate_integrity()
investigations=[]
for site in ('hall','annex'):
    trial=scenario(goals=[goal('knowledge')],topics={'manuscript':site},public_topics=())
    trial.publish_mind_notice(['a'],fact('known-topic','manuscript','research_topic',None))
    result=trial.utility_step('a','inspect')
    assert result['candidate']['template']=='knowledge.investigate' and result['receipt']['decision']=='accepted'
    trial.validate_integrity()
    investigations.append(dict(audit=trial.utility_log('a','inspect'),events=trial.audit_events(actor_ref='a',kind='investigation_result'),
                               personal=trial.observe('a')['investigation_results']))
print(json.dumps(dict(trade=trade,investigations=investigations),indent=2,ensure_ascii=False))
"
D:\anaconda3\python.exe -B -X utf8 -c "from decimal import Decimal as D
from npc_training.utility import combine_scores
import json
table=[('submit',('.40','.50','.20','.10','.25','.10','.02','.01'),('.2675','.2475','.2575')),
       ('continue',('0','0','0','0','.20','0','.025','.002'),('-.030','-.030','-.007')),
       ('switch',('0','0','0','0','.10','0','0','.010'),('-.015','-.015','-.025'))]
rows=[]
for ref,raw,expected in table:
    v,d,p,r,c,b,h,f=map(D,raw)
    u0=D('.30')*v+D('.30')*d+D('.10')*p+D('.15')*r-D('.15')*c
    base=u0-D('.20')*b
    assert (u0,base,base+h-f)==tuple(map(D,expected))
    output=combine_scores(dict(zip('VDPRCBHF',map(float,raw),strict=True)))
    assert all(abs(output[key]-float(result))<1e-12 for key,result in zip(('U0','A','runtime'),expected))
    rows.append(dict(ref=ref,inputs=raw,expected=expected,calculated=output))
print(json.dumps(rows,indent=2))
"
```

[运行清单及 SHA-256](manifest.json) · [源码快照](source.zip) · [首批评分验收](../p1_05_utility_verification/report.md)
