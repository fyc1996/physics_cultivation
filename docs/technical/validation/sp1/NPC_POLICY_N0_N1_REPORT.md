# N0测量与N1首个历史流程实施记录

日期：2026-11-02。性质：【工程实现与实测】，不增加原著设定或游戏内容。对应[主计划v1.2](../../../development/plans/training/2026-11-01-npc-policy-training-master.md)与[SP1附件§9](../../../development/plans/training/2026-11-01-npc-policy-training.md#9-2026-11-02后续实施队列当前采用)。

本轮完成N0测量/判定基础，并做通N1第一条跨段交易、合作取消和换进程恢复流程。**N1整体仍在实施，年度容量尚未通过。**没有追加训练，sp1-v2权重与508维编码不变，也没有使用49001—49003未见池。

## 1. 已经改变的行为

- 新审计报告分别记录因果/信息完整性、实际模型覆盖、行为、容量、玩家体验；旧stage_pass保留原工程含义。行动被接受、结果成立、目标进展分开，后两项未做新行为核验时为null，不冒称成功。
- 历史决策与本次新计算分开；新执行按恢复断点后的命令轨迹计数，沿用旧计划的实际执行也计入，不能按新决策编号替代。未验证来源不能取得覆盖pass。
- core/collect/restore/audit有独立计时边界；采集增加教师标注、存档生成/写入、读回、前缀复制、输出等计时，保留原K/候选/执行/模型调用分项。原生补Core提交/推进内备份/校验、共享备份/校验与导出计时，不进入K、World或存档。
- 内存记录显式根进程及观测到的后代；采样RSS与进程生涯峰分开，旧无范围标记的数据不能当成完整进程树测量。容量须同时有采集和本次审计的进程树RSS与时间证据；缺测不判pass。全适配器GPU计数不当成本进程显存。
- Core副本共享不可变World；修改先建立新状态、验证，再提交。共享交易备份不再深复制完整成长史；Core自身提交的历史复制/全量验证仍待后续处理。
- 共享事件分不可变页与热后缀，命令回执可显式封存；封存后仍能查询旧投入、检查幂等和退还钱款。全量调试/SHARED 3存档保持原语义，旧事件、报价和命令编号未重排。
- 新HistoryStore提供类型化稳定键、不可变摘要段、原子head和可重建索引；缺/坏记录是unavailable，不能当作没有。非空档案缺head拒绝继续，不能新建同名世界抹掉责任。

接口与字段见[执行契约§7](../../prototype/NPC_POLICY_INTERFACE.md#7-n0测量及n1历史纵向实现2026-11-02)。

## 2. 用真实旧世界定位开销

输入分别为同一500人世界的初始、30日与31日安全断点。每组做16次相同状态查询及16次cultivate请求；所有初始World摘要与逐条回执在N0/N1构建间一致。31日是已保存的真实前史，不是年度通过或伪造年龄/库存。

| 前史事件数 | N0共享备份毫秒／16次 | N1共享备份毫秒／16次 | 结论 |
|---:|---:|---:|---|
| 0 | 1.380 | 0.060 | 初始开销很小 |
| 96439 | 96.954 | 18.514 | 不再复制整个成长World，仍有当前状态/报价等成本 |
| 99651 | 86.140 | 21.158 | 同类大前史仍可复用不可变成长状态 |

上述是局部诊断，后台负载未隔离，不相除宣传整机提速倍数。N0月末16次状态导出约2408ms，Core自身备份约81ms、校验约187ms；N1月末Core自身备份仍约67ms，说明剩余热点没有凭共享备份优化消失。嵌套计时不能相加当总耗时，也不是网络推理基准。

测量配置见[登记配置](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/configs/n0_measurement_v1.json)。证据：[既有证据基线](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/n0-existing-baseline.json)、[N0固定工作量](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/n0-history-probe.json)、[N1相同工作量](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/n1-history-probe-final.json)。这些微诊断不运行500人自主策略循环；旧500人日/月/触限结论仍见[修复报告](NPC_POLICY_REPAIR_REPORT.md)。

## 3. 跨段完整流程

采用8人真实原生世界，驱动来源明确为RULE_TEST_DRIVER：0号提出售卖→1号接受并实际转移货款→4号托管加工材料/钱款→0号同意加工→封存→新OS进程恢复→取消加工。取消返还原付款，已投入材料仍消耗，未生成成品；再次提交旧买入ID不会扣款或改变World。

这个流程复用既有资源、交易和取消规则，用于验证存储；没有新增剧情，也不作为NPC自主或模型决策证明。独立旧原生执行器执行相同命令后，完整原生存档逐字一致。

持久示例见[验证记录](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/n1-vertical-verification.json)与[不可变档案入口](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/n1-vertical-world/head.json)。包含6代、6个已发布段，保留双方命令、回执、投入事件和完整小档快照；当前修订的恢复复核另记于[复核记录](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/n1-vertical-review-reopen.json)。

## 4. 验证与采用范围

策略包123项、共享回归33项通过。测试按先失败再实现执行，最终结果以[策略测试日志](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/n0-n1-policy-final.log)、[共享回归日志](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/n0-n1-shared-final.log)及[本轮核验清单](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/n0-n1-final-verification.json)为准。Core完整构建包含8项内容、11项Core、8项存档检查；原生故障注入2800个位置中415次分配失败、2385次成功，失败保持World、封存数量及旧幂等回执不变。

覆盖还包括：缺/坏段、缺head、非法字段、失败事务不发布、写盘失败回滚、跨段在途来源、取消退款、300条混合命令全量差分、真实换进程、模拟采样值为12GiB的审计进程树不因单个进程不足8GiB误判、旧计划接续执行计数，以及memory模式不复用上次streaming的RSS证据。

独立只读审阅的两项Important问题已进入一次修复回归：缺head误建世界、审计内存范围；接续计数按其对真实性的影响升级处理。Minor遗留：部分恶意/畸形清单会以普通JSON/类型异常拒绝，而非统一HistoryUnavailable；未因此创建世界或将坏记录当缺失，统一错误边界归N2补齐。

默认`build/shared_world.dll`与旧实验保留；新原生实现位于`build_n0`/`build_n1`隔离构建。新python测量/审计入口已接入；JournaledWorld只是有明确边界的N1验证适配，**未替换500人运行入口**。没有重新采集500人盲测，没有新GPU训练或年度测试。

## 5. 接下来继续做什么

N1剩余主线是Core内部封闭历史与验证成本、个人必要历史及当前状态/增量导出；当前仍导出完整World，HistoryMap再次封存时会重建冷索引。JournaledWorld为小范围逐步落盘例保留SHARED 3全量快照，不用它跑500人正式采样。

10万事件与32MiB单体限制保留。完成有界原生/个人热状态和类型化冷引用后，N2才接新版分段快照、完整策略证据父链/审计与实际大档恢复；再进入N3调度、N4—N5行为数据与GPU纠错、N6新500人联合复验。不得仅删除上限或拿本轮微基准替代年度容量。
