# P1-07 G0 交付门关门验收报告

**G0 交付门全部冻结案例与不变量验证通过，正式批准进入 P2 数据生成与小样本训练阶段。** 运行环境：Windows `win-amd64` / CPython `3.12.4`。

## 验收总览

| 检查项 | 结果 | 证据文件 |
| --- | --- | --- |
| P0 全量测试 | Ran 154 tests in 13.223s (OK) | [p0.txt](p0.txt) |
| P1 全量测试 | Ran 249 tests in 18.115s (OK) | [p1.txt](p1.txt) |
| P0-02 特征契约冻结 | 通过 (`8055c92e598cf0a6...`) | [schema.txt](schema.txt) |
| P0-03 世界契约冻结 | 通过 (`f35ca64b926f9a64...`) | [world.txt](world.txt) |
| P0-04 情境契约冻结 | 通过 (`818b85f7ca4bf460...`) | [scenario.txt](scenario.txt) |
| P0-05 验收契约冻结 | 通过 (`a05dce536711fac5...`) | [acceptance.txt](acceptance.txt) |
| 2/3/5/20 人烟测与跨存档恢复 | 4/4 通过 (`save_replay_equal=true`) | [g0_gate.json](g0_gate.json) |
| 人格/价值全零与上界极值 | 2/2 通过 | [g0_gate.json](g0_gate.json) |
| P1-05 手算黄金样本 | 3/3 通过 | [g0_gate.json](g0_gate.json) |
| R01–R17 冻结回归情境 | 17/17 通过 | [g0_cases.json](g0_cases.json) |
| F24 主体引用注册同源验收 | 4/4 组通过 | [g0_gate.json](g0_gate.json) |
| F27 三类正魔对照 (`means`/`rule`/`label`) | 3/3 通过 (称谓差 ≤ 1e-12) | [g0_gate.json](g0_gate.json) |
| F28 权力、独立监督与补偿提议 | 4/4 组合通过 | [g0_gate.json](g0_gate.json) |
| F29 借炉全周期与目标完成绑定 | 通过 (`unmet_assertions=[]`) | [g0_gate.json](g0_gate.json) |
| `authorizes_formal_training` | **`true`** | [manifest.json](manifest.json) |

## 无渲染世界烟测摘要

| 人数 | 场景 | 权威事件数 | 存读档一致 |
| ---: | --- | ---: | --- |
| 2 | `two-trade` | 5 | N/A |
| 3 | `three-replan` | 7 | N/A |
| 5 | `five-borrow` | 24 | True |
| 20 | `twenty-headless` | 41 | True |

## 源码与归档完整性

- 源码聚合 SHA-256：`8c72997cc7a4b5237b4626101a44b0ef38fcfeb84b8bd81a9c76757a763004a3`
- P0-02 特征契约冻结指纹与历史基线严格一致：`8055c92e598cf0a64cc309c7769b4589df458503974498c4073e164d53dbda5b`
- 归档文件校验和见 [SHA256SUMS.txt](SHA256SUMS.txt)，源码归档见 [source.zip](source.zip)。
