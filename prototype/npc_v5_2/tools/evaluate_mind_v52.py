"""Frozen paired worlds, individual controls and exact fast/reference timing."""

import argparse
from collections import Counter
from copy import deepcopy
import gzip
import json
from pathlib import Path
import time

import numpy as np
import torch

from prototype.npc_policy.course_v51 import DIMENSIONS
from prototype.npc_policy.dataset_v5 import dump
from prototype.npc_policy.model_v51 import Scorer as OldScorer
from prototype.npc_policy.model_v52 import Scorer,PARENT
from prototype.npc_policy.mind_v52 import Mind
from prototype.npc_policy.mind_v5 import message
from prototype.npc_policy.policy_v52 import choose
from ..mind_initial_v52 import world,PROFILES
from ..mind_runtime_v51 import MindRuntime as OldRuntime
from ..mind_runtime_v52 import MindRuntime
from ..open_social import OpenWorld
from ..open_work import current_work

SEEDS=tuple(range(84000,84012));WINDOW=130*86400;CAP=2048


def clean(row):
    result=deepcopy(row);result.pop('model_ms',None);result.pop('profile_ms',None);return result


class Monitor:
    def __init__(self,runtime):
        self.start=runtime.world.state['now'];self.event=len(runtime.world.state['events'])
        self.theory=sum(runtime.world.state['continuation']['theory'].values())
        self.actions=Counter();self.rejected=Counter();self.objectives=Counter();self.terms=Counter()
        self.decisions=0;self.choice=[];self.profiles=Counter();self.goal_progress={};self.completed=set()
        self.forecasts=0

    def add(self,row):
        self.decisions+=1
        if 'action' not in row:return
        a=row['action'];self.actions[a['verb']]+=1;self.objectives[row.get('objective',row.get('goal'))]+=1
        if a['verb']=='buy_request':self.terms[str((a['terms']['quantity'],a['terms']['price'],a['terms']['ttl']))]+=1
        if row.get('receipt') and not row['receipt']['accepted']:self.rejected[row['receipt']['reason']]+=1
        self.choice.append(row['model_ms']);self.profiles.update(row.get('profile_ms',{}))
        if row['mind_decision']['trace'][-1].get('forecast') is not None:self.forecasts+=1
        for goal in row['mind_after']['goals']:
            key=(row['actor'],goal['id']);self.goal_progress[key]=max(self.goal_progress.get(key,0),goal.get('progress',0))
            if goal['status']=='completed':self.completed.add(key)

    def summary(self,runtime):
        elapsed=runtime.world.state['now']-self.start
        return dict(decisions=self.decisions,elapsed=elapsed,stop='time_window' if elapsed>=WINDOW else 'decision_cap',
            actions=dict(self.actions),objectives=dict(self.objectives),buy_terms=dict(self.terms),rejected=dict(self.rejected),
            events=dict(Counter(e['kind'] for e in runtime.world.state['events'][self.event:])),
            theory_seconds=sum(runtime.world.state['continuation']['theory'].values())-self.theory,
            goals_with_progress=sum(v>0 for v in self.goal_progress.values()),completed_goal_ids=len(self.completed),
            goals_observed=len(self.goal_progress),forecast_decisions=self.forecasts,
            final_stages=dict(Counter(p['stage'] for p in runtime.world.state['actors'].values())),
            p95_choice_ms=float(np.percentile(self.choice,95)) if self.choice else None,
            segment_seconds={k:v/1000 for k,v in self.profiles.items() if k.endswith('_ms')})


def paired(seed,profile,new_scorer,old_scorer):
    initial=world(seed,profile);new=MindRuntime(OpenWorld(deepcopy(initial.state)),new_scorer)
    old=OldRuntime(OpenWorld(deepcopy(initial.state)),old_scorer)
    # Compare versions on the same physical state AND actual individual dispositions.
    for actor in new.minds:
        for key in ('traits','values','interests'):old.minds[actor].state[key]=deepcopy(new.minds[actor].state[key])
    return dict(v51=old,v52=new)


def play(runtime,seconds,cap=CAP,stream=None,probes=None):
    monitor=Monitor(runtime);end=runtime.world.state['now']+seconds
    while monitor.decisions<cap and runtime.world.state['now']<end:
        before=monitor.decisions
        for row in runtime.iter_run(min(1000,cap-monitor.decisions),end-runtime.world.state['now']):
            if probes is not None and monitor.decisions in (0,4,12,32,64,128,512):probes.append(deepcopy(row['context']))
            monitor.add(row)
            if stream is not None:stream.write(json.dumps(row,separators=(',',':'))+'\n')
        if before==monitor.decisions:break
    return monitor.summary(runtime)


