# NPC v6.5 验收归档

归档按运行清单内的实际命令和阶段归类。历史清单保留原字节、运行编号和源指纹。[原始 v1.2 计划和任务映射](plans/P0_TRACEABILITY.md)

## P0-01 工程烟测

| 运行 | 原位置 | 实际记录 |
| --- | --- | --- |
| [669c6862](p0_01_smoke/669c68628bf34fe7a511889908c5e901/manifest.json) | `runs/p0-01/669c68628bf34fe7a511889908c5e901/manifest.json` | `smoke`，P0-01 |
| [7961bea7](p0_01_smoke/7961bea7f16245b9add695a5b020eb9b/manifest.json) | `runs/p0-03/7961bea7f16245b9add695a5b020eb9b/manifest.json` | `smoke`，P0-01，已移至烟测归档 |

## P0-03 世界契约

- **v7 正式验收**在 Windows x64 CPython 3.12.4 上运行，86 项通过，0 项跳过，特征、世界和情境契约校验均通过。[运行清单](p0_03_v7_verification/manifest.json) · [测试输出](p0_03_v7_verification/unittest.txt) · [验收报告](../P0_03_VALIDATION.md) · [冻结记录](../contracts/p0_03_freeze.json)
- **历史冻结版本**按版本保留。[v2 冻结记录](../contracts/p0_03_freeze_v2.json) · [v3 归档](p0_03_v3.zip) · [v4 归档](p0_03_v4.zip) · [v5 归档](p0_03_v5.zip) · [v6 归档](p0_03_v6.zip)
- **P1 强制验收**记录主体引用检查的范围、拒绝语义和待执行用例。[P1 强制验收项](../P1_ACCEPTANCE.md)

## P0-04 情境契约

- **v2 基线复验**在修改前使用当时冻结的代码重新执行。保留 90 项通过的命令原始输出、运行环境、文件哈希和基线包。[运行清单](p0_04_v2_verification/manifest.json) · [测试输出](p0_04_v2_verification/unittest.txt) · [冻结基线包](p0_04_v2_verification/frozen_contract.zip)
- **v3 收尾**记录人物初始状态、心智绑定接口和 P1 回放设计，94 项测试通过。[运行清单](p0_04_v3_verification/manifest.json) · [v3 冻结记录](p0_04_v4_verification/p0_04_freeze_v3.json)
- **v4 修订**记录结构化回放和 C02 对照绑定，97 项测试通过。[运行清单](p0_04_v4_verification/manifest.json) · [v4 冻结记录](p0_04_v5_verification/p0_04_freeze_v4.json)
- **v5 收尾**记录公告与监督分支、证据注册、连续互动断言和空审计拒绝，102 项测试通过。[运行清单](p0_04_v5_verification/manifest.json) · [情境说明](../SCENARIOS.md) · [当前冻结记录](../contracts/p0_04_freeze.json)

## P0-05 验收契约

- **v1 基线**冻结 43 项指标，107 项测试通过。[运行清单](p0_05_verification/manifest.json) · [冻结原件](p0_05_verification/frozen_contract.zip)
- **v2 收尾**补齐 F39–F44，冻结 46 项指标，113 项测试通过。[运行清单](p0_05_v2_verification/manifest.json) · [冻结原件](p0_05_v2_verification/frozen_contract.zip)
- **v3 独立复验**加固 F43 完整性保护，117 项测试通过。[运行清单](p0_05_v3_verification/manifest.json) · [冻结原件](p0_05_v3_verification/frozen_contract.zip)
- **v4 阶段门修订**包含 F43-01、F43-02 与 F45–F50，125 项测试通过。[运行清单](p0_05_v4_verification/manifest.json) · [冻结原件](p0_05_v4_verification/frozen_contract.zip)
- **v5 独立信任根复验**通过 129 项测试、四项契约检查和两组负向测试。三类版本代码篡改在导入项目前即被拒绝。[运行清单](p0_05_v5_verification/manifest.json) · [外部锚点](p0_05_v5_verification/trust_anchor.json) · [可信复验输出](p0_05_v5_verification/trusted_replay.txt) · [v5 冻结归档](p0_05_v5_verification/frozen_contract.zip)

