"""Ragged, world-grouped complete-prefix supervision and actual personality rollouts."""

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

import numpy as np

from .dataset_v5 import load as load_parent,dump
from .mind_v5 import TRAITS,VALUES,message
from .model_v51 import bindings,sha
from .policy_v51 import WIDTH,FEATURE_SHA,encode,teacher
from prototype.shared_world.mind_runtime_v51 import MindRuntime
from prototype.shared_world.open_sandbox import sandbox
from prototype.shared_world.open_routes import allocations

SEEDS=dict(train=tuple(range(78000,78028)),validation=tuple(range(79000,79014)))
PARENT=Path('prototype/npc_policy/datasets/mind-v5-20261120')
DIMENSIONS=[('traits',k) for k in TRAITS]+[('values',k) for k in VALUES]


def initial(seed):
    world=sandbox(seed,('scarce','mature','mixed','ready')[seed%4])
    if seed%4==1:
        # Respect finite rooms; make the source holder part of an actual cohort.
        owner=world.state['continuation']['initial']['owner']
        for actor in sorted(world.state['actors'],key=lambda a:(a!=owner,a)):
            view=world.observe(actor)
            if view['rooms']['occupied']>=view['rooms']['capacity']:
                world.advance(125*86400);view=world.observe(actor)
            lots={r['id']:r['quantity'] for r in view['inventory'] if r['item']=='res.medium_g1'}
            inputs=next(allocations(lots,world.rules.gate['material_quantity']),None)
            if inputs:world.command('v51.mature.'+actor,actor,'start_with_lots',inputs=inputs)
        world.advance(125*86400)
        for actor in sorted(world.state['actors']):
            view=world.observe(actor)
            if view['self']['mana']<view['self']['mana_capacity'] and not world._busy(actor):
                receipt=world.command('v51.breath.'+actor,actor,'breathe',seconds=7*86400)
                if receipt['accepted']:world.advance(7*86400)
        for actor in sorted(world.state['actors']):
            view=world.observe(actor)
            if view['self']['mana']<view['self']['mana_capacity'] and not world._busy(actor):
                world.command('v51.rest.'+actor,actor,'recover')
        world.advance(125*86400)
    runtime=MindRuntime(world,None)
    mode=seed%5
    if mode:
        world.command('v51.claim.1','actor.1','say',to='actor.0',text=message('inform','stock',value=0 if mode==1 else 4))
        if mode==3:world.command('v51.claim.2','actor.1','say',to='actor.0',text=message('inform','stock',value=0))
    if seed%3==0:
        request=world.command('v51.request','actor.0','buy_request',to='actor.1',item='res.medium_g1',quantity=1,price=0,ttl=86400)
        if not request['accepted']:raise ValueError('course prelude request')
        world.command('v51.decline','actor.1','buy_respond',request=request['reference'],decision='decline')
    for actor,mind in runtime.minds.items():mind.observe(runtime.context(actor))
    if mode==4:world.advance(2*86400)
    return runtime.checkpoint()


def trajectory(saved,seed,variant,collect=None):
    runtime=MindRuntime.restore(saved,None)
    if variant:
        group,key=DIMENSIONS[seed%len(DIMENSIONS)]
        runtime.minds['actor.0'].state[group][key]=0 if variant==1 else 100
    runtime.collect=collect
    rows=runtime.run(96 if seed%4==1 else 32,130*86400)
    return runtime,rows


