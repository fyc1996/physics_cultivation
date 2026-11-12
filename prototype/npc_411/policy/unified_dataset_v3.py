"""Immutable correction-v2 plus actual budget/consent observations, audited."""
import argparse,copy,gzip,json,random
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
from . import unified_policy_v3 as policy
from . import unified_dataset_v2 as parent
from .g1_information_dataset import dump,sha
from prototype.shared_world.foundation_practice import World,KIT
from prototype.shared_world.continuation import DAY,CAP,TARGET

BASE=Path('prototype/npc_policy/datasets/unified-d73-correction-v2')
ROLL=Path('prototype/npc_policy/runs/d73-unified-joint-v2')
VARIANTS=[dict(preparation=p,standing_access=v) for p in (0,50,90) for v in (True,False,None)]
SCENES=('short','full','free','expiry','one_off','owned','final','poor')

def bindings():
    return {**parent.bindings(),**{p:sha(p) for p in ('prototype/npc_policy/unified_dataset_v2.py',
        'prototype/npc_policy/learning_budget_policy.py','prototype/npc_policy/unified_policy_v3.py',__file__)}}

def identity(o,split):
    keys={'kind','line','group','sha256'}
    if split not in ('train','validation') or set(o)!=keys or type(o['line']) is not int or o['line']<1:raise ValueError('budget origin schema')
    if not isinstance(o['sha256'],str) or len(o['sha256'])!=64 or any(c not in '0123456789abcdef' for c in o['sha256']):raise ValueError('budget origin digest')
    if o['kind']=='course_v2':allowed=json.loads((BASE/'manifest.json').read_text(encoding='utf-8'))['groups'][split]
    elif o['kind']=='rollout_v2':allowed=['seed:60416'] if split=='train' else []
    elif o['kind']=='fixture':allowed=[f'budget:{s}' for s in range(62111 if split=='train' else 62161,62119 if split=='train' else 62169)]
    else:raise ValueError('budget origin alias')
    if o['group'] not in allowed:raise ValueError('budget origin world/split')
    return policy.digest([o['kind'],o['group'],o['line']])

def match_original(row,raw):
    if row.get('origin',{}).get('kind')=='course_v2' and row['origin']['group']!=raw['origin']['group']:raise ValueError('budget original world group')
    for key in ('view','plan_before','actual'):
        if policy.digest(row.get(key))!=policy.digest(raw.get(key)):raise ValueError('budget fabricated parent '+key)
    if row.get('preference_augmentation',False):
        if row['preferences'] not in VARIANTS:raise ValueError('budget unknown preference variant')
    elif row['preferences']!=raw['preferences']:raise ValueError('budget unmarked preference change')

def physical_key(o,base,v5):
    if o['kind']!='course_v2':return policy.digest([o['kind'],o['group'],o['line']])
    old=base[o['line']]['origin']
    if old['kind']=='base_v5':return parent.parent.observation_id(v5[old['line']]['origin'])
    return policy.digest([old['kind'],old.get('source'),old['group'],old['line']])

def inherited_flags(o,base,v5):
    aug=repeat=False
    if o['kind']=='course_v2':
        raw=base[o['line']];repeat='exposure_repeat' in raw;aug=bool(raw.get('preference_augmentation',False))
        if raw['origin']['kind']=='base_v5':
            upstream=v5[raw['origin']['line']];aug|=bool(upstream.get('preference_augmentation',False));repeat|='exposure_repeat' in upstream
    return dict(inherited_preference_augmentation=aug,inherited_exposure_repeat=repeat)

def record(raw,origin,pref=None):
    v=raw['view'];parent.parent._private_truth(v);p=raw['preferences'] if pref is None else pref;plan=raw['plan_before']
    c=policy.options(v,p,plan);x=policy.encode(v,p,plan,c);prob,ok=policy.targets(v,p,plan,c)
    return dict(view=copy.deepcopy(v),preferences=copy.deepcopy(p),plan_before=copy.deepcopy(plan),actual=copy.deepcopy(raw.get('actual')),
        origin=origin,preference_augmentation=pref is not None,inherited_preference_augmentation=False,inherited_exposure_repeat=False,
        candidates=c,features=x.tolist(),probability=prob.tolist(),acceptable=ok.tolist())

