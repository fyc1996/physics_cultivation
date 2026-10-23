# 当前接续

更新：2026-10-23（Asia/Shanghai），M114。当前任务和验收状态只在[BACKLOG](BACKLOG.md)维护；本页保留恢复现场所需信息。

## 当前阶段与任务

- 当前仍为底层世界规则坚固化与具体内容设计；正式3D游戏、模拟器与实验开发暂停。旧0.3运行时代码已删除，[原型资料](prototype/README.md)仅供历史追溯。
- 当前试用任务TOOL-001：用户明确选择“实现内容修订对比”，授权只读diff、测试和使用说明，不修改正式内容；[任务卡与执行接续](project/CONTENT_DIFF_TASK.md)。该维护工具授权不改变游戏/模拟器暂停边界。
- 命令`python -m content_catalog diff ID`默认采用版→工作版，两端支持working、adopted和snapshot:ID；[使用说明](../content/README.md#审阅修订差异)。比较字段和固定关联/阶段/来源，不自动采用或合并内容。
- 本批基准main：`26451e4f4d46becbb918a618962d46916998188e`；任务分支`feat/content-revision-diff`。AGENTS与M111—M113机制已合并，勿重做。最新HEAD/工作区/远端以实际Git核对，后续合并需该批明确授权。
- 当前已完成：失败测试→实现→13项新增测试通过，统一44项检查通过；临时副本两轮修改可对比，正式库/导出与旧采用版/快照保持。独立审查无阻塞问题，分支同步与CI按PR实际记录；两种事务探针尚未固定成回归，见任务卡。任务状态只在BACKLOG维护。
- 跨会话接续的实际检验需后续新会话继续修改同一功能，本批不以一次测试或agent审查冒称长期效率已验证。下一步先完成本功能审查/交付，再依据试用反馈决定是否修改。

## 已有设计与资料入口

- [世界规则](design/world/README.md)及[系统总览](design/systems/README.md)：M101/M104世界规则与M107系统采用继续有效。
- [内容维护](../content/README.md)、[内容目录](../content/CATALOG.md)、[数据库职责](design/CONTENT_DATABASE.md)：M110的84实体首批迁移已完成，规则`rules-m107`、工作/采用修订、快照`content-m110`及结构版本分别维护；不手改生成物。
- [跨题解释](design/CONTENT_DESIGN.md)保留M080-R01—03、M092-C01—06及其他未决范围；F01已由TC处置。旧研究/验证状态不由本轮升级。
- [原著研究](literature/fanren/README.md)独立于游戏采用，未新增回读与覆盖；原著TXT、证据及原始观察保持。

## 接手续做

按AGENTS和[协作流程](project/DEVELOPMENT_WORKFLOW.md)检查实际分支、HEAD、工作区，读取当前任务相关材料；不要重做已完成步骤。当前检查命令为`python scripts/check.py`和`git diff --check`，只覆盖资料与现有工具，不验证游戏体验。

本批验证与交付见[M114记录](../PROJECT_LOG.md#m114)和PR；机制与首批规则审查历史见M111—M113。日常小功能按提交/分支同步保存，不重复完整备份恢复。重要工作用[任务模板](project/TASK_TEMPLATE.md)，按需读取，不依赖聊天记忆。
