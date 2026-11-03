"""Legal information worlds, actual setup/choice/result, grouped multi-answer data."""
import argparse
from collections import Counter
import copy
import gzip
import json
from pathlib import Path
import random
import numpy as np

from . import g1_dataset as old
from .g1_information_policy import options,encode,targets,select_inputs,FEATURES,FEATURE_SHA,SCHEMA,DAY
from prototype.shared_world.g1_information import World
from prototype.shared_world.g1_execution import MEDIUM

sha,dump=old.sha,old.dump
SOURCES=old.SOURCES+['prototype/shared_world/g1_information.py','prototype/shared_world/information_profile.json',
    'prototype/npc_policy/g1_information_policy.py','prototype/npc_policy/g1_information_dataset.py',
    'prototype/npc_policy/g1_information_backend.py']
def bindings():return {name:sha(name) for name in SOURCES}


def unknown_actors(state):
    import hashlib
    return [actor for actor in state['actors'] if hashlib.sha256((actor+'/medium.'+actor.split('.')[-1]).encode()).digest()[0]%5==0]


def scene(seed):
    previous,_=old.scene(seed);state=json.loads(previous.course_initial);rng=random.Random(seed+400000)
    protected={r['actor'] for r in previous.course_prelude if r['op']=='setup_command' and r['verb']=='start'}
    for lot in list(state['lots'].values()):
        if lot['item']!=MEDIUM or lot['owner'] in protected:continue
        roll=rng.randrange(10)
        if roll==0:lot['label_made_at']=None
        elif roll==1:lot['expires']=state['now']-1;lot['label_made_at']=state['now']
        elif roll==2:lot['effective']=False
        if roll==3 and lot['quantity']>=4:
            part=copy.deepcopy(lot);part.update(id='declared-extra.'+lot['id'],quantity=2,effective=False)
            lot['quantity']-=2;state['lots'][part['id']]=part
    state['g1_course_origin']='declared finite T0 unknown/missing/false labels and mixed actual batches; real setup prefixes below'
    w=World.from_initial_state(state,previous.native,unknown_labels=unknown_actors(state));initial=w.dump();prefix=[]
    for row in previous.course_prelude:
        if row['op']=='advance':w.advance(row['seconds']);prefix.append(row);continue
        verb,terms=row['verb'],row['terms']
        if verb=='start':
            # Curator uses exactly that actor's physically held T0 doses, not
            # efficacy. Protected setup inputs are declared fresh before T0.
            lots=[l for l in w.state['lots'].values() if l['owner']==row['actor'] and l['item']==MEDIUM and l['quantity']]
            entries=[];missing=4
            for lot in sorted(lots,key=lambda l:l['id']):
                n=min(missing,lot['quantity']);entries.append(dict(lot=lot['id'],quantity=n));missing-=n
                if not missing:break
            verb='start_with_lots';terms=dict(inputs=entries)
        receipt=w.command(row['cid'],row['actor'],verb,**terms)
        if not receipt['accepted']:raise ValueError('information setup failed '+receipt['reason'])
        prefix.append(dict(op='setup_command',cid=row['cid'],actor=row['actor'],verb=verb,terms=terms,receipt=receipt))
    prng=random.Random(seed+100000);prefs={a:{'preparation':prng.randrange(101)} for a in w.state['actors']}
    return w,prefs,initial,prefix


