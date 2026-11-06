"""Auditable correction: immutable v5 + opened v1 rollouts + actual full seats.

Old model scores never become labels. All labels are regenerated from the
unchanged personal observation, preferences and prior plan only.
"""
import argparse,copy,gzip,json,random
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
from . import unified_policy_v2 as policy
from . import unified_dataset as parent
from .g1_information_dataset import dump,sha
from prototype.shared_world.foundation_practice import World
from prototype.shared_world.continuation import DAY,TARGET

BASE=Path('prototype/npc_policy/datasets/unified-d73-v5')
ROLLOUT=Path('prototype/npc_policy/runs/d73-unified-joint-v1')


def bindings():
    return {**parent.bindings(),**{str(p):sha(p) for p in
        ('prototype/npc_policy/unified_policy_v2.py',__file__,policy.CONTENT)}}


def read_rows(path):
    with gzip.open(path,'rt',encoding='utf-8') as f:
        for i,line in enumerate(f,1):yield i,json.loads(line)


def identity(origin,split):
    if split not in ('train','validation'):raise ValueError('correction split')
    kind=origin.get('kind');keys={'kind','line','group','sha256'}
    if type(origin.get('line')) is not int or origin['line']<1:raise ValueError('correction origin line')
    h=origin.get('sha256')
    if not isinstance(h,str) or len(h)!=64 or any(c not in '0123456789abcdef' for c in h):raise ValueError('correction origin hash')
    groups=json.loads((BASE/'manifest.json').read_text(encoding='utf-8'))['groups'][split]
    if kind=='base_v5':
        if origin['group'] not in groups:raise ValueError('correction base group')
    elif kind=='rollout_v1':
        keys.add('source');allowed={'4-neural':59304,'4-rule':59304} if split=='train' else {'16-neural':59316}
        if origin.get('source') not in allowed or origin['group']!='seed:'+str(allowed[origin['source']]):raise ValueError('correction rollout group/source')
    elif kind=='occupied_fixture':
        if origin['group']!=('curated:58311' if split=='train' else 'curated:58361'):raise ValueError('correction fixture group')
    else:raise ValueError('correction unknown origin')
    if set(origin)!=keys:raise ValueError('correction origin metadata')
    return policy.digest([kind,origin.get('source'),origin['group'],origin['line']])


def convert(raw,origin):
    v,p,plan=raw['view'],raw['preferences'],raw['plan_before'];parent._private_truth(v)
    c=policy.options(v,p,plan);x=policy.encode(v,p,plan,c);prob,ok=policy.targets(v,p,plan,c)
    return dict(view=copy.deepcopy(v),preferences=copy.deepcopy(p),plan_before=copy.deepcopy(plan),
        actual=copy.deepcopy(raw.get('actual')),origin=origin,candidates=c,features=x.tolist(),probability=prob.tolist(),acceptable=ok.tolist())


def match_parent(row,raw):
    for key in ('view','preferences','plan_before','actual'):
        if policy.digest(row.get(key))!=policy.digest(raw.get(key)):raise ValueError('correction parent '+key)


def replay_journal(path):
    w=None;plans=None
    for _,step in read_rows(path):
        op=step['op']
        if op=='initial':w=World(step['state']);plans={a:policy.initial_plan() for a in w.state['actors']}
        elif op=='advance':w.advance(step['seconds'])
        elif op=='command':
            r=w.command(step['cid'],step['actor'],step['verb'],**step['terms'])
            if r!=step['receipt']:raise ValueError('correction journal receipt')
            p=plans[step['actor']];p['continuation']['last_receipt']=r
            p['active_goal']=parent.policy.goal_for(step['verb'],parent.policy.current_goal(p),w.state['actors'][step['actor']]['stage'])
        elif op=='observe':
            if w.observe(step['actor'])!=step['view']:raise ValueError('correction journal K')
        elif op=='final':
            if policy.digest(w.state)!=step['world_sha256']:raise ValueError('correction journal final')
        else:raise ValueError('correction journal op')
    return w,plans


