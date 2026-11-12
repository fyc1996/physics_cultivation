# v6.0 自主交涉、共同活动与长期后果

## 目标与后果

个人目标记录实际缺口、可用路线、依据、承诺和目标谓词。察药抄本研习完成后计入真实学会的传承。实际到访才推进探索，回到已知地点保留原有进展。路线评分可以看到具体可行的对象和条件。个人事务跟踪提议、协议、工作、责任和调停各阶段，包括付款后仍有的余额。经授权收到案件的调停人会得到复评信号。

个人记忆按对象和话题接收已核验信息、履约及失败证据。不同时间的说法和快照仍带原始时点。定向披露以语义来源和实际收件人限制无变化的重复，保留真实的新情况。跨人消息使用当事人亲历的有限采集结果作依据。

v6.0 沿用 511 系列的冻结决策路径，以 v5.5 R1 为直接基础，继承 v5.9 混合候选中形状一致的评分参数。宽度为 96 的残差网络按本人认识评估目标、计划控制、路线、对象与条款。它接收有角色、期限和后果的事务记录。权威世界在命令收到后核对行动条件并结算。个体人格、记忆和计划随人物保存。

## 世界规则与受控验收

| 功能 | 世界结果 |
|---|---|
| 同行与共同调查 | 双方独立同意有效版本，各自实际旅行、会合和完成有限采集。暂停、改约、退出或超期有状态及回执，退出后保留已经取得的材料和贡献。 |
| 补偿和会馆调停 | 审查、实际支付及剩余债务分别记账，当事人和授权调停人的认识各自保存。 |
| 闭关及对外责任 | 原生修炼或控火过程继续按统一世界时间推进。其他人可行动，已知的义务可在闭关期间到期。 |
| 任职、交接与地方权限 | 会馆职务有实际候选、授权、接任和记录。允许按期限分配查阅权限，旧权限会随任期变化。异地或未经授权的行动由权威检查。 |
| 继承和档案 | 遗嘱关联实际资产和继承人。到寿或死亡时才结算，受益人无法取得此前已转移的资产。接任与阅档分别记录。 |
| 有同意的回合切磋 | 双方确认，逐回合选择，动作先对彼此保密，按模拟时间揭示和结算。可主动退出，结束后释放人物占用。 |

同行暂停需要经过 120 模拟秒才可以提出恢复。世界按同一条件生成可选行动并校验命令。人物可以自行退出，或在暂停期间处理其他事。恢复窗口进入本人复查安排。回归覆盖另一方无法代为恢复、期限之前无法恢复、期限到达后仍由当事人选择，以及退出时保留已经完成的采集。

同一对象明确拒绝教学或结束当前同行后，NPC 对同一事项保留 900 模拟秒的复查窗口。本人收到相关技能消息或得知对方新的实地见闻，可以提前重新考虑。其他人物、目标和行动继续参加评分。这段记忆只用于 NPC 自己的判断，玩家仍可从合法行动中自行选择。

完整的宗门财政、强制冲突、地区接管和跨代组织演变仍待实现。当前世界可检验地方权限、实际继承、闭关和自愿切磋。

## 采集和指标

三份数据按独立开局种子划分。教学记录从同意到实际开工和传承变化，调停记录从授权、核验到实际补偿和后续提议，同行记录从双方同意、行程及采集到两份贡献或解约。每对分支使用同一已知条件，并以两方各自收到的结果为依据。受控分支保留实际命令与干预标记。额外采集无玩家、无指派目标的自然运行轨迹。

最终数据覆盖 36 个独立开局，训练、开发、留出分别包含 9 对受控比较和 183、302、184 条未经干预的决策。两份权重均在 CPU 训练，冻结继承参数保持逐值一致。更新幅度较大的候选完成 24 次更新，留出损失 0.6706 降至 0.5896。小步候选完成 18 次更新，留出损失降至 0.6651。两份候选的留出成对排序都为 9/9，继承初始化也为 9/9。最终按自主交互结果选择小步候选用于试玩。[采集报告](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-training-data-r3-final/report.json) · [24 次更新](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/npc-v60-follow-through-20261124-r3/report.json) · [18 次更新](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/npc-v60-follow-through-20261124-low-lr/report.json) · [试玩权重清单](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/npc-v60-follow-through-20261124-low-lr/manifest.json)。

