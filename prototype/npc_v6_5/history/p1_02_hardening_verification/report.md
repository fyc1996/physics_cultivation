# P1-02 R01–R06 验收报告

本轮通过 P1-02 R01–R06 验收。合作专项按双方工作时长和贡献记录的实验范围验收。源文件及日志哈希已复核。[运行清单](manifest.json) · [补偿回放](compensation_replay.json)

## 任务结果

| 任务 | 实现 |
| --- | --- |
| R01 | 正式注册异议、异议回复及补偿回复，统一校验参数、事务版本、终态和当事人权限。|
| R02 | 补偿提议立即预留灵石，30 模拟秒到期。接受原子支付，拒绝、撤回、到期释放；新提议必须使用新版本。|
| R03 | 补齐借物发起、拒绝、还价、签约、预约、取消、归还、超期、寿尽、失败恢复和重复退款检查。|
| R04 | 精确注入交易材料和价款、借物退押、委托材料和报酬、合作预约和终态、补偿支付和争议写入故障，核对回滚及原命令重试。|
| R05 | 合作继续按工作时间和贡献记录实验验收。`lead_share` 是签署条款字段，无实际分配效果。|
| R06 | 原专项、全量 P1/P0、四类契约检查和补偿回放全部通过。|

## 文件清单

| 文件 | 变更 |
| --- | --- |
| [contracts/p1_transaction_actions.schema.json](../../contracts/p1_transaction_actions.schema.json) | 正式争议命令、撤回命令、补偿期限及实验合作 Schema |
| [contracts/p1_tick_order.json](../../contracts/p1_tick_order.json) | 补偿到期纳入世界期限阶段 |
| [npc_training/transaction_actions.py](../../npc_training/transaction_actions.py) | P1-02 扩展动作注册和参数校验 |
| [npc_training/transactions.py](../../npc_training/transactions.py) | 争议授权、补偿生命周期、结算及历史校验 |
| [npc_training/transaction_ledger.py](../../npc_training/transaction_ledger.py) | 汇总补偿和事务预留、生成补偿托管分录 |
| [npc_training/world_runtime.py](../../npc_training/world_runtime.py) | 统一动作路由、接入到期执行和实验合作观察 |
| [npc_training/world_schedule.py](../../npc_training/world_schedule.py) | 补偿到期任务及优先级 |
| [npc_training/world_events.py](../../npc_training/world_events.py) | 托管及释放权威事件校验 |
| [npc_training/world_state.py](../../npc_training/world_state.py) | 补偿预留、余额和到期任务一致性校验 |
| [p1_tests/test_transaction_hardening.py](../../p1_tests/test_transaction_hardening.py) | R01–R05 专项回归与故障注入 |
| [P1_02_TRANSACTIONS.md](../../P1_02_TRANSACTIONS.md) | 补偿操作和实验合作口径 |
| [history/README.md](../../history/README.md) | 新一轮验收归档导航 |
| [本次归档](manifest.json) | 新增运行清单、原始日志、回放和验收报告 |

## 新增及修改测试

原有测试文件保留。本轮新增以下专项测试。[测试源码](../../p1_tests/test_transaction_hardening.py)

### DisputeAndCompensationTest

- `test_r01_formal_schema_and_runtime_reject_bad_fields`
- `test_r02_held_funds_allow_only_other_stones_to_move`
- `test_r02_hold_blocks_new_trade_and_second_compensation`
- `test_r02_accept_and_retry_cannot_double_pay`
- `test_r02_history_rejects_a_forged_remedy_release_amount`
- `test_r02_reject_releases_reservation_without_debit`
- `test_r02_withdraw_releases_and_old_version_cannot_accept_new_hold`
- `test_r02_expiry_releases_before_same_second_command`

### SettlementFaultTest

- `test_r04_trade_material_fault`
- `test_r04_trade_price_fault`
- `test_r04_commission_delivery_fault`
- `test_r04_commission_fee_fault`
- `test_r04_borrow_refund_posting_fault`
- `test_r04_borrow_return_journal_fault`
- `test_r04_cooperation_booking_release_fault`
- `test_r04_cooperation_terminal_event_fault`
- `test_r04_compensation_payment_fault`
- `test_r04_compensation_payment_event_fault`
- `test_r04_compensation_dispute_event_fault_after_payment`

### BorrowLifecycleTest

