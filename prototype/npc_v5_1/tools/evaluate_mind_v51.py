"""Frozen v5.1 natural worlds, causal controls and decomposed population timing."""

import argparse
from collections import Counter
from copy import deepcopy
import gzip
import json
from pathlib import Path
import time

import numpy as np
import torch

from prototype.npc_policy.course_v51 import initial,DIMENSIONS
from prototype.npc_policy.dataset_v5 import dump
from prototype.npc_policy.mind_v51 import Mind
from prototype.npc_policy.model_v51 import Scorer,sha
from prototype.npc_policy.policy_v51 import choose
from .audit_mind_v51 import clean
from ..mind_runtime_v51 import MindRuntime
from ..open_sandbox import sandbox
from ..open_social import OpenWorld

SEEDS=tuple(range(80000,80008))


def write(path,rows):
    with gzip.open(path,'wt',encoding='utf-8') as stream:
        for row in rows:stream.write(json.dumps(row,separators=(',',':'))+'\n')


def summarize(runtime,rows,start):
    elapsed=runtime.world.state['now']-start
    events=Counter(e['kind'] for e in runtime.world.state['events'])
    return dict(decisions=len(rows),elapsed=elapsed,stop='time_window' if elapsed>=130*86400 else 'decision_cap',
        actions=dict(Counter(r['action']['verb'] for r in rows if 'action' in r)),events=dict(events),
        rejected=dict(Counter(r['receipt']['reason'] for r in rows if r.get('receipt') and not r['receipt']['accepted'])),
        theory_seconds=sum(runtime.world.state['continuation']['theory'].values()),
        goals=dict(Counter(g['status'] for mind in runtime.minds.values() for g in mind.state['goals'])),
        goal_transitions=sum(len(m.state['goal_events']) for m in runtime.minds.values()),
        final_stages=dict(Counter(p['stage'] for p in runtime.world.state['actors'].values())),
        p95_choice_ms=float(np.percentile([r['model_ms'] for r in rows if 'model_ms'in r],95)),
        p95_decision_ms=float(np.percentile([r['profile_ms']['decision_ms'] for r in rows if 'profile_ms'in r],95)))


