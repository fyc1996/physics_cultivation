# 系统设计总览与原著参照

更新：2026-10-22（Asia/Shanghai），M107。用户在完整稿交付后明确“审核通过”，**NS-01—10及66项活动条款已采用，DESIGN-028完成设计审核层**。批准范围见[审核基线](../baselines/SYSTEM_DESIGN_REWRITE_REVIEW.md)。M106当时待审的事实保留在日志与Git历史。

## 定位与阅读

M110后续：M108的43项具体内容和M109数据库方案均通过，具体设计已迁入[SQLite内容库](../../../content/README.md)，阅读见[生成目录](../../../content/CATALOG.md)。通用规则/系统职责保持相对稳定，具体内容可频繁修改并保存工作修订；[跨题解释](../CONTENT_DESIGN.md)与[M110基线](../baselines/CONTENT_CATALOG_REVIEW.md)分别保留联系和通过范围。下方原著参照与采用取舍保持。

[已通过世界规则](../world/README.md)约束世界里什么能够发生；系统正文说明人物如何取得条件、开展活动、受到干扰、停止并留下后果。原著提供有出处的现象和联系，具体组织、修改与扩展属于本游戏的设计。

本目录10份正文维护唯一的NS活动条款和明确承接的具体细则。本页只维护导航、原著对应及取舍，不重复66项正文；旧总体表述与逐批状态说明已归并，旧编号和定位继续可追溯。十层、PD、研究双参与、创建与玩家自主、RC-14/17、MD-14/15及TC等批准保持，具体对应见下表与各页细则。

完整[产品愿景](../../product/PRODUCT_DEFINITION.md)保持：单机PC第三人称3D开放世界沙盒修仙RPG，键鼠与手柄，多地域、多种族、未入修行至高阶、个人与组织、能力研究、生产与建造。本次完成系统层审核与归并，不自动启动正式名录、地图、逐动作脚本、算法、游戏数值、引擎、首版或代码。

