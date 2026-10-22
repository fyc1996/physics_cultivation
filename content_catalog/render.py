"""Deterministic review exports and explicit, non-overwriting recovery tools."""
from contextlib import closing
from pathlib import Path
import os
import sqlite3
import tempfile
from . import store


def dump_sql(db):
    return 'PRAGMA user_version=1;\n'+'\n'.join(db.iterdump())+'\n'


def render_catalog(db):
    lines=['# 具体设计内容目录','', '> 自动生成自 `content/catalog.sqlite3`，请通过维护工具修改数据库，再运行 `python -m content_catalog export`。', '',
           '工作修订允许频繁调整；已采用修订、M110快照和规则基线独立保存。批准游戏内容不代表其中的原著参照已成为小说事实。', '',
           '[维护说明](README.md) · [数据库职责](../docs/design/CONTENT_DATABASE.md) · [跨题解释](../docs/design/CONTENT_DESIGN.md)', '']
    for kind in store.KINDS:
        rows=list(db.execute('SELECT id FROM entry WHERE kind=? ORDER BY id',(kind,)))
        if not rows:continue
        lines += ['## '+kind,'']
        for row in rows:
            e=store.get_entry(db,row['id']);rid=e['revision_id']
            lines += ['<a id="'+e['id']+'"></a>','### '+e['name']+' · `'+e['id']+'`','',
                      f"修订 `{rid}` · 状态 `{e['status']}` · 规则基线 `{e['rule_baseline_id']}`",'',e['summary'],'']
            for field,value in e['profile'].items():
                if value:lines += ['**'+field+'**：'+value,'']
            if e['relations']:
                lines += ['关联：','']
                for rel in e['relations']:
                    lines += [f"- `{rel['role']}` → [{rel['target_id']}](#{rel['target_id']})，固定修订 `{rel['target_revision_id']}`；{rel['conditions']}"]
                lines += ['']
            stages=list(db.execute('SELECT * FROM path_stage WHERE revision_id=? ORDER BY position',(rid,)))
            if stages:
                lines += ['阶段（顺序只是资料展示，不是战力数值）：','']
                lines += [f"- [{r['stage_id']}](#{r['stage_id']}) · `{r['stage_revision_id']}`；{r['conditions']}" for r in stages]
                lines += ['']
            provenance=list(db.execute('SELECT field_name,origin_kind,rationale FROM field_provenance WHERE revision_id=? ORDER BY field_name',(rid,)))
            lines += ['字段性质：'+'；'.join(f"`{p['field_name']}`={p['origin_kind']}（{p['rationale']}）" for p in provenance),'']
            sources=list(db.execute('SELECT s.id,s.locator,s.domain,s.nature,x.role,x.field_name FROM entry_source x JOIN source_reference s ON s.id=x.source_id WHERE x.revision_id=? ORDER BY s.id,x.field_name',(rid,)))
            for s in sources:
                lines += [f"参照 [{s['id']}](../{s['locator']}) · {s['domain']} · {s['role']} · 字段 `{s['field_name']}`。性质与证据限制见研究原页。",'']
            rules=list(db.execute('SELECT r.code,r.locator FROM revision_rule x JOIN rule_reference r ON r.baseline_id=x.baseline_id AND r.code=x.code WHERE x.revision_id=? ORDER BY r.code',(rid,)))
            lines += ['规则联系：'+' · '.join(f"[{r['code']}](../{r['locator']})" for r in rules),'']
    lines += ['## 迁移来源与旧编号','', '43项CN与创建/占用两组配套内容的去向如下。完整M108原稿逐字保存在 `source_document`，用 `source m108` 查看；旧稿当时待审的历史保持，采用事件另外登记在M110。','']
    doc=db.execute("SELECT * FROM source_document WHERE id='m108'").fetchone()
    lines += [f"[固定版本原稿](https://github.com/fyc1996/physics_cultivation/blob/{doc['version']}/{doc['locator']}) · SHA-256 `{doc['sha256']}`",'']
    for frag in db.execute('SELECT id,heading FROM source_fragment ORDER BY id'):
        lines += ['<a id="'+frag['id'].lower()+'"></a>','### '+frag['id']+' · '+frag['heading'],'']
        ids=[r[0] for r in db.execute('SELECT entry_id FROM source_map WHERE fragment_id=? ORDER BY entry_id',(frag['id'],))]
        lines += [' · '.join(f'[{i}](#{i})' for i in ids),'']
    return '\n'.join(lines).replace('(../literature/','(../docs/literature/').rstrip()+'\n'


def _outputs(db,path):
    return {path.with_suffix('.sql'):dump_sql(db),path.parent/'CATALOG.md':render_catalog(db)}


def _atomic_text(path,value):
    fd,name=tempfile.mkstemp(prefix='.'+path.name+'.',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8',newline='\n') as stream:stream.write(value)
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)


def export(path):
    path=Path(path)
    with store.connect(path,readonly=True) as db:
        db.execute('BEGIN')
        errors=store.validate(db)
        if errors:raise ValueError('; '.join(errors))
        outputs=_outputs(db,path)
    for destination,value in outputs.items():_atomic_text(destination,value)


def check_outputs(path):
    path=Path(path)
    with store.connect(path,readonly=True) as db:
        db.execute('BEGIN')
        errors=store.validate(db)
        if errors:return errors
        for destination,value in _outputs(db,path).items():
            if not destination.is_file() or destination.read_text(encoding='utf-8')!=value:
                errors.append('missing or stale export: '+str(destination))
    return errors


def restore(sql_path,destination):
    sql=Path(sql_path).read_text(encoding='utf-8');destination=Path(destination)
    with destination.open('xb'):pass
    try:
        with closing(sqlite3.connect(destination)) as db:
            db.row_factory=sqlite3.Row
            db.executescript(sql)
            db.execute('PRAGMA foreign_keys=ON')
            errors=store.validate(db)
            if errors:raise ValueError('; '.join(errors))
    except BaseException:
        destination.unlink()
        raise


def backup(source,destination):
    destination=Path(destination)
    with destination.open('xb'):pass
    try:
        with store.connect(source,readonly=True) as original,closing(sqlite3.connect(destination)) as target:
            original.backup(target)
            target.row_factory=sqlite3.Row
            errors=store.validate(target)
            if errors:raise ValueError('; '.join(errors))
    except BaseException:
        destination.unlink()
        raise
