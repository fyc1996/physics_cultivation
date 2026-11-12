"""World-grouped ranking plus delayed personal-outcome observations."""

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

import numpy as np

from .course_v51 import DIMENSIONS,load as load_parent
from .dataset_v5 import dump
from .mind_v5 import message
from .model_v52 import bindings,sha
from .policy_v52 import WIDTH,FEATURE_SHA,FEATURES,encode,teacher
from .outcomes_v52 import targets,NAMES
from prototype.shared_world.mind_runtime_v52 import MindRuntime
from prototype.shared_world.mind_initial_v52 import world,PROFILES

SEEDS=dict(train=tuple(range(82000,82024)),validation=tuple(range(83000,83012)))
PARENT=Path('prototype/npc_policy/datasets/mind-v51-20261120-r3')


class ExploringTeacher:
    """Offline behavior exploration only; supervision stays the clean teacher."""
    source='ENGINEERING_EXPLORATION_V52'
    def begin(self,context,mind):
        self.rng=np.random.default_rng(np.random.SeedSequence([mind.state['random_seed'],mind.state['random_cursor'],520613]))

    def score(self,values):
        scores=teacher(values)
        if np.any(values[:,FEATURES.index('stage_final')]):
            scores=scores+self.rng.gumbel(0,.5,len(scores)).astype(np.float32)
        return scores


