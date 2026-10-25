# 当前接续

更新：2026-10-25（Asia/Shanghai），M116。正式任务状态只在[BACKLOG](BACKLOG.md)维护。

## 当前任务与现场

- 用户准备继续开发游戏，希望将已有规则细化至可编码程度；本轮先按其明确要求整理目录、删除无用文件。实现缺口梳理与第一批规格细化是后续建议，尚未启动游戏、模拟器、引擎或数值开发。
- 清理任务DOC-011；基准main为 `88ee3cc97217171cb1a1a95e319cbb9b3953d902`，工作分支 `codex/repository-cleanup`。实际HEAD、未提交修改和远端以Git为准，不自动合并或推main。
- 目录职责见[结构说明](project/REPOSITORY_LAYOUT.md)，删除资料清单及固定原文见[历史索引](archive/README.md#cleanup-20261025)。清理前bundle/ZIP在 `.backups/cleanup-20261025-before/`，本机同盘备份不等于异地保存。
- TOOL-001已完成且已在当前main中，无需再次实现或等待旧分支合并；[任务记录](project/CONTENT_DIFF_TASK.md)保留两项事务探针未固化回归及跨会话续作未验证的边界。

## 现有资料与边界

- [产品定义](product/PRODUCT_DEFINITION.md)、[世界规则](design/world/README.md)、[系统总览](design/systems/README.md)及其批准范围继续有效；批准规则不等于可编码规格或运行验证。
- [内容维护](../content/README.md)与[生成目录](../content/CATALOG.md)：84实体首批内容及规则 `rules-m107`、工作/采用修订、快照 `content-m110` 分别维护，不手改生成物。
- [跨题解释](design/CONTENT_DESIGN.md)与既有审查保留未决范围；[原著研究](literature/fanren/README.md)、真实观察和原始资料保持，不冒称新增研究或实证。
- 当前没有可运行游戏，旧0.3原型仅从历史索引追溯。正式3D游戏、模拟器开发尚未启动。

## 接手续做

按AGENTS与[协作流程](project/DEVELOPMENT_WORKFLOW.md)核对分支和实际修改。清理验收运行 `python scripts/check.py`、`git diff --check`，核对保留文件及删除前后独立恢复；实际结果见[M116](../PROJECT_LOG.md#m116)。后续由当前需求进入实现缺口梳理，避免再次重写总体产品与世界规则。