def build(output,train_scenes=48,valid_scenes=12,ticks=8):
    root=Path(output)
    if root.exists():raise ValueError('preserve original information corpus')
    root.mkdir(parents=True);source=bindings()
    dump(root/'protocol.json',dict(schema='g1-information-corpus-protocol/0.1',sources=source,
        train_scenes=train_scenes,valid_scenes=valid_scenes,ticks=ticks,human_gold=False,
        observations='actual World knowledge, not input erasure',blind_49001_opened=False))
    for name in SOURCES:
        target=root/'source_snapshot'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(Path(name).read_bytes())
    coverage={};groups={}
    for split,count,first in (('train',train_scenes,55001),('validation',valid_scenes,55501)):
        if not 1<=count<=64 or not 1<=ticks<=10:raise ValueError('bounded information corpus')
        xs=[];ys=[];masks=[];goods=[];verbs=Counter();unknown=multi=failures=0;groups[split]=[]
        with gzip.open(root/f'{split}.jsonl.gz','wt',encoding='utf-8') as raw:
            for seed in range(first,first+count):
                groups[split].append(seed);w,prefs,initial,prefix=scene(seed);trace=list(prefix)
                raw.write(json.dumps(dict(op='initial',seed=seed,state=json.loads(initial)))+'\n')
                for row in prefix:raw.write(json.dumps(row)+'\n')
                plans={a:dict(goal='prepare_G1_and_respond_to_actual_feedback',status='unstarted') for a in prefs}
                rng=random.Random(seed+200000);counter=0
                for _ in range(ticks):
                    actors=list(prefs);rng.shuffle(actors)
                    for actor in actors:
                        view=w.observe(actor);before=copy.deepcopy(plans[actor]);c=options(view,prefs[actor],before)
                        x=encode(view,prefs[actor],before,c);p,good=targets(view,prefs[actor],before,c)
                        padded=np.zeros((5,len(FEATURES)),np.float32);padded[:len(c)]=x
                        y=np.zeros(5,np.float32);y[:len(c)]=p
                        mask=np.arange(5)<len(c);ok=np.zeros(5,bool);ok[:len(c)]=good
                        xs.append(padded);ys.append(y);masks.append(mask);goods.append(ok)
                        multi+=int(good.sum()>1);unknown+=sum(l['item']==MEDIUM and l['quantity'] and l['label_made_at'] is None for l in view['inventory'])
                        verbs.update(q['action'][0] for q in c if q['action'])
                        selected=rng.choices(range(len(c)),weights=.8*p+.2/len(c))[0];chosen=c[selected]
                        plans[actor]=copy.deepcopy(chosen['plan']);cid=None;receipt=None
                        if chosen['action']:
                            cid=f'info-course.{seed}.{counter}';counter+=1;verb,terms=chosen['action']
                            receipt=w.command(cid,actor,verb,**terms);plans[actor]['last_receipt']=receipt
                        row=dict(op='decision',seed=seed,view=view,preferences=prefs[actor],plan_before=before,
                            candidates=c,target=p.tolist(),acceptable=good.tolist(),selected=selected,cid=cid,receipt=receipt)
                        trace.append(row);raw.write(json.dumps(row,separators=(',',':'))+'\n')
                    w.advance(5*DAY);row=dict(op='advance',seconds=5*DAY);trace.append(row);raw.write(json.dumps(row)+'\n')
                replay=World(json.loads(initial),w.native)
                for row in trace:
                    if row['op']=='advance':replay.advance(row['seconds']);continue
                    if row['op']=='setup_command':
                        assert replay.command(row['cid'],row['actor'],row['verb'],**row['terms'])==row['receipt'];continue
                    assert replay.observe(row['view']['actor'])==row['view']
                    generated=options(row['view'],row['preferences'],row['plan_before'])
                    assert generated==row['candidates']
                    chosen=row['candidates'][row['selected']]
                    if chosen['action']:
                        verb,terms=chosen['action'];assert replay.command(row['cid'],row['view']['actor'],verb,**terms)==row['receipt']
                assert replay.dump()==w.dump()
                failures+=sum(a['outcome']=='material_preparation_failed' for a in w.state['attempts'].values())
                raw.write(json.dumps(dict(op='final',seed=seed,world_sha256=old.hashlib.sha256(w.dump().encode()).hexdigest()))+'\n')
        path=root/f'{split}.npz';np.savez_compressed(path,x=np.stack(xs),p=np.stack(ys),mask=np.stack(masks),acceptable=np.stack(goods))
        coverage[split]=dict(decisions=len(xs),file_sha256=sha(path),raw_sha256=sha(root/f'{split}.jsonl.gz'),
            candidate_verbs=dict(verbs),unknown_dates=unknown,multiple_acceptable=multi,actual_material_failures=failures)
        if count>=8 and (not verbs['read_label'] or not verbs['start_with_lots'] or not unknown):raise ValueError('information coverage missing')
    if sum(c['decisions'] for c in coverage.values())>20000:raise ValueError('first information course cap')
    manifest=dict(schema='g1-information-corpus/0.1',policy_manifest=dict(feature_count=len(FEATURES),feature_schema=SCHEMA),
        feature_spec=dict(sha256=FEATURE_SHA,names=FEATURES),coverage=coverage,groups=groups,sources=source,
        human_gold=False,world_K_and_policy_replay=True,blind_49001_opened=False)
    dump(root/'manifest.json',manifest);return manifest


def load_checked(root,split):
    root=Path(root);m=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    if m['schema']!='g1-information-corpus/0.1' or m['sources']!=bindings() or m['feature_spec']['sha256']!=FEATURE_SHA:
        raise ValueError('information data/source/feature binding')
    if set(m['groups']['train'])&set(m['groups']['validation']):raise ValueError('information data group overlap')
    if sha(root/f'{split}.npz')!=m['coverage'][split]['file_sha256'] or sha(root/f'{split}.jsonl.gz')!=m['coverage'][split]['raw_sha256']:
        raise ValueError('information data artifact digest')
    with np.load(root/f'{split}.npz') as f:return {k:f[k] for k in ('x','p','mask','acceptable')}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
    print(json.dumps(build(a.output)['coverage']),flush=True)
