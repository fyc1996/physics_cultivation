# SPEC-005 · 0.3 小战斗闭环

日期：2026-10-03。状态：已实现且本地验收；用户已确认点击敌人后自动交战、主动撤退。下列敌人和数值、恢复与失败规则为本轮小范围实现默认，可随试玩调整。

## 玩家目标与范围

凡人完成首次突破后，靠近山谷赤尾兽，点击敌人（也提供面板按钮）开始自动交战；胜利获得一株灵草，用于恢复生命；也可撤退回营地休息，再次挑战。只增加一种敌人，不增加境界、装备、交易、元素反应或模型。

## 规则

- 地图起点附近放置一只赤尾兽和一个营地，均有稳定坐标/ID。位置必须通行且不与NPC/测灵石重叠；敌人占格不可进入，NPC不得进入敌人和营地格。旧存档迁移按确定性顺序选取空闲起点附近位置，不耗RNG，不移动原角色或改地形。
- 敌人ID redtail_001，生命72；玩家需炼气一层、生命>0、相邻曼哈顿距离<=1、世界未暂停且敌人已刷新才可交战。
- 交战每2tick（1秒）结算一轮：玩家先造成12伤害，敌人存活时反击8。不掷随机数，不消耗法力。首次伤害在开始后2tick结算，重复开始同一战斗不重置计时、不额外攻击。
- 交战中禁止移动、吐纳、检测和突破。暂停冻结攻击、恢复、刷新时间及RNG；查询/保存/加载仍允许。
- 敌人生命为0时战斗结束：胜利次数+1、灵草+1，只奖励一次；20tick后满血刷新。刷新前不能攻击。
- 主动撤退无随机失败、无奖励，返回营地并保留当前生命，敌人重置为满血并等待12tick后可再挑战；重复撤退无额外副作用。
- 玩家被击败时返回营地，生命设为1，不扣修为/灵草；敌人重置并等待12tick。提示休息恢复，避免首次原型永久死亡。
- 在营地同格/相邻可开始休息，每tick恢复8生命至上限后停止；移动或开始吐纳/交战停止休息。停止/重复设置休息幂等；交战时不允许休息。
- 战斗外、未暂停且受伤时可以消耗一株灵草恢复40生命（不超过上限）；满血/无草药/战斗中拒绝且不扣物品。此动作消费资源，不自动重试。
- 修为遵守BUG-001瓶颈，不将战斗奖励转换为超额修为。

## 数据/API约定

World增加combat，使用backend/combat.py的CombatState：enemy_x、enemy_y、camp_x、camp_y、enemy_hp=72、target_id=null、next_round_tick=0、respawn_tick=0、wins=0、herbs=0、result="none"。result取none/victory/retreat/defeat；非交战next_round_tick=0；respawn_tick为绝对世界tick，活跃时为0；敌人不可用时为未来tick。

公开快照combat：active、target_id、enemy{id,name,x,y,hp,max_hp,alive,respawn_in_ticks}、camp{x,y,name}、round_in_ticks、wins、herbs、result、can_attack、attack_blockers、can_rest、rest_blockers、can_use_herb。仅用于展示的can_*由事实派生，不写存档。

GameState增加start_combat(target_id)、retreat()、set_rest(active)、use_herb()。HTTP新增POST /api/player/attack {target_id:string}、/api/player/retreat {}、/api/player/rest {active:boolean}、/api/player/use-herb {}；遵循严格字段和error+code格式。

action_state增加“交战”“休息”（仅玩家）。战斗错误沿用world_paused/invalid_request/out_of_range/target_not_found，增加combat_active/realm_required/enemy_unavailable/not_at_camp/no_herbs/health_full。

存档升级save_version=2并增加combat事实，metadata app_version=0.3。继续读取版本1存档，候选世界校验后添加默认未挑战敌人和营地；版本2缺失/未知字段、非法生命/资源、战斗与动作/距离/冷却矛盾拒绝加载。迁移不改原玩家事实或RNG。加载保存的交战和刷新剩余tick，不重发奖励。未知未来版本不覆盖保护保留。

## 验收

1. 凡人、远距离、未知敌人、暂停、未刷新请求拒绝，不改变事实/RNG；非法类型和多余字段400。
2. 相邻炼气角色点击后自动交战，2tick首轮；同目标重复/并发请求不增加攻击。
3. 一次胜利只加一草一胜；继续tick/重发请求不重复奖励，20tick后可以再次挑战。
4. 撤退保留生命且返营地；低生命交战失败返回1生命；两者无奖励。
5. 休息与灵草恢复可观察，满血和无资源不能扣物品；世界暂停不推进。
6. 战斗中和胜利后分别保存、服务重启加载，恢复事实和剩余时间；0.2真实结构旧档迁移无损、异常档回退、不污染当前世界。
7. Edge完整操作、桌面与390宽布局无溢出；真实玩家存档不参与QA。统一检查通过后才标完成，性能/长期运行另行注明。
