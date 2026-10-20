# 当前接续

更新：2026-10-20，M076。用户在RP完整交付后明确“审核通过”，RP-01—14及对应资源/生产/居所细化已通过，DESIGN-014完成设计审核层。CB-01—15仍待审，不写游戏或实验代码，不选引擎或首版。

## 最新指令与完成内容

M075整批交付后，用户明确批准。本轮登记RP通过范围、任务与当前接续，将短审阅页移至基线目录；唯一规则正文仍为资源页，行为规则不改。M001—M075保留发生时历史。

本次批准只对应刚交付的RP批次。DESIGN-013仍待验证，M074的CB原稿及待审入口保持，不以RP通过追认CB。后续按用户新指令推进，不自动开启新批次或制作。

已有基线是M049总体、M053世界、M060代表细则、M070整体玩法GI-01—10、M073成长CG-01—12及M076资源生产/居所RP-01—14；DESIGN-007/008/009/011/012/014完成设计审核层。正式内容、参数、操作、技术/首版与实测继续后置，DC-002/004仍倾向。完整长期愿景保持。

## 接着读什么

1. 本轮见[资源生产与居所基线](design/baselines/RESOURCE_PRODUCTION_REVIEW.md)，十四行各跳到[唯一正文](design/systems/RESOURCES_AND_FACILITIES.md)的RP细节。本批已通过，不重复等待审核。
2. 上一批[能力与战斗审阅入口](design/reviews/ABILITY_COMBAT_REVIEW.md)仍待用户审阅，CB与RP分开登记。后续按新指令推进，不自动通过CB、选技术/首版或编码；成长体系也已通过，见[CG基线](design/baselines/CULTIVATION_GROWTH_REVIEW.md)。
3. 整体联系需要时读[GI基线](design/baselines/GAMEPLAY_INTEGRATION_REVIEW.md)，分类与后续事项见[设计索引](design/README.md)，状态/历史见[BACKLOG](BACKLOG.md)与[PROJECT_LOG](../PROJECT_LOG.md)。

## 不能误接的旧工作

M061—M068的[过程材料](archive/design_process/README.md)与[阶段任务](archive/tasks/README.md)只供追溯，不是当前推进或审核门槛，不自动扩卡/写制造脚本/做纸面功能测试。DESIGN-010/VALID-001仍待验证；真实首卡无场景选择，原话与状态保存在过程归档，不恢复为当前任务。

当前程序仍为Python标准库HTTP+Canvas的0.3二维原型，48×48、6个规则NPC；现有单槽保存版本2可迁移版本1，无自动保存，启动需手动加载。[原型资料](prototype/README.md)只对应现有程序，不限制新产品。

[研究材料](research/README.md)是候选机制与原实验，未知同源风险/规模问题未解决；不默认启动NPC研究。旧83项回归只支持既有程序，功能性验证待对应代码实现后进行。

## 保存与边界

M075资源生产稿已随144f3df正常同步，分类继续沿用。M076审核登记的检查、正常同步与bundle/ZIP独立恢复实证见`.backups/M076-receipt.json`；检查仅保护记录与既有程序，不作为新生产/经营玩法验证。真实main历史继续保留，人工snapshot分支不推送。
