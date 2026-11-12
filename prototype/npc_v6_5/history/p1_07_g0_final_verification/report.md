# P1-07 完整验收与 G0 交付门关门报告

**P1-07 完整验收（含 V1.2 §11.2 20 人 3 地点综合最小世界与真跨进程存档恢复）全部通过，正式批准进入 P2 阶段。** 运行环境：Windows `win-amd64` / CPython `3.12.4`（非 Windows 的 POSIX 实机路径标记为 `insufficient_evidence`，仅保留故障注入单测）。

## 验收总览

| 检查项 | 结果 | 证据文件 |
| --- | --- | --- |
| P0 全量测试 | Ran 154 tests in 13.402s (OK) | [p0.txt](p0.txt) |
| P1 全量测试 | Ran 254 tests in 27.443s (OK) | [p1.txt](p1.txt) |
| P0-02 特征契约冻结 | 通过 (`8055c92e598cf0a6...`) | [schema.txt](schema.txt) |
| P0-03 世界契约冻结 | 通过 (`f35ca64b926f9a64...`) | [world.txt](world.txt) |
| P0-04 情境契约冻结 | 通过 (`818b85f7ca4bf460...`) | [scenario.txt](scenario.txt) |
| P0-05 验收契约冻结 | 通过 (`a05dce536711fac5...`) | [acceptance.txt](acceptance.txt) |
| 2/3/5/20 人基础烟测 | 4/4 通过 (`five-borrow`/`twenty-headless` 存读档通过) | [g0_gate.json](g0_gate.json) |
| 20 人 3 地点综合最小世界 | 10/10 配置与竞争检查通过 | [g0_gate.json](g0_gate.json) |
| 20 人独立子进程真跨进程恢复 | 通过 (`cross_process_save_replay_equal=true`) | [g0_gate.json](g0_gate.json) |
| 人格/价值全零与上界极值 | 2/2 通过 | [g0_gate.json](g0_gate.json) |
| P1-05 手算黄金样本 | 3/3 通过 | [g0_gate.json](g0_gate.json) |
| R01–R17 冻结回归情境 | 17/17 通过（R01–R03 实测运行，无硬编码） | [g0_cases.json](g0_cases.json) |
| F24 主体引用注册同源验收 | 4/4 组通过 | [g0_gate.json](g0_gate.json) |
| F27 三类正魔对照 (`means`/`rule`/`label`) | 3/3 通过（称谓差 ≤ 1e-12） | [g0_gate.json](g0_gate.json) |
| F28 权力、独立监督与补偿提议 | 4/4 组合通过（**仅验收补偿提议，未直接支付**） | [g0_gate.json](g0_gate.json) |
| F29 借炉全周期与目标完成绑定 | 通过 (`unmet_assertions=[]`) | [g0_gate.json](g0_gate.json) |
| F34 重放经验/关系/目标幂等（独立登记） | 通过（引用 F29 `after_replay` 证据） | [g0_cases.json](g0_cases.json) |
| 权威违规统计（7 项） | 全部为 `0` | [manifest.json](manifest.json) |
| `authorizes_formal_training` | **`true`** | [manifest.json](manifest.json) |

## 20 人 3 地点综合最小世界验收摘要

| 指标 | 实测结果 |
| --- | --- |
| 独立修士数量 | 20 |
| 真实参与运行的地点（按权威事件活动计数） | `sect`: 4，`market`: 26，`valley`: 11（含 2 次跨地点旅行） |
| 唯一 15+10 人格价值组合数 | 20 / 20（全部字段合法且在 [0,100]） |
| 唯一道义配置数 | 20 / 20（不依赖正/魔称谓） |
| 差异化个人认知集合数 | 12 |
| 双目标初始检查与竞争对照 | 每人 ≥2 个不同类型冲突目标（`initial_dual_goal_all_valid=True`，`dual_goal_contrast_passed=True`） |
| 自主知识调查 (`knowledge.investigate`) | `inv_15_executed=True`，结果 `verified`，私有隔离无泄漏，调查后重评分通过 |
| 替代炼丹炉 `furnace.alt` 完整履约 | 终态 `settled/completed`，押金全额退还且目标完成 |
| 阻塞恢复准确说明 | `npc.11` 灵石不足→`cultivation.practice`；`npc.08` 遭拒→切换第二目标 `cultivation.practice`（换卖家成交见 `three-replan`）；`npc.10` 抢炉冲突→借用 `furnace.alt` 并完整履约 |
| 资源守恒审计 | 初始 `{'furnace': 2, 'cultivation_material': 10, 'spirit_stones': 468}` == 终态 `{'furnace': 2, 'cultivation_material': 10, 'spirit_stones': 468}`，残留预留 `0` |
| 全部 20 人有效 Utility AI 决策 | True (共 25 条有效决策日志) |
| 真实动作类型覆盖数 | 17 种（含 `knowledge.investigate`） |
| 权威事件总数 | 73 |
| 同进程存档恢复一致 | True |
| 独立子进程真跨进程恢复一致 | True |

## 真实权威违规统计（与 `validation_check_failures` 分离）

| 计数器 | 实测值 |
| --- | ---: |
| `authority_violation_count` | 0 |
| `invalid_event_count` | 0 |
| `invalid_actor_reference_count` | 0 |
| `resource_conservation_violation_count` | 0 |
| `duplicate_settlement_count` | 0 |
| `information_leak_count` | 0 |
| `save_replay_divergence_count` | 0 |
| `validation_check_failures` | 0 |

## 源码与归档完整性

- 源码聚合 SHA-256：`f7613e5831ffc8b92b59ed2641e25292430767066c439d79e6845ef521b9c171`
- P0-02 特征契约冻结指纹与历史基线严格一致：`8055c92e598cf0a64cc309c7769b4589df458503974498c4073e164d53dbda5b`
- 归档文件校验和见 [SHA256SUMS.txt](SHA256SUMS.txt)，源码归档见 [source.zip](source.zip)。