def controls(scorer,root,probes):
    result=[];details=[]
    # Ordinary values, rather than only unrealistic 0/100 extremes.
    for group,dimension in DIMENSIONS:
        changed=action_changed=0
        for index,context in enumerate(probes):
            choices=[]
            for value in (20,50,80):
                mind=Mind.load(context['mind']);mind.state[group][dimension]=value
                selected,_=choose(context,mind,scorer)
                choices.append(dict(value=value,objective=selected['objective'],route=selected['route'],action=selected['action']))
            intent=len({json.dumps({k:v for k,v in c.items() if k!='value'},sort_keys=True) for c in choices})>1
            action=len({json.dumps(c['action'],sort_keys=True) for c in choices})>1
            changed+=intent;action_changed+=action
            details.append(dict(dimension=dimension,probe=index,choices=choices))
        result.append(dict(dimension=dimension,probes=len(probes),intent_changed=changed,action_changed=action_changed))
    with gzip.open(root/'personality.jsonl.gz','wt',encoding='utf8') as f:
        for row in details:f.write(json.dumps(row,separators=(',',':'))+'\n')
    runtime=MindRuntime(world(85010,'scarce'),scorer);runtime.run(8,86400)
    restored=MindRuntime.restore(runtime.checkpoint(),scorer)
    left,right=runtime.run(16,86400),restored.run(16,86400)
    if [clean(r) for r in left]!=[clean(r) for r in right] or runtime.checkpoint()!=restored.checkpoint():raise ValueError('neural resume')
    context=runtime.context('actor.0');lot=next(r for r in runtime.world.state['lots'].values() if r['owner']!='actor.0');lot['quantity']+=1
    after=runtime.context('actor.0')
    if context!=after:raise ValueError('hidden stock changes input')
    if choose(context,runtime.minds['actor.0'],scorer)[0]!=choose(after,runtime.minds['actor.0'],scorer)[0]:raise ValueError('hidden stock changes choice')
    # A relevant, personally experienced timeout is a separate counterfactual control.
    feedback=[]
    for context in probes:
        choices=[]
        for expired in (0,8):
            mind=Mind.load(context['mind'])
            for peer in context['observation']['social']['contacts']:
                key=peer if isinstance(peer,str) else peer['id']
                mind.state['thread_totals'][key]=dict(attempts=expired,expired=expired,declined=0,settled=0)
            selected,_=choose(context,mind,scorer);choices.append(dict(objective=selected['objective'],action=selected['action']))
        feedback.append(choices[0]!=choices[1])
    class RawPolicy:
        source='CONTROL_WITHOUT_FORECAST_ADJUSTMENT'
        def score(self,values):
            with torch.no_grad():return scorer.model.parts(torch.from_numpy(values))[0].numpy()
    ablation=sum(choose(c,Mind.load(c['mind']),scorer)[0]!=choose(c,Mind.load(c['mind']),RawPolicy())[0] for c in probes)
    # Explicitly engineered message/work scenario; not included in natural counts.
    busy=MindRuntime(world(85014,'ready'),scorer);actor='actor.0';lot=busy.world.observe(actor)['inventory'][0]['id']
    busy.world.command('controlled.work',actor,'read_label',lot=lot);before=current_work(busy.world.observe(actor))
    busy.world.command('controlled.question','actor.1','say',to=actor,text=message('ask','stock'))
    row=busy._decide(actor);after=current_work(busy.world.observe(actor));busy.world.advance(before['due']-busy.world.state['now'])
    dump(root/'controlled-busy.json',dict(row=row,final=busy.checkpoint()))
    return dict(personality=result,exact_resume=True,hidden_stock_invariance=True,
        expired_experience_controls=dict(probes=len(feedback),changed=sum(feedback),controlled_not_natural=True),
        forecast_ablation=dict(probes=len(probes),changed=ablation,not_used_for_selection=True),
        busy_message=dict(controlled_not_natural=True,action=row['action'],preserved=before==after,
            job_finished=current_work(busy.world.observe(actor)) is None))


