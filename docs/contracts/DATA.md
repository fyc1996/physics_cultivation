# 当前游戏配置契约 · ENG-003

状态：2026-10-03 实施；适用于 `data/realms.json` 和 `data/spiritual_roots.json`，0.2已实现随机资质、突破及存档，新增配置见下文。

## 加载与校验入口

在项目根目录运行 `python -m backend.data_loader`。成功退出 0；文件不存在、JSON 无效或字段校验失败退出 1，并输出文件名或字段路径及原因。只使用 Python 标准库。

`load_game_data()` 读取文件后调用 `validate_game_data(data)`；校验失败抛出 `DataValidationError`（`ValueError` 子类），不回退到默认配置、不跳过坏行。JSON 重复键也拒绝加载。`validate_game_data()` 不修改输入，合法数据返回 `None`。

## 稳定标识与兼容层

两张表仍按中文展示名索引，这是当前 `GameState` 使用的兼容层。每行新增独立 `id`，角色事实、API及存档已引用稳定标识；中文键仍用于配置兼容和展示，更改配置键前需要评估引用。

| 展示名 | 稳定 ID |
|---|---|
| 凡人 | mortal |
| 炼气一层 | qi_1 |
| 未测 | root_unmeasured |
| 无灵根 | root_none |
| 劣灵根 | root_poor |
| 杂灵根 | root_mixed |
| 单灵根 | root_single |
| 天灵根 | root_heavenly |

`id` 为小写 ASCII 字母开头、仅含小写字母/数字/下划线，在所属表中唯一。部署后不随文案调整而重命名。展示名及 description 必须是非空字符串。表必须是非空对象；当前运行要求保留 `凡人` 和 `未测` 两个回退键。

## 境界表

必需字段：`id`、`order`、`max_hp`、`max_mp`、`cultivation_required`、`base_cultivation_rate`、`next_realm`、`description`。

- `order`：非负整数，表内唯一。布尔值不作为整数接受。
- `max_hp` 和 `cultivation_required`：正的有限数值。
- `max_mp` 和 `base_cultivation_rate`：非负有限数值。
- 数值字段拒绝布尔值、字符串、NaN、Infinity。
- `next_realm`：当前中文键或 `null`。引用必须存在且目标 `order` 更高；禁止回退、自循环和缺失引用。
- `planned_next_realm`：可选非空展示文案，只能在 `next_realm:null` 时存在。它不是可突破目标，也不创建境界，不能用来掩盖非法 `next_realm` 引用。

当前凡人指向炼气一层；炼气一层的下一境界尚未实现，实际引用为 `null`，预留文案为“炼气二层”。后续 UI 可显示预留文案，但必须明确未开放。

## 灵根表与单位

必需字段：`id`、`efficiency`、`description`。`efficiency` 为非负有限数值，同样拒绝布尔值和非数值。`0` 合法。当前表列出原型数据；随机概率由progression.json定义。

本次保持所有现有数值。`base_cultivation_rate` 单位为修为/tick，不是修为/秒；当前每次 tick 的实际增量为：境界基础速率 × 灵根效率 × 所在格灵气密度。`efficiency` 与灵气密度为倍率；`cultivation_required` 为修为阈值，HP/MP 为对应资源量，`order` 无量纲。tick 的现实间隔由后端时间常量定义，不能擅自把速率按秒解释。

当前允许扩展字段；新字段的作用必须先写入规格及相应校验，额外字段不会自动成为功能。

## 0.2成长配置与存档

`data/progression.json`包含root_weights、elements、techniques、intro_technique_id、first_target_realm_id。GameState加载时检查ID引用、权重为有限正数、总和有限（按比例抽取）、五行定义与入门功法引用；统一回归入口验证合法/非法配置。单独data_loader命令仍仅校验原有两张表。

默认权重劣35/杂45/单19/天1，随机资质在创建角色时生成，检测仅揭晓。入门功法basic_breathing，首个目标qi_1；修为阈值来自境界表，当前100。后续改默认数值需玩法验收。

版本1存档保存完整世界事实、角色稳定ID、实际隐藏灵根、技巧、互动及random.Random状态；展示字段/最大HPMP由配置重建。最大2MiB，固定48×48及6个NPC，角色位置必须唯一；严格候选校验通过才替换世界。未来save_version拒绝覆盖，损坏主档可回退合法.bak。格式实现见backend/save_codec.py及[TIME_SAVE规格](../specs/TIME_SAVE.md)。data_version=1，涉及语义变化需定义迁移，不可直接假设旧档兼容。

## 0.3战斗事实与旧档迁移

当前写入save_version=2、app_version=0.3、data_version=1，新增combat事实。版本1读取时先验证原世界，再无RNG地添加初始敌人/营地；不修改原角色、地形或超额修为。版本2保存敌人生命/位置、营地位置、当前目标、绝对next_round_tick/respawn_tick、wins/herbs/result。角色动作新增交战/休息（仅玩家）。派生上限、剩余秒数、按钮状态不存储。

backend/combat.py提供CombatState与确定性放置，暂使用单敌人固定数值，不是完整装备/物品配置系统。严格校验资源非负且herbs<=wins、通行位置及保留格不重叠、交战与动作/距离/境界/生命/回合一致、休息与营地距离一致、死亡敌人和已奖励胜利/刷新一致。战斗中加载恢复剩余tick，不发重复奖励。版本3及更高当前拒绝；保护未知版本不被保存覆盖。规则见[小战斗规格](../specs/SMALL_COMBAT.md)。
