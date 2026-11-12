"""Replay every persona branch and prove the exact ragged training inputs."""

import argparse
from collections import Counter
from copy import deepcopy
import gzip
import json
from pathlib import Path

import numpy as np

from prototype.npc_policy.course_v51 import load,trajectory,DIMENSIONS
from prototype.npc_policy.dataset_v5 import load as parent_load,dump
from prototype.npc_policy.policy_v51 import encode,teacher
from prototype.npc_policy import policy_v5
from prototype.npc_policy.model_v51 import sha


def clean(row):
    row=deepcopy(row);row.pop('model_ms',None);row.pop('profile_ms',None)
    return row


def audit(root,output):
    root=Path(root);reports={}
    for split in ('train','validation'):
        data,meta=load(root,split);parent,_=parent_load('prototype/npc_policy/datasets/mind-v5-20261120',split)
        inherited=meta['splits'][split]['inherited']
        for i in range(inherited):
            a,b=data['offsets'][i:i+2];mask=parent['mask'][i]
            if (not np.array_equal(data['x'][a:b,:206],parent['x'][i,mask]) or np.any(data['x'][a:b,206:])
                    or not np.array_equal(data['p'][a:b],parent['p'][i,mask])
                    or not np.array_equal(data['acceptable'][a:b],parent['acceptable'][i,mask])):
                raise ValueError('inherited course changed')
        initial=json.loads((root/f'{split}-initial.json').read_text(encoding='utf-8'))
        finals=json.loads((root/f'{split}-final.json').read_text(encoding='utf-8'))
        cursor=inherited;decisions=0;choices_changed=0
        with gzip.open(root/f'{split}-executions.jsonl.gz','rt',encoding='utf-8') as executions:
            for seed in meta['splits'][split]['worlds']:
                signatures={}
                for variant in range(3):
                    decision_order={}
                    def collect(context,mind,options):
                        nonlocal cursor
                        marker=(context['actor'],mind.state['decisions']);order=decision_order.setdefault(marker,len(decision_order))
                        if order>=4 and options[0]['stage']!='final':return
                        x=encode(context,mind,options);scores=teacher(x);p=np.exp((scores-scores.max())/.6);p/=p.sum()
                        a,b=data['offsets'][cursor:cursor+2]
                        if (not np.array_equal(data['x'][a:b],x) or not np.allclose(data['p'][a:b],p,atol=1e-7)
                                or not np.array_equal(data['acceptable'][a:b],scores>=scores.max()-.35)):
                            raise ValueError(f'replayed stage mismatch {split}:{seed}:{variant}:{cursor}')
                        cursor+=1
                    runtime,rows=trajectory(initial[str(seed)],seed,variant,collect)
                    for row in rows:
                        recorded=json.loads(next(executions))
                        if recorded['seed']!=seed or recorded['variant']!=variant or clean(recorded['row'])!=clean(row):
                            raise ValueError('actual teacher execution mismatch')
                    if runtime.checkpoint()!=finals[f'{seed}:{variant}']:raise ValueError('actual final world/mind mismatch')
                    signatures[variant]=[(r['actor'],r['at'],r['action']) for r in rows]
                    decisions+=len(rows)
                choices_changed+=signatures[1]!=signatures[2]
                print(f'{split}: replayed {seed}',flush=True)
            if next(executions,None) is not None:raise ValueError('extra execution rows')
        if cursor!=len(data['offsets'])-1:raise ValueError('missing course groups')
        x=data['x'][data['offsets'][inherited]:].copy();offsets=data['offsets'][inherited:]-data['offsets'][inherited]
        contrast={}
        for group,dimension in DIMENSIONS:
            name=('trait_' if group=='traits' else 'value_')+dimension;column=policy_v5.FEATURES.index(name)
            original=x[:,column].copy();x[:,column]=0;low=teacher(x);x[:,column]=1;high=teacher(x);x[:,column]=original
            contrast[dimension]=sum(np.ptp((high-low)[a:b])>1e-5 for a,b in zip(offsets[:-1],offsets[1:]))
        reports[split]=dict(inherited_exact=inherited,new_groups_exact=cursor-inherited,actual_replayed_decisions=decisions,
                            physical_worlds=len(initial),persona_branches=len(finals),worlds_with_persona_rollout_change=choices_changed,
                            personality_nonconstant_supervision={k:int(v) for k,v in contrast.items()})
    report=dict(schema='mind-course-audit/0.5.1',dataset_sha256=sha(root/'manifest.json'),splits=reports)
    dump(output,report);print(json.dumps(report),flush=True)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dataset',dest='root',required=True);parser.add_argument('--output',required=True)
    audit(**vars(parser.parse_args()))
