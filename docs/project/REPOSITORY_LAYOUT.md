# 仓库结构与迁移说明

本次仅整理文件职责与 0.3 原型资源位置，不变更世界/系统规则、SQLite 内容设计源、固定批准基线或 0.3 行为。

## 当前目录职责

- `docs/product/`：产品定义；`docs/design/world/` 和 `docs/design/systems/`：正式规则唯一正文。
- `docs/design/baselines/`：批准范围；`docs/literature/`：原著研究与证据；`docs/archive/`：历史入口。
- `content/catalog.sqlite3`：具体内容唯一维护源；`content/catalog.sql` 和 `content/CATALOG.md`：确定性生成物；`content_catalog/`：维护工具。
- `prototype/frontend/` 和 `prototype/data/`：0.3 原型静态页面及运行配置。
- `backend/`：0.3 Python 运行时，暂保留原包名与入口以免破坏测试和存档；`scripts/`、`tests/`：全仓库检查与验收。
- `research/`：隔离研究实验，不作为已批准规则。

## 本次路径对照

| 原路径 | 新路径 |
| --- | --- |
| `frontend/` | `prototype/frontend/` |
| `data/` | `prototype/data/` |
| `backend/` | 保持原路径（兼容入口） |
| `content/`, `content_catalog/` | 保持原路径（受保护） |

## 兼容与验收

`python -m backend.main`、`python -m backend.data_loader`、`python scripts/check.py` 与 `node scripts/browser_smoke.mjs` 仍为现有入口。后端静态资源根路径和配置路径已随迁移更新。项目 README/AGENTS/文档中的历史命令不重写其发生时状态。迁移应经 CI Windows/Ubuntu Python 3.11/3.12 和可选 Edge 页面验收后才合并。当前 PR 中的远端检查如未运行或未通过，不得视作已验证。

## 后续独立迁移

仅在明确兼容层、存档导入依赖、测试 mock 路径和浏览器测试路径以后，再评估物理移动 `backend/`；不为目录对称性强行重命名 Python 包。