def occupied_fixture(root,split):
    w,plans=replay_journal(BASE/f'curated-{split}.jsonl.gz');steps=[dict(op='initial',state=json.loads(w.dump()))]
    # Continue the real scripted course, without changing any asset or actor.
    initial_plans=copy.deepcopy(plans);samples=[];group='curated:'+str(w.state['seed'])
    for actor in ('actor.0','actor.1'):
        cid='correction.seat.'+actor;terms=dict(seconds=8*3600);r=w.command(cid,actor,'breathe',**terms)
        if not r['accepted']:raise ValueError('correction actual full-seat fixture '+r['reason'])
        p=plans[actor];p['continuation']['last_receipt']=r;p['active_goal']='recovery'
        steps.append(dict(op='command',cid=cid,actor=actor,verb='breathe',terms=terms,receipt=r))
    def observe():
        v=w.observe('actor.2');steps.append(dict(op='observe',actor='actor.2',view=v))
        raw=dict(view=v,preferences=dict(preparation=75),plan_before=copy.deepcopy(plans['actor.2']),actual=None)
        samples.append(convert(raw,dict(kind='occupied_fixture',line=len(steps),group=group,sha256=policy.digest(steps[-1]))))
    observe();w.advance(8*3600);steps.append(dict(op='advance',seconds=8*3600));observe()
    steps.append(dict(op='final',world_sha256=policy.digest(w.state)))
    path=root/f'occupied-{split}.jsonl.gz'
    with gzip.open(path,'wt',encoding='utf-8') as f:
        for step in steps:f.write(json.dumps(step,separators=(',',':'))+'\n')
    replay,other=replay_journal(path)
    if replay.dump()!=w.dump():raise ValueError('correction seats final')
    return samples,dict(path=path.name,sha256=sha(path),initial_plans=initial_plans,actual_commands=2,actual_autonomous_choices=0)


def checked_parents():
    m=json.loads((ROLLOUT/'final-verification.json').read_text(encoding='utf-8'))
    if m['integrity_status']!='PASS' or m['behavior_status']!='NEEDS_CORRECTION':raise ValueError('correction prior evidence')
    if any(sha(p)!=h for p,h in m['sources'].items()):raise ValueError('correction changed frozen v1 sources')
    checks={r['id']:r for r in m['checks']}
    for name in ('4-neural','4-rule','16-neural'):
        for file,h in checks[name]['artifacts'].items():
            if sha(ROLLOUT/name/file)!=h:raise ValueError('correction changed rollout artifact')
    return m


def coverage(rows,split):
    kinds=Counter();unique=defaultdict(set);physical=defaultdict(set);stages=Counter();repeats=0
    originals=dict(read_rows(BASE/f'{split}.jsonl.gz'))
    for row in rows:
        key=identity(row['origin'],split);kind=row['origin']['kind'];kinds[kind]+=1
        unique[kind].add(key)
        physical[kind].add(parent.observation_id(originals[row['origin']['line']]['origin']) if kind=='base_v5' else key)
        stages[parent.stage(row['view'])]+=1;repeats+=int('exposure_repeat' in row)
    return dict(decisions=len(rows),kinds=dict(kinds),unique={k:len(v) for k,v in unique.items()},
        unique_original_observations={k:len(v) for k,v in physical.items()},stages=dict(stages),exposure_repeats=repeats)