- `test_r03_offer_identifies_furnace_and_payer`
- `test_r03_lender_decline_creates_no_hold`
- `test_r03_lender_counteroffer_changes_signed_terms`
- `test_r03_both_counter_deposit_and_deadline_then_sign_same_version`
- `test_r03_confirmation_reserves_furnace_but_does_not_grant_early_access`
- `test_r03_confirmed_cancel_releases_furnace_and_deposit`
- `test_r03_started_access_ends_at_return`
- `test_r03_return_releases_exact_deposit_and_duplicate_does_not_refund_again`
- `test_r03_timeout_releases_held_assets_and_disables_access`
- `test_r03_lifespan_interrupt_records_no_fault_without_blame`
- `test_r03_confirmation_fail_then_same_command_recovers`

### CooperationScopeTest

- `test_r05_share_is_signed_metadata_and_work_only_experiment`

## 实际运行命令与结果

命令在 `prototype/npc_v6_5` 下使用 Windows CPython 3.12.4 执行。专项和全量统计有重叠。失败次数包含断言失败，错误次数单列。契约检查和补偿回放按退出码计为各 1 次检查。

| 测试或检查 | 通过 | 失败 | 错误 | 原始输出 |
| --- | ---: | ---: | ---: | --- |
| original_trade | 1 | 0 | 0 | [original_trade.txt](original_trade.txt) |
| original_borrow | 1 | 0 | 0 | [original_borrow.txt](original_borrow.txt) |
| original_commission | 1 | 0 | 0 | [original_commission.txt](original_commission.txt) |
| original_cooperation | 3 | 0 | 0 | [original_cooperation.txt](original_cooperation.txt) |
| original_dispute | 2 | 0 | 0 | [original_dispute.txt](original_dispute.txt) |
| original_p1_02 | 13 | 0 | 0 | [original_p1_02.txt](original_p1_02.txt) |
| r01 | 1 | 0 | 0 | [r01.txt](r01.txt) |
| r02 | 7 | 0 | 0 | [r02.txt](r02.txt) |
| r03 | 11 | 0 | 0 | [r03.txt](r03.txt) |
| r04 | 11 | 0 | 0 | [r04.txt](r04.txt) |
| r05 | 1 | 0 | 0 | [r05.txt](r05.txt) |
| p1_02_hardening | 31 | 0 | 0 | [p1_02_hardening.txt](p1_02_hardening.txt) |
| p1_01 | 36 | 0 | 0 | [p1_01.txt](p1_01.txt) |
| p1_all | 80 | 0 | 0 | [p1_all.txt](p1_all.txt) |
| p0_all | 154 | 0 | 0 | [p0_all.txt](p0_all.txt) |
| validate_schema | 1 | 0 | 0 | [validate_schema.txt](validate_schema.txt) |
| validate_world | 1 | 0 | 0 | [validate_world.txt](validate_world.txt) |
| validate_scenarios | 1 | 0 | 0 | [validate_scenarios.txt](validate_scenarios.txt) |
| validate_acceptance | 1 | 0 | 0 | [validate_acceptance.txt](validate_acceptance.txt) |
| compensation_replay | 1 | 0 | 0 | [compensation_replay.json](compensation_replay.json) |

以下为实际执行的测试和契约检查命令。回放脚本作为 `compensation_replay` 项的 `command` 字段保存，可从运行清单复现。

```powershell
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transactions.py' '-k' 'trade'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transactions.py' '-k' 'borrow'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transactions.py' '-k' 'commission'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transactions.py' '-k' 'cooperation'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transactions.py' '-k' 'dispute'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transactions.py'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transaction_hardening.py' '-k' 'r01'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transaction_hardening.py' '-k' 'r02'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transaction_hardening.py' '-k' 'r03'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transaction_hardening.py' '-k' 'r04'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transaction_hardening.py' '-k' 'r05'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_transaction_hardening.py'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v' '-p' 'test_world*.py'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'p1_tests' '-v'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'unittest' 'discover' '-s' 'tests' '-v'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'npc_training' 'validate_schema'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'npc_training' 'validate_world'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'npc_training' 'validate_scenarios'
& 'D:\anaconda3\python.exe' '-B' '-X' 'utf8' '-m' 'npc_training.acceptance'
```

## 验收边界

本轮未发现待处理的高优先级缺陷。合作的真实世界目标验证和按份额分配仍待后续产品验收，当前合作只通过实验范围测试。回滚验证覆盖同一世界实例，跨进程恢复仍归 P1-06。
