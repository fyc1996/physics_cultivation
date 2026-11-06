"""Complete immutable v3 course plus independent, replayed copy-knowledge worlds."""
import argparse,copy,gzip,json
from collections import Counter
from pathlib import Path
import numpy as np
from . import unified_dataset_v3 as parent,unified_policy_v4 as policy
from .learning_access_audit import bindings as audited_bindings
from prototype.shared_world.audit_prefix_cache import bound_bytes,sha,dump
from prototype.shared_world.personal_projection import World
from prototype.shared_world.message_throughput import World as Reference
from prototype.shared_world.continuation import DAY,CAP,TARGET

BASE=Path('prototype/npc_policy/datasets/unified-budget-v3')
BASE_SHA='34801062d127bf60c2184d1909610b15a26478e98a2bb08fc5bb08d2acffeb9f'
SEEDS={'train':tuple(range(65111,65135)),'validation':tuple(range(65211,65223))}
VARIANTS=tuple(dict(preparation=p,standing_access=s) for p in (0,50,90) for s in (True,False,None))
NEEDED=parent.parent.parent.NEEDED

def parent_manifest():return json.loads(bound_bytes(BASE/'manifest.json',BASE_SHA))
def bindings():return {**parent.bindings(),**audited_bindings(),__file__:sha(__file__)}
def group(value):return 'seed:'+str(int(value.split(':')[-1]))
def check_groups(groups):
    if {group(g) for g in groups['train']}&{group(g) for g in groups['validation']}:raise ValueError('access course physical world leakage')
def fixture_identity(seed,split):
    if split not in SEEDS or type(seed) is not int or seed not in SEEDS[split]:raise ValueError('access course fixture split')
    return f'access:{seed}'

def record(raw,origin,pref=None):
    v=raw['view'];p=raw['preferences'] if pref is None else pref;plan=raw['plan_before'];c=policy.options(v,p,plan)
    x=policy.encode(v,p,plan,c);prob,ok=policy.targets(v,p,plan,c)
    return dict(view=copy.deepcopy(v),preferences=copy.deepcopy(p),plan_before=copy.deepcopy(plan),actual=copy.deepcopy(raw.get('actual')),
        origin=origin,physical_world_group=group(origin['group']),candidates=c,features=x.tolist(),probability=prob.tolist(),acceptable=ok.tolist())

def convert_parent(raw,line):
    r=record(raw,dict(kind='parent_v3',line=line,group=raw['origin']['group'],sha256=policy.digest(raw)))
    content={'view','preferences','plan_before','actual','candidates','features','probability','acceptable'}
    r['parent_metadata']={k:copy.deepcopy(v) for k,v in raw.items() if k not in content}
    return r

def scripted(seed):
    if type(seed) is not int or seed<0:raise ValueError('access script seed')
    owner=f'actor.{seed%2}';price=(0,1,2,4)[seed%4];delay=(0,300,900)[seed%3];duration=(3600,7200,14400)[seed%3]
    w=World.fixture(count=4,seed=seed,rooms=4,owner=owner,notice_delay=delay,practice_source=True)
    for p in w.state['actors'].values():
        p.update(stage=TARGET,control=0,chapter_learned=False,source_control=80,progress=0,
            mana_capacity=w.rules.stages[TARGET]['mana_capacity'],life_limit_s=w.rules.life['realm.foundation'])
    w.state['access_course_fixture_origin']='declared finite preT0 stable4,zero current learning,original money/materials and one book';w.validate()
    trace=[dict(op='initial',state=json.loads(w.dump()))];rows=[];plans={a:policy.initial_plan() for a in w.state['actors']};pref=dict(preparation=seed%101,standing_access=True)
    def observe(actor,phase,decision=True):
        view=w.observe(actor);raw=dict(op='observe',actor=actor,view=view,preferences=pref,plan_before=copy.deepcopy(plans[actor]),phase=phase,decision=decision)
        trace.append(raw)
        if decision:
            origin=dict(kind='fixture',line=len(trace),group=f'access:{seed}',sha256=policy.digest(raw))
            for p in (pref,*[v for v in VARIANTS if v!=pref]):
                r=record(raw,origin,p);r['preference_augmentation']=p!=pref;rows.append(r)
        return view
    def command(actor,verb,accepted=True,**terms):
        cid=f'access-script.{seed}.{len(trace)}';r=w.command(cid,actor,verb,**terms)
        if r['accepted'] is not accepted:raise ValueError('access fixture unexpected command outcome '+r['reason'])
        trace.append(dict(op='command',actor=actor,cid=cid,verb=verb,terms=terms,receipt=r))
        plans[actor]['continuation']['last_receipt']=copy.deepcopy(r);plans[actor]['last_execution']=dict(proposal='script.'+cid,**r)
        if verb in ('use_access','accept_reading','self_study'):plans[actor]['active_goal']='theory'
        return r['reference']
    def advance(n):w.advance(n);trace.append(dict(op='advance',seconds=n))
    observe(owner,'owner_before_consent');observe('actor.2','no_permission')
    licensed=command(owner,'grant_access',copy='copy.foundation.1',price=price,expires=w.state['now']+20*DAY)
    quote=command(owner,'post_reading',copy='copy.foundation.1',price=price,expires=w.state['now']+1)
    observe('actor.2','known_quotes')
    command('actor.3','accept_reading',offer=quote,seconds=duration);advance(2)
    observe('actor.2','expired_quote_still_running');observe(owner,'owned_copy_away');observe('actor.3','own_reading_running')
    advance(duration-2);observe('actor.2','ended_before_delivery')
    if delay:advance(delay)
    observe('actor.2','delivered_release')
    quote=command(owner,'post_reading',copy='copy.foundation.1',price=price,expires=w.state['now']+DAY)
    command('actor.3','accept_reading',offer=quote,seconds=7200);observe('actor.2','historical_release_then_new_running')
    advance(7200+delay);observe('actor.2','second_release')
    command('actor.3','use_access',access=licensed,seconds=3600);observe('actor.2','private_busy_is_unknown')
    command('actor.2','use_access',accepted=False,access=licensed,seconds=3600);observe('actor.2','refusal_feedback_not_immediate_redecision',False)
    advance(3600+delay);observe('actor.2','released_after_refusal')
    command('actor.2','use_access',access=licensed,seconds=CAP);advance(CAP);observe('actor.2','paid_learning_result');observe(owner,'income_result')
    command(owner,'self_study',copy='copy.foundation.1',seconds=3600);observe(owner,'own_self_study');observe('actor.2','private_owner_study_unknown')
    advance(3600+delay);observe('actor.2','owner_reading_finished')
    trace.append(dict(op='final',world_sha256=policy.digest(w.state)));return rows,trace

