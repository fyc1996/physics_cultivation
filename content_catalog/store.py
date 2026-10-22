"""Typed design content with append-only revisions and independent rule baselines."""
from contextlib import contextmanager, closing
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
import sqlite3

KINDS = ('species','background','realm','path','method','material','item','recipe','facility','organization','place','care','activity','creation_option')
RELATIONS = {
    'uses_material': ({'recipe','method','facility'}, {'material'}),
    'produces': ({'recipe'}, {'item','material','facility'}),
    'applies_to': ({'method','item','care','background'}, {'species'}),
    'supports': ({'facility','item','material'}, {'method','path','activity'}),
    'teaches': ({'organization'}, {'method'}),
    'occupancy': ({'method','realm','care','recipe'}, {'activity'}),
    'next_stage': ({'realm'}, {'realm'}),
    'depends_on': (set(KINDS), set(KINDS)),
}


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


class CatalogConnection(sqlite3.Connection):
    """Close the file handle when leaving a with block (not just commit)."""
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def connect(path: Path, readonly: bool = False):
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    db = sqlite3.connect(path.as_uri() + ('?mode=ro' if readonly else '?mode=rw'), uri=True, isolation_level=None, factory=CatalogConnection)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db


def create(path: Path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb'):
        pass
    try:
        with closing(sqlite3.connect(path)) as db:
            db.executescript(Path(__file__).with_name('schema.sql').read_text())
    except BaseException:
        path.unlink()
        raise


@contextmanager
def transaction(db):
    db.execute('SAVEPOINT catalog_write')
    try:
        yield
        db.execute('RELEASE catalog_write')
    except BaseException:
        db.execute('ROLLBACK TO catalog_write')
        db.execute('RELEASE catalog_write')
        raise


def fields(db, kind):
    if kind not in KINDS:
        raise ValueError('unknown content kind: '+kind)
    return [r['name'] for r in db.execute('PRAGMA table_info('+kind+'_profile)') if r['name']!='revision_id']


def profile(db, revision_id, kind):
    row = db.execute('SELECT * FROM '+kind+'_profile WHERE revision_id=?', (revision_id,)).fetchone()
    return {} if row is None else {k:row[k] for k in row.keys() if k!='revision_id'}


def get_entry(db, entry_id, adopted=False, snapshot=None):
    entry = db.execute('SELECT * FROM entry WHERE id=?', (entry_id,)).fetchone()
    if entry is None:
        raise KeyError(entry_id)
    rid = entry['adopted_revision_id' if adopted else 'working_revision_id']
    if snapshot is not None:
        row = db.execute('SELECT revision_id FROM snapshot_entry WHERE snapshot_id=? AND entry_id=?',(snapshot,entry_id)).fetchone()
        if row is None:
            raise KeyError((snapshot,entry_id))
        rid = row[0]
    if rid is None:
        raise ValueError('no requested revision for '+entry_id)
    row = db.execute('SELECT * FROM entry_revision WHERE id=?', (rid,)).fetchone()
    out = dict(row)
    out.update(id=entry_id, revision_id=rid, kind=entry['kind'], retired=bool(entry['retired']))
    out['profile'] = profile(db, rid, entry['kind'])
    out['relations'] = [dict(r) for r in db.execute('SELECT role,target_id,target_revision_id,conditions FROM entry_relation WHERE revision_id=? ORDER BY role,target_id',(rid,))]
    return out


def _insert_profile(db, rid, kind, values):
    allowed = fields(db, kind)
    if set(values)-set(allowed) or not all(isinstance(v,str) for v in values.values()):
        raise ValueError('profile fields must be known text fields')
    columns = ['revision_id']+list(values)
    db.execute('INSERT INTO '+kind+'_profile('+','.join(columns)+') VALUES('+','.join('?' for _ in columns)+')', [rid,*values.values()])


def add_entry(db, entry_id, kind, name, summary, values, rule_baseline_id):
    if not re.fullmatch(r'[a-z][a-z0-9_]*',entry_id) or not isinstance(name,str) or not name.strip() or not isinstance(summary,str):
        raise ValueError('invalid stable ID, name or summary')
    rid = entry_id+'@1'
    with transaction(db):
        db.execute('INSERT INTO entry(id,kind) VALUES(?,?)',(entry_id,kind))
        db.execute('INSERT INTO entry_revision VALUES(?,?,?,?,?,?,?,?,?)',(rid,entry_id,None,name,summary,'working',rule_baseline_id,'initial import',timestamp()))
        _insert_profile(db,rid,kind,values)
        db.executemany('INSERT INTO field_provenance VALUES(?,?,?,?)',[(rid,f,'unconfirmed','initial classification required') for f in ['name','summary',*fields(db,kind)]])
        db.execute('UPDATE entry SET working_revision_id=? WHERE id=?',(rid,entry_id))
        db.execute('INSERT INTO change_record(revision_id,reason,created_at) VALUES(?,?,?)',(rid,'initial import',timestamp()))
    return rid


def _copy_revision(db, old, patch, reason):
    if not reason or not isinstance(reason,str) or not reason.strip():
        raise ValueError('change reason required')
    if not isinstance(patch,dict) or set(patch)-{'name','summary','profile'} or not patch:
        raise ValueError('patch accepts name, summary and typed profile')
    for f in ('name','summary'):
        if f in patch and (not isinstance(patch[f],str) or (f=='name' and not patch[f].strip())):
            raise ValueError('invalid '+f)
    values = old['profile'].copy()
    if 'profile' in patch:
        if not isinstance(patch['profile'],dict) or set(patch['profile'])-set(fields(db,old['kind'])) or not all(isinstance(v,str) for v in patch['profile'].values()):
            raise ValueError('unknown profile fields or non-text value')
        values.update(patch['profile'])
    n = db.execute('SELECT count(*) FROM entry_revision WHERE entry_id=?',(old['id'],)).fetchone()[0]+1
    rid = old['id']+'@'+str(n)
    db.execute('INSERT INTO entry_revision VALUES(?,?,?,?,?,?,?,?,?)',(rid,old['id'],old['revision_id'],patch.get('name',old['name']),patch.get('summary',old['summary']),'working',old['rule_baseline_id'],reason,timestamp()))
    _insert_profile(db,rid,old['kind'],values)
    for table in ['field_provenance','entry_source','entry_relation','revision_rule','path_stage']:
        cols = [r['name'] for r in db.execute('PRAGMA table_info('+table+')')]
        rest = [c for c in cols if c!='revision_id']
        db.execute('INSERT INTO '+table+'('+','.join(cols)+') SELECT ?, '+','.join(rest)+' FROM '+table+' WHERE revision_id=?',(rid,old['revision_id']))
    changed = [k for k in patch if k!='profile']+list(patch.get('profile',{}))
    for field in changed:
        db.execute('INSERT OR REPLACE INTO field_provenance VALUES(?,?,?,?)',(rid,field,'needs_review',reason))
        db.execute("UPDATE entry_source SET role='historical' WHERE revision_id=? AND field_name IN (?, '*')",(rid,field))
    db.execute('UPDATE entry SET working_revision_id=? WHERE id=?',(rid,old['id']))
    db.execute('INSERT INTO change_record(revision_id,reason,created_at) VALUES(?,?,?)',(rid,reason,timestamp()))
    return rid


def edit(db, entry_id, patch, reason):
    with transaction(db):
        rid = _copy_revision(db,get_entry(db,entry_id),patch,reason)
        errors = validate(db)
        if errors:
            raise ValueError('; '.join(errors))
    return rid


def adopt(db, entry_id, milestone, reason):
    if not isinstance(milestone,str) or not re.fullmatch(r'M\d+',milestone) or not isinstance(reason,str) or not reason.strip():
        raise ValueError('explicit milestone and approval reason required')
    with transaction(db):
        errors = validate(db)
        if errors:
            raise ValueError('; '.join(errors))
        row = get_entry(db,entry_id)
        if row['status']=='adopted':
            return row['revision_id']
        dependencies = row['relations'] + [dict(target_id=r['stage_id'],target_revision_id=r['stage_revision_id']) for r in db.execute('SELECT * FROM path_stage WHERE revision_id=?',(row['revision_id'],))]
        for dep in dependencies:
            status=db.execute('SELECT status FROM entry_revision WHERE id=?',(dep['target_revision_id'],)).fetchone()[0]
            if status!='adopted':
                raise ValueError('dependency has no adopted revision: '+dep['target_id'])
        db.execute('INSERT INTO review_event(revision_id,decision,milestone,reason,created_at) VALUES(?,?,?,?,?)',(row['revision_id'],'adopt',milestone,reason,timestamp()))
        db.execute("UPDATE entry_revision SET status='adopted' WHERE id=?",(row['revision_id'],))
        db.execute('UPDATE entry SET adopted_revision_id=? WHERE id=?',(row['revision_id'],entry_id))
    return row['revision_id']


def add_relation(db, rid, role, target_id, conditions=''):
    source=db.execute('SELECT e.kind FROM entry_revision r JOIN entry e ON e.id=r.entry_id WHERE r.id=?',(rid,)).fetchone()
    target=get_entry(db,target_id)
    allowed=RELATIONS.get(role)
    if source is None or allowed is None or source[0] not in allowed[0] or target['kind'] not in allowed[1]:
        raise ValueError('incompatible relation types')
    db.execute('INSERT INTO entry_relation VALUES(?,?,?,?,?)',(rid,role,target_id,target['revision_id'],conditions))


def validate(db):
    errors=[]
    if db.execute('PRAGMA user_version').fetchone()[0]!=1:
        return ['unsupported catalog schema version']
    if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
        errors.append('SQLite integrity check failed')
    errors += ['broken foreign key: '+str(tuple(r)) for r in db.execute('PRAGMA foreign_key_check')]
    for e in db.execute('SELECT * FROM entry'):
        for col in ('working_revision_id','adopted_revision_id'):
            if e[col] is None:
                if col=='working_revision_id':errors.append('missing working revision: '+e['id'])
                continue
            rev=db.execute('SELECT * FROM entry_revision WHERE id=?',(e[col],)).fetchone()
            if rev is None or rev['entry_id']!=e['id'] or (col=='adopted_revision_id' and rev['status']!='adopted'):
                errors.append('invalid revision pointer: '+e['id'])
    for rev in db.execute('SELECT r.*,e.kind FROM entry_revision r JOIN entry e ON e.id=r.entry_id'):
        if not profile(db,rev['id'],rev['kind']):errors.append('missing typed profile: '+rev['id'])
        if rev['status']=='adopted' and not db.execute("SELECT 1 FROM review_event WHERE revision_id=? AND decision='adopt'",(rev['id'],)).fetchone():errors.append('approval evidence missing: '+rev['id'])
    graph={}
    for rel in db.execute('SELECT x.*,e.kind source_kind,t.kind target_kind,tr.entry_id actual_target FROM entry_relation x JOIN entry_revision r ON r.id=x.revision_id JOIN entry e ON e.id=r.entry_id JOIN entry t ON t.id=x.target_id JOIN entry_revision tr ON tr.id=x.target_revision_id'):
        allowed=RELATIONS.get(rel['role'])
        if not allowed or rel['source_kind'] not in allowed[0] or rel['target_kind'] not in allowed[1] or rel['actual_target']!=rel['target_id']:
            errors.append('incompatible relation: '+rel['revision_id'])
        if rel['role']=='next_stage' and db.execute('SELECT 1 FROM entry WHERE working_revision_id=?',(rel['revision_id'],)).fetchone():graph.setdefault(rel['revision_id'].split('@')[0],[]).append(rel['target_id'])
    visiting=set();done=set()
    def visit(n):
        if n in visiting:return True
        if n in done:return False
        visiting.add(n)
        if any(visit(x) for x in graph.get(n,[])):return True
        visiting.remove(n);done.add(n);return False
    if any(visit(n) for n in graph):errors.append('cyclic realm transitions')
    for table in ('source_document','source_fragment'):
        for row in db.execute('SELECT id,body,sha256 FROM '+table):
            if hashlib.sha256(row['body'].encode()).hexdigest()!=row['sha256']:errors.append('source checksum mismatch: '+row['id'])
    for row in db.execute('SELECT s.*,r.entry_id actual_entry,r.status FROM snapshot_entry s JOIN entry_revision r ON r.id=s.revision_id'):
        if row['entry_id']!=row['actual_entry'] or row['status']!='adopted':errors.append('invalid snapshot revision')
    for row in db.execute('SELECT p.*,e.kind owner_kind,t.kind stage_kind,r.entry_id actual_stage FROM path_stage p JOIN entry_revision owner ON owner.id=p.revision_id JOIN entry e ON e.id=owner.entry_id JOIN entry t ON t.id=p.stage_id JOIN entry_revision r ON r.id=p.stage_revision_id'):
        if row['owner_kind']!='path' or row['stage_kind']!='realm' or row['stage_id']!=row['actual_stage']:
            errors.append('invalid path stage: '+row['revision_id'])
    return errors


def link(db, entry_id, role, target_id, conditions, reason):
    with transaction(db):
        old=get_entry(db,entry_id)
        rid=_copy_revision(db,old,{'summary':old['summary']},reason)
        db.execute('DELETE FROM entry_relation WHERE revision_id=? AND role=? AND target_id=?',(rid,role,target_id))
        add_relation(db,rid,role,target_id,conditions)
        db.execute('INSERT OR REPLACE INTO field_provenance VALUES(?,?,?,?)',(rid,'relations','needs_review',reason))
        errors=validate(db)
        if errors:raise ValueError('; '.join(errors))
    return rid


def dependents(db, entry_id):
    """Current downstream revisions retain pins; report whether the target moved."""
    target=get_entry(db,entry_id)
    rows=[dict(r) for r in db.execute('SELECT e.id, x.revision_id,x.role,x.target_revision_id FROM entry_relation x JOIN entry e ON e.working_revision_id=x.revision_id WHERE x.target_id=? ORDER BY e.id,x.role',(entry_id,))]
    rows += [dict(r) for r in db.execute("SELECT e.id,p.revision_id,'path_stage' role,p.stage_revision_id target_revision_id FROM path_stage p JOIN entry e ON e.working_revision_id=p.revision_id WHERE p.stage_id=? ORDER BY e.id",(entry_id,))]
    for row in rows:row['outdated']=row['target_revision_id']!=target['revision_id']
    return rows
