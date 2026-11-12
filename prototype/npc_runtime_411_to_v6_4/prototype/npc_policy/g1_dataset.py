"""Finite legal worlds -> decision-before-result records and grouped tensors."""
import argparse
from collections import Counter
import copy
import gzip
import hashlib
import json
from pathlib import Path
import random

import numpy as np
from .g1_contract import options,encode,project,FEATURES,FEATURE_SHA,SCHEMA,DAY
from .g1_labels import targets,SCHEMA as LABEL_SCHEMA
from prototype.shared_world.g1_procurement import World
from prototype.shared_world.g1_execution import MEDIUM

SOURCES=['prototype/shared_world/'+tail for tail in ('g1_rules.py','g1_execution.py','g1_preparation.py',
 'preparation_rules.py','native_growth.py','g1_supply.py','supply_rules.py','g1_procurement.py',
 'procurement_policy.py','tools/validate_supply.py','build_g1math/growth_math.dll','build_g1math/manifest.json')]
SOURCES+=['prototype/npc_policy/'+tail for tail in ('g1_contract.py','g1_labels.py','g1_dataset.py','g1_backend.py','model.py')]

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def dump(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def bindings():return {name:sha(name) for name in SOURCES}


def scene(seed):
    rng=random.Random(seed);ids=[f'actor.{i}' for i in range(16)];rng.shuffle(ids)
    w=World.fixture(count=16,seed=seed,rooms=rng.choice((2,4,8)),plants=rng.randrange(1,7),
        initial_age_days=rng.choice((300,350,359,360,449)),grower=ids[0],maker=ids[1],world_id='g1-course-'+str(seed))
    # A legal finite T0 redistribution, declared BEFORE any action/observation.
    allocation=Counter(rng.randrange(16) for _ in range(64))
    for i in range(16):
        person=w.state['actors'][f'actor.{i}'];person['control']=rng.choice((40,60,80))
        person['progress']=rng.choice((9990,10000,10000));person['mana']=rng.choice((10,38,46))
        lot=w.state['lots'][f'medium.{i}'];age=rng.choice((0,0,150,175,179,181))
        lot.update(quantity=allocation[i],created_at=w.state['now']-age*DAY,
                   label_made_at=w.state['now']-age*DAY,expires=w.state['now']+(180-age)*DAY)
    profile=seed%8
    maker=ids[1]
    if profile in (0,1,2):
        w._fund(maker,'res.dew_herb',100,potency=100)
        w.state['actors'][maker]['mana']=46
        if profile==1:w._fund(maker,'res.clean_water',2)
        if profile==2:w._fund(maker,'res.binder',200)
    targets=ids[2:8]
    if profile in (3,4,5,6):
        # Declare six preparation-ready holders BEFORE actual setup actions.
        lots=[w.state['lots']['medium.'+actor.split('.')[-1]] for actor in targets]
        donors=[l for l in w.state['lots'].values() if l['item']==MEDIUM and l not in lots]
        pool=sum(l['quantity'] for l in lots+donors)
        for l in lots+donors:l['quantity']=0
        for l in lots:
            l.update(quantity=4,created_at=w.state['now'],label_made_at=w.state['now'],expires=w.state['now']+180*DAY)
        donors[0]['quantity']=pool-4*len(lots)
        for actor in targets:w.state['actors'][actor].update(progress=10000,mana=46,control=100)
    w.state['g1_course_origin']='declared finite T0 redistribution/older labelled batches, no invented prior interactions'
    w.validate()
    for i in range(16):
        lot=w.state['lots'][f'medium.{i}']
        if lot['quantity'] and rng.random()<.8:
            amount=min(lot['quantity'],rng.choice((1,2,4)))
            w.command(f'initial-quote.{i}',f'actor.{i}','sell',lot=lot['id'],quantity=amount,price=amount*rng.randrange(1,5))
    prng=random.Random(seed+100000)
    prefs={actor:{'preparation':prng.randrange(101)} for actor in w.state['actors']}
    initial=w.dump();prelude=[]
    def execute(actor,verb,**terms):
        cid='setup.'+str(len(prelude));receipt=w.command(cid,actor,verb,**terms)
        prelude.append(dict(op='setup_command',cid=cid,actor=actor,verb=verb,terms=terms,receipt=receipt))
        if not receipt['accepted']:raise ValueError('illegal curriculum setup: '+receipt['reason'])
    def advance(seconds):
        w.advance(seconds);prelude.append(dict(op='advance',seconds=seconds))
    if profile==3:
        actor=targets[0];execute(actor,'start')
        a=w.state['attempts'][w.state['actors'][actor]['active_attempt']];advance(a['due']-w.state['now'])
        execute(actor,'cancel');execute(actor,'recover')
    elif profile in (4,5,6):
        stable=None
        for actor in targets:
            execute(actor,'start')
            for _ in range(2):
                a=w.state['attempts'][w.state['actors'][actor]['active_attempt']]
                advance(a['due']-w.state['now'])
            if w.state['actors'][actor]['stage']=='realm.foundation.early':stable=actor;break
        if stable is None:raise ValueError('bounded curriculum did not reach real stabilization')
        if profile==5:execute(stable,'cancel')
        if profile==6:
            execute(stable,'cancel');execute(stable,'resume')
    w.course_initial=initial;w.course_prelude=prelude
    return w,prefs


def build(output,train_scenes=48,valid_scenes=12,ticks=8):
    root=Path(output)
    if root.exists():raise ValueError('preserve original corpus')
    root.mkdir(parents=True);source=bindings()
    dump(root/'protocol.json',dict(schema='g1-corpus-protocol/0.1',sources=source,
        train_scenes=train_scenes,valid_scenes=valid_scenes,ticks=ticks,feature_sha256=FEATURE_SHA,
        label_schema=LABEL_SCHEMA,random_exploration=.2,human_gold=False,blind_49001_opened=False))
    for name in SOURCES:
        target=root/'source_snapshot'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(Path(name).read_bytes())
    coverage={};groups={};total=0
    for split,count,first in (('train',train_scenes,52001),('validation',valid_scenes,52501)):
        if not 1<=count<=100 or not 1<=ticks<=10:raise ValueError('bounded corpus parameters')
        xs=[];ps=[];masks=[];accepts=[];kind=Counter();verbs=Counter();multi=0;unknown_own=unknown_offer=0;groups[split]=[]
        rawpath=root/f'{split}.jsonl.gz'
        with gzip.open(rawpath,'wt',encoding='utf-8') as raw:
            for seed in range(first,first+count):
                groups[split].append(seed);w,prefs=scene(seed);initial=w.course_initial;trace=list(w.course_prelude)
                plans={actor:dict(goal='prepare_G1_and_respond_to_actual_feedback',status='unstarted') for actor in prefs}
                rng=random.Random(seed+200000);counter=0
                raw.write(json.dumps(dict(op='initial',seed=seed,state=json.loads(initial)))+'\n')
                for row in trace:raw.write(json.dumps(row)+'\n')
                for tick in range(ticks):
                    actors=list(prefs);rng.shuffle(actors)
                    for actor in actors:
                        world_view=w.observe(actor);view=project(world_view,True)
                        before=copy.deepcopy(plans[actor]);c=options(view,prefs[actor],before)
                        x=encode(view,prefs[actor],before,c);p,acc=targets(view,prefs[actor],before,c)
                        if len(c)>5:raise ValueError('candidate cap')
                        padded=np.zeros((5,len(FEATURES)),np.float32);padded[:len(c)]=x
                        yp=np.zeros(5,np.float32);yp[:len(c)]=p
                        mask=np.arange(5)<len(c);good=np.zeros(5,bool);good[:len(c)]=acc
                        xs.append(padded);ps.append(yp);masks.append(mask);accepts.append(good)
                        multi+=int(acc.sum()>1);kind.update(candidate['kind'] for candidate in c)
                        verbs.update(candidate['action'][0] for candidate in c if candidate['action'])
                        unknown_own+=sum(l['label_made_at'] is None and l['quantity']>0 for l in view['inventory'])
                        unknown_offer+=sum(l['label_made_at'] is None for l in view['offers'])
                        selected=rng.choices(range(len(c)),weights=.8*p+.2/len(c))[0]
                        chosen=c[selected];plans[actor]=copy.deepcopy(chosen['plan']);receipt=None;cid=None
                        if chosen['action'] is not None:
                            cid=f'course.{seed}.{counter}';counter+=1
                            verb,terms=chosen['action'];receipt=w.command(cid,actor,verb,**terms)
                            plans[actor]['last_receipt']=receipt
                        record=dict(op='decision',seed=seed,view=view,world_observation=world_view,
                            observation_profile='declared-medium-date-erasure',preferences=prefs[actor],plan_before=before,
                            candidates=c,target=p.tolist(),acceptable=acc.tolist(),selected=selected,cid=cid,receipt=receipt)
                        trace.append(record);raw.write(json.dumps(record,separators=(',',':'))+'\n')
                    w.advance(5*DAY);record=dict(op='advance',seconds=5*DAY)
                    trace.append(record);raw.write(json.dumps(record)+'\n')
                replay=World(json.loads(initial),w.native)
                for row in trace:
                    if row['op']=='advance':replay.advance(row['seconds']);continue
                    if row['op']=='setup_command':
                        assert replay.command(row['cid'],row['actor'],row['verb'],**row['terms'])==row['receipt'];continue
                    actual=replay.observe(row['view']['actor'])
                    assert actual==row['world_observation'] and project(actual,True)==row['view']
                    chosen=row['candidates'][row['selected']]
                    if chosen['action'] is not None:
                        verb,terms=chosen['action']
                        assert replay.command(row['cid'],row['view']['actor'],verb,**terms)==row['receipt']
                assert replay.dump()==w.dump()
                raw.write(json.dumps(dict(op='final',seed=seed,world_sha256=hashlib.sha256(w.dump().encode()).hexdigest()))+'\n')
        path=root/f'{split}.npz'
        np.savez_compressed(path,x=np.stack(xs),p=np.stack(ps),mask=np.stack(masks),acceptable=np.stack(accepts))
        coverage[split]=dict(decisions=len(xs),file_sha256=sha(path),raw_sha256=sha(rawpath),
            multiple_acceptable=multi,candidate_kinds=dict(kind),candidate_verbs=dict(verbs),
            unknown_inventory_dates=unknown_own,unknown_offer_dates=unknown_offer);total+=len(xs)
        if count>=8:
            if not all(verbs[v]>0 for v in ('make','draw_water','resume','pause_recovery')) or not unknown_own or not unknown_offer:
                raise ValueError('required curriculum coverage absent')
    assert not set(groups['train'])&set(groups['validation'])
    if total>20000:raise ValueError('first corpus cap')
    manifest=dict(schema='g1-grouped-corpus/0.2',policy_manifest=dict(feature_count=len(FEATURES),feature_schema=SCHEMA),
        feature_spec=dict(sha256=FEATURE_SHA,names=FEATURES),coverage=coverage,groups=groups,
        sources=source,label_schema=LABEL_SCHEMA,human_gold=False,teacher_fields_in_features=False,
        full_world_K_replay=True,observation_profile='declared-medium-date-erasure; raw observation separate',blind_49001_opened=False)
    dump(root/'manifest.json',manifest)
    return manifest


def load_checked(root,split):
    root=Path(root);m=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    if m['schema']!='g1-grouped-corpus/0.2' or m['policy_manifest']['feature_schema']!=SCHEMA or m['feature_spec']['sha256']!=FEATURE_SHA or m['sources']!=bindings():
        raise ValueError('G1 corpus schema/features/source')
    if set(m['groups']['train'])&set(m['groups']['validation']):raise ValueError('G1 group leakage')
    if sha(root/f'{split}.npz')!=m['coverage'][split]['file_sha256'] or sha(root/f'{split}.jsonl.gz')!=m['coverage'][split]['raw_sha256']:
        raise ValueError('G1 corpus artifact digest')
    with np.load(root/f'{split}.npz') as data:result={k:data[k] for k in ('x','p','mask','acceptable')}
    if result['x'].shape[-1]!=len(FEATURES):raise ValueError('G1 corpus width')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);a=parser.parse_args()
    print(json.dumps(build(a.output)['coverage']),flush=True)