def replay(trace):
    w=None;plans={};observations={}
    for line,s in enumerate(trace,1):
        if s['op']=='initial':w=Reference(copy.deepcopy(s['state']));plans={a:policy.initial_plan() for a in w.state['actors']}
        elif s['op']=='advance':w.advance(s['seconds'])
        elif s['op']=='command':
            r=w.command(s['cid'],s['actor'],s['verb'],**s['terms'])
            if r!=s['receipt']:raise ValueError('access fixture independent command replay')
            plans[s['actor']]['continuation']['last_receipt']=copy.deepcopy(r);plans[s['actor']]['last_execution']=dict(proposal='script.'+s['cid'],**r)
            if s['verb'] in ('use_access','accept_reading','self_study'):plans[s['actor']]['active_goal']='theory'
        elif s['op']=='observe':
            v=w.observe(s['actor'])
            if v!=s['view'] or plans[s['actor']]!=s['plan_before']:raise ValueError('access fixture independent K/plan replay')
            observations[line]=copy.deepcopy(s)
        elif s['op']=='final':
            if policy.digest(w.state)!=s['world_sha256']:raise ValueError('access fixture final replay')
        else:raise ValueError('access fixture op')
    return observations

def arrays(rows):
    data={'x':np.zeros((len(rows),24,148),np.float32),'p':np.zeros((len(rows),24),np.float32),
        'mask':np.zeros((len(rows),24),bool),'acceptable':np.zeros((len(rows),24),bool)}
    for i,r in enumerate(rows):
        n=len(r['candidates'])
        if not 1<=n<=24:raise ValueError('access candidate capacity')
        for k,field in [('x','features'),('p','probability'),('acceptable','acceptable')]:data[k][i,:n]=r[field]
        data['mask'][i,:n]=True
    return data
def check_arrays(data,rows):
    expected=arrays(rows)
    if set(data)!=set(expected) or any(data[k].dtype!=a.dtype or data[k].shape!=a.shape or not np.array_equal(data[k],a) for k,a in expected.items()):raise ValueError('access raw/tensor binding')

def coverage(rows):
    stages=Counter();busy=set();unknown=set();release=set();groups=set();aug=0;inherited=0
    for r in rows:
        stages[parent.parent.parent.stage(r['view'])]+=1;groups.add(r['physical_world_group']);aug+=int(r.get('preference_augmentation',False))
        inherited+=int('exposure_repeat' in r.get('parent_metadata',{}))
        if r['origin']['kind']!='fixture':continue
        f=[policy.access.facts(r['view'],q) for q in r['candidates'] if q['action'] and q['action'][0] in policy.access.READ_VERBS]
        g=r['physical_world_group']
        if any(x['occupancy']=='KNOWN_BUSY' for x in f):busy.add(g)
        if any(x['occupancy']=='UNKNOWN' for x in f):unknown.add(g)
        if any(x['latest_release_at'] is not None for x in f):release.add(g)
    return dict(decisions=len(rows),stages=dict(stages),groups=sorted(groups),distinct_busy_worlds=len(busy),distinct_unknown_worlds=len(unknown),distinct_release_worlds=len(release),
        parent_rows=sum(r['origin']['kind']=='parent_v3' for r in rows),new_preference_augmentations=aug,parent_exposure_repeats_preserved=inherited)
