"""Replay all persona branches, masked forecasts and reference encodings."""

import argparse
from collections import Counter
from copy import deepcopy
import gzip
import json
from pathlib import Path

import numpy as np

from prototype.npc_policy.course_v53 import load,rollout,observed_future
from prototype.npc_policy.course_v52 import load as parent_load
from prototype.npc_policy.dataset_v5 import dump
from prototype.npc_policy.policy_v53 import encode,teacher
from prototype.npc_policy.outcomes_v53 import targets,NAMES
from prototype.npc_policy.model_v53 import sha


def clean(row):
    return {k:v for k,v in row.items() if k not in ('model_ms','profile_ms')}


def audit(dataset,output):
    root=Path(dataset);report={};physical_groups={}
    for split in ('train','validation'):
        data,meta=load(root,split);parent,_=parent_load('prototype/npc_policy/datasets/mind-v52-20261120-r4',split)
        inherited=meta['splits'][split]['inherited']
        for i in range(inherited):
            a,b=data['offsets'][i:i+2];c,d=parent['offsets'][i:i+2]
            if (not np.array_equal(data['x'][a:b,:263],parent['x'][c:d]) or np.any(data['x'][a:b,263:])
                or not np.array_equal(data['p'][a:b],parent['p'][c:d]) or not np.array_equal(data['acceptable'][a:b],parent['acceptable'][c:d])
                or data['observed'][a:b].any()):raise ValueError('mind53 rehearsal mismatch')
        initials=json.loads((root/f'{split}-initial.json').read_text(encoding='utf-8'))
        physical_groups[split]={s['runtime']['world']['seed'] for s in initials.values()}
        if len(physical_groups[split])!=len(initials):raise ValueError('duplicate physical world')
        finals=json.loads((root/f'{split}-final.json').read_text(encoding='utf-8'))
        cursor=inherited;decisions=0;sampled=0;positive=np.zeros(len(NAMES),np.int64);completed=0
        with gzip.open(root/f'{split}-executions.jsonl.gz','rt',encoding='utf-8') as stream:
            for seed in meta['splits'][split]['worlds']:
                for variant in range(3):
                    order={};final_map={}
                    def collect(context,mind,options,*,stage,prefix,selected=None):
                        nonlocal cursor,sampled
                        marker=(context['actor'],mind.state['decisions']);ordinal=order.setdefault(marker,len(order))
                        if ordinal>=2 and stage!='final':return
                        x=encode(context,mind,options);reference=encode(context,mind,options,optimized=False)
                        if not np.array_equal(x,reference):raise ValueError('fast/reference features differ')
                        scores=teacher(x);p=np.exp((scores-scores.max())/.7);p/=p.sum();a,b=data['offsets'][cursor:cursor+2]
                        if (not np.array_equal(x,data['x'][a:b]) or not np.allclose(p,data['p'][a:b],atol=1e-7)
                            or not np.array_equal(scores>=scores.max()-.4,data['acceptable'][a:b])):raise ValueError('mind53 replayed group')
                        if stage=='final':final_map[marker]=(cursor,selected)
                        else:
                            if data['observed'][a:b].any():raise ValueError('unchosen prefix has fake outcomes')
                        sampled+=len(x);cursor+=1
                    runtime,rows,post=rollout(initials[str(seed)],seed,variant,collect)
                    for i,row in enumerate(rows):
                        saved=json.loads(next(stream))
                        if saved['seed']!=seed or saved['variant']!=variant or clean(saved['row'])!=clean(row) or saved['post']!=post[i]:raise ValueError('mind53 actual execution mismatch')
                        group,selected=final_map[(row['actor'],row['context']['mind']['decisions'])];a,b=data['offsets'][group:group+2]
                        y,mask=targets(row,post[i],observed_future(rows,post,i))
                        positive+=(np.abs(y)>.001)&mask
                        if not np.array_equal(data['y'][a+selected],y) or not np.array_equal(data['observed'][a+selected],mask):raise ValueError('mind53 delayed target mismatch')
                        other=np.delete(data['observed'][a:b],selected,axis=0)
                        if other.any():raise ValueError('fabricated unchosen outcome')
                    if runtime.checkpoint()!=finals[f'{seed}:{variant}']:raise ValueError('mind53 final checkpoint mismatch')
                    start=len(initials[str(seed)]['runtime']['world']['events'])
                    completed+=sum(e['kind']=='PracticeEnded' and e.get('outcome')=='completed' and e.get('effective',0)>0 for e in runtime.world.state['events'][start:])
                    decisions+=len(rows)
                print(f'{split}: verified {seed}',flush=True)
            if next(stream,None) is not None:raise ValueError('extra executions')
        if cursor!=len(data['offsets'])-1:raise ValueError('missing groups')
        report[split]=dict(worlds=len(initials),branches=len(finals),replayed_decisions=decisions,rehearsal_exact=inherited,
            new_groups_exact=cursor-inherited,fast_reference_options_exact=sampled,
            actual_effective_practice_completions=completed,nonzero_observed=dict(zip(NAMES,map(int,positive))),
            observed=dict(zip(NAMES,map(int,data['observed'].sum(0)))))
        if not completed or not positive[11] or not positive[12]:raise ValueError('actual continuous stage coverage missing')
    if physical_groups['train']&physical_groups['validation']:raise ValueError('physical split leakage')
    result=dict(schema='mind-course-audit/0.5.3',dataset_sha256=sha(root/'manifest.json'),splits=report,physical_seeds={k:sorted(v) for k,v in physical_groups.items()})
    dump(output,result);print(json.dumps(result),flush=True);return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dataset',required=True);parser.add_argument('--output',required=True)
    audit(**vars(parser.parse_args()))