def population(scorer,root):
    initial=OpenWorld.fixture(count=500,seed=85002,rooms=8,practice_source=True,notice_delay=300,redistribute=True)
    results={};reference_rows=None;reference_checkpoint=None
    # Model already warmed in natural runs; both implementations use the same weights.
    for optimized in (False,True):
        runtime=MindRuntime(OpenWorld(deepcopy(initial.state)),scorer,optimized=optimized)
        started=time.perf_counter();rows=runtime.run(500,86400);wall=time.perf_counter()-started
        normalized=[clean(r) for r in rows];checkpoint=runtime.checkpoint();checkpoint.pop('optimized')
        if reference_rows is None:reference_rows=normalized;reference_checkpoint=checkpoint
        elif normalized!=reference_rows or checkpoint!=reference_checkpoint:raise ValueError('500 fast/reference differs')
        segments={k:sum(r['profile_ms'][k] for r in rows)/1000 for k in ('observe_ms','mind_context_ms','choice_ms','inference_ms','submit_ms','finish_ms','decision_ms')}
        name='fast' if optimized else 'reference'
        results[name]=dict(decisions=len(rows),distinct_actors=len({r['actor'] for r in rows}),wall_seconds=wall,
            segment_seconds=segments,generation_encoding_seconds=segments['choice_ms']-segments['inference_ms'],
            scheduler_other_seconds=max(0,wall-segments['decision_ms']),choice_budget_seconds=1,
            choice_budget_pass=segments['choice_ms']<=1,total_budget_pass=wall<=1)
        with gzip.open(root/f'population500-{name}.jsonl.gz','wt',encoding='utf8') as f:
            for row in rows:f.write(json.dumps(row,separators=(',',':'))+'\n')
    return dict(**results,exact_decisions_and_state=True,wall_speedup=results['reference']['wall_seconds']/results['fast']['wall_seconds'],
        generation_speedup=results['reference']['generation_encoding_seconds']/results['fast']['generation_encoding_seconds'],
        inference_is_subset_of_choice=True,cold_first_decision_per_actor=True)


def run(model,output):
    torch.set_num_threads(1);scorer=Scorer(model);old_scorer=OldScorer(PARENT);root=Path(output);root.mkdir(parents=True,exist_ok=False)
    reports=[];probes=[]
    dump(root/'frozen.json',dict(model_manifest_sha256=scorer.identity,seeds=list(SEEDS),profiles=list(PROFILES),cap=CAP,seconds=WINDOW))
    for seed in SEEDS:
        profile=PROFILES[(seed-SEEDS[0])%len(PROFILES)];runtimes=paired(seed,profile,scorer,old_scorer);summaries={}
        folder=root/str(seed);folder.mkdir()
        for version,runtime in runtimes.items():
            dump(folder/f'{version}-initial.json',runtime.checkpoint())
            with gzip.open(folder/f'{version}-trace.jsonl.gz','wt',encoding='utf8') as stream:
                summaries[version]=play(runtime,WINDOW,stream=stream,probes=probes if version=='v52' else None)
            dump(folder/f'{version}-final.json',runtime.checkpoint())
            print(f'natural {seed} {version}: '+json.dumps(summaries[version]),flush=True)
        common=min(s['elapsed'] for s in summaries.values());matched={}
        for version,runtime in paired(seed,profile,scorer,old_scorer).items():
            if summaries[version]['elapsed']==common:matched[version]=summaries[version]
            else:matched[version]=play(runtime,common) if common else Monitor(runtime).summary(runtime)
            if matched[version]['elapsed']!=common:raise ValueError('matched time window differs')
            if common<WINDOW:matched[version]=dict(matched[version],stop='matched_window')
        report=dict(seed=seed,profile=profile,physical_prepared=profile in PROFILES[4:],full=summaries,common_seconds=common,matched=matched)
        reports.append(report);dump(folder/'summary.json',report)
    controlled=controls(scorer,root,probes);timing=population(scorer,root)
    report=dict(schema='mind-behavior/0.5.2',model=str(model),model_manifest_sha256=scorer.identity,
        baseline_manifest_sha256=old_scorer.identity,natural=reports,controls=controlled,population500=timing,
        blind_used_for_selection=False,full_product_acceptance=False)
    dump(root/'report.json',report);print('population '+json.dumps(timing),flush=True);return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--model',required=True);parser.add_argument('--output',required=True)
    run(**vars(parser.parse_args()))
