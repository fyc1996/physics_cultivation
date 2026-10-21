# 当前设计索引

更新：2026-10-21，M081机制深化稿。M049/M053/M060/M070/M073/M076/M078原确认保持；用户要求先完善规则，审查合理性、愿景与产品符合程度，再判断具体数值阶段，正式地图提议后置。

## 阅读顺序与规则来源

先读[产品定义](../product/PRODUCT_DEFINITION.md)及[整体玩法整合](baselines/GAMEPLAY_INTEGRATION_REVIEW.md)，按问题进入分题正文。基线页负责通过范围，分题页负责具体规则，代表稿展开局部细则；本索引不另写一套规则。

## 当前待审与推进顺序

[机制深化MD-01—17](reviews/MECHANISM_DEEPENING_REVIEW.md)：M081按“继续”完成能力研究/人物取舍、反馈/熟悉安排/局部夺身及必要对象与长期联系草案，DESIGN-018待统一设计审阅；各组只在对应系统正文维护。当前问题映射已更新，旧批准不变，RC和MD都未自动通过。

[产品与规则详细审查](reviews/RULE_PRODUCT_AUDIT.md)：M080已交付。总体方向吻合，但能力内部研究/人物取舍两项优先机制和三项衔接仍需补清；必要内容覆盖、长期联动风险及当前说明分别登记，不把所有留白算作规则错误。DESIGN-017完成审查；后续DESIGN-018现已于M081起草待审，审查建议不替代规则批准。

[规则补齐审阅入口](reviews/RULE_COMPLETION_REVIEW.md)：M079新增RC-01—23已整批成稿，DESIGN-016等待统一设计审核；缺口、显式选择与数值阶段条件在入口集中导航，详细规则仍在各分题正文。RC-03未知模式、RC-14采纳DC-002/004与RC-17默认继续方式均未自动通过。

先补规则并审阅，再处理会改变基本结果的剩余选择，满足RC-22后才进入相应数值设计。CG/CB/RP/SO继续已通过，不重复审核；本轮未开始新地图、参数表、心理/规模实验或正式代码。

## 最近通过

[能力与战斗基线](baselines/ABILITY_COMBAT_REVIEW.md)和[交往合作与组织基线](baselines/SOCIAL_ORGANIZATION_REVIEW.md)：M078用户明确“都审阅完毕了通过了”，DESIGN-013/015完成设计审核层。详细规则仍只维护在各自系统正文，不新增代码或心理算法授权。

## 已通过的基线

| 文件 | 已确认范围 | 保留边界 |
|---|---|---|
| [能力运用与战斗](baselines/ABILITY_COMBAT_REVIEW.md) | M078，CB-01—15：作用/组合、准备/调整、施展/打断、目标后果与操控/委托接管 | 正式法门/数值/操作/技术及实测后置 |
| [交往合作与组织](baselines/SOCIAL_ORGANIZATION_REVIEW.md) | M078，SO-01—14：生活交往/关系、计划履约、身份制度/组织/委派与长期联系 | 心理机制/未知同源/规模、正式内容/参数/技术及实测后置 |
| [资源、生产与居所](baselines/RESOURCE_PRODUCTION_REVIEW.md) | M076，RP-01—14：物资/储运/交易、技艺/加工/炼器炼丹、设施/施工/运作与居所/长期供给 | 正式内容/数值、具体工艺/操作、制度技术及实测后置 |
| [修炼与功法成长](baselines/CULTIVATION_GROWTH_REVIEW.md) | M073，CG-01—12：阶段、学法、不同道路、突破恢复与长期人生 | 正式内容/参数、操作/技术/首版和实际验证另定 |
| [整体玩法整合](baselines/GAMEPLAY_INTEGRATION_REVIEW.md) | M070，GI-01—10：长期人生、玩法联系、成长与整体衔接 | 不是全部内容、代码或体验完成 |
| [系统总体](baselines/REVIEW_OVERVIEW.md) | M049，R01—R32及相应总体方案 | 单列候选、正式内容与参数另定 |
| [世界底层](baselines/WORLD_FOUNDATIONS_REVIEW.md) | M053，28项方向，含M051先确认WF-001 | 样区/案例数值、具体方法与实测另定 |
| [代表玩法细则](baselines/REPRESENTATIVE_REVIEW.md) | M060，RR-01—09 | 正式名称、S0/S1/B0/L0输入及交互/体验后置 |

## 世界规则正文

| 文件 | 职责 |
|---|---|
| [能源与物质](world/WORLD_FOUNDATIONS.md) | 灵气、供能、转化、储能和实际来源 |
| [生命与意识](world/LIFE_AND_CONSCIOUSNESS.md) | 载体、主体连续性、成长来源和寿命 |
| [能力尺度与高阶](world/POWER_AND_WORLD_LIMITS.md) | 五行、结构成长、领域、天道、时空与飞升边界 |
| [地理与社会循环](world/WORLD_CYCLES.md) | 地域、生态、生产、制度和长期后果 |
| [世界与时间](world/WORLD_AND_TIME.md) | 原W保持，RC-05—08补探索、旅行/加速与长活动规则，待审 |

