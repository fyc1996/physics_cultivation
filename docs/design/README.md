# 第2阶段规则设计入口

更新：2026-10-22（Asia/Shanghai），M110已登记用户对M108具体内容与M109数据库方案的整体批准，DESIGN-029/030完成设计审核层；43项CN及创建/占用配套内容已拆分为84个实体迁入SQLite。规则相对稳定，具体设计可频繁调整；工作修订、批准快照和规则基线分别保存。

## 当前从哪里读

当前先读[内容库维护说明](../../content/README.md)与[当前目录](../../content/CATALOG.md)，具体设计仅在库中维护。[跨题解释](CONTENT_DESIGN.md)保留原著取舍、联系与未决范围，[M110基线](baselines/CONTENT_CATALOG_REVIEW.md)登记整体批准。规则依[系统总览](systems/README.md)与[世界规则总览](world/README.md)进入唯一正文，内容修改不暗改通用规则。

| 需要什么 | 入口与职责 |
|---|---|
| 内容数据库维护方式 | [结构与维护](CONTENT_DATABASE.md)、[操作说明](../../content/README.md)，规则/工作修订/快照/结构分别维护 |
| 当前具体内容 | [自动生成目录](../../content/CATALOG.md)，84个实体；[跨题联系与旧CN去向](CONTENT_DESIGN.md)，M110已采用首批 |
| 已采用的系统设计 | [系统总览及10份正文](systems/README.md)，NS-01—10/66项条款与明确承接的具体细则 |
| 灵气与力量、器物/阵法、符文、命牌/榜录、煞气/材料/符宝 | [灵气与器物](world/WORLD_FOUNDATIONS.md) |
| 主体连续性、成长/化形/真血/透支、器灵/傀儡/外来魔念 | [生命与成长](world/LIFE_AND_CONSCIOUSNESS.md) |
| 资质/境界/功法、术法神识、合修/传承、适应/封禁/占感/心境、高阶时空 | [修炼与能力](world/POWER_AND_WORLD_LIMITS.md) |
| 地理生态、生产分工、组织契约、制度与界域交融后果 | [生态与社会](world/WORLD_CYCLES.md) |
| 地域可达、探索同行、共同时间、旅行与长活动 | [世界与时间](world/WORLD_AND_TIME.md)；社会期限另沿[TC基线](baselines/TIME_BASIS_CLARIFICATION.md)进入唯一正文 |
| 这一批何时通过、采用什么 | [M107系统基线](baselines/SYSTEM_DESIGN_REWRITE_REVIEW.md)、[M104扩展基线](baselines/WORLD_RULE_EXTENSIONS_REVIEW.md)、[M101基线](baselines/NOVEL_INSPIRED_WORLD_RULES_REVIEW.md)，不复制232项细化 |
| 为什么这样取舍、原著候选如何处理 | [规则联系与原著取舍](world/RULE_CONNECTIONS.md)；已删除过程稿见[历史目录](../archive/README.md) |
| 完整产品、其它系统及批准历史 | [产品定义](../product/PRODUCT_DEFINITION.md)、[游戏设计索引](GAME_DESIGN_INDEX.md)，旧“下一步/可量化”不自动开工 |
| 事实/信息/中断首批审查 | [M112 / FCI-001—003](reviews/FACT_CAUSALITY_FIRST_BATCH.md)：现行规则解释、反例边界与内容/工程余项，不改正式规则 |
| 当前未决事项 | [M080产品审查](reviews/RULE_PRODUCT_AUDIT.md)的R01—03与[M092细节审查](reviews/RULE_DETAIL_EXECUTABILITY_AUDIT.md)的C01—06保留；F01已由TC处置，不自动开新工作 |
| 小说实际怎样、证据与缺口 | [原著研究](../literature/fanren/README.md)、[M102参照审查](reviews/NOVEL_REFERENCE_GAP_AUDIT.md)，独立于游戏原创与批准 |

## 来源与覆盖

M108复核既有E/NE并局部回查S1已有证据范围作为内容参照；M109/M110未新增回读、证据条目、章号覆盖统计或修改研究正文。研究主稿52条/E表114项、NE札记26项与累计158章号局部回读保持，不宣称全书核尽。用户“仙界篇”为TXT第十一卷《真仙降世》2171—2446共276章，主E表18章局部证据、M102另8章相关段落回读；M097独立续作仅额外参考、暂不展开。原著RESEARCH-002整批待审状态不升级。

## 当前边界

完整单机PC第三人称3D开放世界沙盒修仙RPG愿景保持：多地域、多种族、凡人到高阶、个人与组织、能力研究、生产与建造。本轮采用首批具体内容与数据库方案并完成资料工具/迁移；完整正式名录、地图、逐动作流程、算法、游戏数值、引擎、首版或游戏/实验代码未自动启动；旧案例参数不升级，不恢复逐动作卡片和纸面功能测试。旧0.3运行时代码已删除，[原型资料](../archive/README.md#cleanup-20261025)仅供历史追溯；现行工具维护内容与项目记录，规则获批和文档检查不等于新世界运行或体验验证。

接续见[HANDOFF](../HANDOFF.md)，任务见[BACKLOG](../BACKLOG.md)，历史见[PROJECT_LOG](../../PROJECT_LOG.md)。
