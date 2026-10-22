# 内容数据库与完整迁移实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 将M108已通过的具体设计迁入可频繁维护的SQLite内容库，保留稳定规则、历史快照、来源与完整去向。

**Architecture:** 内容库维护当前工作修订，已批准快照独立保留；规则引用固定到独立规则基线。类型明细、关联和字段来源组成可查询内容，SQL及阅读页从库生成。维护工具与旧游戏运行系统分开。

**Tech Stack:** Python标准库sqlite3/json/argparse、SQLite、unittest，现有Git与备份机制。

**Spec:** [数据库方案](../design/CONTENT_DATABASE.md)、M110用户“全部审核通过，但是具体的设计和规则不一样，规则不容易该，设计会频繁变更”。本次按整体批准在同一会话执行可逆的资料维护与迁移，不再重复请求同一范围授权；不实现游戏功能。

## Global Constraints

- M108的43项内容与M109存储方案已通过；只升级DESIGN-029/030，原著整批及旧验证状态不自动升级。
- 规则默认稳定但可明确修订；设计允许频繁编辑。分别记录规则基线、内容修订/快照、数据库结构版本。
- 已批准修订不原地覆盖；日常编辑产生工作修订，不要求每次文案/内容调整重走整批规则审核。重要机制变化集中说明，改变通用规则另处理。
- 保留43项及配套解释的完整来源和去向，实体按实际含义拆分；不新增原著事实、游戏数值、地图或运行逻辑。
- SQLite是维护源，SQL/阅读页自动生成；旧data/JSON与backend/frontend行为不变。

## Review Focus

- 已批准内容修改后，历史与规则基线保持，当前工作版可查询；不能静默覆盖批准快照。
- 拆分复合提案时丢条件/例外或错误归类；43个来源段落及配套解释必须完整可追溯。
- 改名、缺引用、关系类型不匹配和依赖循环；失败事务不留下半份修改。
- 数据库与导出不一致、恢复丢审核历史；检查须检出过时输出并比较恢复后的逻辑记录。
- 来源性质沿旧修订不当继承；编辑相关字段后应标记来源待复核，不能冒称新文字已由小说证明。

### Task 1: 核心数据库与版本编辑

**Files:** Create `content_catalog/schema.sql`, `content_catalog/__init__.py`, `content_catalog/store.py`; Test `tests/test_content_catalog.py`。

**Interfaces:** `create(path: Path) -> None`, `connect(path: Path, readonly: bool=False) -> sqlite3.Connection`, `validate(connection) -> list[str]`, `edit(connection, entry_id, patch, reason) -> str`, `adopt(connection, entry_id, milestone, reason) -> str`。

- [x] 写真实临时SQLite测试：工作修订编辑、批准旧版不可变、字段来源复核、缺/错关联及循环回滚；先观察缺少功能导致失败。
- [x] 实现类型明细、来源/规则基线、修订/快照和一致性约束，编辑在事务内复制修订并校验。
- [x] 运行 `python -m unittest tests.test_content_catalog -v`，对应测试全部通过。

### Task 2: 迁移与去向核对

**Files:** Create `content/catalog.sqlite3`, `content/catalog.sql`; migration extraction在本轮临时脚本中完成，初始来源/去向清单保存库内。

**Interfaces:** 库中每一实体有类型明细、来源CN、固定规则引用与M110采用事件；43项来源与完整M108原稿有校验值。

- [x] 写测试核对43项来源、丹药拆分/族群背景分开/飞升非境界、全部来源和规则引用可达，再观察空库缺数据失败。
- [x] 从固定M108版本提取完整内容并按实体拆分导入，不用模型另写一套新设计替代原稿。
- [x] 比较原稿逐段文本、来源及全部配套说明，运行内容测试与SQL完整性检查。

### Task 3: 维护入口、确定性输出与恢复

**Files:** Create `content_catalog/render.py`, `content_catalog/__main__.py`, `content/README.md`, `content/CATALOG.md`; extend `tests/test_content_catalog.py`。

**Interfaces:** `dump_sql(connection) -> str`, `render_catalog(connection) -> str`, `export(path: Path) -> None`, `restore(sql_path: Path, destination: Path) -> None`; CLI `check/list/show/edit/adopt/export/restore/backup`。

- [x] 先测只读查询不建库、改名关系保持、错误输入不改库、过时导出能检出、SQL往返逻辑相同、备份一致且不覆盖既有目标。
- [x] 实现JSON补丁式编辑和按类型/状态查询、自动导出、独立SQL恢复及SQLite在线备份；读操作不隐式写入。
- [x] 运行内容测试，演示临时库修改、导出/检查、恢复与快照查阅；不修改正式库内容作演示。

### Task 4: 正文切换、批准登记与全量核验

**Files:** Modify `docs/design/CONTENT_DESIGN.md`, `docs/design/CONTENT_DATABASE.md`, 当前入口/接续/任务/日志, `scripts/check.py`; Create `docs/design/baselines/CONTENT_CATALOG_REVIEW.md`。

**Interfaces:** 世界/系统正文继续有效；CONTENT_DESIGN保留跨题解释和去向，具体实体见自动生成CATALOG；检查入口校验库与导出一致。

- [x] 将当前用户批准和规则/设计维护区别落实为状态与维护约定，旧历史保留；更新CN定位与唯一维护入口。
- [x] 运行 `python scripts/check.py`、差异/链接、来源与迁移完整性审计；全分支独立审查后处理实质问题。
提交后的交付步骤：正常整合/同步已配置远端，生成bundle/ZIP并独立恢复，检查内容库/旧原型；实际结果以`.backups/M110-receipt.json`及交付为准。