开放世界对照使用三个相同种子和两个模拟小时。目标推进指人物自己选择的目标出现可核对进展。受邀、接受、开始工作、支付部分款项和最终履约分别记账。运行截止时尚待处理的事项保留在报告中。规模场次独立记录墙钟耗时和实际观察窗口。

## 无玩家开放世界

下表的初始条件一致，每场 8 人，无共享剧情指令。种子分别是 68230、68231 和 68232。

| 世界 | v5.9 实际推进人数 | v6.0 继承初始化推进人数 | v6.0 继承初始化实际结果 |
|---|---:|---:|---|
| 坊市 | 6/8 | 8/8 | 完成研习、探索与成长，未出现高级事务结算 |
| 药谷 | 6/8 | 8/8 | 完成研习、探索与成长，未出现高级事务结算 |
| 工坊 | 5/8 | 8/8 | 2 次同行完成，18 条见闻答复满足证据校验 |

工坊的两份同行约定分别要求双方到场、完成有限采集并各提交一份成果。三场都没有再出现 `duplicate_society_proposal` 拒绝，v5.9 同种子分别为 120、117 和 126 次。拒绝下降和目标进展人数分别计算。各场 [坊市](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-warm-r3-market/report.json)、[药谷](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-warm-r3-herb_valley/report.json)、[工坊](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-warm-r3-workshops/report.json)。

两份训练后权重在三个同种子场次都跑满 7,200 模拟秒，也都保持每场 8 人推进目标。

| 权重 | 坊市完成同行 / 有依据答复 | 药谷完成同行 / 有依据答复 | 工坊完成同行 / 有依据答复 |
|---|---:|---:|---:|
| v6.0 继承初始化 | 0 / 0 | 0 / 0 | 2 / 18 |
| 24 次更新 | 0 / 0 | 0 / 5 | 0 / 0 |
| 18 次小步更新 | 1 / 15 | 1 / 10 | 3 / 18 |

小步权重也出现限额、忙碌或已有购买请求导致的拒绝。完整同行在这里指两份采集成果都送入同一协议并结算。小步候选 [坊市](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-market/report.json) · [药谷](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-herb_valley/report.json) · [工坊](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-workshops/report.json)。

小步候选在另外三个种子 69790、69791、69792 各跑满两个模拟小时，23/24 人推进自选目标，继承初始化为 24/24。独立坊市出现 1 次完成同行和 15 次有据答复，继承初始化在同场完成 2 次同行和 21 次有据答复。两者在独立药谷和工坊均未出现这两项完成。试玩选用小步候选体现前三场新增的自主同行结果，其跨开局收益仍有波动。自然场次中，双方可以自主发起、拒绝或退出，教学、调停和切磋尚缺稳定的自主完成证据。[独立坊市](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-independent-market/report.json) · [坊市继承初始化对照](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-warm-r3-independent-market/report.json) · [独立药谷](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-independent-herb_valley/report.json) · [独立工坊](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-independent-workshops/report.json)。

三组个人消息反事实中，旁人的私下变化均未改变被观察者的输入及选择。消息实际送达后的 3 组本人观察和评分发生变化，最终选择均未变化。单独调整人格和价值观的 42 组对照中，有 4 组最终行动变化，涉及归属、求道和自主倾向。[反事实记录](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-private-contrast.json)。

单独的 12 人工坊场次跑满六个模拟小时。12 人都推进了个人目标，有 2 次完整同行、30 次有据答复、3 次实际会馆接任、16 次档案查阅和 1 次闭关。80 次切磋邀请都收到拒绝。该世界持续运行时会出现职责和查阅行为，切磋接受与回合结算在此场仍无自主样本。[12 人长时轨迹统计](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-small-six-hours/report.json)。

