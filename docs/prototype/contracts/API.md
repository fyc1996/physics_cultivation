# 当前API契约 · 0.3

服务默认127.0.0.1:8765。以下接口已实现；请求为恰好包含所列字段的JSON对象。

| 方法与路径 | 请求 | 成功结果 |
|---|---|---|
| GET /api/world | 无 | 世界快照 |
| GET /api/save/status | 无 | exists、backup_exists |
| POST /api/player/move | dx/dy，整数-1/0/1，不同时非零 | 世界快照；阻挡时位置不变 |
| POST /api/player/cultivate | active:boolean | 设置吐纳并返回快照 |
| POST /api/player/interact | target_id:"root_stone_001" | 揭晓资质、首次获得功法并返回快照 |
| POST /api/player/breakthrough | target_realm_id:"qi_1" | 条件满足首次必成功；返回快照 |
| POST /api/player/attack | target_id:"redtail_001" | 开始自动交战，同战斗重复请求不加速 |
| POST /api/player/retreat | 空对象 | 战斗中返营地，非战斗幂等 |
| POST /api/player/rest | active:boolean | 设置营地休息，重复设置幂等 |
| POST /api/player/use-herb | 空对象 | 消耗1灵草恢复40生命至上限 |
| POST /api/world/pause | paused:boolean | 设置暂停并返回快照 |
| POST /api/save | slot_id:"slot01" | 快照附save_result |
| POST /api/load | slot_id:"slot01" | 完整恢复快照附load_result（主档或备份来源） |

普通服务的POST /api/world/tick返回404；仅注入debug_tick=True的隔离测试实例允许空对象推进一次tick。

修为达到当前境界瓶颈后自动停止吐纳，can_cultivate=false，cultivation_blockers给出瓶颈原因；active=true返回409 / cultivation_capped。旧存档已有超额修为保留但不继续增长。

成功200；未知路径404；非法JSON、重复键、字段或类型400；请求体超过64KiB为413。规则冲突409。存档缺失404，损坏422，未来版本409，I/O故障500。错误统一为`{"error":"说明","code":"稳定错误码"}`。参数和候选存档验证失败不改变当前世界。暂停时移动、检测、吐纳及突破返回规则冲突；查询/保存/加载允许。

快照保留time/map/camera/player/npcs/current_tile/progression/log，并增加interactions。角色用realm_id/root_id/techniques稳定标识，中文展示字段仍保留。检测前player.root_id为null、root_elements为空、efficiency为null；真实资质仅在内部和本地存档中。progression包含can_breakthrough与next_realm_available；qi_1之后尚未开放。time.paused表示暂停，seconds_per_tick为0.5。

0.3快照增加combat，包含enemy/camp、active/target_id、剩余回合/刷新tick、wins/herbs/result与派生的can_attack/can_rest/can_use_herb和阻挡原因。暂停冻结战斗/恢复/刷新。交战时移动、吐纳（含停止）、检测、突破、休息和灵草返回409 / combat_active；查询、暂停与存档允许。目标不存在404 / target_not_found；其他规则错误有realm_required、enemy_unavailable、out_of_range、not_at_camp、health_full、no_herbs。完整单位和数值见[小战斗规格](../specs/SMALL_COMBAT.md)。

前端不会自动重试不确定结果的修改请求。移动、灵草消费与保存/加载的重发需用户判断；检测/首次突破不会重复奖励，显式暂停/吐纳/休息避免切换接口歧义。完整字段和错误条件以实现及tests/test_http.py、tests/test_gameplay.py、tests/test_combat.py为验收依据。
