# 核心世界与人物行为设计

索引更新：2026-10-31。状态：【游戏设计·草案】；共同规则基线与内容参数分别绑定版本。原始清单审查后进入内容与数值配置，运行实现和游玩验证另行开展。返回[产品导航](../README.md)。覆盖结论及后续边界见[设计审查](../DESIGN_AUDIT.md)。

## 1. 基础规则与阅读顺序

基本生活处理见[日常生活简化与修仙机制边界v0.11.1](SIMULATION_SCOPE.md)：生活减负不等于修仙模型全面收缩。下列修行、学习、人物、信息和责任规则继续保留；停止吃喝取水与普通粮运排班，不据此删并功法控制等状态。

| 顺序 | 规则专题 | 唯一维护的内容 |
|---|---|---|
| 1 | [共用规则与数据约定](COMMON_CONTRACTS.md) | 标识、版本、类型、认识隔离、条件效果、字段准入与视图／意图边界 |
| 2 | [人物与个人状态](CHARACTERS.md) | 模板和实例、身体资质、性格价值、关系记忆、识别与生活安排 |
| 3 | [修行与成长](CULTIVATION.md) | 境界寿元、瓶颈突破、伤势、路线代价及改修／兼修 |
| 4 | [功法与能力](ABILITIES.md) | 功法法术神通技艺、学习传授、组合和来源失效 |
| 5 | [物品与资源生态](ITEMS_ECOLOGY.md) | 数量品质、产权持有、生产繁育、维护、库存与环境来源 |
| 6 | [地点与组织](PLACES_ORGANIZATIONS.md) | 通路设施、进入控制、组织制度、预算岗位和接续 |
| 7 | [行动、信息、约定与责任](ACTIONS_INFORMATION_OBLIGATIONS.md) | 尝试执行、中断、查证传播、买卖借贷、承诺履行和追索 |
| 8 | [时间与世界演变](TIME_WORLD_EVOLUTION.md) | 统一时钟、闭关、远近同因果、生成来源、人口与事件连续性 |

这八篇共同覆盖用户原始九类要求；地点生态与组织制度在同一专题分节维护。产品体验以[产品定义](../PRODUCT_DEFINITION.md)为准，世界采用原则见[游戏世界观](../GAME_WORLDVIEW.md)，原著依据见[原著研究](../../literature/fanren/README.md)。

## 2. 必要细则

| 文档 | 作用与边界 |
|---|---|
| [需求、目标与计划](PERSONAL_GOALS.md) | 需求更新、目标生命周期、受阻重评及模板实例化契约；具体人物模板已移至实例目录 |
| [共用字段登记](schemas/README.md) | 类型、单位、消费者和W/K投影声明；与具体功法/人物/物品数据分开 |

