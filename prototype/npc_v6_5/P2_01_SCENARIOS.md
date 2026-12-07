# P2-01 40 个基础情境库与分层参数采样器（v2 修复版）

依据 [V1.2 开发计划](history/plans/NPC_PERSONALITY_VALUE_TRAINING_PLAN_V1_2.md) §7.3、§7.5、§8.2a、§12.5 以及冻结的 [P0-04 情境清单](SCENARIOS.md) 实现并完成情境实例化与参数采样正确性修复。所有 P0-02/P0-03/P0-04/P0-05 冻结契约文件保持原样不变。

## 版本与模块

- [p2_sampler.py](npc_training/p2_sampler.py)（`p2-sampler/2`）：
  - **15 项人格分层采样**：低 `20–35`（30%）、中 `40–60`（35%）、高 `65–80`（30%）、极端 `0–15 / 85–100`（5%），各维度独立采样，不绑定固定职业。
  - **10 项价值观三模式采样**：覆盖 `single_dominant`、`multi_conflict`、`near_balanced`。
  - **道义、称谓与处境解耦**：15 项道义摘要与 4 类原则（`breach`、`coercion`、`deception`、`unconsented_cost`）及 3 种模式（`absolute`、`conditional`、`permissive`）独立采样；`conditional` 原则自动绑定合法 `exception_evidence_refs`；外界称谓（`正道`/`魔道`/`散修`）与道义、境界、财富完全独立。
  - **分区种子派生与显式上限**：严格将 `train`（10000–19999）、`validation`（20000–29999）、`test`（30000–39999）、`challenge`（50000–59999）隔离在冻结命名空间内，显式设置 `MAX_VARIANT_INDEX = 248`（40 情境 × 249 变体 = 9,960 个零碰撞唯一种子），超限抛出 `ValueError`，禁止静默回绕。
- [p2_candidate_specs.py](npc_training/p2_candidate_specs.py)：
  - 按 `scenario_id + candidate_id` 为全部 40 个基础情境（161 个候选）和 5 个挑战情境（20 个候选）建立独立的结构化 `terms` 映射表，不混淆押金/价格/酬劳与各类时间窗，不将文本 `binding` 混作结构化 `terms`。
  - 21 个已注册动作 100% 通过 `validate_action_terms()` 校验（`implementation_status="registered"`）；26 个计划动作显式标记为 `implementation_status="planned"` 并通过 `validate_planned_action_terms()` 校验。
  - 根据采样后的灵石、寿元、时间窗与当地规则重新计算 `feasibility` 与 `feasibility_reasons`，同时保留冻结 `frozen_feasibility`。
- [p2_scenarios.py](npc_training/p2_scenarios.py)（`p2-scenario-library/2` / `p2-template/2`）：
  - `instantiate()` 深拷贝完整保留冻结 `initial_snapshot`、`replay_state`、`entity_refs`、`evidence_registry` 以及锚定目标/道义（如 `B01`、`B23`、`B31`、`B32`）。
  - `build_world(instance, return_report=True)` 完整物化地点/路线、人物、资源、`extra_entities`、定向 `evidence_registry` 通知与信息隔离、组织与外部称谓（不泄漏进入 `observe_mind`）、当地规则/同意/监督/分配权威以及 `B01` 的运行中事务 `loan.b`，并输出显式 `materialization_report`（不静默丢弃状态）。
  - `build_coverage_manifest()` 自动绑定 P0-04 指纹与 `catalog_sha256`，并输出 `candidate_schema_audit` 与 `initial_state_preservation` 审计字段。
- [test_p2_scenarios.py](p2_tests/test_p2_scenarios.py)：13 项 P2-01 专项测试（含 45 情境全量 Schema 校验、B01/B03/B04/B06/B15/B31/B34 候选语义检查、B01/B23/B31/B32 初始状态与 WorldRuntime 物化及信息隔离检查、独立子进程跨进程确定性、候选顺序不变性、种子上限与唯一性、冻结契约保护）。
- [coverage_manifest.json](runs/p2-01/coverage_manifest.json)：`variants=5`（200 实例，805 候选）完整覆盖与审计清单。

## 验收结果

- **测试全量回归**：
  - `p2_tests`：**13/13 通过**
  - `tests`（P0 冻结契约与核心测试）：**154/154 通过**
  - `p1_tests`（P1 运行时、自主决策、F24/F27/F28/F29/F34、20人最小世界与跨进程恢复）：**254/254 通过**
- **冻结契约校验**：`validate_schema`、`validate_world`、`validate_scenarios`、`npc_training.acceptance` 全部通过。
- **Schema 与初始状态审计**（`variants=5`）：
  - 已注册动作候选：`510 / 510` 通过 `validate_action_terms()`；
  - 计划动作候选：`295 / 295` 通过 `validate_planned_action_terms()`；
  - `schema_failures = 0`；
  - `initial_state_preservation = 200 / 200 (all_preserved = True)`；
  - 跨分区泄漏：`0`。

## 文件 SHA-256 校验和

| 文件 | SHA-256 |
| --- | --- |
| `npc_training/p2_sampler.py` | `D6A4D71952E3ACCE87CF3FB85E7A7785169E70D1F11CE0C4C2B11147B460F02A` |
| `npc_training/p2_candidate_specs.py` | `CC68D1B64AA3FADE2BC46892BFDB89C20584A2D3F10AE1084B52DAB42CFFF494` |
| `npc_training/p2_scenarios.py` | `8EE6703CE5FB44CE734E6050DD5099D3B8703723EB887F6A4E110A305211DA2D` |
| `p2_tests/test_p2_scenarios.py` | `0DB6C0F15CFB471EC0EF6FCEED38006AB7BAADD06E9566FD8268CDAD2F5E1D82` |
| `runs/p2-01/coverage_manifest.json` | `6BB7FCF6E06BDCC5CE78DC22BE3D7369997944AD8A40AD76501A865FB039A448` |

## 对既有 G1 数据与 Checkpoint 的影响评估

仓库归档目录 [history/p2_g1_5k_verification/](history/p2_g1_5k_verification/report.md) 下存在修复前（基于旧版 `p2-scenario-library/1` 与通用 `_candidate_terms_grid()`）生成的 5,000 决策点审核产物与 9 个 M0/M1 checkpoint：

- **受影响结论**：**受影响，需在后续进入 P2-02/P2-04/P2-05 或复核 G1 时基于 `p2-scenario-library/2` 重新生成数据集并重训/重验模型**。原因在于旧版 P2-01 存在 58/102 已注册动作候选 `terms` 不符合 World Schema、不同候选共享通用条款以及 `B01`/`B23`/`B31`/`B32` 初始状态在实例化阶段未完整保留的问题，导致旧版 5k 样本中的候选参数与部分情境初始态存在语义失真。
- **本次处置**：严格遵守本次任务边界，**未修改或删除** `history/p2_g1_5k_verification/` 下的历史归档文件，也未提前重跑 5,000 决策点生成或 M0/M1 训练。

## 运行与审计命令

```powershell
python -B -X utf8 -m unittest discover -s p2_tests -v
python -B -X utf8 -m npc_training.cli audit_p2_scenarios --variants 5 --output runs/p2-01/coverage_manifest.json
```
