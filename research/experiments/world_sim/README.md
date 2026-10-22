# 无玩家世界模拟实验 V0.1（非正式游戏运行时）

本实验仅验证 A「单人采集」和 B「两人竞争一份有限资源」；不包含玩家、界面、战斗、交易、完整人格模型或自动开放式规划。示例人物、三处地点、距离单位、单株资源、候选目标均是实验输入，**不作为新的世界规则或正式数值**。不读写 `content/catalog.sqlite3`。

仓库根目录运行：

```sh
python -m research.experiments.world_sim.sim --scenario A
python -m research.experiments.world_sim.sim --scenario B
python scripts/check.py
```

每条 JSON 事件保留共同时间、行动者、发生事件及相关状态。NPC 只能依据自身 belief 决策；观察时才从当前真实资源更新 belief。行动/到达在同一世界时间内形成意图，单一资源不会重复取得。多个同刻采集请求在本实验中标记为 unresolved contested，**不暗定谁获胜**；正式同刻争夺的细化实现另行研究。A/B 之外的长期自主重规划、社会传播与跨区时间尚未验证。

依据：现行 `docs/design/systems/NPC_AND_SOCIETY.md` 中 MD-07—09/RC-20，以及 `docs/design/systems/SYSTEM_CONTRACTS.md` 中 NS-10.1/10.4、RC-21。实验实现不替代正式审查；通过测试只证明有限的可执行性质。