def scripted(seed,scene):
    w=World.fixture(count=4,seed=seed,rooms=4,owner='actor.2' if scene=='owned' else 'actor.1',practice_source=True)
    for actor in ('actor.1','actor.2'):
        p=w.state['actors'][actor];p.update(stage=TARGET,control=0,chapter_learned=False,source_control=80,progress=0,
            mana_capacity=w.rules.stages[TARGET]['mana_capacity'],life_limit_s=w.rules.life['realm.foundation'])
    w.state['budget_fixture_origin']='declared preT0 stable foundation bodies1/2, zero theory/practice/control; original finite money and single book'
    w.validate();trace=[dict(op='initial',state=json.loads(w.dump()))];plans={a:policy.initial_plan() for a in w.state['actors']};rows=[]
    def observe(actor):
        v=w.observe(actor);trace.append(dict(op='observe',actor=actor,view=v,plan_before=copy.deepcopy(plans[actor])))
        raw=dict(view=v,preferences=dict(preparation=75),plan_before=plans[actor],actual=None)
        origin=dict(kind='fixture',line=len(trace),group=f'budget:{seed}',sha256=policy.digest(trace[-1]))
        rows.append(record(raw,origin))
        for pref in VARIANTS:rows.append(record(raw,origin,pref))
        return v
    def command(actor,verb,**terms):
        cid=f'budget-fixture.{seed}.{len(trace)}';r=w.command(cid,actor,verb,**terms)
        if not r['accepted']:raise ValueError('budget fixture rejected '+r['reason'])
        p=plans[actor];p['continuation']['last_receipt']=r
        p['active_goal']=parent.parent.policy.goal_for(verb,parent.parent.policy.current_goal(p),w.state['actors'][actor]['stage'])
        trace.append(dict(op='command',actor=actor,cid=cid,verb=verb,terms=terms,receipt=r));return r['reference']
    def advance(seconds):w.advance(seconds);trace.append(dict(op='advance',seconds=seconds))
    observe('actor.2' if scene=='owned' else 'actor.1');command('actor.1','publish_practice',source=KIT)
    if scene=='owned':observe('actor.2');command('actor.2','self_study',copy='copy.foundation.1',seconds=CAP);advance(DAY);observe('actor.2')
    else:
        if scene=='one_off':ref=command('actor.1','post_reading',copy='copy.foundation.1',price=2,expires=w.state['now']+60*DAY)
        else:ref=command('actor.1','grant_access',copy='copy.foundation.1',price=0 if scene=='free' else 2,expires=w.state['now']+(DAY if scene=='expiry' else 360*DAY))
        if scene=='final':
            for _ in range(19):command('actor.2','use_access',access=ref,seconds=CAP);advance(DAY)
            command('actor.2','use_access',access=ref,seconds=7*3600);advance(DAY)
            offer=command('actor.2','sell',lot='focus.2',quantity=1,price=2);command('actor.3','accept',offer=offer)
        elif scene=='poor':
            offer=command('actor.3','sell',lot='focus.3',quantity=1,price=2);command('actor.2','accept',offer=offer);advance(17*3600)
        elif scene!='full':advance(17*3600)
        learner=observe('actor.2')
        if scene=='short':
            advance(3*3600);learner=observe('actor.2');advance(3*3600);learner=observe('actor.2')
        action='accept_reading' if scene=='one_off' else 'use_access';terms={'offer' if scene=='one_off' else 'access':ref}
        seconds=min(learner['practice']['available_seconds'],learner['continuation']['required_theory_seconds']-learner['continuation']['theory_seconds'])
        command('actor.2',action,seconds=seconds,**terms);advance(seconds);observe('actor.2');observe('actor.1')
    trace.append(dict(op='final',world_sha256=policy.digest(w.state)))
    return rows,trace

