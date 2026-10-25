# 项目文档索引

更新：2026-10-22，M110已登记用户对M108具体内容与M109数据库方案的整体批准，DESIGN-029/030完成设计审核层；43项CN及创建/占用配套内容已拆分为84个实体迁入SQLite。规则相对稳定，具体设计可频繁调整；工作修订、批准快照和规则基线分别保存。

[仓库结构与迁移说明](project/REPOSITORY_LAYOUT.md)解释代码、原型资源与正式设计库的分工。

## 从哪里开始

- [内容库维护](../content/README.md)及[生成目录](../content/CATALOG.md)：当前84个具体实体，SQLite维护、SQL/阅读页生成；[结构与职责](design/CONTENT_DATABASE.md)说明三种版本。
- [具体内容跨题解释](design/CONTENT_DESIGN.md)：原著取舍、跨题联系、未决范围与旧CN去向；[M110基线](design/baselines/CONTENT_CATALOG_REVIEW.md)登记整体通过。
- [系统设计总览](design/systems/README.md)：10份已采用正文、原著对应、旧条款承接与变化；[M107基线](design/baselines/SYSTEM_DESIGN_REWRITE_REVIEW.md)登记本批批准范围。
- [原著研究](literature/fanren/README.md)：规则精要、章节证据、实际覆盖与缺口；主文本为用户上传TXT，本传与仙界篇分开。
- [世界规则总览](design/world/README.md)：五份正文、完整编号、术语和跨题联系。
- [当前设计入口](design/README.md)：世界规则、联系说明、原著研究与其它游戏设计分流。
- [游戏设计索引](design/GAME_DESIGN_INDEX.md)：M107现行系统、M101/M104世界规则与M049—M094批准历史，按唯一正文导航；旧推进语句不自动开工。
- [产品定义](product/PRODUCT_DEFINITION.md)：3D开放世界沙盒修仙RPG定位与完整长期愿景，本轮取舍已结合，完整愿景不缩减。
- 接续见[HANDOFF](HANDOFF.md)，状态见[BACKLOG](BACKLOG.md)，历史依据见[PROJECT_LOG](../PROJECT_LOG.md)。

## 分类与边界

| 分类 | 内容与入口 | 使用边界 |
|---|---|---|
| 原著研究 | [凡人原著规则](literature/fanren/README.md)及[上传TXT](《凡人修xian传》作者：忘语.txt) | 独立的小说资料和提炼；不把游戏/动画、旧规则或M109当原著事实 |
| 产品 | [产品定义](product/PRODUCT_DEFINITION.md)、[产品补充](product/PRODUCT_BRIEF.md) | 定位和长期愿景保留，不反推小说设定 |
| 游戏设计 | [世界规则总览](design/world/README.md)、[扩展基线](design/baselines/WORLD_RULE_EXTENSIONS_REVIEW.md)、[设计索引](design/GAME_DESIGN_INDEX.md) | GW-01—42已采用、细化唯一归并；旧批准与后置边界保持，旧推进语句不自动开工 |
| 项目协作 | [项目资料](project/README.md) | 工作、保存和协作，不维护第二份规则正文 |
| NPC研究 | [研究索引](research/README.md) | 候选和旧实验；当前不启动心理/规模研究 |
| 原型历史 | [0.3资料](archive/README.md#cleanup-20261025) | 只保留已删除二维原型的规格与结果，不是当前运行时、原著证据或最终产品范围 |
| 历史 | [历史目录](archive/README.md) | 过程全文固定到清理前Git版本，当前树只保留目录；不作推进或审核门槛 |

规则、证据、覆盖各有唯一职责；索引只导航，HANDOFF只写当前，PROJECT_LOG保存历史。新研究补入同一正文，不逐轮复制同权报告。原始小说不擅自校改；发现差异记录来源和定位，未核实的不补造解释。
