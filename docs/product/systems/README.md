# 核心世界与人物行为设计

本目录维护世界与人物行为的通用规则、字段及验收要求。返回[产品导航](../README.md)。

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
| [NPC 个体心智与自主行为](NPC_MIND.md) | 人格差异、持续经历、自主目标、信息与交往的整体能力及行为验收；511 演进方向 |
| [NPC 性格与价值编码](NPC_PERSONALITY_VALUE_ENCODING.md) | 大五的 15 项细分性格、施瓦茨的 10 项价值、道义输入及验收 |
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

## 5. 内容与数值

境界寿元、地区族群、能力、资源工艺、早期路线及内容采用值见[内容配置](../../game_content/packages/content/README.md)。基本生活的适用范围以[日常生活简化与修仙机制边界](SIMULATION_SCOPE.md)为准。