def admitted(cov):return all(NEEDED<=set(c['stages']) and all(c[k]>=(16 if s=='train' else 8) for k in ('distinct_busy_worlds','distinct_unknown_worlds','distinct_release_worlds')) for s,c in cov.items())

def expected_rows(split):
    parent_manifest();parent.load_checked(BASE,split)
    rows=[convert_parent(raw,line) for line,raw in parent.parent.read_rows(BASE/f'{split}.jsonl.gz')];scripts={}
    for seed in SEEDS[split]:
        fixture_identity(seed,split);extra,trace=scripted(seed);replay(trace);scripts[f'fixture-{seed}.jsonl.gz']=trace;rows+=extra
    return rows,scripts
def write_rows(path,rows):
    with gzip.open(path,'wt',encoding='utf-8') as f:
        for r in rows:f.write(json.dumps(r,separators=(',',':'))+'\n')
def build(output):
    root=Path(output)
    if root.exists():raise ValueError('preserve access training course')
    root.mkdir(parents=True);cov={};scripts={};source=bindings()
    for split in SEEDS:
        rows,journals=expected_rows(split);data=arrays(rows);check_arrays(data,rows);write_rows(root/f'{split}.jsonl.gz',rows);np.savez_compressed(root/f'{split}.npz',**data)
        scripts[split]={}
        for name,trace in journals.items():write_rows(root/name,trace);scripts[split][name]=sha(root/name)
        cov[split]=dict(**coverage(rows),file_sha256=sha(root/f'{split}.npz'),raw_sha256=sha(root/f'{split}.jsonl.gz'))
        print('course',split,json.dumps(cov[split]),flush=True)
    check_groups({s:c['groups'] for s,c in cov.items()})
    manifest=dict(schema='unified-access-course/0.1',sources=source,parent_manifest_sha256=BASE_SHA,coverage=cov,scripts=scripts,
        policy_manifest=dict(feature_schema=policy.SCHEMA,feature_count=148),feature_spec=dict(sha256=policy.FEATURE_SHA,names=list(policy.FEATURES)),
        eligible_for_bounded_GPU_training=admitted(cov),human_gold=False,development_validation_only=True)
    if not manifest['eligible_for_bounded_GPU_training']:raise ValueError('access course admission coverage')
    for file,h in source.items():
        path=Path(file);rel=path.relative_to(Path.cwd()) if path.is_absolute() else path;dest=root/'source_snapshot'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(bound_bytes(path,h))
    dump(root/'manifest.json',manifest);return manifest
def checked(root,split):
    root=Path(root)
    if split not in SEEDS:raise ValueError('access split')
    m=json.loads((root/'manifest.json').read_bytes())
    if (m.get('schema')!='unified-access-course/0.1' or m.get('sources')!=bindings() or m.get('parent_manifest_sha256')!=BASE_SHA or
        m.get('policy_manifest')!=dict(feature_schema=policy.SCHEMA,feature_count=148) or m.get('feature_spec')!=dict(sha256=policy.FEATURE_SHA,names=list(policy.FEATURES)) or
        m.get('eligible_for_bounded_GPU_training') is not True):raise ValueError('access course binding')
    for file,h in m['sources'].items():
        path=Path(file);rel=path.relative_to(Path.cwd()) if path.is_absolute() else path;bound_bytes(path,h);bound_bytes(root/'source_snapshot'/rel,h)
    check_groups({s:c['groups'] for s,c in m['coverage'].items()})
    rows,scripts=expected_rows(split);actual=[r for _,r in parent.parent.read_rows(root/f'{split}.jsonl.gz')]
    if policy.digest(rows)!=policy.digest(actual):raise ValueError('access fabricated/omitted parent or fixture/metadata/labels')
    expected_scripts={f'fixture-{s}.jsonl.gz' for s in SEEDS[split]}
    if set(m['scripts'][split])!=expected_scripts:raise ValueError('access registered script set')
    for name,trace in scripts.items():
        bound_bytes(root/name,m['scripts'][split][name]);raw=[r for _,r in parent.parent.read_rows(root/name)]
        if policy.digest(raw)!=policy.digest(trace):raise ValueError('access scripted provenance')
        replay(raw)
    bound_bytes(root/f'{split}.npz',m['coverage'][split]['file_sha256']);bound_bytes(root/f'{split}.jsonl.gz',m['coverage'][split]['raw_sha256'])
    with np.load(root/f'{split}.npz') as archive:data={k:archive[k] for k in archive.files}
    check_arrays(data,rows);measured=coverage(rows)
    if any(m['coverage'][split].get(k)!=v for k,v in measured.items()) or not admitted(m['coverage']):raise ValueError('access fabricated admission')
    return data,rows
def load_checked(root,split):return checked(root,split)[0]

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args();build(a.output)