| 编号 | 唯一系统正文 | 活动条款数 |
|---|---|---|
| [NS-01](CORE_LOOP.md#ns-01) | [修仙人生与活动联系](CORE_LOOP.md#ns-01) | 6 |
| [NS-02](CHARACTER_CREATION.md#ns-02) | [角色创建与入世](CHARACTER_CREATION.md#ns-02) | 6 |
| [NS-03](CHARACTER_MODEL.md#ns-03) | [人物、身体与认识](CHARACTER_MODEL.md#ns-03) | 6 |
| [NS-04](PROGRESSION_AND_RESEARCH.md#ns-04) | [修炼、成长与传承](PROGRESSION_AND_RESEARCH.md#ns-04) | 8 |
| [NS-05](ABILITIES_AND_COMBAT.md#ns-05) | [术法、御器、战斗与研究](ABILITIES_AND_COMBAT.md#ns-05) | 8 |
| [NS-06](RESOURCES_AND_FACILITIES.md#ns-06) | [资源、工艺、饲育与居所](RESOURCES_AND_FACILITIES.md#ns-06) | 8 |
| [NS-07](NPC_AND_SOCIETY.md#ns-07) | [交往、同伴与组织](NPC_AND_SOCIETY.md#ns-07) | 6 |
| [NS-08](INTERFACE_AND_PRESENTATION.md#ns-08) | [操作、消息与可知反馈](INTERFACE_AND_PRESENTATION.md#ns-08) | 6 |
| [NS-09](DEATH_AND_CONTINUITY.md#ns-09) | [伤损、死亡与主体延续](DEATH_AND_CONTINUITY.md#ns-09) | 6 |
| [NS-10](SYSTEM_CONTRACTS.md#ns-10) | [时间、供给与跨系统约束](SYSTEM_CONTRACTS.md#ns-10) | 6 |

## 原著参照与性质

以下是本批重写实际使用的既有证据入口，不是重新通读原著的声明。复核的是已维护的RULES/E/NE资料；未新增原著章号覆盖，主稿52条、114项E、26项NE及累计158章号局部回读保持。主文本为用户TXT本传；第十一卷《真仙降世》仍属本传，独立续作、动画和游戏改编不参与本轮补机制。

**原著事实与判断**只在本节及所链研究页成立，叙述性质和限制不能省略；**NS条文全部是已采用的游戏设计**，即使有原著对应，也不冒称原文明说。标为“缺口”的内容保持未证，不由本次设计反向补证。

| 参照 | 已核资料与性质 | 本次设计取用与边界 |
|---|---|---|
| NR-01 功法与施法 | 第7章同诀不同结果、运功承受；第67章已有法力仍需学法术：[E-0007](../../literature/fanren/EVIDENCE.md#e-0007)、[E-0067](../../literature/fanren/EVIDENCE.md#e-0067)，事件/人物误认分开 | 分开资质、所学、运转与施用；不让得到口诀等于学会全部招式 |
| NR-02 成长与稳固 | 第215章炼丹与筑基、第217章剑诀前提、第235章服丹炼化、第398章结丹未稳：[E-0215](../../literature/fanren/EVIDENCE.md#e-0215)、[E-0217](../../literature/fanren/EVIDENCE.md#e-0217)、[E-0235](../../literature/fanren/EVIDENCE.md#e-0235)、[E-0398](../../literature/fanren/EVIDENCE.md#e-0398) | 参考成长的准备、形成与稳固；不普及韩立的药量、材料供应或成功次数 |
| NR-03 资质与多道路 | 第127章少年解释灵根；第1196章天澜分身谈炼体；第1267章凡人灵具：[E-0127](../../literature/fanren/EVIDENCE.md#e-0127)、[E-1196](../../literature/fanren/EVIDENCE.md#e-1196)、[E-1267](../../literature/fanren/EVIDENCE.md#e-1267) | 人物说明与灵具事件分别保留；游戏不以单一灵根门槛封尽所有生命，雷/冰组合版本冲突不在此定表 |
| NR-04 器物与借用 | 第148章器物/储物介绍、第164章符宝说明、第226章残版阵器、第872章虚天鼎经文：[E-0148](../../literature/fanren/EVIDENCE.md#e-0148)、[E-0164](../../literature/fanren/EVIDENCE.md#e-0164)、[E-0226](../../literature/fanren/EVIDENCE.md#e-0226)、[E-0872](../../literature/fanren/EVIDENCE.md#e-0872) | 区分持有、驱使、培炼、预制和自行设计；不套统一品级、继承损失或专属口诀门槛 |
| NR-05 材料与工艺 | 第131章灵石与摊位、第138章制符材料/经验、第215章连续材料供应；地域妖丹路线：[E-0131](../../literature/fanren/EVIDENCE.md#e-0131)、[E-0138](../../literature/fanren/EVIDENCE.md#e-0138)、[NE-04](../../literature/fanren/GAP_EVIDENCE.md#ne-04) | 参考供应、损耗和工艺学习；摊位报价、人物经验及主角材料条件不作全界定值 |
| NR-06 洞府与通路 | 第220章灵眼叙述、第271章残阵/典籍防护、第1320章当地灵地制度、第1326章洞府药园虫室：[E-0220](../../literature/fanren/EVIDENCE.md#e-0220)、[E-0271](../../literature/fanren/EVIDENCE.md#e-0271)、[E-1320](../../literature/fanren/EVIDENCE.md#e-1320)、[E-1326](../../literature/fanren/EVIDENCE.md#e-1326) | 将住所、场地、储藏、生产与通行连起来；不照搬当地地权、年限或所有传送同一防护条件 |
| NR-07 组织与谈判 | 第134/141/144章选拔、升仙令和分配争执；第641/673章高阶招揽与资源庇护：[E-0134](../../literature/fanren/EVIDENCE.md#e-0134)、[E-0141](../../literature/fanren/EVIDENCE.md#e-0141)、[E-0144](../../literature/fanren/EVIDENCE.md#e-0144)、[E-0641](../../literature/fanren/EVIDENCE.md#e-0641)、[E-0673](../../literature/fanren/EVIDENCE.md#e-0673) | 制度、名誉、资质判断和私人利益同时作用；不把宗门职位当升级必经任务或令牌当宇宙权限 |
| NR-08 生灵与器灵 | [NE-01—03](../../literature/fanren/GAP_EVIDENCE.md#ne-01)、[NE-05—12](../../literature/fanren/GAP_EVIDENCE.md#ne-05)，繁育/控制/炼血有事件与判断，银月另明言自身特殊，器灵族来历有自述 | 参照生命史、适配、关系与主体；器物成灵完整机理、普遍遗传及控制上限仍缺证 |
| NR-09 知识、特殊联系与环境 | [NE-13—24](../../literature/fanren/GAP_EVIDENCE.md#ne-13)，文字/传承、命牌后续追寻、异界任职、禁地与禁空、榜璧异象、预言报告、心境诊断、生态制度和交融预测分别标性质 | 信息所得按来源区分；传承珠机理多为韩立推断，榜璧共时事件不证明原著具有本游戏所定探测原理，预言不是完整未来 |
| NR-10 神魂与契约 | 第488章离体代价、第2189章神游看护；第2429/2430章约定和实际签约：[E-0488](../../literature/fanren/EVIDENCE.md#e-0488)、[E-2189](../../literature/fanren/EVIDENCE.md#e-2189)、[E-2429](../../literature/fanren/EVIDENCE.md#e-2429)、[E-2430](../../literature/fanren/EVIDENCE.md#e-2430)；外魔见[NE-25](../../literature/fanren/GAP_EVIDENCE.md#ne-25) | 参照离体保护、实际核约及外来侵入，人物保证与已发生效果分开；不普及神游距离、绝对契约或轮回 |

创建预算、人格参考、直接操作、暂停/存读档与呈现来自产品和游戏设计，不列为小说机制。NR是本次设计的参照导航，不新增原著证据号；相关E/NE的完整卷章、行号与性质仍唯一维护在研究目录。

<a id="legacy-map"></a>

## 对旧系统的承接与变化

旧总体CL、P、AC、RF、N、I、DC等表述由NS活动体系重组，不与新稿并列维护；CC的预算与族群分类、I的镜头/暂停/保存/可读性细则、十层及CG/CB/RP/SO、RC/MD/SR/PD/BM/OP/TC等具体细则按本表承接，原编号保留。普通身体与代表方法/器物的适用范围已说明，不能扩成全体模型。旧稿由[固定Git版本](https://github.com/fyc1996/physics_cultivation/tree/00da41ce606888d0b2c1ccc81474fc3f3622ce51/docs/design/systems)追溯，历次批准不倒改。

| 旧正文与主要依据 | 现行正文承接 | 已采用的重组、扩展或明确的变化 |
|---|---|---|
| 核心循环：CL-001—008，GI | [NS-01](CORE_LOOP.md#ns-01) | 自由人生、实际条件与研究双参与保留；将修仙生活和稳定长期经营放在活动联系中心，不围绕单一代表情境组织全体系 |
| 创建：CC-01—04、RC-01—04、PD-12 | [NS-02](CHARACTER_CREATION.md#ns-02) | 预算、经历、已知/未知资质与玩家自主保留；由具体生命史先约束身体/出身，接入异种与器物载体方向，不把它们套普通人体 |
| 人物模型：十层、MD-05—09、SR-08—10、PD | [NS-03](CHARACTER_MODEL.md#ns-03) | 十层职责与五组十五分面参考保留；把化形、真血、器灵、分支、记忆传授和有限特殊信息接入来源判断，不新增万能人格总分 |
| 成长：P-01—07、CG-01—12、MD-16、SR-01—04、BM-01—04 | [NS-04](PROGRESSION_AND_RESEARCH.md#ns-04) | 积累/突破/稳固、自稳与恢复保留；按法门与身体分路，补入完整传承、合修、真血、化形、异界适应和退出风险的活动承接 |
| 能力：AC-001—006、CB-01—15、RC-23、MD-01—04、SR-05—07、BM-05—09 | [NS-05](ABILITIES_AND_COMBAT.md#ns-05) | 预制与有限调整、研究内部、伤损和接管保留；并列不同施术/御器/阵法/遁法作用，原引热/推送/护持仅是适用范围明确的参照 |
| 生产：RF-001—007、RP-01—14、MD-12/13、SR-11/12、BM-10—14 | [NS-06](RESOURCES_AND_FACILITIES.md#ns-06) | 真实工序、维修替代、熟悉安排保留；将药材/妖丹、符箓符宝、器物/傀儡、饲育和洞府条件接成不同生产活动，不以一个引热夹代表全生产 |
| 人物社会：N-01—08、SO-01—14、RC-18—20、MD/PD/SR相关规则 | [NS-07](NPC_AND_SOCIETY.md#ns-07) | 有限认识、自主判断、关系/制度/授权区别保留；补入传承、突破资源、门派招收与庇护的实质联系，以及灵兽/器灵等独立主体关系 |
| 呈现：I-01—07、RC-09—12、MD-10/11、OP-01—12 | [NS-08](INTERFACE_AND_PRESENTATION.md#ns-08) | 第三人称、双输入、暂停、持续意图与认识反馈保留；表达范围扩至御器、布阵、培育、传承与特殊信息，OP旧方法不普及为全部活动通用操作 |
| 死亡：DC-001—007、RC-13—17、MD-14/15 | [NS-09](DEATH_AND_CONTINUITY.md#ns-09) | 原主体终结/无自动记忆、局部控制及玩家继续方式均保持；把外来魔念、器灵换寄身、命牌和记忆传承纳入同一救治/争夺/延续联系 |
| 共同约束：RC-21/22、MD-17、SR-13—15、TC-01—05 | [NS-10](SYSTEM_CONTRACTS.md#ns-10) | 资源时间与有限认识、期限计时保持；补明跨界适应、交融遗留和真实技术进步怎样共同改变活动，不借新系统各算一份世界 |

<a id="novel-activity-map"></a>

## 补充原著主题怎样进入系统活动

本表展开NR-08/09等复合参照，便于核对新增世界规则有没有真正进入系统。章号只定位既有札记，性质、原始行号、适用条件与缺口仍以所链NE为准，不表示这里列的每章均已全章读完。

| 原著主题与章节依据 | 现行正文中的具体活动承接 |
|---|---|
| [NE-01 繁育与成熟，522/1357章](../../literature/fanren/GAP_EVIDENCE.md#ne-01) | [NS-06.7](RESOURCES_AND_FACILITIES.md#ns-06-7)饲育、孵化、催育与成长分开，[NS-03.6](CHARACTER_MODEL.md#ns-03-6)主体与经历 |
| [NE-02 驭兽与控制负担，522/1373/1328章](../../literature/fanren/GAP_EVIDENCE.md#ne-02) | [NS-05.3](ABILITIES_AND_COMBAT.md#ns-05-3)多处控制，[NS-07.5](NPC_AND_SOCIETY.md#ns-07-5)训练、关系与约束变化 |
| [NE-03 化形，520章](../../literature/fanren/GAP_EVIDENCE.md#ne-03) | [NS-04.6](PROGRESSION_AND_RESEARCH.md#ns-04-6)身体变化与适配，[NS-02.1](CHARACTER_CREATION.md#ns-02-1)/03.2不同生命形式 |
| [NE-04 地域妖丹路线，377章](../../literature/fanren/GAP_EVIDENCE.md#ne-04) | [NS-06.1](RESOURCES_AND_FACILITIES.md#ns-06-1)/06.4/06.5材料取得、丹药工艺与替代 |
| [NE-05 真血与跨族改法，1425/1760章](../../literature/fanren/GAP_EVIDENCE.md#ne-05) | [NS-04.6](PROGRESSION_AND_RESEARCH.md#ns-04-6)取得、炼化与激发分开，[NS-03.2](CHARACTER_MODEL.md#ns-03-2)身体改变 |
| [NE-06 精血与真元透支，605/901章](../../literature/fanren/GAP_EVIDENCE.md#ne-06) | [NS-04.7](PROGRESSION_AND_RESEARCH.md#ns-04-7)实际损耗与恢复，[NS-09.1](DEATH_AND_CONTINUITY.md#ns-09-1)危急救护 |
| [NE-07 煞气转用，915章](../../literature/fanren/GAP_EVIDENCE.md#ne-07) | [NS-06.1](RESOURCES_AND_FACILITIES.md#ns-06-1)危险材料来源、[NS-04.6](PROGRESSION_AND_RESEARCH.md#ns-04-6)方法适配与[NS-10.5](SYSTEM_CONTRACTS.md#ns-10-5)处理后果，不普及原著特定法门 |
| [NE-08 合修与特定赠予，244/1157/587章](../../literature/fanren/GAP_EVIDENCE.md#ne-08) | [NS-04.6](PROGRESSION_AND_RESEARCH.md#ns-04-6)共同运转与单向取得，[NS-07.5](NPC_AND_SOCIETY.md#ns-07-5)关系不等于服从 |
| [NE-09 器灵诉求与寄身，616章](../../literature/fanren/GAP_EVIDENCE.md#ne-09) | [NS-07.5](NPC_AND_SOCIETY.md#ns-07-5)器灵合作/离开，[NS-09.5](DEATH_AND_CONTINUITY.md#ns-09-5)载体迁移与身份 |
| [NE-10 傀儡材料与分神，684/968章](../../literature/fanren/GAP_EVIDENCE.md#ne-10) | [NS-05.3](ABILITIES_AND_COMBAT.md#ns-05-3)控制与自动/自主，[NS-06.4](RESOURCES_AND_FACILITIES.md#ns-06-4)器物工艺条件 |
| [NE-11 炼尸与遗体，64/1147章](../../literature/fanren/GAP_EVIDENCE.md#ne-11) | [NS-09.1](DEATH_AND_CONTINUITY.md#ns-09-1)/09.5遗体、可恢复主体与重建不同，不把材料活动判作本人复生 |
| [NE-12 器物成灵，1833/2262/1301章](../../literature/fanren/GAP_EVIDENCE.md#ne-12) | [NS-02.1](CHARACTER_CREATION.md#ns-02-1)可成立生命起点，[NS-03.3](CHARACTER_MODEL.md#ns-03-3)/07.5自主生命；形成机理不冒称已查清 |
| [NE-13 特殊文字，1164章](../../literature/fanren/GAP_EVIDENCE.md#ne-13) | [NS-04.2](PROGRESSION_AND_RESEARCH.md#ns-04-2)学习/翻译/理解，[NS-08.4](INTERFACE_AND_PRESENTATION.md#ns-08-4)资料与知识记录 |
| [NE-14 传承珠，1291章](../../literature/fanren/GAP_EVIDENCE.md#ne-14) | [NS-04.2](PROGRESSION_AND_RESEARCH.md#ns-04-2)特殊传授与本人适配，[NS-03.3](CHARACTER_MODEL.md#ns-03-3)/09.5记忆与主体分别判断 |
| [NE-15 命牌追寻，1984/2430/2432章](../../literature/fanren/GAP_EVIDENCE.md#ne-15) | [NS-08.5](INTERFACE_AND_PRESENTATION.md#ns-08-5)有限线索与搜寻，[NS-09.6](DEATH_AND_CONTINUITY.md#ns-09-6)死亡消息与遗产认识 |
| [NE-16 异界适应与任职，1317/1318章](../../literature/fanren/GAP_EVIDENCE.md#ne-16) | [NS-05.6](ABILITIES_AND_COMBAT.md#ns-05-6)/10.5跨界适应，[NS-07.3](NPC_AND_SOCIETY.md#ns-07-3)当地供给/制度；不照搬固定服役出路 |
| [NE-17 禁地窗口，160章](../../literature/fanren/GAP_EVIDENCE.md#ne-17) | [NS-05.4](ABILITIES_AND_COMBAT.md#ns-05-4)/05.6封禁、实际开放与准入，[NS-08.4](INTERFACE_AND_PRESENTATION.md#ns-08-4)过时路线 |
| [NE-18 禁空差异，390/2443章](../../literature/fanren/GAP_EVIDENCE.md#ne-18) | [NS-05.4](ABILITIES_AND_COMBAT.md#ns-05-4)/05.6分作用处理封锁，不按地点名封尽所有行动 |
| [NE-19 榜璧远感，1328章](../../literature/fanren/GAP_EVIDENCE.md#ne-19) | [NS-08.5](INTERFACE_AND_PRESENTATION.md#ns-08-5)异常显现与所得信息，[NS-10.4](SYSTEM_CONTRACTS.md#ns-10-4)再经消息传播进入组织认识 |
| [NE-20 占卜线索，1360章](../../literature/fanren/GAP_EVIDENCE.md#ne-20) | [NS-08.5](INTERFACE_AND_PRESENTATION.md#ns-08-5)有来源线索、预测与调查，[NS-03.4](CHARACTER_MODEL.md#ns-03-4)不免费补全真相 |
| [NE-21 功法改变心境，2147章](../../literature/fanren/GAP_EVIDENCE.md#ne-21) | [NS-04.7](PROGRESSION_AND_RESEARCH.md#ns-04-7)改修/退出/恢复，[NS-03.5](CHARACTER_MODEL.md#ns-03-5)实际影响与玩家选择 |
| [NE-22 兽潮与族约，1276章](../../literature/fanren/GAP_EVIDENCE.md#ne-22) | [NS-07.6](NPC_AND_SOCIETY.md#ns-07-6)公共事务、生态与协议，[NS-06.1](RESOURCES_AND_FACILITIES.md#ns-06-1)采集后果 |
| [NE-23 凡俗与共同社会，390/2443章](../../literature/fanren/GAP_EVIDENCE.md#ne-23) | [NS-01.3](CORE_LOOP.md#ns-01-3)生计与工艺人生，[NS-07.6](NPC_AND_SOCIETY.md#ns-07-6)普通社会及制度变化 |
| [NE-24 界域交融，1766/1833章](../../literature/fanren/GAP_EVIDENCE.md#ne-24) | [NS-07.6](NPC_AND_SOCIETY.md#ns-07-6)组织迁徙/利益，[NS-10.5](SYSTEM_CONTRACTS.md#ns-10-5)通路、环境与遗留 |
| [NE-25 外来魔念，1860/1988/2181/2183章](../../literature/fanren/GAP_EVIDENCE.md#ne-25) | [NS-09.3](DEATH_AND_CONTINUITY.md#ns-09-3)侵入与救护，[NS-04.7](PROGRESSION_AND_RESEARCH.md#ns-04-7)内在失稳与外部主体区别 |
| [NE-26 符宝，164章](../../literature/fanren/GAP_EVIDENCE.md#ne-26) | [NS-05.2](ABILITIES_AND_COMBAT.md#ns-05-2)预制借用、[NS-06.4](RESOURCES_AND_FACILITIES.md#ns-06-4)制作与[NS-06.8](RESOURCES_AND_FACILITIES.md#ns-06-8)量产后果 |

表中有些活动沿已有框架深化，有些新增系统层承接；不能据此声称26项都是全新机制，或原著每一种现象都必须单设一个系统。

## 与未决事项的关系

[M080的R01—03](../reviews/RULE_PRODUCT_AUDIT.md)仍需内容、定参和实证，本次系统设计只在系统设计中承接：长活动安排真实联络/供养/关系，成熟生产允许改变生活，新增状态必须服务选择和后果。不能据此宣称消除错失压力、证明长期经济稳定或制作性能。

[M092的C01—06](../reviews/RULE_DETAIL_EXECUTABILITY_AUDIT.md)仍是按主题补具体内容的要求。本次系统设计给出生命起点、方法/工艺、事务与环境怎样选入系统，不冒称全部族群、身体、法门、动作占用、医学、政体、配方和地图都已齐全；F01计时问题已由TC处置，不重开为待审。DESIGN-003/010、VALID-001、RESEARCH-001/002等旧状态不升级。

原著缺口同样保留：器物成灵、传承珠与榜录的完整机理、完整遗传/跨族适配、各类契约与特殊空间的普遍边界、全部配方和族群生命史，均未由本批资料穷尽。本次系统设计的有界扩展是游戏选择，不等于补出小说真相。
