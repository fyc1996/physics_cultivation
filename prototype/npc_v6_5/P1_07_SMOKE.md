# P1-07 固定情境、无渲染烟测与 G0 交付门关门

依据 [V1.2 计划](history/plans/NPC_PERSONALITY_VALUE_TRAINING_PLAN_V1_2.md) P1-07 和 [G0 阶段门](ACCEPTANCE.md#p0-05-07-g0g4-阶段门)。P1-07 全部阻塞项（F29 目标完成状态绑定、F27 三类正魔对照、F28 权力与监督回放、R10 询价闭环、R04–R17 冻结参数回放、F24 主体引用注册同源验收）均已补齐并通过实测，G0 交付门正式关闭，获准进入 P2 阶段。

## 运行

从 NPC 工程目录运行。默认种子为 17。

```powershell
python -B -X utf8 -m npc_training.cli test_world --suite all --seed 17
python -B -X utf8 -m npc_training.cli simulate --seed 17
python -B -X utf8 -m npc_training.cli verify_g0 --seed 17
python -B -X utf8 -m unittest discover -s p1_tests -v
```

| 情境 | 实际验证 |
| --- | --- |
| 2 人 | 两人使用 Utility AI 自主出价、签署、启动及结算，检查到账所有权、价款和个人结果 |
| 3 人 | 原交易对象按固定拒绝分支回应，发起人经 Utility AI 改选另一人并结算；两笔事务的个人结果隔离 |
| 5 人 | 固定命令验证借物拒绝、改条款、同炉位争夺、取消和超时退款、在途读档、重复归还及委托结算，同时实际研习和练功 |
| 20 人基础烟测 | 原有 `_headless()` 场景：2 人自主交易、9 人研习、9 人练功，在途存档并同进程恢复比对 |
| 20 人 3 地点综合最小世界 | 满足 V1.2 §11.2 完整配置：20 名修士分布于 `sect` / `market` / `valley` 三个真实活动地点（含跨地点旅行），20 套唯一 15+10 人格价值与 20 套独立道义、12 组差异化个人认知、每人 ≥2 个不同类型冲突目标（附双目标竞争对照）、`npc.15` 经 Utility AI 自主调查 `scripture.valley` 并私密更新信念、共享炼丹炉争夺被拒后 `npc.10` 借用替代炉 `furnace.alt` 并完整履约退押、`npc.08` 遭拒后切换推进第二目标 `cultivation.practice`（换卖家成交由 `three-replan` 单独验证），并通过**独立 Python 子进程真跨进程存档恢复** |

评分动作记录实际选中的候选和提交回执，固定输入的回应、议价与指定借约边界另存实际命令。JSON 包含权威事件和评分记录，适用于主持端离线验收。

## 冻结案例与发布边界

- **F24**：主体引用注册检查 4 类正反用例同源验收全部通过（见 [P1_ACCEPTANCE.md](P1_ACCEPTANCE.md)）。
- **F27**：`authority.negotiate` 已接入组织门规与个人原则检查，`F27-means`、`F27-rule`、`F27-label` 三类正魔对照全部通过（称谓对照最大分数差 ≤ 1e-12）。
- **F28**：`authority.allocate`、`authority.appeal`、`authority.propose_remedy` 与存读档已接通，独立监督开/关 × 公平/偏袒全部 4 组合通过；**当前验收范围为补偿提议（`propose_remedy`），不直接转移灵石，不误报为补偿已支付**。
- **F29**：六步命令与存读档重试全部通过，第 6 步归还结算后 `goal.borrow.status == "completed"`，未满足断言为空。
- **F34**：独立登记通过（直接引用 F29 `after_replay` 证据：经验数=1、重试无重复经验/关系/目标重复完成、人格价值不变）。
- **R01–R17**：R01–R03 由 G0 门实际运行契约单测（无硬编码），R04–R17 冻结参数级运行回放（含 R10 `trade.inquire` 询价闭环）全部通过。
- **真实权威违规统计**：逐事件 Schema 校验、主体引用审计、资源总量与预留守恒审计、重复结算与信息隔离审计全部为 `0`（与 `validation_check_failures` 严格分离）。

[G0 最终验收报告](history/p1_07_g0_final_verification/report.md) · [最终运行清单](history/p1_07_g0_final_verification/manifest.json) · [冻结案例逐项索引](history/p1_07_g0_final_verification/g0_cases.json) · [历史首轮记录](history/p1_07_initial_verification/report.md) · [历史关门记录](history/p1_07_g0_closeout_verification/report.md) · [历史完整记录](history/p1_07_g0_full_verification/report.md)
