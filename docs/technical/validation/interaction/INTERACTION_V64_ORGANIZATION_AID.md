# v6.4 会馆金钱援助验证

会馆成员可以在会馆提出限时援助请求，现任掌事者可以拒绝，或在资金额度内提出全部或部分援助。受援人独立接受或拒绝。接受后复用已有赠与结算，产生双方的钱款变化和对应凭证。拒绝或到期会释放这笔报价占用的额度。交接后，旧任未支付的报价失效。

试验采用掌事者代持的额度。每笔入账都需要已经完成的成员现金赠与，同一笔赠与只能入账一次。报价占用审批额度，实际付款由原生结算重新核对代持人的可用现金。资金交接、独立组织账户和守卫出动仍待实现。

## 验证

- 权限、到期、交接、重复提交、真实转账、当事人私有投影、存档还原和伪造存档拒绝已纳入回归。既有会馆职务、材料委托和 v6.4 运行时一并回归，共 17 项通过。
- 使用已训练的 v6.4 父权重启动本机 2D 页面。通过 HTTP 读取可选动作、以玩家身份提交 12 枚钱的求援，确认记录进入待回应状态。应用层集成另覆盖掌事者报价、申请人接受和付款，以及玩家加密存档恢复。
- 首轮诊断从 24 个世界根采集 96 条分支，包含 24 次受控真实付款及 48 次拒绝。父模型在 24 条收到报价的分支中都先预约设施，报价留待处理。[首轮采集](../../../../logs/v64-organization-aid-data/report.json)

## 继承训练与无玩家留出

冻结既有 v6.4 权重，另训练会馆排序头。它读取角色本人已知的申请、资金、近期经历和价值倾向，与既有策略的首选方案比较。准备了 40 个独立世界根，按 24／8／8 拆分，执行 600 条真实命令分支。收付款来自原生事件，价值标签来自明确的设计取舍，训练时用于测量报价效果的对方接受标记为受控。

第 48 和 144 次更新均保存权重。按开发集选用 144 次候选，开发集最佳动作吻合设计标签 46／56，未训练头为 12／56。独立留出吻合 45／56。[检查点](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-aid-20261201/144/manifest.json) · [训练与留出](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-aid-20261201/report.json)

8 组四人留出世界，各跑满 600 模拟秒。初态只准备成员、职务、资金和各自的钱款，没有预先提出申请、要求回应或设置剧情任务。

| 策略 | 申请并实际付款 | 申请后被拒 | 未发起 |
| --- | ---: | ---: | ---: |
| v6.4 父模型 | 0 | 0 | 8 |
| 会馆排序头 144 次 | 6 | 1 | 1 |

另在 8 个新世界根保持同一申请与世界状态，只更改掌事者的归属感和互惠偏好。8 组均出现低偏好拒绝、高偏好报价。这个对照覆盖两项偏好的联合影响。真实训练权重在报价后的存档恢复中，接下来 15 次决策、收据及最终存档一致。[人格对照与恢复](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-aid-20261201/audit.json)

使用训练权重从实际网页入口推进，NPC 在 9 次决策内完成 24 枚钱援助，随后可在时间线查看。[2D 运行记录](../../../../logs/v64-aid-trained-browser-report.json)

组织账户、人员庇护和长期后果仍需单独验证。这里的开放对照规模为 4 人和 600 模拟秒。

[世界规则](../../../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/organization_aid_v64.py) · [2D 入口](../../../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/observer/play_v64_aid.py) · [回归](../../../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/tests/test_organization_aid_v64.py)

## 本机启动

```powershell
& D:/anaconda3/envs/therock312/python.exe -B -m prototype.shared_world.observer.play_v64_aid --model prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json --weights prototype/npc_policy/runs/v64-social-route-training/576/manifest.json --aid-demo --seed 60 --count 4 --port 6807
```

打开 http://127.0.0.1:6807。演示默认使用成员 actor.2，在操作菜单选择「向会馆求援」，随后可以在个人面板的「会馆援助」和事件时间线查看记录。追加 --spectate 可旁观。追加 --player-actor 0 可在新会话中使用掌事者身份。

当前源码启动训练版时，使用 --aid-weights prototype/npc_policy/runs/v64-aid-20261201-membership-driver/144/manifest.json 和 --spectate。该权重在招揽驱动上重训并复现原有 8 场的付款、拒绝和未发起分布。[重训记录](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-aid-20261201-membership-driver/report.json) · [招揽与援助的合并入口](INTERACTION_V64_ORGANIZATION_MEMBERSHIP.md)