def replay_script(path):
    w=None;plans=None;observations={}
    for line,s in parent.read_rows(path):
        if s['op']=='initial':w=World(s['state']);plans={a:policy.initial_plan() for a in w.state['actors']}
        elif s['op']=='advance':w.advance(s['seconds'])
        elif s['op']=='command':
            r=w.command(s['cid'],s['actor'],s['verb'],**s['terms'])
            if r!=s['receipt']:raise ValueError('budget fixture command replay')
            p=plans[s['actor']];p['continuation']['last_receipt']=r
            p['active_goal']=parent.parent.policy.goal_for(s['verb'],parent.parent.policy.current_goal(p),w.state['actors'][s['actor']]['stage'])
        elif s['op']=='observe':
            v=w.observe(s['actor'])
            if v!=s['view'] or plans[s['actor']]!=s['plan_before']:raise ValueError('budget fixture K/plan replay')
            observations[line]=(s,dict(view=v,plan_before=plans[s['actor']],preferences=dict(preparation=75),actual=None))
            observations[line]=copy.deepcopy(observations[line])
        elif s['op']=='final' and policy.digest(w.state)!=s['world_sha256']:raise ValueError('budget fixture final replay')
    return observations

def original_rollout():
    m=json.loads((ROLL/'final-verification-v2.json').read_text(encoding='utf-8'))
    if m['status']!='PASS' or any(sha(p)!=h for p,h in m['sources'].items()):raise ValueError('budget parent proof/sources')
    check=next(r for r in m['checks'] if r['id']=='16-neural')
    if sha(ROLL/'16-neural/trace.jsonl.gz')!=check['artifacts']['trace.jsonl.gz']:raise ValueError('budget changed trajectory')
    return m

def coverage(rows,split):
    kinds=Counter();stages=Counter();trap=set();permission=set();aug=repeat=inherited_aug=inherited_repeat=0;groups=set()
    base=dict(parent.read_rows(BASE/f'{split}.jsonl.gz'));v5=dict(parent.read_rows(parent.BASE/f'{split}.jsonl.gz'))
    for r in rows:
        identity(r['origin'],split);key=physical_key(r['origin'],base,v5);groups.add(r['origin']['group']);kinds[r['origin']['kind']]+=1
        stages[parent.parent.stage(r['view'])]+=1;aug+=int(r['preference_augmentation']);repeat+=int('exposure_repeat' in r)
        inherited_aug+=int(r['inherited_preference_augmentation']);inherited_repeat+=int(r['inherited_exposure_repeat'])
        for q in r['candidates']:
            f=policy.budget.facts(r['view'],q)
            if f['short_fee_trap'] and f['can_wait_for_full_segment']:trap.add(key)
            if q['action'] and q['action'][0] in ('grant_access','post_reading'):permission.add(key)
    return dict(decisions=len(rows),kinds=dict(kinds),stages=dict(stages),distinct_trap_observations=len(trap),distinct_permission_observations=len(permission),
        new_preference_augmentations=aug,new_exposure_repeats=repeat,inherited_preference_augmentations=inherited_aug,
        inherited_exposure_repeats=inherited_repeat,groups=sorted(groups))

def admitted(cov):return all(c['distinct_trap_observations']>=3 and c['distinct_permission_observations']>=8 and parent.parent.NEEDED<=set(c['stages']) for c in cov.values())