def build(output):
    root=Path(output)
    if root.exists():raise ValueError('preserve correction course')
    for split in ('train','validation'):parent.load_checked(BASE,split)
    checked_parents();root.mkdir(parents=True);cov={};groups={};fixtures={}
    for split in ('train','validation'):
        rows=[]
        for i,raw in read_rows(BASE/f'{split}.jsonl.gz'):
            row=convert(raw,dict(kind='base_v5',line=i,group=raw['origin']['world_group'],sha256=policy.digest(raw)))
            if 'exposure_repeat' in raw:row['exposure_repeat']=raw['exposure_repeat']
            rows.append(row)
        buckets=defaultdict(list);seen=Counter();rng=random.Random(914 if split=='train' else 916)
        for name in (('4-neural','4-rule') if split=='train' else ('16-neural',)):
            for i,raw in read_rows(ROLLOUT/name/'trace.jsonl.gz'):
                if raw['op']!='decision' or not raw['view']['self']['alive']:continue
                v=raw['view'];bucket=parent.stage(v)
                if v['self']['stage']==TARGET and v['self']['control']>=20 and not v['self']['chapter_learned']:bucket='overcontrol'
                seen[bucket]+=1
                sample=(name,i,raw)
                if len(buckets[bucket])<96:buckets[bucket].append(sample)
                else:
                    j=rng.randrange(seen[bucket])
                    if j<96:buckets[bucket][j]=sample
        for bucket in sorted(buckets):
            for name,i,raw in buckets[bucket]:
                source=dict(view=raw['view'],preferences=raw['preferences'],plan_before=raw['plan_before'],actual=dict(action=raw['selected']['action'],receipt=raw['receipt']))
                rows.append(convert(source,dict(kind='rollout_v1',source=name,line=i,group='seed:'+str(59304 if split=='train' else 59316),sha256=policy.digest(raw))))
        extra,fixtures[split]=occupied_fixture(root,split);rows+=extra
        if split=='train':
            for n in range(62):row=copy.deepcopy(extra[n%2]);row['exposure_repeat']=n+1;rows.append(row)
        tensors={k:[] for k in ('x','p','mask','acceptable')}
        with gzip.open(root/f'{split}.jsonl.gz','wt',encoding='utf-8') as f:
            for row in rows:
                n=len(row['candidates']);x=np.zeros((24,len(policy.FEATURES)),np.float32);p=np.zeros(24,np.float32);ok=np.zeros(24,bool)
                x[:n]=row['features'];p[:n]=row['probability'];ok[:n]=row['acceptable']
                for key,value in zip(tensors,(x,p,np.arange(24)<n,ok)):tensors[key].append(value)
                f.write(json.dumps(row,separators=(',',':'))+'\n')
        np.savez_compressed(root/f'{split}.npz',**{k:np.stack(v) for k,v in tensors.items()})
        cov[split]=dict(**coverage(rows,split),file_sha256=sha(root/f'{split}.npz'),raw_sha256=sha(root/f'{split}.jsonl.gz'))
        groups[split]=sorted({r['origin']['group'] for r in rows})
    parent.audit_groups(groups)
    m=dict(schema='unified-correction-course/0.1',sources=bindings(),base_manifest_sha256=sha(BASE/'manifest.json'),parent_final_sha256=sha(ROLLOUT/'final-verification.json'),
        policy_manifest=dict(feature_schema=policy.SCHEMA,feature_count=len(policy.FEATURES)),feature_spec=dict(sha256=policy.FEATURE_SHA,names=policy.FEATURES),
        coverage=cov,groups=groups,fixtures=fixtures,human_gold=False,development_validation_only=True,
        labels_from_original_personal_K_only=True,opened_development_worlds=[59304,59316],eligible_for_bounded_GPU_training=True)
    dump(root/'manifest.json',m)
    for p in bindings():
        path=Path(p);relative=path.relative_to(Path.cwd()) if path.is_absolute() else path;target=root/'source_snapshot'/relative
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(path.read_bytes())
    return m


