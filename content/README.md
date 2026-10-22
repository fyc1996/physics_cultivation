# 具体设计内容库

更新：2026-10-22，M110。M108内容与M109存储方案已获用户整体批准；43项CN及创建/占用配套内容已迁入84个实体。这里维护具体设计，尚不接入游戏运行。

[生成内容目录](CATALOG.md) · [跨题解释与未决范围](../docs/design/CONTENT_DESIGN.md) · [数据库职责与结构](../docs/design/CONTENT_DATABASE.md) · [批准范围](../docs/design/baselines/CONTENT_CATALOG_REVIEW.md)

## 三种版本分开

| 版本 | 用途 | 怎样变更 |
|---|---|---|
| 规则基线 `rules-m107` | 固定已批准世界/系统依据，定位到Git版本 | 通用因果规则改变时明确说明，建立新基线；日常内容编辑不改它 |
| 内容修订与 `content-m110` 快照 | 当前工作版可频繁调整，批准历史可重现 | 编辑生成新工作修订，旧采用版和快照保留；改名不改稳定ID |
| 数据结构 `user_version=1` | 表结构与维护工具的兼容性 | 真正需要新字段/类型时另做结构迁移，不与内容审核混同 |

世界规则相对稳定，具体族群、境界表现、丹方、功法、组织与地点是可以持续改进的设计。例行内容修改不要求重审整套世界规则；显著改变条件、效果或依赖时说明影响，只有触及通用规则才单独修订规则。`working`是当前编辑状态，不代表设计尚未被允许维护。

`catalog.sqlite3`是唯一维护源；`catalog.sql`与`CATALOG.md`由工具生成，一起提交。SQL用于Git差异审阅及恢复，Markdown用于阅读，不手改两套。完整M108原稿及43项来源片段和两组配套内容另存库内作不可变出处，不充当当前条目定义。

## 查询与日常编辑

在仓库根目录运行（只需Python标准库）：

```bash
python -m content_catalog list --kind item
python -m content_catalog list --source CN-P02
python -m content_catalog show pill_yangmai
python -m content_catalog show pill_yangmai --adopted
python -m content_catalog show pill_yangmai --snapshot content-m110
python -m content_catalog source CN-P02
python -m content_catalog source m108
python -m content_catalog history pill_yangmai
python -m content_catalog dependents pill_yangmai
```

`show`默认读取当前工作修订；`--adopted`读取最近一次明确采用版，`--snapshot`读取固定快照。关联同时保存稳定ID和当时目标修订，目标改名/改内容不会静默替换下游依据；`dependents`列出当前下游及`outdated`标记，提示人工核对，不自动改写关联。

编辑补丁只含要变更的名称、摘要或本类型字段，例如将以下内容写入临时`patch.json`：

```json
{"profile":{"limitations":"补充后的具体适用限制"}}
```

```bash
python -m content_catalog edit pill_yangmai --patch patch.json --reason "补充适用条件"
python -m content_catalog link recipe_yangmai uses_material greenbud --conditions "取可用部分并检验" --reason "明确投入关系"
python -m content_catalog check
python scripts/check.py
```

成功写入会校验数据库并刷新SQL和阅读页；若导出因文件写入失败而中断，已保存数据库仍是维护源，排除文件问题后重新`export`，`check`会发现不一致。错误字段/非法关系在事务中回滚。新增条目用`add ID TYPE --name 名称 --summary 摘要 --profile profile.json --rules rules-m107`，其中profile是该类型字段的JSON对象；用`show`或`schema.sql`查看字段。新增内容默认工作版与来源未确认，不自动继承M110批准。

只有存在明确采用决定时使用`adopt ID --milestone M编号 --reason 决定依据`登记具体修订；不能用该命令虚构用户确认。日常编辑不必立刻采用，也不必重新批准世界规则。新增/变更字段的来源性质会标为`needs_review`，旧证据转作历史参照；维护工具不代替查证原著。

来源性质编码：`original`=游戏原创，`adapted`=改写，`reference`=参照，`unconfirmed`=未确认，`needs_review`=修改后待复核。原著的原文叙述、人物判断、研究推断与未证事项保存在独立E/NE研究页及`source_reference.nature`，不与这些游戏字段标签混用。`*`来源范围表示上下文参照，不表示所有字段都有小说直接证明。

## 导出、备份与恢复

```bash
python -m content_catalog export
python -m content_catalog backup /tmp/catalog-backup.sqlite3
python -m content_catalog --db /tmp/restored.sqlite3 restore content/catalog.sql
python -m content_catalog --db /tmp/restored.sqlite3 show pill_yangmai --snapshot content-m110
```

备份使用SQLite在线一致快照；恢复只接受可信的本项目SQL，目标必须不存在，失败会清理本次新建目标，不覆盖原库。恢复后可对恢复库执行`export/check`；校验比较全部逻辑记录，不要求数据库文件字节相同。

SQLite需串行维护。编辑前同步，若远端也改了库，先比较SQL差异、重放确认的修改，再导出，不能直接合并二进制或覆盖别人提交。表格工具适合查看；编辑优先用维护命令，以保留修订/来源/关联约束。不要直接改已采用版本、来源快照和规则基线。

M110的84个实体是首批内容，不代表完整名录。比例、寿元、时长等未定值保持未定；本库无玩家存档、运行库存、地图、游戏算法或数值实现。原著TXT与研究覆盖保持原样。
