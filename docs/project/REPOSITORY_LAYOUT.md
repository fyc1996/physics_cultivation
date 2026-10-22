# 项目结构整理与原型清理

2026-10-22：用户明确允许删除不再维护的 0.3 二维游戏代码。本次从工作树中移除 `backend/`、`frontend/`、`data/`（第一阶段暂移至 `prototype/` 的对应内容一并删除）、原型专用浏览器验收脚本及依赖该运行时的测试。旧版本仍可通过 Git 历史查阅。

## 当前维护边界

- `docs/product/`：产品定义；`docs/design/world/` 和 `docs/design/systems/`：正式规则唯一正文；`docs/design/baselines/`：批准范围。
- `docs/literature/`：原著研究与证据；`docs/prototype/`：历史原型规格与结果，不代表当前仍有可运行的游戏。
- `content/catalog.sqlite3`：具体设计维护源；`content/catalog.sql`、`content/CATALOG.md`：其生成物；`content_catalog/`：维护工具。
- `scripts/check.py`：只执行现行资料、SQLite 和剩余测试检查。
- `research/`：独立实验，不代表已采用规则。

## 删除范围与保留范围

删除：旧 0.3 游戏运行时、网页与运行配置，以及专用的游戏回归/浏览器脚本。保留：已批准世界和系统规则、全部批准基线、原著 TXT 与研究证据、项目历史、SQLite 数据库及维护器、内容和项目检查测试。保留 `docs/prototype/` 作为历史说明；其中原运行命令不再适用于当前工作树。

## 验证

`python scripts/check.py` 和 GitHub CI 现只验证仍维护的项目资料、内容库及相应测试；不将历史原型的通过状态写作当前正式游戏的实现情况。后续正式游戏技术架构另立方案。