def initial(seed):
    profile=PROFILES[seed%len(PROFILES)]
    runtime=MindRuntime(world(seed,'no_supply' if profile=='mature' else profile),None);w=runtime.world
    actors=sorted(runtime.minds)
    stocks={a:sum(r['quantity'] for r in w.observe(a)['inventory'] if r['item']=='res.medium_g1') for a in actors}
    seller=max(actors,key=lambda a:stocks[a]);buyer=next(a for a in actors if a!=seller)
    if seed%3!=2:
        w.command('course52.request',buyer,'buy_request',to=seller,item='res.medium_g1',quantity=1 if seed%2 else 4,
                  price=(4,12,20)[seed%3],ttl=(1 if (seed//3)%2 else 7)*86400)
    if seed%5 in (1,2,3):
        w.command('course52.claim','actor.1','say',to='actor.0',text=message('inform','stock',value=0 if seed%5==1 else stocks['actor.1'],busy_until=w.state['now']))
        if seed%5==3:w.command('course52.contradiction','actor.1','say',to='actor.0',text=message('inform','stock',value=stocks['actor.1']+1))
    if seed%4==0:w.command('course52.question','actor.0','say',to='actor.1',text=message('ask','learning' if profile in ('mature','no_supply') else 'stock'))
    if seed%7==0:
        lot=w.observe('actor.0')['inventory'][0]['id'];w.command('course52.busy','actor.0','read_label',lot=lot)
    for actor,mind in runtime.minds.items():mind.observe(runtime.context(actor))
    return runtime.checkpoint()


def rollout(saved,seed,variant,collect=None):
    runtime=MindRuntime.restore(saved,None)
    runtime.scorer=ExploringTeacher()
    if variant:
        group,dimension=DIMENSIONS[seed%len(DIMENSIONS)]
        runtime.minds['actor.0'].state[group][dimension]=20 if variant==1 else 80
    runtime.collect=collect;rows=[];post=[]
    for row in runtime.iter_run(96,130*86400):
        rows.append(row);post.append(runtime.context(row['actor']))
    return runtime,rows,post


def observed_future(rows,post,index):
    row=rows[index];actor=row['actor'];end=row['at']+7*86400
    candidates=[r['context'] for r in rows[index+1:] if r['actor']==actor and r['at']<=end]
    return candidates[-1] if candidates else post[index]


def build(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=False);sources=bindings();summaries={}
    for split,seeds in SEEDS.items():
        parent,_=load_parent(PARENT,split);xs=[];ps=[];ac=[];ys=[];masks=[];offsets=[0];metadata=[]
        def add(x,p,a,meta):
            xs.append(x);ps.append(p);ac.append(a);ys.append(np.zeros((len(x),len(NAMES)),np.float32));masks.append(np.zeros((len(x),len(NAMES)),bool))
            offsets.append(offsets[-1]+len(x));metadata.append(meta);return len(xs)-1
        for i in range(len(parent['offsets'])-1):
            a,b=parent['offsets'][i:i+2];x=np.zeros((b-a,WIDTH),np.float32);x[:,:237]=parent['x'][a:b]
            add(x,parent['p'][a:b],parent['acceptable'][a:b],dict(source='inherited_v51',stage='rehearsal',row=i))
        inherited=len(xs);initials={};finals={};execution_count=0;counts=Counter();actions=Counter();outcomes=[]
        executions=gzip.open(root/f'{split}-executions.jsonl.gz','wt',encoding='utf-8')
        for seed in seeds:
            saved=initial(seed);initials[str(seed)]=saved
            for variant in range(3):
                order={};final_map={}
                def collect(context,mind,options,*,stage,prefix,selected=None):
                    marker=(context['actor'],mind.state['decisions']);ordinal=order.setdefault(marker,len(order))
                    if ordinal>=2 and stage!='final':return
                    x=encode(context,mind,options);scores=teacher(x);p=np.exp((scores-scores.max())/.7);p/=p.sum()
                    group=add(x,p,scores>=scores.max()-.4,dict(source='K_ONLY_TEACHER_V52',group=f'world:{seed}',seed=seed,variant=variant,
                        actor=context['actor'],decision=mind.state['decisions'],stage=stage,prefix=prefix,selected=selected,behavior='seeded_final_gumbel_0.5',
                        options=[dict(goal=o['goal'],objective=o['objective'],route=o['route'],target=o['target'],action=o.get('action')) for o in options]))
                    counts.update((stage,o['route']) for o in options)
                    if stage=='final':final_map[marker]=(group,selected)
                runtime,rows,post=rollout(saved,seed,variant,collect)
                for i,row in enumerate(rows):
                    marker=(row['actor'],row['context']['mind']['decisions']);group,selected=final_map[marker]
                    ys[group][selected],masks[group][selected]=targets(row,observed_future(rows,post,i))
                    executions.write(json.dumps(dict(seed=seed,variant=variant,row=row,post=post[i]),separators=(',',':'))+'\n')
                    execution_count+=1
                finals[f'{seed}:{variant}']=runtime.checkpoint();actions.update(r['action']['verb'] for r in rows)
                outcomes.append(dict(seed=seed,variant=variant,decisions=len(rows),events=dict(Counter(e['kind'] for e in runtime.world.state['events'])),
                    theory_seconds=sum(runtime.world.state['continuation']['theory'].values()),
                    elapsed=runtime.world.state['now']-saved['runtime']['world']['now']))
            print(f'{split} {seed}: {len(xs)-inherited} new groups',flush=True)
        data=dict(x=np.concatenate(xs),p=np.concatenate(ps),acceptable=np.concatenate(ac),offsets=np.asarray(offsets,np.int64),
                  y=np.concatenate(ys),observed=np.concatenate(masks))
        np.savez_compressed(root/f'{split}.npz',**data)
        executions.close()
        for name,records in ((f'{split}.jsonl.gz',metadata),):
            with gzip.open(root/name,'wt',encoding='utf-8') as stream:
                for record in records:stream.write(json.dumps(record,separators=(',',':'))+'\n')
        dump(root/f'{split}-initial.json',initials);dump(root/f'{split}-final.json',finals)
        summaries[split]=dict(rows=len(xs),inherited=inherited,new=len(xs)-inherited,worlds=list(seeds),variants=3,executions=execution_count,
            observed_targets=dict(zip(NAMES,map(int,data['observed'].sum(0)))),actions=dict(actions),
            coverage={f'{s}:{r}':int(n) for (s,r),n in counts.items()},rollouts=outcomes)
    if bindings()!=sources:raise ValueError('mind52 sources changed during generation')
    dump(root/'manifest.json',dict(schema='mind-course/0.5.2',width=WIDTH,feature_sha256=FEATURE_SHA,sources=sources,splits=summaries,
        parent_manifest_sha256=sha(PARENT/'manifest.json'),files={p.name:sha(p) for p in root.iterdir()},outcomes=list(NAMES),
        labels='clean engineering ranking; seeded Gumbel(0,0.5) final-choice behavior exploration; masked personal on-policy outcomes; unchosen unknown'))
    return summaries


def load(root,split):
    root=Path(root);meta=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    if meta['schema']!='mind-course/0.5.2' or meta['feature_sha256']!=FEATURE_SHA or meta['sources']!=bindings():raise ValueError('mind52 course protocol')
    if set(meta['splits']['train']['worlds'])&set(meta['splits']['validation']['worlds']):raise ValueError('mind52 split overlap')
    for name,expected in meta['files'].items():
        if sha(root/name)!=expected:raise ValueError('mind52 course artifact changed')
    with np.load(root/f'{split}.npz',allow_pickle=False) as archive:data={k:archive[k] for k in archive.files}
    o=data['offsets'];p=data['p']
    if (data['x'].shape!=(len(p),WIDTH) or not np.isfinite(data['x']).all() or not np.isfinite(data['y']).all()
        or o[0]!=0 or o[-1]!=len(p) or np.any(np.diff(o)<=0) or np.any(p<0)
        or not np.allclose(np.add.reduceat(p,o[:-1]),1,atol=1e-5)):raise ValueError('mind52 arrays')
    return data,meta


def batch(data,ids):
    offsets=data['offsets'];maximum=int((offsets[ids+1]-offsets[ids]).max());shape=(len(ids),maximum)
    x=np.zeros((*shape,WIDTH),np.float32);p=np.zeros(shape,np.float32);valid=np.zeros(shape,bool);acceptable=valid.copy()
    y=np.zeros((*shape,len(NAMES)),np.float32);observed=np.zeros(y.shape,bool)
    for j,i in enumerate(ids):
        a,b=offsets[i:i+2];n=b-a;x[j,:n]=data['x'][a:b];p[j,:n]=data['p'][a:b];valid[j,:n]=True
        acceptable[j,:n]=data['acceptable'][a:b];y[j,:n]=data['y'][a:b];observed[j,:n]=data['observed'][a:b]
    return x,p,valid,acceptable,y,observed


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True)
    print(json.dumps(build(parser.parse_args().output)))