def build(output):
    root=Path(output)
    if root.exists():raise ValueError('preserve budget course')
    for split in ('train','validation'):parent.load_checked(BASE,split)
    original_rollout();root.mkdir(parents=True);cov={};scripts={}
    for split in ('train','validation'):
        rows=[];base_rows=dict(parent.read_rows(BASE/f'{split}.jsonl.gz'));v5=dict(parent.read_rows(parent.BASE/f'{split}.jsonl.gz'))
        for line,raw in parent.read_rows(BASE/f'{split}.jsonl.gz'):
            r=record(raw,dict(kind='course_v2',line=line,group=raw['origin']['group'],sha256=policy.digest(raw)))
            r.update(inherited_flags(r['origin'],base_rows,v5))
            rows.append(r)
        if split=='train':
            buckets=defaultdict(list);seen=Counter();rng=random.Random(943)
            for line,raw in parent.read_rows(ROLL/'16-neural/trace.jsonl.gz'):
                if raw['op']!='decision':continue
                bucket=parent.parent.stage(raw['view'])
                if any(policy.budget.facts(raw['view'],c)['short_fee_trap'] for c in policy.options(raw['view'],raw['preferences'],raw['plan_before'])):bucket='budget_trap'
                seen[bucket]+=1;item=(line,raw)
                if len(buckets[bucket])<64:buckets[bucket].append(item)
                else:
                    j=rng.randrange(seen[bucket])
                    if j<64:buckets[bucket][j]=item
            for bucket in sorted(buckets):
                for line,raw in buckets[bucket]:
                    before=dict(view=raw['view'],preferences=raw['preferences'],plan_before=raw['plan_before'],actual=dict(action=raw['selected']['action'],receipt=raw['receipt']))
                    rows.append(record(before,dict(kind='rollout_v2',line=line,group='seed:60416',sha256=policy.digest(raw))))
        scripts[split]={}
        for i,scene in enumerate(SCENES):
            seed=(62111 if split=='train' else 62161)+i;extra,trace=scripted(seed,scene);file=f'fixture-{seed}.jsonl.gz'
            with gzip.open(root/file,'wt',encoding='utf-8') as f:
                for s in trace:f.write(json.dumps(s,separators=(',',':'))+'\n')
            replay_script(root/file);scripts[split][file]=sha(root/file);rows+=extra
        if split=='train':
            traps=[r for r in rows if any(policy.budget.facts(r['view'],c)['short_fee_trap'] and policy.budget.facts(r['view'],c)['can_wait_for_full_segment'] for c in r['candidates'])]
            for i in range(max(0,192-len(traps))):r=copy.deepcopy(traps[i%len(traps)]);r['exposure_repeat']=i+1;rows.append(r)
        arrays={k:[] for k in ('x','p','mask','acceptable')}
        with gzip.open(root/f'{split}.jsonl.gz','wt',encoding='utf-8') as f:
            for r in rows:
                n=len(r['candidates']);x=np.zeros((24,len(policy.FEATURES)),np.float32);p=np.zeros(24,np.float32);ok=np.zeros(24,bool)
                x[:n]=r['features'];p[:n]=r['probability'];ok[:n]=r['acceptable']
                for k,v in zip(arrays,(x,p,np.arange(24)<n,ok)):arrays[k].append(v)
                f.write(json.dumps(r,separators=(',',':'))+'\n')
        np.savez_compressed(root/f'{split}.npz',**{k:np.stack(v) for k,v in arrays.items()})
        cov[split]=dict(**coverage(rows,split),file_sha256=sha(root/f'{split}.npz'),raw_sha256=sha(root/f'{split}.jsonl.gz'))
    parent.parent.audit_groups({s:c['groups'] for s,c in cov.items()})
    m=dict(schema='unified-budget-course/0.1',sources=bindings(),base_manifest_sha256=sha(BASE/'manifest.json'),parent_final_sha256=sha(ROLL/'final-verification-v2.json'),
        policy_manifest=dict(feature_schema=policy.SCHEMA,feature_count=len(policy.FEATURES)),feature_spec=dict(sha256=policy.FEATURE_SHA,names=policy.FEATURES),
        coverage=cov,scripts=scripts,human_gold=False,development_validation_only=True,eligible_for_bounded_GPU_training=admitted(cov))
    dump(root/'manifest.json',m)
    for file in bindings():
        path=Path(file);rel=path.relative_to(Path.cwd()) if path.is_absolute() else path;dst=root/'source_snapshot'/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(path.read_bytes())
    return m

