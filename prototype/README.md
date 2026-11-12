# 原型与模型版本

原型按开发阶段或模型版本存放。训练、模型与验证文件的完整列表见 [NPC 模型版本索引](../docs/technical/models/NPC_MODEL_VERSIONS.md)。

| 目录 | 内容 |
|---|---|
| [npc_v6_5](npc_v6_5/README.md) | 按 v1.2 独立开发的人格与价值观交互决策，已冻结 P0-02 并交付 P0-03 世界契约 |
| [npc_personality_ranking_v1](npc_personality_ranking_v1/README.md) | 从零训练的人格候选排序模型。训练方案、题库生成、代码和本地运行产物同属此版本 |
| [npc_personality_g1](npc_personality_g1/prototype/personality_decision/README.md) | G1 独立人格决策原型，含小世界、共享策略训练和验收记录 |
| [cultivation_m3a](cultivation_m3a/prototype/cultivation_core/README.md) | M3a 长时成长原型，含 C++ 修炼与寿元执行器、内容编译工具 |
| [interaction_m1_m2a](interaction_m1_m2a/prototype/interaction_core/README.md) | M1 至 M2a 早期人物交互原型，含借炉、议价、归还与押金结算 |
| [policy_sf0_pl1_pl2](policy_sf0_pl1_pl2/prototype/policy_learning/README.md) | SF0 的 PL1、PL2 两轮借炉策略训练和部署实验 |
| `npc_runtime_411_to_v6_4/` | 跨版本共用的 [策略与历史权重](npc_runtime_411_to_v6_4/prototype/npc_policy/README.md)及[共享世界与观察入口](npc_runtime_411_to_v6_4/prototype/shared_world/README.md) |
| `npc_411/`、`npc_511/`、`npc_v5/` 至 `npc_v6_4/` | 历史版本的模型、课程、训练和相关运行代码，按版本实际归档 |

顶层目录只保留上表的版本入口。历史文档中的命令如果使用 `prototype/npc_policy/`、`prototype/shared_world/` 等旧相对路径，先切换到下面的历史运行根目录，再按原命令运行。该目录里的兼容联接用于解析历史数据和源码路径，换机器时需要重建。历史版本专属目录仍保存各版本的源码快照。

```powershell
Push-Location .\prototype\npc_runtime_411_to_v6_4
python -m prototype.personality_decision simulate --steps 3 --seed 601
Pop-Location
```

当前的 [人格候选排序 v1](npc_personality_ranking_v1/README.md) 继续从项目根目录运行。
