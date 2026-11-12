# v6.2 个人日程与交互方案

## 决策与世界执行

每次最多对照 3 个个人目标与 12 个方案，方案列出最多 3 个当前可预见步骤。评分使用 v6.1 的本地编码器，同时预测对方回应、实际完成、耗时和代价。各 NPC 的认识、经历、目标和未了工作分别保存。世界接收所选方案的第一条命令并结算，随后人物按实收事件复评。

同行计划用会合与采集期限检查本人预期可用时间。付费教学区分报价到期和课程完成。新提议会考虑本人已经同意的同行和课程。先中止原工作再履约属于独立方案，只有中止命令实际成功才释放占用。

证据争议沿用声明、披露、核验、归还及调停命令。过去的回应和实际履约分别进入个体记忆。只有收到证据的当事人能据此更新判断，证据不一致保留原时点与来源。

## 回归

使用原生世界命令复现了剩余近 30 天的修行尝试和短期同行邀请。方案比较记录直接同意的时间冲突，当前工作可继续。验证还覆盖已承诺活动的重复占用、报价与完工时间区别、真实教学改价、隐私对照以及存档接续。

人物、采集、运行时和旧版兼容相关的 62 项回归通过。冻结权重的 42 组人格对照中有 1 组改变了行动。药谷一名 NPC 的猜疑程度不同，向同一对象分别表达感谢或赔礼。其他组的最终行动相同。[人格对照](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/personality-selected.json)

## 经历采集与训练

按根世界隔离训练、开发和留出。各分区收集 36、18、18 对原生受控分支，以及各 9 个无玩家的自然开局。训练、开发、留出分别保存 648、612、612 条记录。没有观察到的标签保留未知。训练前核对采集器、执行来源、分区和文件摘要。[本次采集](../../../../logs/experience-v62-full-r2-76200/report.json)

两份候选继承同一份 v6.1 试玩权重并训练新评分头。开发集初始损失为 0.3518，48 次更新后为 0.3279，144 次后为 0.2378。训练完成后按原生执行和目标推进比较候选。[48 次更新](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/npc-v62-calendar-48/report.json) · [144 次更新](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/npc-v62-calendar-144/report.json)

三组开发开局按两候选共有的模拟窗口比较，两组均有 24 人次取得进展，均完成 4 次同行。48 次候选在坊市的长窗口遇到 OpenBLAS 分配失败，此场按双方可验证的前 1,500 模拟秒比较。我用开发集的预测损失打破平局，选择 144 次更新权重。冻结后首次读取留出结果，损失从 0.3519 降到 0.2445。[同窗口选模](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/selection.json) · [冻结后留出](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/holdout-selected.json)

## 开放世界开发对照

使用 v6.1 父权重和 v6.2 训练候选，逐开局取共同模拟时长。

| 开局 | 模拟秒 | v6.1 已知时间冲突 / 可核对的同行交涉 | v6.2 已知时间冲突 / 可核对的同行交涉 | v6.1 / v6.2 完成同行 |
| --- | ---: | ---: | ---: | ---: |
| 坊市 68230 | 3,428 | 0 / 0 | 0 / 212 | 0 / 2 |
| 药谷 68231 | 3,844 | 110 / 246 | 0 / 175 | 2 / 2 |
| 工坊 68232 | 4,450 | 0 / 0 | 0 / 170 | 0 / 2 |

两版均有 24 人次推进目标。冲突计数依据原始手头工作预计结束时间与该版协议期限，覆盖已提交并收到成功回执的提议、同意及改约。付费教学和核验后的后续变化未在这些开发对照窗口出现。[原始对照计数](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/dev-parent-comparison.json)

## 九个独立开局

坊市、药谷和工坊各有三个开局，每局八人，无玩家或指定互动任务。三版用同一初态，逐局取三者共有的模拟窗口。12 小时目标在 v6.1 的九局均达到，v6.2 两组各达到五局，另四局触及墙钟预算。

