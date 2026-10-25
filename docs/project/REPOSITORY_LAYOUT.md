# 项目目录职责与清理记录

更新：2026-10-25。目录按维护职责划分，不预建尚未实现的游戏模块。

| 路径 | 维护内容 |
|---|---|
| `README.md`、`AGENTS.md` | 项目入口与稳定协作约定 |
| `PROJECT_LOG.md` | 重要决定与里程碑历史 |
| `docs/product/` | 产品定义与体验目标 |
| `docs/design/world/`、`docs/design/systems/` | 当前世界与系统规则的唯一正文 |
| `docs/design/baselines/` | 批准范围与依据，不能作为冗余稿删除 |
| `docs/design/representative/`、`docs/design/reviews/` | 仍有关联的代表设计、审查结论和未决事项 |
| `docs/literature/`、`docs/research/` | 原著证据、研究与真实观察；原著TXT保留原路径和字节 |
| `docs/project/` | 协作、备份、目录说明、任务模板及仍有接续价值的任务记录 |
| `docs/archive/README.md` | 已清理资料的固定Git版本入口 |
| `docs/HANDOFF.md`、`docs/BACKLOG.md` | 当前接续与正式任务状态 |
| `content/` | SQLite具体内容维护源、生成SQL与阅读目录，三者配套保留 |
| `content_catalog/` | 内容维护工具，尚未接入游戏运行 |
| `research/experiments/` | 可复现实验及结果，与研究文档互相引用 |
| `scripts/`、`tests/`、`.github/` | 检查、备份、测试与CI |

## 本次清理

2026-10-25：移除11份已停用二维原型资料及2份已完成实施计划，统一从[历史索引](../archive/README.md#cleanup-20261025)查阅原文。修正当前入口引用及世界总览中“仍有0.3程序”的过时说明，HANDOFF恢复为当前仓库的接续信息。

清理前版本为 `88ee3cc97217171cb1a1a95e319cbb9b3953d902`，本地备份位于 `.backups/cleanup-20261025-before/`。Git历史、正式设计与批准、SQLite及导出、原著、研究和实验保持。内容对比任务含延期验证事项，继续保留。研究、案例或审查文件不能仅凭名称判定无用。

2026-10-22已移除旧0.3运行源码、网页和专用回归脚本，该历史事实保持。当前没有游戏运行时或启动命令。后续实现规格细化、引擎和游戏开发另按具体任务推进。

## 新文件放置原则

规则修改回到对应唯一正文；具体内容通过内容库工具维护；复杂持续任务按需保留一份任务记录。已完成过程稿可合并到固定Git历史入口，保留未决事项与来源。缓存、构建产物和本机备份按 `.gitignore` 排除，不清除未授权旧备份、凭据或玩家存档。
