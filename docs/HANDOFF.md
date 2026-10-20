# 当前接续

更新：2026-10-20，M078。用户明确“都审阅完毕了通过了”，CB-01—15与SO-01—14及对应细化已通过，DESIGN-013/015完成设计审核层。不写游戏或实验代码，不选引擎或首版。

## 最新指令与完成内容

两批完整交付后，用户明确批准全部已交付待审批次。本轮登记CB与SO通过范围、任务/索引/接续，将两份短审阅页移至基线目录；详细规则仍在原系统正文，行为规则不改。M001—M077保留发生时历史，不倒改此前待审状态。

这次批准不锁人格/心理/记忆/信念字段、阈值和算法；未知同源问题、NPC规模/远近精度仍后置，DESIGN-003/RESEARCH-001不因此完成。旧过程候选和实际验证维持原边界，不把“都通过”扩大为未列入本批审阅的旧局部稿、所有内容库或代码授权。

已有基线是M049总体、M053世界、M060代表细则、M070整体GI、M073成长CG、M076资源居所RP及M078能力战斗CB/交往组织SO；DESIGN-007/008/009/011/012/013/014/015完成设计审核层。正式内容、参数、操作、技术/首版与实测继续后置，DC-002/004仍倾向。完整长期愿景保持。

## 接着读什么

1. 本轮见[能力与战斗基线](design/baselines/ABILITY_COMBAT_REVIEW.md)和[交往合作与组织基线](design/baselines/SOCIAL_ORGANIZATION_REVIEW.md)，编号链接到各自唯一正文。两批已通过，不重复等待审核。
2. RP与CG继续已通过，见[资源居所基线](design/baselines/RESOURCE_PRODUCTION_REVIEW.md)和[成长基线](design/baselines/CULTIVATION_GROWTH_REVIEW.md)。后续按用户新指令深化尚未定稿部分，不自动开启下一批、心理实验或制作。
3. 整体联系需要时读[GI基线](design/baselines/GAMEPLAY_INTEGRATION_REVIEW.md)，分类与后续事项见[设计索引](design/README.md)，状态/历史见[BACKLOG](BACKLOG.md)与[PROJECT_LOG](../PROJECT_LOG.md)。

## 不能误接的旧工作

M061—M068的[过程材料](archive/design_process/README.md)与[阶段任务](archive/tasks/README.md)只供追溯，不是当前推进或审核门槛，不自动扩卡/写制造脚本/做纸面功能测试。DESIGN-010/VALID-001仍待验证；真实首卡无场景选择，原话与状态保存在过程归档，不恢复为当前任务。

当前程序仍为Python标准库HTTP+Canvas的0.3二维原型，48×48、6个规则NPC；现有单槽保存版本2可迁移版本1，无自动保存，启动需手动加载。[原型资料](prototype/README.md)只对应现有程序，不限制新产品。

[研究材料](research/README.md)是候选机制与原实验，未知同源风险/规模问题未解决；不默认启动NPC研究。旧83项回归只支持既有程序，功能性验证待对应代码实现后进行。

## 保存与边界

M077社会稿已随74e690a正常同步，分类继续沿用。M078审核登记的检查、正常同步与bundle/ZIP独立恢复实证见`.backups/M078-receipt.json`；检查仅保护记录与既有程序，不作为新战斗/NPC/社会玩法验证。真实main历史继续保留，人工snapshot分支不推送。
