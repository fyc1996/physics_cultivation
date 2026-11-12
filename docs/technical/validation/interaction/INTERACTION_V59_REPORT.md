# v5.9 修仙交互、训练与开放世界验收

## 决策输入与世界规则

NPC 的候选将药材批次与对应鉴定绑定，将人物与已知技艺及消息来源绑定，将会馆身份与所在地、实际职责贡献及授权绑定。实例编号用于关联，送入评分网络的是本人可见的语义和数值。路线输入包含耗时、成本、风险和估计进展。旧完整行动仍能调用冻结继承网络。对象对换、未经鉴定、留出编号与相同个人认识的回归已覆盖。

| 已接入的机制 | 世界结算 |
|---|---|
| 有限披露与核验 | 只有证据的作者可以有限分享自己的已核验快照。听到声称和收到快照的人可以比较具体字段，结果保留来源及各自时点。 |
| 履约与补偿 | 实际还款、逾期、履行失败和补偿都沿原义务编号结算，相关当事人得到对应的私人履约记录。 |
| 会馆调停与权益保护 | 一方提出可结算的补偿，另一方独立同意调停后，符合所在地、成员身份和贡献要求的调停人才能核验。只有实际支付关联金额，才记录案款已付，剩余债务继续保留。 |

玩家菜单与 NPC 使用相同世界命令。每人的观察只展示自己有权获知的证据、职责和个案。公开界面保留模拟交互记录，开发视图提供个人输入、分步选项、接受回执和实际结果。空等且候选只有等待时，原本短于 900 模拟秒的定时复查延后至该间隔。已知期限、工作完成或真正送达的消息仍可提前唤醒。

## 训练资料与模型

90 个独立种子和世界分为训练、开发、留出三组。每组 30 个同一初态的分支比较，27 对产生可用偏好。覆盖等待与继续做事、鉴定与直接执行、守约与退出、以及核验财务证据与凭说法行事。首次决定使用模型的实际可选项，受控分支由真实命令结算，两方观察与结果引用均有保留。180 条捕获轨迹通过去墙钟计时的精确复算。三组各有 3 对在资金充足且实际完成偿还时结果相同。

GPU 在 AMD HIP 分配显存时退出，使用 CPU 完成 8 轮、64 次权重更新。从开发集损失选择第 8 轮，冻结继承参数逐值一致。留出偏好排列从 21/27 到 24/27，损失从 0.3351 到 0.1706。社会核验子组从 0/3 到 3/3，药材核验子组维持 3/6。训练结果表示这些受控取舍的排序变化。

[采集报告](../../../../logs/v59-stage5-final/report.json) · [训练报告](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/npc-v59-experience-20261123/report.json) · [候选权重清单](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/npc-v59-experience-20261123/manifest.json)

第一版训练在 3 个两小时自然开局中均未主动选用新的社会规则。初始化对照实际出现 3 次披露、5 次核验及 1 次申请调停和对方同意。两版都有角色推进实际目标。因新交互在自然开局中的使用下降，首轮权重保留作对照。[双溪坊轨迹统计](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/interaction-v59-T-market/report.json) · [长汀药谷](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/interaction-v59-T-herb_valley/report.json) · [炎窟作坊](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/interaction-v59-T-workshops/report.json)

第二版补入三个独立种子下的无玩家自然经历，共 1,188 条实际决策。混合训练分区为 1,248 条记录，其中 652 条进入损失。训练完成 45 次更新，冻结继承参数逐值相等。留出排序同为 24/27，损失从初始化的 0.3351 降至 0.3031。该候选的独立自然世界检查另做比较。[混合训练报告](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/npc-v59-mixed-20261123/report.json)

## 等长开放世界对照

下表采用各 8 人、无玩家和预设任务的三组新开发种子。初始化和混合训练权重都跑满 3,600 模拟秒。推进人数按已选择的目标谓词值实际增加计算。

