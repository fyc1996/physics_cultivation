# P1-04 自主行为工作包验收

**自主候选生成与权威执行工作包通过。** 验证环境为 Windows CPython 3.12.4。

[候选生成实现](../../npc_training/autonomy.py)接收 `observe_mind` 及本人行动上下文，按活跃目标生成候选，并使用本人库存、关系和预约标记阻断及失败风险。[权威接入](../../npc_training/world_runtime.py)复核观察指纹和候选标识，转换个人引用后提交给 P1-01／P1-02 权威接口。

[专项测试](../../p1_tests/test_autonomy.py)覆盖两名 NPC 自主完成交易、四类事务结算、还价与拒绝、受阻后换人、个人库存与时间、实际移动及研习，以及候选预算、旧观察、命令重试和双世界隔离。双世界用例改变隐藏库存、对手位置或全局事务编号，对应个人观察下的候选保持一致。执行时真实世界仍可拒绝依据不完整观察提出的行动。

| 检查 | 通过 | 失败 | 原始日志 |
| --- | ---: | ---: | --- |
| P1-04 自主专项 | 16 | 0 | [autonomy.txt](autonomy.txt) |
| P1 全量 | 160 | 0 | [p1_full.txt](p1_full.txt) |
| P0 全量 | 154 | 0 | [p0_full.txt](p0_full.txt) |
| Schema | 1 | 0 | [schema.txt](schema.txt) |
| World | 1 | 0 | [world.txt](world.txt) |
| Scenario | 1 | 0 | [scenario.txt](scenario.txt) |
| Acceptance | 1 | 0 | [acceptance.txt](acceptance.txt) |

P0-02 冻结文件和生效的世界契约与 P1-03 R12 一致。组织上下文运行接入和效用评分各按设计阶段推进。合作沿用既有实验语义。[实现范围与阶段边界](../../P1_04_MIND.md)

## 实际执行命令

```text
D:\anaconda3\python.exe -B -X utf8 -m unittest p1_tests.test_autonomy -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s p1_tests -v
D:\anaconda3\python.exe -B -X utf8 -m unittest discover -s tests -v
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_schema
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_world
D:\anaconda3\python.exe -B -X utf8 -m npc_training validate_scenarios
D:\anaconda3\python.exe -B -X utf8 -m npc_training.acceptance
```

[运行清单与 SHA-256](manifest.json) · [源码快照](source.zip)
