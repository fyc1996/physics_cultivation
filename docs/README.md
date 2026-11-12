# 项目文档导航

按查阅目的进入对应目录。阶段复盘与实施记录由开发文档索引汇总。

## 文档分类

| 目录 | 查阅内容 |
|---|---|
| [产品与系统设计](product/README.md) | 产品范围、世界观、玩法规则与验收标准 |
| [游戏内容与实例](game_content/README.md) | 功法、地区、资源、数值、配置和独立体验情境 |
| [美术设计与参考](art/README.md) | 美术风格、场景空间设计和概念图 |
| [技术文档](technical/README.md) | 架构研究、原型与程序接口、模型说明、分类实测和证据 |
| [开发记录与计划](development/README.md) | 阶段复盘、设计审查、实施计划、阶段方案和执行账本 |
| [原著研究](literature/fanren/README.md) | 原著设定、考证资料、证据与覆盖范围 |

## 按工作目的阅读

| 目的 | 建议顺序 |
|---|---|
| 首次了解项目 | [产品定义](product/PRODUCT_DEFINITION.md) → [世界观](product/GAME_WORLDVIEW.md) → [核心系统](product/systems/README.md) |
| 查阅开发进展与历史 | [开发记录索引](development/README.md) → [阶段复盘](development/STAGE_REVIEW.md)或[分类实测](technical/validation/README.md) |
| 完善玩法与规则 | [生活简化边界](product/systems/SIMULATION_SCOPE.md) → [共用数据规则](product/systems/COMMON_CONTRACTS.md) → [相关系统专题](product/systems/README.md) → [已有内容](game_content/packages/content/README.md) |
| 调整数值或验证情境 | [采用与联合校准](game_content/packages/content/JOINT_CALIBRATION_CLOSURE.md) → [内容/情境索引](game_content/packages/README.md) → [数据说明](game_content/packages/data/README.md) |
| 查阅美术视觉要求 | [半写实国风风格规范](art/STYLE_GUIDE.md) |
| 接入程序 | [技术契约索引](technical/prototype/README.md) → 相关契约及对应原型README → [实际验证记录](technical/validation/README.md) |
| 以后恢复模型训练 | [模型阶段总结](technical/models/NPC_POLICY_MODEL_SUMMARY.md) → 核验原件和游戏变化 → 重新确定训练范围；当前不自动开训 |
| 追溯某个阶段为什么这样做 | [原著证据](literature/fanren/README.md)或[历史计划](development/plans/README.md)，按问题查阅 |

## 文档效力和维护

- 项目各阶段的进度和取舍见[阶段复盘](development/STAGE_REVIEW.md)，模型状态见[模型总结](technical/models/NPC_POLICY_MODEL_SUMMARY.md)。记录中的“当前”和“下一步”对应各自日期。
- 产品定义记录体验与范围；系统专题记录共用规则；具体条目和数值在game_content；美术视觉基准统一维护在art/STYLE_GUIDE.md。场景参考与制作入口见美术设计与参考索引。
- 原著事实、游戏取舍、原创扩展保持区分；有设计、有参数、有实现、有实测分别说明，不互相替代。
- 实测报告保留当时版本、范围、失败结果和原件摘要；新结果另行登记。JSON、存档、模型及代码依赖有版本绑定，整理目录时先检查引用。
- 新文档放入所属分区并更新索引，使用相对链接。产品与系统设计维护体验、规则及验收标准。阶段进度、实施变更、训练结果和实测证据归入开发记录、技术实测或对应执行账本。
- 权重、完整课程和世界轨迹有本机忽略目录，保存要求见模型总结；文档可读不等于历史实验全部可在新机器复现。
