# v6.1 个人取舍、通用同行与地方后果

本轮执行用户确认的四点改进。运行时使用 v6.0 小步权重作直接父模型，继续以 v5.5 R1 及其 511 系列来源作冻结基础。新增代码保存在 v61 文件中。

## 个人判断和记忆

同行和切磋的同意、完成、拒绝、取消及过期按本人实际观察写入分对象、分领域的记忆。相关历史参与下一次回应意愿估计，其他对象与领域保留各自记录。人格输入参与社交收益、协商成本、风险、时间和责任的取舍。候选保留合法的邀请、接受、拒绝和退出。

模型继续按目标、控制、路线、对象和条款分步评分。初始成本与收益估计包含人工先验，随后继承训练调整神经评分参数。报告以受控经历、开放世界和独立开局分别判断效果。

同行同意与改约采用相同的已知收益依据，再次协商计入成本。已知资源的库存允许未知，评分保留不确定性。个人估计和实际结果分别写入轨迹。

同意后有充分时间继续、且没有占用冲突时，暂停或退出会计入损失机会和已投入行程的代价。权限公告送达后，缺少证书的路段进入路线前提，直接旅行由世界校验。玩家仍可在界面尝试提交旅行。

自己的拒绝不写成对方的拒绝，旅行途中不刷新已经离开的地点库存。不同期限进入不同的条款特征。世界事件游标留在存档校验中，人物输入只接收其有权知道的内容。相关回归分别覆盖行为归属、在途观察、期限特征和隐私反事实。

## 通用行动与世界规则

同行可选择真实已知的采集来源、目的地、数量和期限。初始候选提供有界参数组合，模型选择具体组合。改约产生新版本，双方同意对应版本后，各自完成原生旅行、会合和有限采集，交付真实贡献。旧式混合采集请求和 v6.0 世界事件仍可重建。新闻传播保留源头和个人获知范围。

地方规则由已任职且具备贡献的人物宣布。实际组织药材供给形成有限通行担保额度，证书占用真实托管药材并按时间到期。已获准的在途旅行继续执行。人物回到公告地点或实际查阅档案后才获得相应消息。闭关与其他工作继续使用统一世界时间。该实现覆盖地方供给、授权、通行和档案，完整的宗门财政、军事接管和跨代组织演变仍需后续机制。

## 数据与训练

教学、补偿调停、同行和切磋使用真实命令采集有结果的分支，保留干预标记。分支选择的原始网络评分和重算一致性会校验。自然经历来自无玩家、无指派互动目标的开局。训练、开发和留出按开局种子隔离。

训练器核对采集时的运行源码、标签源码、采集器身份、数据文件哈希和分组标记。来源过期的数据已经在实际检查中被拒绝。

切磋课程中，共同行动的实际完成产生有界互惠价值，耗时与其他结果另行记录。这项价值定义属于本轮的监督设计。

第一轮数据包含 45 个独立开局。每个分区有 12 对成熟分支，教学、调停、同行和切磋各 3 对。训练、开发和留出另含 267、263、222 条自然决策。采集失败和受控结果截断均为 0。[第一轮采集报告](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-data-release-20261128/report.json)。

小步候选执行 24 次更新。较充分训练的候选执行 96 次更新，留出集损失从 0.5640 降到 0.2338，成对排序从 9/12 到 12/12。两份候选的冻结继承参数都逐值保持一致。实际神经权重通过重新加载和来源绑定检查。[24 次更新](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/npc-v61-small-release-20261128/report.json) · [96 次更新](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/npc-v61-outcomes-release-20261128/report.json)。

当前源码下重新采集 63 个独立开局。各分区 18 对受控比较增加了出发前退出及暂停后退出两类，另含 273、236、225 条自然决策。两份训练继承同一 v6.0 权重。36 次更新候选的留出损失为 0.4986，144 次更新候选为 0.2955，继承初始化为 0.5048。三者的留出排序均为 15/18，切磋比较均为 0/3。[当前数据](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-data-final-check/report.json) · [36 次更新](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/npc-v61-commitment-small/report.json) · [144 次更新](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/npc-v61-commitment-complete/report.json)。