def run(model,output):
    torch.set_num_threads(1);scorer=Scorer(model);root=Path(output);root.mkdir(parents=True,exist_ok=False)
    reports=[];probes=[]
    for seed in SEEDS:
        profile=('scarce','mixed','ready','mature')[(seed-SEEDS[0])%4]
        runtime=MindRuntime(sandbox(seed,profile),scorer);start=runtime.world.state['now'];folder=root/str(seed);folder.mkdir()
        dump(folder/'initial.json',runtime.checkpoint())
        rows=[];end=start+130*86400
        while len(rows)<1024 and runtime.world.state['now']<end:
            part=runtime.run(min(1000,1024-len(rows)),end-runtime.world.state['now'])
            if not part:break
            rows.extend(part)
        write(folder/'trace.jsonl.gz',rows);dump(folder/'final.json',runtime.checkpoint())
        report=dict(seed=seed,profile=profile,**summarize(runtime,rows,start));reports.append(report);dump(folder/'summary.json',report)
        for slot in (0,4,12,32,64,128,512):
            if slot<len(rows) and 'context' in rows[slot]:probes.append((seed,slot,rows[slot]['context']))
        print('natural '+json.dumps(report),flush=True)
    controls=[];control_rows=[]
    for group,dimension in DIMENSIONS:
        changed=actions_changed=0;examples=[]
        for seed,slot,context in probes:
            choices=[]
            for value in (0,100):
                mind=Mind.load(context['mind']);mind.state[group][dimension]=value
                selected,_=choose(context,mind,scorer)
                choices.append(dict(value=value,goal=selected['goal'],route=selected['route'],action=selected['action']))
            action_diff=choices[0]['action']!=choices[1]['action'];intent_diff=action_diff or choices[0]['goal']!=choices[1]['goal'] or choices[0]['route']!=choices[1]['route']
            changed+=intent_diff;actions_changed+=action_diff
            row=dict(dimension=dimension,seed=seed,slot=slot,choices=choices,action_changed=action_diff,intent_changed=intent_diff)
            control_rows.append(row)
            if intent_diff and len(examples)<3:examples.append(row)
        controls.append(dict(dimension=dimension,probes=len(probes),intent_changed=int(changed),action_changed=int(actions_changed),examples=examples))
    write(root/'personality.jsonl.gz',control_rows)
    probe=MindRuntime(sandbox(81010,'scarce'),scorer);probe.run(8,86400);restored=MindRuntime.restore(probe.checkpoint(),scorer)
    left,right=probe.run(16,86400),restored.run(16,86400)
    if [clean(r) for r in left]!=[clean(r) for r in right] or probe.checkpoint()!=restored.checkpoint():raise ValueError('neural resume mismatch')
    context=probe.context('actor.0');own={r['id'] for r in context['observation']['inventory']}
    lot=next(r for k,r in probe.world.state['lots'].items() if k not in own);lot['quantity']+=1
    after=probe.context('actor.0')
    if context!=after:raise ValueError('hidden counterparty stock affected input')
    c1,_=choose(context,probe.minds['actor.0'],scorer);c2,_=choose(after,probe.minds['actor.0'],scorer)
    if c1!=c2:raise ValueError('hidden counterparty stock affected neural choice')
    controlled=[]
    for seed in (81000,81001,81005):
        # Explicitly controlled initial states; never counted as natural-world outcomes.
        runtime=MindRuntime.restore(initial(seed),None)
        runtime.scorer=runtime.planner=scorer
        start=runtime.world.state['now'];rows=runtime.run(256,130*86400)
        write(root/f'controlled-{seed}.jsonl.gz',rows);dump(root/f'controlled-{seed}-final.json',runtime.checkpoint())
        controlled.append(dict(seed=seed,**summarize(runtime,rows,start)))
        print('controlled '+json.dumps(controlled[-1]),flush=True)
    population=MindRuntime(OpenWorld.fixture(count=500,seed=81002,rooms=8,practice_source=True,notice_delay=300,redistribute=True),scorer)
    started=time.perf_counter();rows=population.run(500,86400);seconds=time.perf_counter()-started
    write(root/'population500.jsonl.gz',rows)
    keys=('observe_ms','mind_context_ms','choice_ms','inference_ms','submit_ms','finish_ms','decision_ms')
    segments={key:sum(r['profile_ms'][key] for r in rows if 'profile_ms'in r)/1000 for key in keys}
    benchmark=dict(count=500,actual_distinct_actors=len({r['actor'] for r in rows}),decisions=len(rows),wall_seconds=seconds,
        segment_seconds=segments,choice_generation_encoding_seconds=segments['choice_ms']-segments['inference_ms'],
        scheduler_and_other_seconds=max(0,seconds-segments['decision_ms']),
        p95_decision_ms=float(np.percentile([r['profile_ms']['decision_ms'] for r in rows],95)),
        p95_choice_ms=float(np.percentile([r['model_ms'] for r in rows],95)),budget_seconds=1,budget_pass=seconds<=1,
        cold_start_only=True,segments_overlap_inference_is_part_of_choice=True)
    report=dict(schema='mind-behavior/0.5.1',model=str(model),model_manifest_sha256=scorer.identity,natural=reports,
        personality_controls=controls,controlled=controlled,exact_resume=True,hidden_stock_invariance=True,
        population500=benchmark,blind_used_for_selection=False,full_product_acceptance=False)
    dump(root/'report.json',report);print('population '+json.dumps(benchmark),flush=True)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--model',required=True);parser.add_argument('--output',required=True)
    run(**vars(parser.parse_args()))