def build(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=False);sources=bindings();summaries={}
    for split,seeds in SEEDS.items():
        parent,_=load_parent(PARENT,split)
        xs=[];ps=[];ac=[];offsets=[0];metadata=[];counts=Counter();top=Counter();actual=Counter()
        def add(x,p,a,meta):
            xs.append(x);ps.append(p);ac.append(a);offsets.append(offsets[-1]+len(x));metadata.append(meta)
        for i in range(len(parent['x'])):
            mask=parent['mask'][i];x=np.zeros((int(mask.sum()),WIDTH),np.float32)
            x[:,:206]=parent['x'][i,mask]
            add(x,parent['p'][i,mask],parent['acceptable'][i,mask],dict(source='inherited_v5',row=i,stage='rehearsal'))
        inherited=len(metadata);initials={};executions=[];finals={};outcomes=[]
        for seed in seeds:
            saved=initial(seed);initials[str(seed)]=saved
            for variant in range(3):
                decision_order={};seen=set()
                def collect(context,mind,options):
                    marker=(context['actor'],mind.state['decisions'])
                    order=decision_order.setdefault(marker,len(decision_order))
                    stage=options[0]['stage']
                    if order>=4 and stage!='final':return
                    prefix=(stage,options[0]['goal'] if stage not in ('goal','final') else '',
                            options[0]['route'] if stage in ('object','terms') else '',
                            options[0]['target'] if stage=='terms' else '')
                    key=(marker,prefix)
                    if key in seen:raise ValueError('prefix was recorded twice')
                    seen.add(key)
                    x=encode(context,mind,options);score=teacher(x)
                    p=np.exp((score-score.max())/.6);p/=p.sum()
                    a=score>=score.max()-.35
                    add(x,p,a,dict(source='K_ONLY_ENGINEERING_TEACHER_V51',group=f'world:{seed}',
                        seed=seed,variant=variant,actor=context['actor'],decision=mind.state['decisions'],stage=stage,
                        options=[dict(goal=o['goal'],route=o['route'],target=o['target'],action=o.get('action')) for o in options]))
                    counts.update((stage,o['route']) for o in options)
                    top[(stage,options[int(score.argmax())]['route'])]+=1
                runtime,rows=trajectory(saved,seed,variant,collect)
                finals[f'{seed}:{variant}']=runtime.checkpoint()
                outcomes.append(dict(seed=seed,variant=variant,decisions=len(rows),
                    elapsed=runtime.world.state['now']-saved['runtime']['world']['now'] if 'world' in saved['runtime'] else None,
                    events=dict(Counter(e['kind'] for e in runtime.world.state['events'])),
                    theory_seconds=sum(runtime.world.state['continuation']['theory'].values()),
                    goal_transitions=sum(len(m.state['goal_events']) for m in runtime.minds.values())))
                executions.extend(dict(seed=seed,variant=variant,row=r) for r in rows)
                actual.update(r['action']['verb'] for r in rows)
                if any(r.get('receipt') and not r['receipt']['accepted'] for r in rows):
                    actual['rejected']+=sum(not r['receipt']['accepted'] for r in rows if r.get('receipt'))
            print(f'{split}: {seed}, {len(metadata)-inherited} new groups',flush=True)
        data=dict(x=np.concatenate(xs),p=np.concatenate(ps),acceptable=np.concatenate(ac),offsets=np.asarray(offsets,np.int64))
        np.savez_compressed(root/f'{split}.npz',**data)
        for name,rows in ((f'{split}.jsonl.gz',metadata),(f'{split}-executions.jsonl.gz',executions)):
            with gzip.open(root/name,'wt',encoding='utf-8') as stream:
                for row in rows:stream.write(json.dumps(row,separators=(',',':'))+'\n')
        dump(root/f'{split}-initial.json',initials)
        dump(root/f'{split}-final.json',finals)
        summaries[split]=dict(rows=len(metadata),inherited=inherited,new=len(metadata)-inherited,
            options=len(data['x']),worlds=list(seeds),variants=3,actual_teacher_decisions=len(executions),actual_actions=dict(actual),
            option_coverage={f'{stage}:{route}':v for (stage,route),v in sorted(counts.items())},
            teacher_top={f'{stage}:{route}':v for (stage,route),v in sorted(top.items())},rollouts=outcomes)
    if bindings()!=sources:raise ValueError('source changed during course')
    dump(root/'manifest.json',dict(schema='mind-course/0.5.1',width=WIDTH,feature_sha256=FEATURE_SHA,sources=sources,
        parent_manifest_sha256=sha(PARENT/'manifest.json'),files={p.name:sha(p) for p in root.iterdir()},splits=summaries,
        labels='engineering multi-solution targets; all persona branches actually rolled; not human gold'))
    return summaries


def load(root,split):
    root=Path(root);meta=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    if meta['schema']!='mind-course/0.5.1' or meta['sources']!=bindings() or meta['feature_sha256']!=FEATURE_SHA:
        raise ValueError('mind51 course protocol')
    if set(meta['splits']['train']['worlds'])&set(meta['splits']['validation']['worlds']):raise ValueError('course split overlap')
    for name,expected in meta['files'].items():
        if sha(root/name)!=expected:raise ValueError('course artifact changed')
    with np.load(root/f'{split}.npz',allow_pickle=False) as archive:data={k:archive[k] for k in archive.files}
    offsets=data['offsets'];p=data['p']
    if (data['x'].shape!=(len(p),WIDTH) or offsets[0]!=0 or offsets[-1]!=len(p) or np.any(np.diff(offsets)<=0)
        or not np.isfinite(data['x']).all() or not np.isfinite(p).all() or np.any(p<0)
        or not np.allclose(np.add.reduceat(p,offsets[:-1]),1,atol=1e-5)):
        raise ValueError('mind51 ragged arrays')
    return data,meta


def batch(data,ids):
    offsets=data['offsets'];lengths=offsets[ids+1]-offsets[ids];maximum=int(lengths.max())
    x=np.zeros((len(ids),maximum,WIDTH),np.float32);p=np.zeros((len(ids),maximum),np.float32)
    mask=np.zeros((len(ids),maximum),bool);acceptable=mask.copy()
    for j,i in enumerate(ids):
        a,b=offsets[i:i+2];size=b-a
        x[j,:size]=data['x'][a:b];p[j,:size]=data['p'][a:b];mask[j,:size]=True;acceptable[j,:size]=data['acceptable'][a:b]
    return x,p,mask,acceptable


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True)
    print(json.dumps(build(parser.parse_args().output)))