v5 的启动器和信任锚点发布摘要见下表。调用者从可信发布渠道取得并在工作区外保存两个值。复验前用系统哈希命令核对启动器，随后将锚点摘要提供给启动器。

| 文件 | SHA-256 |
| --- | --- |
| [启动器原件](p0_05_v5_verification/frozen_contract.zip) | `a7da9bf93653bb6c187b300ab6ced133faba49f5b46e42d5044d6cd120bc6b01` |
| [信任锚点](p0_05_v5_verification/trust_anchor.json) | `9649eac0df9ef8c82a986fa551b0fe9e62e910731232e6ac28cdbab1e34ea6ca` |


- **v6 外部来源与完整分母**通过 136 项测试、四项契约检查、两组负向测试及 6 项 G3 集成测试。正式来源注册表为空，G0–G4 等待对应阶段的实测证据。[运行清单](p0_05_v6_verification/manifest.json) · [G3 集成输出](p0_05_v6_verification/g3_integration.txt) · [可信复验输出](p0_05_v6_verification/trusted_replay.txt) · [v6 冻结归档](p0_05_v6_verification/frozen_contract.zip)

| v6 发布文件 | SHA-256 |
| --- | --- |
| [独立验证器原件](p0_05_v6_verification/frozen_contract.zip) | `9b900b59d223c8112719cb357bde0bf98c681e6fad96036c6fbaa66247684053` |
| [信任锚点](p0_05_v6_verification/trust_anchor.json) | `7ff8b1d5617e11c5bba96de502a651f7be25327cf2a22ff6654201fe0f4529fc` |


- **v7 独立组、恢复范围和运行来源**通过 145 项全量测试与四项契约检查。启动器先核验外部交付的验证器和信任锚点摘要，再执行隔离复验。[运行清单](p0_05_v7_verification/manifest.json) · [可信复验](p0_05_v7_verification/trusted_replay.txt) · [F53 专项](p0_05_v7_verification/runtime_evidence.txt) · [v7 冻结归档](p0_05_v7_verification/frozen_contract.zip)


- **v8 幅度诊断、实验预算与原始采集**通过 154 项测试、四项契约检查和外部摘要核验后的隔离复验。[运行清单](p0_05_v8_verification/manifest.json) · [可信复验](p0_05_v8_verification/trusted_replay.txt) · [预算专项](p0_05_v8_verification/resource_budget.txt) · [v8 原始归档](p0_05_v8_verification/frozen_contract.zip)
- **v8 外部交付记录**。项目所有者已在本次 Codex 会话确认接收并担任独立复核和保管方。启动器、验证器和信任锚点的 SHA-256 通过同一会话直接交付，并另存于项目与 ZIP 之外。接收方的独立复核结果尚待其核对。正式运行来源的审批与登记另行执行。

## P1-01 权威世界核心

9 项 P1-01 专项测试、154 项 P0 回归及四项契约检查通过。2 人与 20 人烟测使用同一固定种子在三个地点推进到 60 模拟秒，资源守恒，两份结果分别通过重复输出比对。[实现说明](../P1_01_WORLD_RUNTIME.md) · [运行清单](p1_01_verification/manifest.json) · [2 人输出](p1_01_verification/smoke_2.json) · [20 人输出](p1_01_verification/smoke_20.json)

- **P1-01 加强版**完成 A01–A08 及 B01–B08。本次通过 24 项 P1 测试、154 项 P0 回归和四项契约检查。20 人用例的全部人物均完成一次活动并参与资源交互。[独立运行清单](p1_01_hardening_verification/manifest.json) · [20 人实际日志](p1_01_hardening_verification/smoke_20.json)