共同财产、加工分账和机构受理的共用字段维护在[行动专题§10](ACTIONS_INFORMATION_OBLIGATIONS.md#10-多人共有委托与受理的扩展字段)。W2突破配置和W3地方条款是具体实例，已移至[实例包](../../game_content/packages/README.md)，不再列为通用规则细则。

## 3. 代表验证与数据

| 验证文档 | 对应数据及覆盖 |
|---|---|
| [W1代表情境](../../game_content/packages/validation/SCENARIOS.md) | [W1数据](../../game_content/packages/data/representative_v0.1.json)：借炉、加工、阶段成长、闭关和归还 |
| [W2突破情境](../../game_content/packages/validation/BREAKTHROUGH_CASES.md) | [W2数据](../../game_content/packages/data/breakthrough_v0.2.json)：需求、准备路线、突破、恢复和职责 |
| [W3合作情境](../../game_content/packages/validation/COOPERATION_CASES.md) | [W3数据](../../game_content/packages/data/cooperation_v0.3.json)：采集委托、分配、闭关失约和追索 |
| [字段登记样例](schemas/contract_catalog_v0.4.json) | 16项类型、单位、来源、消费者和投影声明；不构成新情境或完整生产Schema |

本节只提供跨目录入口；具体配置、情境和数据实际维护在[游戏内容与实例](../../game_content/README.md)。阅读数据前先看[数据边界说明](../../game_content/packages/data/README.md)。三套世界独立，不免费迁移资产／能力；手写轨迹不是唯一合理行为。静态核算不能证明NPC已经自主完成、存档真实恢复、数值好玩或500人性能。

## 4. 文档效力与维护

- **原著事实／人物判断／研究归纳**保留原始证据性质和链接，不把人物判断提升为世界真理。
- **游戏设计·草案**表示提出的规则结构；具体参数和正式内容仍需实现与游玩验证。
- **原创样例**用于检验规则连接，不等于用户批准该人物、数值或故事为正式内容。
- **后续工作**按设计审查的边界登记；未配置的战斗、高阶能力等不得在样例中假称已完成。

当前任务不再沿用此前自行追加的跨季节情境建议。以后新增内容先指出对应需求和规则缺口，再决定是否需要样例；同一规则只在所属专题维护，其余文档引用。

[交互原型契约](../../technical/prototype/INTERACTION_DESIGN.md)继续解释现有秒级原型；本目录解释长期领域设计。两者差异不能靠改一份文档就假称程序已升级。已有技术研究、原型和实测入口见[技术导航](../../technical/README.md)。

## 5. 与原型的差异登记

| 原型约定 | 本目录扩展 | 迁移原则 |
|---|---|---|
| 单件数量为 1 | 实例与同质批次、数量拆分及来源链 | 旧物品按数量 1 载入；不凭相同类型合并不同历史 |
| 研习进度只作交互收益 | 功法阶段、能力与实际成长结果 | 旧进度不能自动换算境界或寿元 |
| 首版技能缺项为 0 | 执行态的未掌握与认识态的未知分开 | 旧字段只解释旧执行状态 |
| 模拟秒、秒级配方与借期 | 同一时钟上承载天／月／年 | 不把旧 30 秒配方直接当正式炼丹时间 |
| 双方借约 | 多角色义务、服务、债务、合作与追索 | 保留原借约事实与已发生付款 |
| 禁止无权转售的首版交易接口 | 社会授权与物理控制分别检查 | 非法转移须使用明确行动，不能绕过旧接口 |
| 单轮语言模型与候选规则 | 可替换决策后端与持续计划 | 不要求本阶段修改模型或开始训练 |
| schema_version | 存档结构、内容定义与规则版本分别记录 | 显式转换；不默默重算旧资产与历史 |

## 6. 审查与历史

当前逐项覆盖、补齐内容和最终检查见[原始清单审查](../DESIGN_AUDIT.md)。旧轮次的方案、核算数量和局部审阅见[设计迭代记录](DESIGN_HISTORY.md)，保留证据但不作为当前下一步指令。

## 7. 内容与数值

[内容制作索引](../../game_content/packages/content/README.md)维护进度和顺序。首项[境界、寿元与成长基准](../../game_content/packages/content/REALM_LIFESPAN_BASELINE.md)与[参数数据](../../game_content/packages/data/realm_lifespan_v0.5.json)已单独编制；随后完善功法能力、地图族群、资源繁育工艺和联合校准。内容目录不覆盖W1—W3，也不以新故事代替条目配置。

当前已配置[能力库首批](../../game_content/packages/content/ABILITY_LIBRARY.md)和[地图族群首批](../../game_content/packages/content/REGIONS_PEOPLES.md)，与资源参数分别保留未绑定依赖和版本。

当前以[日常生活边界v0.11.1](SIMULATION_SCOPE.md)为准：基本生活融入背景，修仙/人物机制保留。v0.9成长算术仍按原前提参考，v0.9/v0.10的全体吃喝、普通粮运和生活排班退出当前约束。

[早期路线与筑基辅助v0.12](../../game_content/packages/content/FOUNDATION_ROUTES.md)和[筑基能力与机会v0.13](../../game_content/packages/content/FOUNDATION_APPLICATIONS.md)是已有追加成果，不是原计划新增的必经阶段。原内容阶段仍以联合校准收尾。

**当前任务统一见[阶段复盘](../STAGE_REVIEW.md)。**[联合校准v0.14](../../game_content/packages/content/JOINT_CALIBRATION_CLOSURE.md)已给出采用、依赖、敏感性与运行准入，本轮原内容阶段静态收尾。已进入[长期领域首范围](../../technical/prototype/LONG_TERM_CORE_SCOPE.md)的M3a实现/验证，随后接资源、学习、人物交互与G1；引气、高阶、完整战斗和共享500人仍分别按依赖开展。
