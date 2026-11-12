# P1-02 第三轮验收

R07、R08、R09、R11 已通过。R10 等待产品确认，零金额补偿沿用当前规则。合作仍按工作时长和双方贡献记录的实验范围验收。[运行清单](manifest.json) · [补偿回放](compensation_replay.json)

## 实现

- R07 绑定事件来源、人物、已接受命令和回执，按顺序重建争议状态，拒绝伪造授权、重复发起、缺失前序及快照差异。
- R08 验证交易和委托的错过开工、履约超期、寿尽中断和取消，检查预约、余额、分录和重复终止。
- R09 补齐撤回的正常和非法输入，核对 Schema、运行时、预留与事件日志。
- R10 待确认方案。
- R11 已复验原专项、本轮专项、P1 和 P0 全量、四项契约及补偿回放。

## 修改文件

| 文件 | 变更 |
| --- | --- |
| [npc_training/world_events.py](../../npc_training/world_events.py) | 校验人物事件的 command_id 与事件来源 |
| [npc_training/world_runtime.py](../../npc_training/world_runtime.py) | 将已接受的争议命令及回执纳入权威快照 |
| [npc_training/transactions.py](../../npc_training/transactions.py) | 关联命令及事件，重放争议和补偿历史 |
| [npc_training/world_state.py](../../npc_training/world_state.py) | 接收快照中的已接受争议命令证据 |
| [contracts/p1_authority_event.schema.json](../../contracts/p1_authority_event.schema.json) | 为事务附注登记 command_id |
| [p1_tests/test_transaction_hardening.py](../../p1_tests/test_transaction_hardening.py) | 新增 R07–R09 用例，原 R01 用例增加撤回命令 |
| [P1_02_TRANSACTIONS.md](../../P1_02_TRANSACTIONS.md) | 补充第三轮验证边界 |
| [history/README.md](../../history/README.md) | 链接本轮记录 |
| [本轮归档](manifest.json) | 运行清单、原始日志、补偿回放及本报告 |

## 新增测试名称与结果

### R07

- `test_r07_01_forged_opening_actor_rejected` 通过
- `test_r07_02_forged_dispute_source_rejected_even_if_payload_id_changes` 通过
- `test_r07_03_forged_closing_actor_rejected` 通过
- `test_r07_04_opener_cannot_close_own_dispute` 通过
- `test_r07_05_dispute_cannot_close_with_held_compensation` 通过
- `test_r07_06_duplicate_opening_rejected_in_commands_and_history` 通过
- `test_r07_07_skipped_opening_and_stale_snapshot_rejected` 通过
- `test_r07_08_normal_close_withdraw_and_accepted_payment_replay` 通过

### R08

- `test_r08_trade_start_missed` 通过
- `test_r08_trade_fulfillment_expired` 通过
- `test_r08_trade_lifespan_interrupt` 通过
- `test_r08_trade_cancel_and_repeated_refund_command` 通过
- `test_r08_commission_start_missed` 通过
- `test_r08_commission_fulfillment_expired` 通过
- `test_r08_commission_lifespan_interrupt` 通过
- `test_r08_commission_cancel_and_repeated_refund_command` 通过

### R09

- `test_r09_formal_withdraw_schema_and_empty_or_invalid_versions` 通过

## 实际执行命令与结果

专项与全量测试有重叠。契约和回放统计为检查次数。

| 检查 | 通过 | 失败 | 错误 | 原始输出 |
| --- | ---: | ---: | ---: | --- |
| original_13 | 13 | 0 | 0 | [original_13.txt](original_13.txt) |
| original_31 | 31 | 0 | 0 | [original_31.txt](original_31.txt) |
| r07 | 8 | 0 | 0 | [r07.txt](r07.txt) |
| r08 | 8 | 0 | 0 | [r08.txt](r08.txt) |
| r09 | 1 | 0 | 0 | [r09.txt](r09.txt) |
| p1_01 | 36 | 0 | 0 | [p1_01.txt](p1_01.txt) |
| p1_all | 97 | 0 | 0 | [p1_all.txt](p1_all.txt) |
| p0_all | 154 | 0 | 0 | [p0_all.txt](p0_all.txt) |
| validate_schema | 1 | 0 | 0 | [validate_schema.txt](validate_schema.txt) |
| validate_world | 1 | 0 | 0 | [validate_world.txt](validate_world.txt) |
| validate_scenarios | 1 | 0 | 0 | [validate_scenarios.txt](validate_scenarios.txt) |
| validate_acceptance | 1 | 0 | 0 | [validate_acceptance.txt](validate_acceptance.txt) |
| compensation_replay | 1 | 0 | 0 | [compensation_replay.json](compensation_replay.json) |

实际从 `prototype/npc_v6_5` 执行的测试和契约命令如下。补偿回放的完整内嵌脚本保存在运行清单的 `compensation_replay.command`。

```powershell
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transactions.py'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transaction_hardening.py' '-k' 'r01' '-k' 'r02' '-k' 'r03' '-k' 'r04' '-k' 'r05'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transaction_hardening.py' '-k' 'r07'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transaction_hardening.py' '-k' 'r08'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transaction_hardening.py' '-k' 'r09'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_world*.py'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'tests' '-v'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'npc_training' 'validate_schema'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'npc_training' 'validate_world'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'npc_training' 'validate_scenarios'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'npc_training.acceptance'
```

## 失败及范围

最初一次 R07-05 用例继承了补偿预留事件的资源索引，伪造关闭事件先在结构校验被拒绝。修正测试夹具后已命中补偿预留状态检查，最终复验没有失败或错误。
目前唯一待确认项是 R10 的零金额补偿策略。历史授权复验需要随当前快照导出的已接受命令证据。完整跨进程恢复仍归 P1-06。真实世界合作目标判定及份额分配仍待产品验收。
