# 历史归档索引

更新：2026-10-20，M071。这里保留历史来源与独有记录，文中的状态和下一步按撰写时理解；不代表当前待办、已确认需求或实现功能。当前设计见[设计索引](../design/README.md)。

## 分类

| 分类 | 内容 | 当前地位 |
|---|---|---|
| [设计过程](design_process/README.md) | 原问题/覆盖记录、旧世界参考、纸面走查、卡片与局部检视 | 参考，不作为整体审阅前置；不自动恢复局部测试 |
| [阶段任务](tasks/README.md) | 前轮任务范围、分工、审核及同步实证 | 历史，当前状态以BACKLOG与最新确认登记为准 |
| [早期游戏设计](early_design/game_design.md) | 原始2D、全员LLM等早期想法 | 不作为当前产品承诺 |
| [早期开发规划](early_design/development_plan.md) | 早期版本路线和技术计划 | 不沿用为新产品工期/首版 |
| [原世界观](early_design/physics_cultivation.md) | 世界设定、灵感和旧数值 | 专题参考，旧种族分类/数值不自动生效 |
| [旧机制检查](engineering/MECHANISM_AUDIT_20261003.md) | 2026-10-03当时工程缺口 | 现有落实情况以任务表和代码为准 |

## M071分类与合并

文件名保留，主要迁移规则如下；Git提交的重命名记录可逐文件追溯。

| 原位置 | 当前位置 |
|---|---|
| docs/PRODUCT_DEFINITION.md、PRODUCT_BRIEF.md | docs/product/ |
| docs/design下四份审核入口 | docs/design/baselines/ |
| docs/design下世界/系统正文 | docs/design/world/、systems/ |
| docs/design下热路/成长/连续经历及样区 | docs/design/representative/；对应M060细则仍已通过，案例仍未定稿 |
| docs/design下交互/检视/旧参考与validation/interaction | docs/archive/design_process/；真实评价实验报告转docs/research/ |
| docs/tasks/ | docs/archive/tasks/；当前无另建活动任务卡 |
| docs/contracts、specs、releases、decisions | docs/prototype/下同名分类 |
| docs/DEVELOPMENT_WORKFLOW.md、BACKUP.md | docs/project/ |

**合并删除：**`docs/design/OPEN_QUESTIONS.md`的完整问题正文已并入[历史覆盖记录的原问题提纲](design_process/REVIEW_COVERAGE.md#原问题提纲)，删除独立重复文件。现行待定事项只在[设计索引](../design/README.md#后续设计与尚未定稿)组织，不再让旧问题表充当当前清单。

PROJECT_LOG历史里程碑保留原决定、原话与发生时状态，只修正Markdown链接目标；其中行内旧路径仍指当时位置。归档卡片/报告同样只调整引用，未把作者推演改成真实玩家数据或提升确认范围。独有审核/原始观察和研究记录未删除。旧世界观目录的11处失效章节锚点已按原有标题修正，只改链接，不改旧设定。

## 更早的合并记录

- 原七份分题提纲曾合并为OPEN_QUESTIONS；本轮再与覆盖记录合并，原问题仍可在上方找到。
- 原01_PLAYER_EXPERIENCE、09_CHARACTER_MODEL、10_EVENT_APPRAISAL分别演进为当前[创建](../design/systems/CHARACTER_CREATION.md)、[人物模型](../design/systems/CHARACTER_MODEL.md)与[心理研究草案](../research/EVENT_APPRAISAL.md)。
- 原AI_WORKFLOW已合入[统一流程](../project/DEVELOPMENT_WORKFLOW.md)；评价实验源码只维护在[研究目录](../../research/experiments/appraisal/README.md)，不重复保存ZIP、日志和设计副本。

整理前文件可由提交c725bc3恢复；本轮保存与独立恢复实证见`.backups/M071-receipt.json`。不包含玩家存档或凭据。
