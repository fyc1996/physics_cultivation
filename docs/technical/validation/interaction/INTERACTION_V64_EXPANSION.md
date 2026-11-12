# v6.4 扩展联调验证

## 私下信息与来源

转述支持附带来源或匿名。保密副本需要显式报告；揭穿只对同一对象、话题和观察时点的矛盾证据结算。收到多份可追溯至同一出处的副本时，个人可以按来源归并。旁人无法从个人观察取得这些副本。

三类命令已接入整合世界及 2D 玩家动作菜单。联调用玩家的可见选项转述一条声明，验证了接收、第三人隔离和存档恢复。该批转述命令尚缺 NPC 权重和无玩家验收。[世界规则与菜单](../../../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/private_information_v64.py) · [运行时回归](../../../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/tests/test_v64_expansion_runtime.py)

## 组织物资账户与庇护

会馆成员贡献真实清水，公有账户记录受托批次及专用余额。账目随组织延续。每项庇护占用一份预算，守卫拒绝或未上岗前过期会解除预留。守卫本人同意后开始实际值守，在值守期间不能同时出行。庇护当前作用为阻止新的切磋邀请，受援者和守卫可以结束值守。此处的组织账户覆盖庇护清水，现金仍沿用代持账。

在既有援助与招揽权重上训练庇护排序头，保存 48 和 144 次更新检查点，按开发集选择 144 次。6 个留出世界分别用父模型、训练版有库存、训练版无库存各推进 480 模拟秒。初态预置一次切磋邀请以提供相同压力，之后守卫与受援者由模型独立决策。有库存训练版 3 场出现已上岗；无库存和父模型均为 0 场。此处尚未验证无初始事件的普通世界庇护，也未覆盖遭遇伤害时的保护。

寿尽回归中，守卫到达寿元上限后值守中止。个人遗产按原生遗嘱结算，剩余会馆物资仍可用于后续庇护。分段跨越寿尽时刻和从存档一次推进的结果一致。

[训练与留出](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-shelter-integrated-20261201/report.json) · [权重](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-shelter-integrated-20261201/144/manifest.json) · [2D 旁观证据](../../../../logs/v64-expansion-browser-20261201.json)

## 区域供给与迟到消息

同一个存档分为原路线开放、需要通行证但没有通行证、取得通行证三条分支。使用原生移动、采集与交易，开放和持证都在第 900 模拟秒到货 4 单位米，以 3 枚钱成交。缺证时没有离开、到货或成交。异地人物在第 1200 模拟秒回到告示板才得知规则。该用例由命令驱动，已在整合世界复跑，覆盖一条路线和一批货。[区域供给对照](../../../../logs/v64-expansion-regional-supply-20261201.json)

## UE 5.8 本机传输

UE 同时具备原生世界适配器和 v6.4 扩展适配器。扩展适配器向客户端返回玩家本人可见状态和可选动作，由同一套 NPC 运行时推进；请求重发复用原回执。UE 5.8 随附的 Python 进程实测提交求援、推进 120 秒、恢复原状态及拒绝来自旧会话的写入。现场关卡和打包成品尚未验收。[客户端实测](../../../../logs/v64-expansion-ue-client-20261201.json) · [扩展适配器](../../../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/ue_expansion_transport.py)

## 规模预检

整合版载入了 500 名 NPC，在开局时刻执行 8 次真实决策并完成一致的存档恢复。此次预检推进了 0 模拟秒，500 人长时交互质量和吞吐仍待验收。原定 16 组六小时留出也尚无完整组报告。[500 人预检](../../../../logs/v64-expansion-500-smoke-20261201.json)

## 旁观入口

```powershell
& D:/anaconda3/envs/therock312/python.exe -B -m prototype.shared_world.observer.play_v64_expansion --model prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json --weights prototype/npc_policy/runs/v64-social-route-training/576/manifest.json --aid-weights prototype/npc_policy/runs/v64-aid-20261201-membership-driver/144/manifest.json --membership-weights prototype/npc_policy/runs/v64-membership-retention-20261201/144/manifest.json --shelter-weights prototype/npc_policy/runs/v64-shelter-information-driver-20261201/144/manifest.json --shelter-demo --spectate --seed 207516 --count 4 --port 6811
```

在 2D 页分别查看 actor.2 的庇护状态与 actor.1 的值守。该环境为有库存且先收到切磋邀请的诊断初态。