## 500 人持续观察

使用小步权重、坊市种子 98000、无玩家开局。目标为六个模拟小时，每 1,000 次决策写入可接续存档。第 1,000 次和第 6,000 次决策各取一份存档。每份均由两个独立进程各继续 8 次决策，去计时的决策轨迹摘要和最终运行状态摘要逐对相同。[早期接续 A](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-500-long/resume-proof-a.json) · [早期接续 B](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-500-long/resume-proof-b.json) · [较晚存档](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-500-long/resume-late-input.json.gz) · [较晚接续 A](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-500-long/resume-late-a.json) · [较晚接续 B](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-500-long/resume-late-b.json)。

首段约 30 分钟墙钟，推进 1,140 模拟秒，覆盖 500 人和 7,794 次决策。480 人推进自选目标，世界记录了 1,197 宗旅行或采集等社会工作、1 宗修炼工作完成和 3 次实际组织贡献。1,878 次切磋邀请涉及 1,878 个不同的发起人和收件人组合，其中 1,838 次被拒绝，40 次尚待回复。另有 53 个未结见闻询问。这段未出现完整同行或切磋结算，仍缺六小时的观察证据。[首段统计](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-500-long/report.json) · [首段终档](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-500-long/final.json.gz)。

从首段终档继续运行，约 3 分钟墙钟内又有 507 次决策，只推进 4 模拟秒，仍在处理密集的见闻和切磋邀请。两段共覆盖 8,301 次决策、19 分 4 秒模拟时间和 480 名实际推进个人目标的 NPC。截止时 42 项切磋邀请和 64 项见闻询问尚未结案。两段模拟时点相接，使用同一权重和运行时身份，第二段终档含全部 500 人。[续跑统计](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-500-long-segment-2/report.json) · [最新终档](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-500-long-segment-2/final.json.gz)。

从第 4,000 次决策的独立副本测量后续 40 次决策，耗时约 10.28 墙钟秒。其中命令提交约占 6.97 秒，包含全量校验 2.80 秒及事务备份 1.69 秒。人物分步评分与候选处理所在的决策阶段共占约 1.85 秒。采样时有 21 次切磋邀请和 17 次拒绝，在这个边界只有 2 模拟秒经过。该样本与持续观察同时运行。[独立存档采样](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-low-lr-500-long/checkpoint-sample-profile.json)。

## 本地试玩

在 [2D 原型](http://127.0.0.1:6774) 选择 NPC，展开「在途事项、工作与地方变化」，用时间线查看人物本人看到的提议、工作和结果。也可从玩家菜单提交当时可用的行动，把世界推进到其他 NPC 回应。

本地重启命令从项目根目录执行。使用本次训练权重以及与其绑定的 v5.5 R1 和 v5.9 父权重。省略玩家控制需要加 `--spectate`。

```powershell
& D:/anaconda3/envs/therock312/python.exe -B -m prototype.shared_world.observer.play_v60 `
    --model prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json `
    --weights prototype/npc_policy/checkpoints/npc-v60-follow-through-20261124-low-lr/manifest.json `
    --port 6774 --count 8 --seed 68230
```

Edge 验收中，玩家的询问获得世界收据，7 名 NPC 自主作出 24 次决策，12 条决策记录出现目标进展。actor.4 邀请 actor.5 切磋，actor.5 自行拒绝。关系图显示实际双方，时间线显示选择。下载后推进世界，再读入相同存档，恢复的运行状态和历史逐项相等。[浏览器验收](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-browser/report.json) · [桌面截图](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v60-browser/observer.png)。

Python 回归 275 项，274 项通过，1 项 DirectML 测试跳过。前端快速回归 27 项，26 项通过，1 项需要现成 Edge CDP 会话的测试跳过。本次独立启动 Edge 的端到端验收通过。