## 系统正文

| 文件 | 职责与未定项 |
|---|---|
| [核心循环](systems/CORE_LOOP.md) | CL-001—008及活动联系，逐项确认历史保留 |
| [跨系统约束](systems/SYSTEM_CONTRACTS.md) | 原约束保持，RC-21/22补争夺交接与数值阶段条件，待审 |
| [角色创建](systems/CHARACTER_CREATION.md) | 原CC保持，RC-01—04补创建/回改/预算/未知模式/开局，待审；正式名录与点数未定 |
| [人物十层结构](systems/CHARACTER_MODEL.md) | 玩家/NPC共用人物职责；心理字段与机制未全部确定 |
| [修炼与功法成长](systems/PROGRESSION_AND_RESEARCH.md) | P-01—07保持，CG-01—12已于M073通过；正式内容/参数后置 |
| [能力运用与战斗](systems/ABILITIES_AND_COMBAT.md) | AC/CB已通过，RC-23补命中/损伤/资源表达规则，待审；正式法门/数值/操作技术后置 |
| [资源、生产与居所](systems/RESOURCES_AND_FACILITIES.md) | 原RF保持，RP-01—14已于M076通过；正式内容/数值/操作技术后置 |
| [人物交往与组织](systems/NPC_AND_SOCIETY.md) | N/SO已通过，RC-18—20补认识/记忆情绪/计划更新规则，待审；具体框架/数值算法、实证与规模后置 |
| [追求与呈现](systems/INTERFACE_AND_PRESENTATION.md) | 原I保持，RC-09—12补追求记录、预览执行、暂停与保存规则，待审；视觉与键位后置 |
| [死亡与延续](systems/DEATH_AND_CONTINUITY.md) | 原确认保持，RC-13—17补状态/争夺/适应/结束，待审；DC-002/004仍倾向，RC-14明确推荐采纳但未通过 |
| [修真叙述规范](NARRATIVE_STYLE.md) | 叙述与内部说明的用语边界，不凭名称增加新规则 |

## 代表细则与说明性案例

以下正文对应的RR细则已于M060通过；其中具体人物、地点、时段和数值仍是案例，不等于正式世界内容。

| 文件 | 用途 |
|---|---|
| [探索、研究与合作](representative/REPRESENTATIVE_PLAY.md) | 同一处境下的选择、分工与后果 |
| [方法、器物与活动](representative/REPRESENTATIVE_METHODS.md) | 方法细则、制作研究及S0/S1内部核对输入 |
| [修炼与突破](representative/CULTIVATION_BREAKTHROUGH.md) | 一种结构成长、过程阶段、适应与停止边界 |
| [连续经历与节奏](representative/CONTINUOUS_PLAY.md) | 同一人物的活动组合、资源/机会结转与L0案例 |
| [代表地域草案](representative/WORLD_REGION_DRAFT.md) | 说明性地域与人物条件，不是正式地图/人口表 |

## 后续设计与尚未定稿

| 主题 | 当前需要补的内容 | 推进边界 |
|---|---|---|
| 成长正式内容 | 正式境界、灵根、功法、药物与各族身体、寿命/增长曲线 | CG规则已通过，不等于正式内容库或参数完成 |
| 创建与正式世界内容 | 族群/境界/地域/历史、身体与生命史、预算及具体资质方案 | 已通过分类与方向，具体内容需统一创作审阅 |
| 能力、生产与社会内容 | CB/RP/SO规则已通过，具体法门、工艺、人物/组织/制度内容另定 | 设计通过不等于全部内容与心理算法定稿，不继续纸面功能测试 |
| 操作、技术与制作 | 输入/界面、引擎、实施规格、首版及资产/机器条件 | 另行明确；功能正确性在相应代码存在后检验，性能/乐趣需实际证据 |
| NPC心理与规模 | 具体认知/评价机制、未知同源风险、规模与精度方案 | 见[研究索引](../research/README.md)，不把候选或旧实验当作基线实现 |

当前先统一审阅M081机制修订与RC显式选择，再按[RC-22](systems/SYSTEM_CONTRACTS.md#rc-22规则完善与进入数值阶段的条件)及MD-17逐主题判断相应数值条件。MD-16只提供少量待审必要参照，不代表全族群/高阶已完成；正式地图、全内容库、心理/规模实验、技术/首版和编码不自动启动。

旧42项问题及84条映射已合并到[历史覆盖记录](../archive/design_process/REVIEW_COVERAGE.md)；停止推进的卡片、局部走查和检视稿见[过程归档](../archive/design_process/README.md)。它们可追溯，不是当前待办或本轮审核前置。
