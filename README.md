# Dao of AI

**一个以自主演化世界为核心的单机修仙沙盒 RPG 设计项目。**

长期目标是打造第三人称、3D、PC 开放世界：人物与组织不因玩家出现才开始生活；修炼、生产、交易、探索和社会变化共用一套世界事实、时间与因果规则。每个主体依据自身能力、需求和有限认知行动，行动的投入、风险与后果真实留存在世界中。玩家是这个世界的一员，而不是推动一切事件的唯一开关。

**当前阶段：底层世界规则坚固化与具体系统设计。** 已有正式批准的世界/系统规则及内容资料库，正在检查跨系统的一致性与规则边界；正式 3D 游戏尚未开发，也不宣称自主世界已通过实际运行验证。此前 0.3 二维原型源码已从当前工作树移除，仅保留历史资料供追溯。

## 从这里开始

- [产品定义](docs/product/PRODUCT_DEFINITION.md)
- [世界规则总览](docs/design/world/README.md)和[系统设计总览](docs/design/systems/README.md)：正式规则正文。
- [具体内容目录](content/CATALOG.md)及[维护说明](content/README.md)：SQLite 具体设计的工作、采用修订与固定快照。
- [完整文档导航](docs/README.md)、[当前接续](docs/HANDOFF.md)、[任务状态](docs/BACKLOG.md)、[项目历史](PROJECT_LOG.md)。
- [项目目录职责与清理记录](docs/project/REPOSITORY_LAYOUT.md)。

## 目录分工

- `docs/`：产品、世界规则、系统设计、批准基线、原著研究、审查与原型历史记录。
- `content/`：具体内容唯一维护源 `catalog.sqlite3`，附生成的 SQL 与阅读目录。
- `content_catalog/`：维护、校验及导出工具；`research/`：独立研究实验。
- `scripts/` 和 `tests/`：项目资料与内容库检查。

## 协作工作台

- [Notion 设计工作台](https://app.notion.com/p/401a220414fc81bf959fe8bd3edde7aa?pvs=204)与[底层规则审查专项](https://app.notion.com/p/401a220414fc81979234fd056337a728?pvs=204)：讨论、候选方案、待审核问题；不是正式规则源。
- GitHub 管正式批准规则与审查历史；SQLite 管具体内容实体与修订。AI / Codex 必须先读 [AGENTS.md](AGENTS.md) 及[协作流程](docs/project/DEVELOPMENT_WORKFLOW.md)，未获明确批准不得将草案升为正式基线。

## Codex接手

先读[AGENTS.md](AGENTS.md)、[当前接续](docs/HANDOFF.md)和[当前任务](docs/BACKLOG.md)，再按任务读取相关材料。[协作流程](docs/project/DEVELOPMENT_WORKFLOW.md)说明修改、验证和交接；复杂任务使用[轻量模板](docs/project/TASK_TEMPLATE.md)，小修改直接完成。

## 检查

Python 3.11/3.12，标准库即可：

```bash
python scripts/check.py
python -m content_catalog check
```

这两个命令检查现有内容库及项目记录；**不再启动或验证已删除的 0.3 游戏原型**。此前原型运行、战斗和 Edge 体验证据仅具历史意义，参见[原型历史资料](docs/archive/README.md#cleanup-20261025)。