| 运行模型 | 推进目标的人次 | 已知时间冲突 / 可核对同行交涉 | 完成同行 / 出现的开局数 | 付费学成 | 核验 / 有后续回应或行动 |
| --- | ---: | ---: | ---: | ---: | ---: |
| v6.1 试玩权重 | 72 | 14 / 14 | 0 / 0 | 0 | 10 / 0 |
| v6.2 继承初始化 | 72 | 0 / 858 | 8 / 4 | 0 | 38 / 0 |
| v6.2 训练 144 次 | 72 | 0 / 864 | 9 / 5 | 0 | 22 / 0 |

v6.1 的 14 次可核对同行交涉集中在坊市 197057。两份 v6.2 在这局均未作出同行承诺。已知冲突下降、目标推进和多开局同行结算通过当前窗口检查。付费教学与核验后的回应仍缺，四局的完整 12 小时自然观察也缺结果。v6.2 作为实验版提供，500 人六小时自然功能验收尚未进入。[九局门槛结果](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/campaign-gate.json) · [同窗口逐局结果](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/campaign-summary.json)

## 补充诊断

在三组新开局安排真实前史，进入运行后由 NPC 自主行动。两组教学前史只让潜在师生获得对方的技艺消息；证据前史保留实际收到的资金声明及独立快照。用原生命令按时间顺序重放全部回执并校验世界。

- 坊市有 7 次同意教学和 4 次取消。人物反复提出 0 或 32 的课费，57 次被世界拒绝，只涉及 4 种不同的请求条款。受拒时的方案比较中，同意和拒绝各出现了 33 次。工坊有 9 次同意和 4 次取消。两地均未观察到付费学成。[坊市](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/diagnostic-prior-teaching-market-197101/reconstructed-report.json) · [工坊](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/diagnostic-prior-teaching-workshops-197102/reconstructed-report.json)
- 药谷完成 1 次自主核验，观察窗口内未出现可关联的后续回应或行动。受控采集验证了实际查证和借还，开放场的后续行为仍需证据。[药谷](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/diagnostic-prior-evidence-herb_valley-197103/reconstructed-report.json)

## 500 人工程检查

继承初始化运行 512 次决策，覆盖 500 名 NPC，推进 300 模拟秒。两个新进程从同一保存点接续，轨迹和最终状态摘要相等。此场记录载入与接续。[原始运行](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/final-warm-500-replay/report.json) · [复演 A](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/final-warm-500-replay/resume-a.json) · [复演 B](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/final-warm-500-replay/resume-b.json)

## 2D 实测

观察入口载入 144 次更新的权重。Edge 实测中，actor.1 自主向 actor.6 询问技艺，actor.6 用实际世界命令拒绝。页面展示方案可行性、预计时间、证据和所选行动。保存点有 4 项在途工作，继续推进再上传原存档后，完整运行状态逐项相等。[本机观察](http://127.0.0.1:6785) · [Edge 观察验收](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/browser-trained-spectator/report.json) · [屏幕记录](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/browser-trained-spectator/observer.png)

玩家入口的真实询问获得世界回执。用同一存档密钥在新进程载入 Edge 下载的存档，完整快照的校验值相等。初次玩家浏览器运行遇到进程内 BLAS 分配失败，单进程限制计算线程后通过复验。[本机试玩](http://127.0.0.1:6786) · [Edge 玩家验收](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/browser-trained-player-retry/report.json) · [换进程读档](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v62-independent/browser-trained-player-retry/cross-process.json)

从项目根目录可重启观察服务。玩家服务使用端口 6786 和种子 68231，移除 `--spectate` 并沿用 `--save-key logs/v62-trained-player.savekey` 可继续加载本轮玩家存档。

```powershell
& D:/anaconda3/envs/therock312/python.exe -B -m prototype.shared_world.observer.play_v62 `
    --model prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json `
    --weights prototype/npc_policy/checkpoints/npc-v62-calendar-144/manifest.json `
    --port 6785 --count 8 --seed 197057 --variant herb_valley --spectate
```