- **P1-01 第二轮**完成 R01–R06。原 24 项和新增 12 项 P1 测试、154 项 P0 回归、四项契约检查全部通过。资源竞争及两组实际活动输出已另行复验。[运行清单](p1_01_round2_verification/manifest.json) · [R01–R05 专项输出](p1_01_round2_verification/round2_unittest.txt) · [20 人日志](p1_01_round2_verification/smoke_20.json)

## P1-02 事务运行时

交易、借炉、委托和合作均已通过完整回放。13 项 P1-02 专项测试包含在 49 项 P1 回归中，154 项 P0 回归和四项冻结契约检查全部通过。[实现与验收](../P1_02_TRANSACTIONS.md) · [运行清单](p1_02_verification/manifest.json) · [四类事务回放及个人观察](p1_02_verification/transaction_replay.json)

- **P1-02 R01–R06**。补偿预留、支付、拒绝、撤回和到期释放通过验收。合作按工作时长和双方贡献记录验收。[报告](p1_02_hardening_verification/report.md) · [运行清单](p1_02_hardening_verification/manifest.json)

- **P1-02 第三轮**。R07、R08、R09、R11 已通过，R10 等待产品确认。97 项 P1 和 154 项 P0 测试全部通过。[验收报告](p1_02_round3_verification/report.md) · [运行清单](p1_02_round3_verification/manifest.json)

- **P1-02 R10**。补偿金额至少为 1 枚灵石，已支付状态绑定真实转账。4 项新增测试及全量回归通过。[验收报告](p1_02_r10_verification/report.md) · [P0 v9 契约复验](p0_05_v9_verification/manifest.json)

### P1-02 阶段结论

**开发完成、验收通过、合作功能保留实验边界。** 最终验收覆盖 101 项 P1 测试、154 项 P0 测试和四项契约检查。合作按预约工作时长及双方贡献记录履约，真实世界目标完成判定与 `lead_share` 实际分配仍在实验范围之外。[最终验收与原始回放](p1_02_r10_verification/report.md)

## P1-03 个体心智

按 [v1.2 开发计划](plans/NPC_PERSONALITY_VALUE_TRAINING_PLAN_V1_2.md) 启动开发。[实现范围及验收](../P1_03_MIND.md)

- **P1-03 R01～R05**。目标引用、道义例外、完整心智档案、精确反馈及全量回归通过验收。复验保留 `npc-mind/3`、特征清单和 P1-01、P1-02 兼容性证据。[最终报告](p1_03_final_verification/report.md) · [运行清单](p1_03_final_verification/manifest.json)

- **P1-03 R06～R08**。自主目标对象可见性和个人资源别名修复已验收。双世界复验覆盖隐藏资源、秘密销毁及隐藏事务编号。保留 R01～R05 验收记录。[第二轮最终报告](p1_03_round2_verification/report.md) · [运行清单](p1_03_round2_verification/manifest.json)

- **P1-03 R09～R11 收尾**。跨阶段组织上下文设计、资源转移别名补充回归与阶段归档已完成。P1-03 验收关闭，组织上下文运行实现列入 P1-04。[跨阶段设计](../P1_04_MIND.md) · [收尾报告](p1_03_closeout_verification/report.md) · [运行清单](p1_03_closeout_verification/manifest.json)

- **P1-03 R12**。初始资源清单与权威正向入账分别定义初始和运行期的个人别名顺序。批量转移双世界复验覆盖隐藏编号反转、不同地点和数量、转出再取得、命令重放及事务结算。[R12 最终报告](p1_03_r12_verification/report.md) · [运行清单](p1_03_r12_verification/manifest.json)

## P1-04 自主行为工作包

个人观察驱动的候选生成和权威提交已接通。专项覆盖两名 NPC 自主完成交易、四类事务结算、个人库存和预约边界、拒绝后改选及双世界信息隔离。[P1-04 实现及阶段边界](../P1_04_MIND.md) · [运行报告](p1_04_autonomy_verification/report.md)