| 开局 | 初始化有进展人数 / 披露 / 核验 | 混合训练有进展人数 / 披露 / 核验 |
|---|---|---|
| 双溪坊 | 5 / 2 / 0 | 6 / 30 / 0 |
| 长汀药谷 | 7 / 0 / 0 | 5 / 39 / 1 |
| 炎窟作坊 | 6 / 0 / 0 | 6 / 46 / 1 |

另用三个新种子观察混合候选，同样跑满一小时。有进展的 NPC 分别为 6、7、6 名，7 次核验产生实际结果，7 次个人研习完成。125 次披露里，45 次是相同发送者向同一人再次披露内容相同的消息。没有看到完整的自然调停结束。本轮以混合候选作 v5.9 观察，采用更成熟的正式默认仍须检验实际目标、关系和责任后果。[双溪坊](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/interaction-v59-mixed-holdout-market/report.json) · [长汀药谷](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/interaction-v59-mixed-holdout-herb_valley/report.json) · [炎窟作坊](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/interaction-v59-mixed-holdout-workshops/report.json)

三组测试中，局外赠与和有限披露均不影响未获知的观察者，真实送达的消息均改变该人的认识及目标评分。三次送达后该时点的语义动作均相同。固定个人认识改变人格的一次性对照中，混合候选有 20/42 组改变动作，初始化版本同为 20/42，目标头选择均保持一致。本次未验证人格取舍跨多时点持续。[混合对照](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/interaction-v59-mixed-contrast.json) · [初始化对照](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/interaction-v59-initial-contrast.json)

## 500 人负载与存档

两轮使用同一个 500 人种子 98000，无玩家和预设任务，目标推进 8 个模拟日。墙钟循环、终态校验以及继续运行分别计时。不同长度的预算用于覆盖检查，性能数据保留当次运行条件，部分时间与小世界验收并行。

| 权重 | 循环预算 | 覆盖全部 500 人 | 决策 | 实际推进 | 终态观察及校验计入后的墙钟 |
|---|---:|---:|---:|---:|---:|
| 首轮受控经历 | 600 秒 | 29.51 秒 | 8,552 | 16 模拟分钟 | 609.71 秒 |
| 混合经历 | 120 秒 | 23.68 秒 | 3,024 | 5 模拟分钟 | 124.34 秒 |

两场都未达到 8 日目标。混合候选执行了 98 次有限披露，窗口内没有已选目标谓词的真实推进。首轮权重 600 秒样本里，策略选择累计 438.15 秒，其中初始候选构造 107.59 秒，实际模型评分 109.31 秒。后段方案装配、过滤、编码和组织候选计入其余策略时间。两场均为高频主动行动，等待合并在这两场没有机会发挥作用。相比 v5.7 在 600 秒内推进 4 小时 8 分的历史结果，这次推进时间更短。[首轮 500 人](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/interaction-v59-T-population/report.json) · [混合 500 人](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/interaction-v59-mixed-population-short/report.json)

两个 500 人终档分别在两个全新进程续跑 8 条决策。各自两次去计时决策与最终存档摘要完全一致。[首轮 A](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/interaction-v59-T-pop-resume-a.json) · [首轮 B](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/interaction-v59-T-pop-resume-b.json) · [混合 A](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/interaction-v59-mixed-pop-resume-a.json) · [混合 B](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/interaction-v59-mixed-pop-resume-b.json)

## 2D 观察与验证

Edge 使用真实混合训练权重，完成玩家发起旅行、推进 NPC 决策、查看当事人证据面板以及下载并读取存档。25 条决策中，NPC 实际披露了证据 `social-rule.23`。读取后的时间线与保存前一致。[本机观察页](http://127.0.0.1:6772) · [浏览器记录](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/interaction-v59-mixed-browser/report.json)

```powershell
& D:/anaconda3/envs/therock312/python.exe -B -m prototype.shared_world.observer.play_v59 --model prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json --weights prototype/npc_policy/checkpoints/npc-v59-mixed-20261123/manifest.json --port 6772 --count 8 --seed 59380
```

Python 回归 232 项，231 项通过，CPU 环境跳过 DirectML 项。4 项观察器 JavaScript 检查通过。
