# 当前接续

更新：2026-10-23（Asia/Shanghai），M111。当前任务和验收状态只在[BACKLOG](BACKLOG.md)维护；本页保留恢复现场所需信息。

## 当前阶段与任务

- 当前仍为底层世界规则坚固化与具体内容设计；正式3D游戏、模拟器与实验开发暂停。旧0.3运行时代码已删除，[原型资料](prototype/README.md)仅供历史追溯。
- 用户已认可长期Codex协作建议，本批DOC-009整理约定、任务模板、接续及保存流程；[实施记录](project/CODEX_WORKFLOW_PLAN.md)。这不构成引擎、数值或游戏功能的开发授权。
- 本批基准提交：`bb1757127b04906c8576e5bfb312721a2d384a13`；任务分支：`docs/codex-long-term-workflow`。最新提交、未提交改动和远端状态须从实际Git/PR核对，不能用此基准当最新HEAD。
- 后续规则审查入口：DESIGN-031，[Notion审查工作台](https://app.notion.com/p/401a220414fc81979234fd056337a728)的FCI-001同刻争夺、FCI-002过时消息、FCI-003长活动交接。先核对已有正文，结论区分已有解释、具体内容、规则候选与工程选择；未确证问题不称漏洞，不自动改正式规则。

## 已有设计与资料入口

- [世界规则](design/world/README.md)及[系统总览](design/systems/README.md)：M101/M104世界规则与M107系统采用继续有效。
- [内容维护](../content/README.md)、[内容目录](../content/CATALOG.md)、[数据库职责](design/CONTENT_DATABASE.md)：M110的84实体首批迁移已完成，规则`rules-m107`、工作/采用修订、快照`content-m110`及结构版本分别维护；不手改生成物。
- [跨题解释](design/CONTENT_DESIGN.md)保留M080-R01—03、M092-C01—06及其他未决范围；F01已由TC处置。旧研究/验证状态不由本轮升级。
- [原著研究](literature/fanren/README.md)独立于游戏采用，未新增回读与覆盖；原著TXT、证据及原始观察保持。

## 接手续做

按AGENTS和[协作流程](project/DEVELOPMENT_WORKFLOW.md)检查实际分支、HEAD、工作区，读取当前任务相关材料；不要重做已完成步骤。当前检查命令为`python scripts/check.py`和`git diff --check`，只覆盖资料与现有工具，不验证游戏体验。

本批实际验证、审查、同步及恢复结果见[M111记录](../PROJECT_LOG.md#m111)和PR交付；未完成的环节保持明确标记。重要工作用[任务模板](project/TASK_TEMPLATE.md)，不依赖聊天记忆；下一步以任务表和用户新指令为准。