def load_checked(root,split):
    root=Path(root);m=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    if (m['schema']!='unified-budget-course/0.1' or m['sources']!=bindings() or m['feature_spec']!={'sha256':policy.FEATURE_SHA,'names':list(policy.FEATURES)} or
        m['policy_manifest']!={'feature_schema':policy.SCHEMA,'feature_count':len(policy.FEATURES)} or not m['eligible_for_bounded_GPU_training'] or not admitted(m['coverage'])):raise ValueError('budget course protocol/admission')
    if sha(BASE/'manifest.json')!=m['base_manifest_sha256'] or sha(ROLL/'final-verification-v2.json')!=m['parent_final_sha256']:raise ValueError('budget original proof')
    parent.load_checked(BASE,split);original_rollout();parent.parent.audit_groups({s:c['groups'] for s,c in m['coverage'].items()})
    for s in ('train','validation'):
        if sha(root/f'{s}.npz')!=m['coverage'][s]['file_sha256'] or sha(root/f'{s}.jsonl.gz')!=m['coverage'][s]['raw_sha256'] or any(sha(root/p)!=h for p,h in m['scripts'][s].items()):raise ValueError('budget course artifact')
    base=dict(parent.read_rows(BASE/f'{split}.jsonl.gz'));v5=dict(parent.read_rows(parent.BASE/f'{split}.jsonl.gz'))
    scripts={};rollout={};requests=defaultdict(set)
    for _,r in parent.read_rows(root/f'{split}.jsonl.gz'):
        o=r['origin'];identity(o,split)
        if o['kind']=='rollout_v2':requests['roll'].add(o['line'])
    if requests['roll']:
        for line,r in parent.read_rows(ROLL/'16-neural/trace.jsonl.gz'):
            if line in requests['roll']:rollout[line]=r
    seeds=list(range(62111 if split=='train' else 62161,62119 if split=='train' else 62169))
    if set(m['scripts'][split])!={f'fixture-{s}.jsonl.gz' for s in seeds}:raise ValueError('budget registered fixture set')
    for seed,scene in zip(seeds,SCENES):
        file=f'fixture-{seed}.jsonl.gz';_,expected_trace=scripted(seed,scene)
        actual_trace=[r for _,r in parent.read_rows(root/file)]
        if policy.digest(actual_trace)!=policy.digest(expected_trace):raise ValueError('budget invented fixture initial/commands')
        scripts[file]=replay_script(root/file)
    data=dict(np.load(root/f'{split}.npz'));count=m['coverage'][split]['decisions']
    if set(data)!={'x','p','mask','acceptable'} or any(data[k].dtype!=(np.float32 if k in ('x','p') else np.bool_) or data[k].shape!=((count,24,len(policy.FEATURES)) if k=='x' else (count,24)) for k in data):raise ValueError('budget tensor shape/type')
    rows=[];seen=set();base_lines=set()
    for i,r in parent.read_rows(root/f'{split}.jsonl.gz'):
        o=r['origin'];identity(o,split);line=o['line']
        if o['kind']=='course_v2':raw=base[line];expected=raw;base_lines.add(line)
        elif o['kind']=='rollout_v2':
            raw=rollout[line]
            if raw['op']!='decision':raise ValueError('budget nondecision source')
            expected=dict(view=raw['view'],preferences=raw['preferences'],plan_before=raw['plan_before'],actual=dict(action=raw['selected']['action'],receipt=raw['receipt']))
        else:
            file=f"fixture-{o['group'].split(':')[1]}.jsonl.gz";raw,expected=scripts[file][line]
        if policy.digest(raw)!=o['sha256']:raise ValueError('budget original row hash')
        match_original(r,expected)
        flags=inherited_flags(o,base,v5)
        if any(type(r.get(k)) is not bool or r[k]!=v for k,v in flags.items()) or type(r.get('preference_augmentation')) is not bool:raise ValueError('budget inherited augmentation metadata')
        key=policy.digest([identity(o,split),r['preferences']]);is_repeat=key in seen
        if is_repeat!=('exposure_repeat' in r) or ('exposure_repeat' in r and (type(r['exposure_repeat']) is not int or r['exposure_repeat']<1)):raise ValueError('budget unmarked/forged exposure repeat')
        seen.add(key);recomputed=record(expected,o,r['preferences'] if r['preference_augmentation'] else None)
        for k in ('candidates','features','probability','acceptable'):
            if policy.digest(r[k])!=policy.digest(recomputed[k]):raise ValueError('budget recomputed '+k)
        n=len(r['candidates']);index=i-1
        for k,field in [('x','features'),('p','probability'),('acceptable','acceptable')]:
            if not np.array_equal(data[k][index,:n],np.asarray(r[field],dtype=np.float32 if k!='acceptable' else bool)) or np.any(data[k][index,n:]!=0):raise ValueError('budget tensor/raw binding')
        if not np.array_equal(data['mask'][index],np.arange(24)<n):raise ValueError('budget mask')
        rows.append(r)
    measured=coverage(rows,split)
    if base_lines!=set(base) or len(rows)!=count or any(m['coverage'][split][k]!=v for k,v in measured.items()):raise ValueError('budget fabricated coverage/omitted parent')
    return data

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args();print(json.dumps(build(a.output)['coverage']),flush=True)