## 验证记录

目标推进、履约、等待、失败与截止未结事项分别计数。500 人的功能观察窗口与墙钟速度分别记录。

62 项人物决策、新旧运行时、交互及采集回归通过。地方制度的 17 项回归使用实际 v6.1 世界组合执行并通过。前端快速测试 26 项通过，1 项需要现成 Edge CDP 会话的检查跳过。独立启动浏览器的验收通过。

三组受控对照均保留私下世界变化的隔离。收到实际拒绝后，对该对象的切磋接受估计从 0.50 变为约 0.33，旁人保持 0.50。在 42 组人格反事实中，36 次更新候选有 4 组最终动作变化，144 次更新候选有 1 组。实际送达地方公告后，坊市和工坊对照都从去田野改为去会馆。世界实际拒绝无证外出，签发有供给担保的证书后，同一人物可抵达田野。[小步反事实](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-small-contrast.json) · [较大更新反事实](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-final-contrast.json)。

早期 96 次更新候选在坊市的 5,169 模拟秒内完成 2 次自主切磋，在药谷 7,200 模拟秒内完成 23 份有依据的答复。三个同种子场次均未自然完成同行，仍有密集暂停和退出。192 次更新实验的留出排序达到 18/18，其自然轨迹仍出现了同行暂停与退出。这两组结果促成了对放弃约定代价和已知通行前提的修正。[坊市记录](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-release-outcomes-market/report.json) · [药谷记录](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-release-outcomes-herb_valley/report.json) · [192 次更新训练](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/npc-v61-followthrough-20261128/report.json)。

## 当前开放世界结果

以下为无人控制、无指派互动目标的实际运行。每格分别记录已完成的答复、同行和切磋，三类各自计数。

| 开局 | 模拟时间 | 推进目标的人数 | 答复 | 同行 | 切磋 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 小步，坊市 68230 | 7,200 秒 | 8/8 | 9 | 0 | 0 |
| 小步，药谷 68231 | 7,200 秒 | 8/8 | 13 | 2 | 0 |
| 小步，工坊 68232 | 7,200 秒 | 8/8 | 9 | 0 | 0 |
| 小步，坊市 69790 | 7,200 秒 | 8/8 | 12 | 0 | 2 |
| 小步，药谷 69791 | 7,200 秒 | 8/8 | 9 | 0 | 0 |
| 小步，工坊 69792 | 7,200 秒 | 8/8 | 6 | 0 | 0 |
| 小步，12 人长场 69793 | 21,600 秒 | 12/12 | 15 | 0 | 0 |

同种子 v6.0 的前三场共完成 5 次旧式同行或协作，12 人长场有 2 次。v6.1 小步药谷完成 2 次新同行，选项包含地点、来源、数量与期限，同场记录 72 次同行退出。144 次更新候选在同种子坊市完成 2 次同行，工坊三类均为 0；药谷仅推进 4,699 秒，当时有 1 件在办同行。选择小步候选供试玩，依据是其六个 8 人场次均跑满、自然出现两种双人履约，以及较多人格反事实产生动作变化。两次切磋仍只出现在一组开局，持续履约和跨开局的稳定性仍不足。[小步药谷](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-commitment-small-herb_valley/report.json) · [小步独立坊市](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-small-independent-market/report.json) · [小步六小时](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-small-six-hours/report.json) · [144 次更新药谷](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-commitment-complete-herb_valley/report.json) · [v6.0 基线](INTERACTION_V60_REPORT.md)。

## 500 人功能与观测窗口

受控场以小步候选载入 500 个 NPC，由真实世界命令建立一条供给、权限及同行的因果链。任职者采集和贡献药材后宣布通行规则，无证旅行被拒，两份证书各自签发后，两名参与者实际抵达、会合和采集。采集在途存档可逐项恢复，原世界和恢复世界分别结算后状态完全一致。双方履约完成，旁人仍看不到协议。该场的行动由验收主动提交。[受控记录](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-small-500-authority/report.json) · [在途存档](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-small-500-authority/mid.json.gz)。

