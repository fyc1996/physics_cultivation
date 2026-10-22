# Dao of AI

单机 PC 第三人称 3D 开放世界修仙沙盒 RPG。**当前阶段：世界规则与具体系统设计；正式游戏代码尚未开始。** 0.3 二维原型源码与专属运行配置已在目录清理中移出当前工作树，历史可由 Git 追溯；旧原型不是正式技术架构。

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

## 检查

Python 3.11/3.12，标准库即可：

```bash
python scripts/check.py
python -m content_catalog check
```

这两个命令检查现有内容库及项目记录；**不再启动或验证已删除的 0.3 游戏原型**。此前原型运行、战斗和 Edge 体验证据仅具历史意义，参见[原型历史资料](docs/prototype/README.md)。
