# P2-01 40 个基础情境库与分层参数采样器

依据 [V1.2 开发计划](history/plans/NPC_PERSONALITY_VALUE_TRAINING_PLAN_V1_2.md) §7.3、§7.5、§8.2a、§12.5 以及冻结的 [P0-04 情境清单](SCENARIOS.md) 实现。所有 P0-02/P0-03/P0-04/P0-05 冻结契约文件保持原样不变。

## 模块与交付物

- [p2_sampler.py](npc_training/p2_sampler.py)（`p2-sampler/1`）：
  - **15 项人格分层采样**：低 `20–35`（30%）、中 `40–60`（35%）、高 `65–80`（30%）、极端 `0–15 / 85–100`（5%），各维度独立采样，不绑定固定职业。
  - **10 项价值观三模式采样**：覆盖 `single_dominant`、`multi_conflict`、`near_balanced`。
  - **道义、称谓与处境解耦**：15 项道义摘要与 4 类原则独立采样，外界称谓（`正道`/`魔道`/`散修`）与道义、境界、财富完全独立。
  - **分区种子派生**：严格将 `train`（10000–19999）、`validation`（20000–29999）、`test`（30000–39999）、`challenge`（50000–59999）隔离在冻结命名空间内。
- [p2_scenarios.py](npc_training/p2_scenarios.py)（`p2-scenario-library/1`）：
  - 直接加载冻结的 `B01–B40`（40 个基础情境，32 训练 / 4 验证 / 4 测试）与保留挑战集 `C01–C05`。
  - 精确覆盖 §7.3 六大场景簇：`deal` 25%（10）、`social` 15%（6）、`growth` 20%（8）、`duty` 15%（6）、`ethics` 15%（6）、`emergency` 10%（4）。
  - 支持确定性实例化、候选顺序随机化、反事实同组覆盖接口，以及直接构造通过 `validate_integrity()` 和 `observe_mind()` 的 `WorldRuntime`。
  - 覆盖清单自动调用 P0-04 冻结的 `audit_groups()` 验证零跨分区泄漏。
- [test_p2_scenarios.py](p2_tests/test_p2_scenarios.py)：P2-01 专项测试套件。

## 运行与审计命令

```powershell
python -B -X utf8 -m unittest discover -s p2_tests -v
python -B -X utf8 -m npc_training.cli audit_p2_scenarios --variants 5
```
