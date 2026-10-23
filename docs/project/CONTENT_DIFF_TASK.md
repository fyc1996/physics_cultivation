# TOOL-001 · 只读内容修订对比

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 让频繁修改设计时可直接审阅一个条目的字段和关联变化，试跑真实代码/文档开发闭环。

**Architecture:** 复用现有SQLite读取和版本指针，新增独立compare模块，CLI输出JSON；两端在同一读取事务中比较。默认已采用版到工作版，支持固定快照。测试使用临时真实数据库。

**Tech Stack:** Python 3.11/3.12标准库、SQLite、unittest；无新增依赖或结构迁移。

**Spec:** 用户在2026-10-23明确选择“实现内容修订对比（推荐）”：只读diff比较工作版、已采用版或固定快照，显示字段/关联变化，配套测试与使用说明，不修改内容数据。该选择已批准本小功能范围，不重复请求实现许可。

## 方案与边界

- 采用独立CLI子命令；直接审阅SQL差异较难定位条目，另建网页后台会扩大本轮范围。
- 命令：`python -m content_catalog diff ID --from adopted --to working`；选择器仅working、adopted、snapshot:快照ID，默认如示例。不扩展任意历史修订、跨条目比较、自动合并或审核采用。
- 输出条目ID/类型、两端选择器/真实修订/状态及changes列表；每项含field、before、after。无差异返回空列表，成功退出0；输入/查找失败沿现有CLI退出2。
- 比较名称、摘要、规则基线、各profile字段、关系（含固定目标修订/条件）、道路阶段、字段来源性质、来源关联与规则引用；集合稳定排序。不把创建时间、修改理由、父修订与修订ID当设计差异，修订信息单独展示。
- 正式SQLite、SQL/阅读页、采用历史/快照及世界规则保持不变；仅临时副本做修改演示。现有游戏/模拟器开发暂停边界保持。

## Review Focus

- 只比较当前两指针却忽略固定快照，或快照不存在时偷偷回退工作版。
- 无内容变化的新修订因时间/理由被误报；空值、中文和多行正文遗漏。
- 关联固定目标修订、道路阶段或来源复核信息漏报。
- 查询意外写库/触发导出，或者缺库时创建文件。
- 两端读取不一致，错误输出/退出码破坏既有CLI；下游内容更新不能静默替换固定关联。

## Task 1：实现、验证与交付

**Files:** 新增content_catalog/compare.py、tests/test_content_diff.py；修改content_catalog/__main__.py、content/README.md及必要任务/接续/日志。

**Interfaces:** `compare.diff_entry(db, entry_id: str, before: str='adopted', after: str='working') -> dict`；CLI只读调用，不导出或建立新修订。

- [x] 写真实临时库测试，断言已采用版/快照到工作版的中文多行字段变化、无差异及不被元数据误报；缺少函数时观察失败。
- [x] 实现选择器、规范化只读视图和差异输出；补测关系修订/条件、阶段及来源/规则变化，验证增删改不漏报。
- [x] 写CLI集成测试，观察缺少diff子命令失败；实现参数、JSON和退出码，覆盖错误输入/缺库及查询不写库/不导出。
- [x] 更新使用说明；在临时内容副本演示编辑前后与固定快照对比，正式库哈希/导出保持。
- [x] 运行受影响测试、python scripts/check.py、git diff --check，独立审查后处理实际问题。

提交后正常同步任务分支、建立PR并核对CI；合并main需要该批明确授权，先交付可审查结果。日常小功能不重复完整备份恢复。

## 执行接续

- 基准main：26451e4f4d46becbb918a618962d46916998188e；分支feat/content-revision-diff，起始工作区干净，基线31项检查通过。
- 实现选择：本会话串行完成代码与文档，一次独立审查；用这份任务卡同时记录范围/计划/接续，不新建重复方案。
- 红绿实证：新增13项真实SQLite/CLI测试，缺少compare模块/diff子命令时观察到失败；实现后13项通过。统一检查44项通过，git diff --check通过。
- 修改演示：临时副本先改适配说明再改名，形成pill_yangmai@2/@3；从content-m110对比显示name、profile.limitations、provenance、sources。采用版/快照仍为@1，正式SQLite/SQL/CATALOG哈希未变；临时实证见/tmp/content-diff-trial.json。
- 独立审查：无Critical/Important问题；另用临时SQLite验证并发WAL提交仍保留原读取快照、失败时保留调用者外层事务。
- 延期小项：并发写入/嵌套事务两种探针尚未固化为回归测试；当前行为经独立审查验证，后续若改动事务机制应补相应回归，避免意外移除快照保护而缺少自动检出。
- 当前进度：实现、44项统一检查、两轮修改演示与独立审查完成；分支同步/CI按PR实际记录，不自动合并main。跨新会话的真实续作仍待下次使用，不以本轮审查代替。