开放场以无玩家、无互动目标指派的同一 500 人坊市种子启动。两份训练候选各从独立保存的中间检查点启动两个新进程，各推进 8 次决策，逐项比较去除计时后的轨迹与最终完整状态，摘要一致。[小步复演 A](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-small-500/resume-a.json) · [小步复演 B](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-small-500/resume-b.json) · [144 次更新复演 A](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-final-500/resume-a.json) · [144 次更新复演 B](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-final-500/resume-b.json)。

| 500 人坊市 98000 | 模拟时间 | 墙钟时间 | 决策 | 推进目标的人数 | 本段完成的交互事务 | 截止在办 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 继承初始化，单独预跑 | 900 秒 | 约 260 秒 | 2,636 | 480 | 0 | 3 件询问 |
| 36 次更新，首段 | 961 秒 | 约 560 秒 | 3,427 | 481 | 0 | 8 件询问 |
| 36 次更新，从首段最终存档续跑 | 119 秒 | 约 210 秒 | 841 | 2 | 0 | 22 件询问 |
| 144 次更新，首段 | 962 秒 | 约 660 秒 | 3,129 | 500 | 0 | 175 件同行、2 件询问 |

两场训练候选的 500 名 NPC 都作了自主决定。小步首段有 1,200 项日常工作结算和 1 项修行工作结算。墙钟来自本次并行运行，不能作为独立机器的性能比较。[继承初始化](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-final-warm-500/report.json) · [36 次更新首段](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-small-500/report.json) · [144 次更新首段](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-final-500/report.json)。

小步候选两段使用相同的权重和执行来源，首段结束时间与次段开始时间均为 `31104001261`。累计推进 18 个模拟分钟、4,268 次决策，481 名 NPC 至少有一次目标进展。两段都因墙钟预算结束。该开放场没有观察到自主同行或切磋结算，六小时的 500 人自然交互验证仍缺结果。次段结束存档已在新进程读回并验证可继续决策。[第二段报告](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-small-500-segment-2/report.json) · [可续跑存档](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-small-500-segment-2/final.json.gz) · [次段存档读回](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-small-500-segment-2/resume-check.json)。

发现续跑进程可能在最终压缩存档还在写入时读取文件。检查工具现先关闭临时存档，再替换最终路径，最后发布报告；使用新代码连跑两段，通过同模型、结束与起始世界时间衔接以及文件发布检查。[发布与接续复验](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-publication-check-continued/report.json)。

## 第一轮 2D 实际操作

第一轮 Edge 验收使用 96 次更新候选。页面显示本人认识、在途事项、地方消息和当时的成本收益估计。玩家菜单调用同一套世界命令。

Edge 实测中，玩家询问获得接受收据，7 名 NPC 自主作出 88 次决策，其中 28 条出现目标进展。actor.2 提出同行，actor.3 独立接受，关系图与时间线显示实际参与方。后续观察中也出现暂停和退出。下载存档后继续推进，再经页面上传恢复，运行状态与历史逐项相等，桌面和手机视口均完成检查。[浏览器记录](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-browser/report.json) · [截图](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-browser/observer.png)。

## 当前 2D 入口

小步候选的 Edge 操作覆盖真实玩家询问、NPC 独立收到并拒绝见闻询问，以及在途事项和地方处境面板。保存、继续推进并上传恢复后逐项相等。该候选的独立坊市实际完成 2 次切磋，作为当前试玩入口。[本机试玩](http://127.0.0.1:6777) · [浏览器验收](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-small-browser/report.json) · [截图](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v61-small-browser/observer.png)。

从根目录启动该入口。

```powershell
& D:/anaconda3/envs/therock312/python.exe -B -m prototype.shared_world.observer.play_v61 `
    --model prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json `
    --weights prototype/npc_policy/checkpoints/npc-v61-commitment-small/manifest.json `
    --port 6777 --count 8 --seed 68231 --variant herb_valley
```

