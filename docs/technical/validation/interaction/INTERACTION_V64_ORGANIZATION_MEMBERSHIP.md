# v6.4 会馆招揽验证

在会馆的现任掌事者可以邀请同在会馆的非成员。只有收件人能回应。接受会通过原生命令写入会馆成员名单，受容量、地点及现任授权约束；拒绝和独立入会仍可进行。邀请只对双方可见，超时后不能接受。

## 训练与实际表现

在会馆援助排序头的基础上训练独立的招揽排序头。模型能比较邀请、接受、拒绝与其他活动，使用人物已知关系、近期回应和个人价值。训练执行原生分支检查实际结果，取舍由设计偏好标注。训练、开发及留出按世界根拆分。保存 48 和 144 次更新检查点，按开发集选择 144 次。

第一轮 6 个四人留出世界出现 1 笔接受、4 笔拒绝，其中一个世界在 360 模拟秒内重邀一次。修正训练对近期拒绝的权重后，另外 6 个独立留出世界均跑满 360 模拟秒。

| 可观察结果 | 继承模型 | 纠偏后的训练版 |
| --- | ---: | ---: |
| 通过 NPC 邀请加入 | 0 | 3 |
| 拒绝 NPC 邀请 | 0 | 2 |
| 收件人先自行加入，邀请失效 | 0 | 1 |
| 近期拒绝后重复发出邀请 | 0 | 0 |
| 所有入会方式合计 | 4 | 6 |

另外 4 个独立世界做受控对照。同一份邀请在低归属、高自主、较谨慎条件下均被拒绝；改变这组个人偏好后均被接受并取得求援资格。邀请中的存档恢复在每个分支复现动作、回执和结算后的世界。既有职务、委托、援助和存档回归均通过，共 21 项。

[首轮对照](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-membership-20261201/report.json) · [纠偏留出](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-membership-retention-20261201/report.json) · [偏好与恢复](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-membership-retention-20261201/paired-resume.json)

同时启用招揽和援助权重，复跑此前 8 个援助留出世界。每场 600 模拟秒，仍有 6 场付款、1 场拒绝、1 场未发起。[合并模型援助回归](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-membership-retention-20261201/combined-aid-retention.json)

## 2D 旁观

```powershell
& D:/anaconda3/envs/therock312/python.exe -B -m prototype.shared_world.observer.play_v64_aid --model prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json --weights prototype/npc_policy/runs/v64-social-route-training/576/manifest.json --aid-weights prototype/npc_policy/runs/v64-aid-20261201-membership-driver/144/manifest.json --membership-weights prototype/npc_policy/runs/v64-membership-retention-20261201/144/manifest.json --membership-demo --spectate --seed 207132 --count 4 --port 6810
```

在 actor.3 的个人面板「会馆邀请」查看其收到的邀请、回应和资格变化。演示预置普通成员、掌事者和在场人物，邀请和回应由运行中的 NPC 自己选择。[浏览器接口实测](../../../../logs/v64-membership-corrected-browser-report.json)
