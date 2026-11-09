# 项目文档导航

更新：2026-11-06。本页是项目文档总入口。先看[当前阶段](product/STAGE_REVIEW.md)，再按工作类型进入对应目录。**模型训练已暂停**，后续恢复条件见[模型总结](technical/models/NPC_POLICY_MODEL_SUMMARY.md)。

## 文档分区

| 分区 | 内容 | 入口 |
|---|---|---|
| 产品与系统设计 | 游戏体验、世界规则、人物/修行/物品/组织/行动及共用字段 | [产品导航](product/README.md) → [核心系统](product/systems/README.md) |
| 游戏内容与实例 | 具体境界寿元、功法、地区、资源工艺、代表人物与情境、采用参数 | [内容导航](game_content/README.md) → [内容配置](game_content/packages/content/README.md) |
| 美术与资产制作 | 视觉风格、山谷坊市资产清单、开发期生产管线 | [美术导航](art/README.md) |
| 技术与程序接口 | 架构研究、原型边界、模型接口、UE接入契约 | [技术导航](technical/README.md) → [原型契约](technical/prototype/README.md) |
| 模型与实测证据 | 模型能力/文件/恢复说明、各版本实际行为与性能、紧凑证据 | [模型总结](technical/models/NPC_POLICY_MODEL_SUMMARY.md)、[分类实测](technical/validation/README.md) |
| 原著研究 | 原著世界观、规则、寿元与证据覆盖；与游戏原创取舍分开 | [凡人研究](literature/fanren/README.md) |
| 实施沿革 | 历次实施计划、执行账本及阶段技术设计 | [计划索引](superpowers/plans/README.md)、[阶段方案](superpowers/specs/README.md) |

```text
docs/
├─ README.md          总导航
├─ product/           产品范围、当前阶段、通用系统设计
├─ game_content/      具体内容、参数、独立实例与静态校准
├─ art/               美术规范、资产清单、生产管线
├─ technical/         技术研究、接口契约、模型说明、实测与证据
├─ literature/        原著研究与证据
└─ superpowers/       历史实施计划、执行账本及阶段方案
```

## 按工作目的阅读

| 目的 | 建议顺序 |
|---|---|
| 首次了解项目 | [产品定义](product/PRODUCT_DEFINITION.md) → [世界观](product/GAME_WORLDVIEW.md) → [阶段复盘](product/STAGE_REVIEW.md) |
| 完善玩法与规则 | [生活简化边界](product/systems/SIMULATION_SCOPE.md) → [共用数据规则](product/systems/COMMON_CONTRACTS.md) → [相关系统专题](product/systems/README.md) → [已有内容](game_content/packages/content/README.md) |
| 调整数值或验证情境 | [采用与联合校准](game_content/packages/content/JOINT_CALIBRATION_CLOSURE.md) → [内容/情境索引](game_content/packages/README.md) → [数据说明](game_content/packages/data/README.md) |
| 制作场景和美术资产 | **[当前交接与下一步（2026-11-10）](art/ART_HANDOFF.md)** → [风格指南](art/STYLE_GUIDE.md) → [首批资产](art/ENVIRONMENT_ASSETS.md) → [生产管线](art/ART_PIPELINE_DESIGN.md) |
| 接入程序 | [技术契约索引](technical/prototype/README.md) → 相关契约及对应原型README → [实际验证记录](technical/validation/README.md) |
| 以后恢复模型训练 | [模型阶段总结](technical/models/NPC_POLICY_MODEL_SUMMARY.md) → 核验原件和游戏变化 → 重新确定训练范围；当前不自动开训 |
| 追溯某个阶段为什么这样做 | [原著证据](literature/fanren/README.md)或[历史计划](superpowers/plans/README.md)，按问题查阅 |

## 文档效力和维护

- 当前项目状态统一看[阶段复盘](product/STAGE_REVIEW.md)；模型状态看模型总结。历史正文里的“当前”“下一步”只描述当时。
- 产品定义记录体验与范围；系统专题记录共用规则；具体条目和数值在game_content；视觉和制作要求在art。一个事实在所属文档维护，其他入口使用链接。
- 原著事实、游戏取舍、原创扩展保持区分；有设计、有参数、有实现、有实测分别说明，不互相替代。
- 实测报告保留当时版本、范围、失败结果和原件摘要；新结果另行登记。JSON、存档、模型及代码依赖有版本绑定，整理目录时先检查引用。
- 新文档放入所属分区并补目录索引；使用相对链接。短期进展写入对应账本，首页只保留稳定入口。
- 权重、完整课程和世界轨迹有本机忽略目录，保存要求见模型总结；文档可读不等于历史实验全部可在新机器复现。