def load_checked(root,split):
    root=Path(root);m=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    if (m['schema']!='unified-correction-course/0.1' or m['sources']!=bindings() or m['feature_spec']!={'sha256':policy.FEATURE_SHA,'names':list(policy.FEATURES)} or
        m['policy_manifest']!={'feature_schema':policy.SCHEMA,'feature_count':len(policy.FEATURES)} or not m['eligible_for_bounded_GPU_training']):raise ValueError('correction source/schema')
    if sha(BASE/'manifest.json')!=m['base_manifest_sha256'] or sha(ROLLOUT/'final-verification.json')!=m['parent_final_sha256']:raise ValueError('correction parent proof')
    parent.load_checked(BASE,split);checked_parents();parent.audit_groups(m['groups'])
    for s in ('train','validation'):
        if sha(root/f'{s}.npz')!=m['coverage'][s]['file_sha256'] or sha(root/f'{s}.jsonl.gz')!=m['coverage'][s]['raw_sha256'] or sha(root/m['fixtures'][s]['path'])!=m['fixtures'][s]['sha256']:raise ValueError('correction artifacts')
    base_rows=dict(read_rows(BASE/f'{split}.jsonl.gz'));rollouts={};fixture=m['fixtures'][split];path=root/fixture['path'];fw,fp=replay_journal(path)
    # Initial fixture is bound to the actual v5 final, including the actor plan.
    prior,prior_plans=replay_journal(BASE/f'curated-{split}.jsonl.gz')
    steps=dict(read_rows(path))
    if steps[1]['state']!=prior.state or fixture['initial_plans']!=prior_plans:raise ValueError('correction invented fixture start')
    w=World(steps[1]['state']);plans=copy.deepcopy(prior_plans);fixture_rows={};commands=0
    for i,step in steps.items():
        if step['op']=='command':
            r=w.command(step['cid'],step['actor'],step['verb'],**step['terms']);p=plans[step['actor']];p['continuation']['last_receipt']=r;p['active_goal']='recovery';commands+=1
        elif step['op']=='advance':w.advance(step['seconds'])
        elif step['op']=='observe':fixture_rows[i]=dict(view=w.observe(step['actor']),preferences=dict(preparation=75),plan_before=copy.deepcopy(plans[step['actor']]),actual=None)
    if commands!=2 or fixture['actual_commands']!=commands or fixture['actual_autonomous_choices']!=0:raise ValueError('correction fixture counts')
    tensors=dict(np.load(root/f'{split}.npz'));rows=[]
    for i,row in read_rows(root/f'{split}.jsonl.gz'):
        origin=row['origin'];identity(origin,split);kind=origin['kind'];line=origin['line']
        if kind=='base_v5':raw=base_rows[line];expected=raw
        elif kind=='rollout_v1':
            name=origin['source']
            if name not in rollouts:rollouts[name]=dict(read_rows(ROLLOUT/name/'trace.jsonl.gz'))
            raw=rollouts[name][line]
            if raw['op']!='decision':raise ValueError('correction nondecision origin')
            expected=dict(view=raw['view'],preferences=raw['preferences'],plan_before=raw['plan_before'],actual=dict(action=raw['selected']['action'],receipt=raw['receipt']))
        else:raw=steps[line];expected=fixture_rows[line]
        if policy.digest(raw)!=origin['sha256']:raise ValueError('correction original row digest')
        match_parent(row,expected);recomputed=convert(expected,origin)
        for key in ('features','probability','acceptable','candidates'):
            if policy.digest(row[key])!=policy.digest(recomputed[key]):raise ValueError('correction recomputed '+key)
        rows.append(row);n=len(row['candidates']);index=i-1
        for key,field in [('x','features'),('p','probability'),('acceptable','acceptable')]:
            if not np.array_equal(tensors[key][index,:n],np.asarray(row[field],dtype=np.float32 if key!='acceptable' else bool)) or np.any(tensors[key][index,n:]!=0):raise ValueError('correction tensor/raw')
        if not np.array_equal(tensors['mask'][index],np.arange(24)<n):raise ValueError('correction mask')
    count=len(rows)
    if set(tensors)!={'x','p','mask','acceptable'} or any(tensors[k].dtype!=(np.float32 if k in ('x','p') else np.bool_) or tensors[k].shape!=((count,24,len(policy.FEATURES)) if k=='x' else (count,24)) for k in tensors):raise ValueError('correction tensor shape/type')
    if sorted({r['origin']['group'] for r in rows})!=m['groups'][split] or any(m['coverage'][split][k]!=v for k,v in coverage(rows,split).items()):raise ValueError('correction fabricated coverage')
    if m['coverage'][split]['unique'].get('occupied_fixture')!=2 or m['coverage'][split]['unique'].get('rollout_v1',0)<20:raise ValueError('correction insufficient support')
    return tensors


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args();print(json.dumps(build(a.output)['coverage']),flush=True)