- **P1-04 R01～R04**。补齐出借人炉具预约校验、个人研习可见性与最小组织权威、披露及历史审计。独立记录本轮全量回归和 20 人无渲染运行，保留首批自主工作包记录。[最终验收](p1_04_final_verification/report.md) · [运行清单](p1_04_final_verification/manifest.json)

- **P1-04 R05**。研习候选区分位置主张的置信度、状态、来源和独立确认。冲突说法保留风险，真实地点和访问权限由权威执行复核。保留 R01～R04 记录。[R05 验收报告](p1_04_r05_verification/report.md) · [运行清单](p1_04_r05_verification/manifest.json)

- **P1-04 已验收关闭**。正式验收版本为 `npc_v6_5（20261206-054539）`，验收源码 SHA-256 为 `614556b3cceba93bab6f3fc12b265a1c32757e136c7e4b1c3ebb265c2fc62ec2`。R01～R04 和 R05 分别保留独立的 Windows 日志和源码包。[正式关闭记录](p1_04_closeout/README.md)

## P1-05 效用评分

设计交接已准备，范围包括 V/D/P/R/C、道义 B、惯性 H、重复及切换惩罚 F、规则先验、可追溯日志、纯规则基准 A 及手算黄金样本。[P1-05 设计与交接](../P1_05_UTILITY.md)

- **P1-05 纯规则工作包**。接入八项效用分解、规则先验、基准 A、惯性及惩罚下的运行选择和个人评分日志。手算样本、真实评分交易和信息隔离纳入验收。[实现及配置](../P1_05_UTILITY.md) · [运行报告](p1_05_utility_verification/report.md)

- **P1-05 R01～R04**。区分未知与不适用的评分输入，登记版本化规则先验及全部回退，接入个人调查的候选、评分、权威证据与失败记录。保留首批验收。[最终验收](p1_05_final_verification/report.md) · [运行清单](p1_05_final_verification/manifest.json)

- **P1-05 R05～R06**。正式验收严重伤害概率的可信度、来源聚合、未知储备和可重算日志。P1-05 纯规则阶段验收关闭。保留原验收轮次及其原始日志。[正式验收报告](p1_05_r05_verification/report.md) · [运行清单及源码哈希](p1_05_r05_verification/manifest.json)

- **P1-05 R07**。补充主观风险储备、预期损失比例、最大值聚合及 K 的手算说明。[风险参数说明](../P1_05_UTILITY.md#r07-风险储备与损失比例)

- **P1-05 R08 正式发布**。按 R07 后的现行配置重新运行完整验收并重建源码包、评分证据和发布清单。R01～R06 验收归档保留原版。[最终发布报告](p1_05_r08_verification/report.md) · [正式发布清单](p1_05_r08_verification/manifest.json)

## P1-06 存档与跨进程恢复

P1-06 初轮实现按 V1.2 接通存档、加载、调度接续及可复现决策。另存首轮验证证据，保留 P1-05 发布归档。[接口与格式](../P1_06_SAVEGAME.md) · [初轮验收](p1_06_savegame_verification/report.md) · [运行清单](p1_06_savegame_verification/manifest.json)

- **P1-06 R01 正式发布**。版本为 npc_v6_5 / P1-06-R01，基线标识为 `20261206-123327`。持久性增强覆盖 POSIX 父目录同步、平台降级、原存档保护和替换后恢复。Windows 全量回归、跨进程回放和源码指纹记录见正式归档，首轮验收仍保留。[R01 最终回归](p1_06_r01_verification/report.md) · [正式发布清单及源码指纹](p1_06_r01_verification/manifest.json)

## P1-07 固定情境与无渲染烟测

首轮接通 2、3、5 人固定情境和 20 人混合活动烟测，并重放在途事务与冻结 F29 命令。G0 保持开放，剩余冻结案例及未满足断言按项登记。[实现和运行方式](../P1_07_SMOKE.md) · [首轮 G0 报告](p1_07_initial_verification/report.md) · [运行清单](p1_07_initial_verification/manifest.json)
