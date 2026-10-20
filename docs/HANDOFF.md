# 当前接续

更新：2026-10-20，M077。用户在RP通过后要求“继续”，本轮完成人物交往、合作与组织生活SO-01—14整批细化，待统一审阅。CB-01—15仍待审；不写游戏或实验代码，不选引擎或首版。

## 最新指令与完成内容

在现有人物与社会正文新增SO-01—14，覆盖完整人物生活、交谈/消息/关系/师友同伴、共同计划/履约/分歧修复、身份/加入退出/职位掌事、委派报告/公共供给/组织更替与长期世界/便利。短审阅页只导航，DESIGN-015待验证（等统一设计审核）；无重复规则正文、逐动作脚本或功能测试报告，M001—M076保留发生时历史。

本轮只细化交往合作与组织玩法，不锁人格/心理/记忆/信念字段、阈值和算法；未知同源问题、NPC规模/远近精度仍后置，DESIGN-003/RESEARCH-001不因此完成。CB/DESIGN-013仍待审，稿件不改，不将本次继续记为通过。

已有基线是M049总体、M053世界、M060代表细则、M070整体玩法GI-01—10、M073成长CG-01—12及M076资源生产/居所RP-01—14；DESIGN-007/008/009/011/012/014完成设计审核层。正式内容、参数、操作、技术/首版与实测继续后置，DC-002/004仍倾向。完整长期愿景保持。

## 接着读什么

1. 本轮先读[交往合作与组织审阅入口](design/reviews/SOCIAL_ORGANIZATION_REVIEW.md)，十四行各跳到[唯一正文](design/systems/NPC_AND_SOCIETY.md)的SO细节。N与原基线保持，新SO待审；整批交付后按用户意见修订，不自动通过或开启新批次/制作。
2. [能力与战斗审阅入口](design/reviews/ABILITY_COMBAT_REVIEW.md)仍待用户审阅，CB与SO分别登记。RP与CG已通过，见[资源居所基线](design/baselines/RESOURCE_PRODUCTION_REVIEW.md)和[成长基线](design/baselines/CULTIVATION_GROWTH_REVIEW.md)，不重复等待。
3. 整体联系需要时读[GI基线](design/baselines/GAMEPLAY_INTEGRATION_REVIEW.md)，分类与后续事项见[设计索引](design/README.md)，状态/历史见[BACKLOG](BACKLOG.md)与[PROJECT_LOG](../PROJECT_LOG.md)。

## 不能误接的旧工作

M061—M068的[过程材料](archive/design_process/README.md)与[阶段任务](archive/tasks/README.md)只供追溯，不是当前推进或审核门槛，不自动扩卡/写制造脚本/做纸面功能测试。DESIGN-010/VALID-001仍待验证；真实首卡无场景选择，原话与状态保存在过程归档，不恢复为当前任务。

当前程序仍为Python标准库HTTP+Canvas的0.3二维原型，48×48、6个规则NPC；现有单槽保存版本2可迁移版本1，无自动保存，启动需手动加载。[原型资料](prototype/README.md)只对应现有程序，不限制新产品。

[研究材料](research/README.md)是候选机制与原实验，未知同源风险/规模问题未解决；不默认启动NPC研究。旧83项回归只支持既有程序，功能性验证待对应代码实现后进行。

## 保存与边界

M076审核登记已随1c6d549正常同步，分类继续沿用。M077成稿的检查、正常同步与bundle/ZIP独立恢复实证见`.backups/M077-receipt.json`；检查仅保护记录与既有程序，不作为新NPC/社会玩法验证。真实main历史继续保留，人工snapshot分支不推送。
