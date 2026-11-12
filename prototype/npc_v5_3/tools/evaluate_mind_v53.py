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
from prototype.npc_policy.model_v53 import Scorer,PARENT,sha
from prototype.npc_policy.model_v52 import Scorer as MiddleScorer
from prototype.npc_policy.model_v51 import Scorer as FirstScorer
from ..mind_runtime_v52 import MindRuntime as MiddleRuntime
from prototype.npc_policy.mind_v53 import Mind
from prototype.npc_policy.mind_v5 import message
from prototype.npc_policy.policy_v53 import choose
from ..mind_initial_v52 import world,PROFILES
from ..mind_runtime_v51 import MindRuntime as OldRuntime
from ..mind_runtime_v53 import MindRuntime
from ..open_social import OpenWorld
from ..open_work import current_work

SEEDS=tuple(range(88000,88012));WINDOW=130*86400;CAP=512
EVALUATION_SOURCE_SHA=sha(__file__)


def clean(row):
    result=deepcopy(row);result.pop('model_ms',None);result.pop('profile_ms',None);return result


class Monitor:
    def __init__(self,runtime):
        self.start=runtime.world.state['now'];self.event=len(runtime.world.state['events'])
        self.theory=sum(runtime.world.state['continuation']['theory'].values())
        self.practice=sum(runtime.world.state['practice']['progress'].values())
        self.control=sum(p['control'] for p in runtime.world.state['actors'].values())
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
            if goal['status']=='completed' and goal.get('completion_earned',True):self.completed.add(key)

    def summary(self,runtime):
        elapsed=runtime.world.state['now']-self.start
        return dict(decisions=self.decisions,elapsed=elapsed,stop='time_window' if elapsed>=WINDOW else 'decision_cap',
            actions=dict(self.actions),objectives=dict(self.objectives),buy_terms=dict(self.terms),rejected=dict(self.rejected),
            events=dict(Counter(e['kind'] for e in runtime.world.state['events'][self.event:])),
            theory_seconds=sum(runtime.world.state['continuation']['theory'].values())-self.theory,
            practice_seconds=sum(runtime.world.state['practice']['progress'].values())-self.practice,
            control_points=sum(p['control'] for p in runtime.world.state['actors'].values())-self.control,
            goals_with_progress=sum(v>0 for v in self.goal_progress.values()),completed_goal_ids=len(self.completed),
            goals_observed=len(self.goal_progress),forecast_decisions=self.forecasts,
            final_stages=dict(Counter(p['stage'] for p in runtime.world.state['actors'].values())),
            p95_choice_ms=float(np.percentile(self.choice,95)) if self.choice else None,
            segment_seconds={k:v/1000 for k,v in self.profiles.items() if k.endswith('_ms')})


def paired(seed,profile,new_scorer,old_scorer):
    initial=world(seed,profile)
    versions=(('v51',OldRuntime,FirstScorer('prototype/npc_policy/checkpoints/mind-v51-20261120/192x96-seed612.manifest.json')),
              ('v52',MiddleRuntime,old_scorer),('v53',MindRuntime,new_scorer))
    result={v:cls(OpenWorld(deepcopy(initial.state)),scorer) for v,cls,scorer in versions}
    for runtime in result.values():
        for actor in runtime.minds:
            for key in ('traits','values','interests'):runtime.minds[actor].state[key]=deepcopy(result['v53'].minds[actor].state[key])
    return result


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
    class WithoutFutureValue:
        source='CONTROL_WITHOUT_V53_VALUE'
        def score(self,values):
            from prototype.npc_policy.model_v52 import Model as ParentModel
            with torch.no_grad():
                x=torch.from_numpy(values);raw,pred=scorer.model.parts(x)
                return (raw+ParentModel.adjustment(x[...,:263],pred[...,:8])).numpy()
    future_ablation=sum(choose(c,Mind.load(c['mind']),scorer)[0]!=choose(c,Mind.load(c['mind']),WithoutFutureValue())[0] for c in probes)
    # Explicitly engineered message/work scenario; not included in natural counts.
    busy=MindRuntime(world(85014,'ready'),scorer);actor='actor.0';lot=busy.world.observe(actor)['inventory'][0]['id']
    busy.world.command('controlled.work',actor,'read_label',lot=lot);before=current_work(busy.world.observe(actor))
    busy.world.command('controlled.question','actor.1','say',to=actor,text=message('ask','stock'))
    row=busy._decide(actor);after=current_work(busy.world.observe(actor));busy.world.advance(before['due']-busy.world.state['now'])
    dump(root/'controlled-busy.json',dict(row=row,final=busy.checkpoint()))
    return dict(personality=result,exact_resume=True,hidden_stock_invariance=True,
        expired_experience_controls=dict(probes=len(feedback),changed=sum(feedback),controlled_not_natural=True),
        forecast_ablation=dict(probes=len(probes),changed=ablation,not_used_for_selection=True),
        future_value_ablation=dict(probes=len(probes),changed=future_ablation,keeps_parent_forecast=True,not_used_for_selection=True),
        busy_message=dict(controlled_not_natural=True,action=row['action'],preserved=before==after,
            job_finished=current_work(busy.world.observe(actor)) is None))


def population(scorer,root):
    from ..mind_batch_v53 import MindRuntime as GuardedRuntime
    initial=OpenWorld.fixture(count=500,seed=89002,rooms=8,practice_source=True,notice_delay=300,redistribute=True)
    results={};reference=None;reference_state=None;reference_cont=None;reference_cont_state=None
    # Compare exactly the same per-person requests, choices and final states.
    for batched in (False,True):
        runtime=GuardedRuntime(OpenWorld(deepcopy(initial.state)),scorer,batch=batched)
        class TimedScorer:
            source=scorer.source;identity=scorer.identity
            def __init__(self):self.calls=0;self.seconds=0.
            def evaluate(self,x):
                at=time.perf_counter();out=scorer.evaluate(x);self.seconds+=time.perf_counter()-at;self.calls+=1;return out
        meter=TimedScorer();runtime.scorer=meter
        prepared=[0.];prepare=runtime.prepare_batch
        def timed_prepare(actors):
            at=time.perf_counter();prepare(actors);prepared[0]+=time.perf_counter()-at
        runtime.prepare_batch=timed_prepare
        start_time=runtime.world.state['now'];started=time.perf_counter();rows=runtime.run(500,86400);first=time.perf_counter()-started
        first_time=runtime.world.state['now'];first_snapshot=runtime.checkpoint()
        normalized=[(r['context'],r['objective'],r['action'],r.get('receipt'),r['mind_after']) for r in rows]
        checkpoint=runtime.checkpoint();checkpoint.pop('batch')
        first_inference=dict(calls=meter.calls,seconds=meter.seconds,precompute_wall_seconds=prepared[0])
        if reference is None:reference=normalized;reference_state=checkpoint
        elif normalized!=reference or checkpoint!=reference_state:raise ValueError('500 batched requests or decisions or state differ')
        started=time.perf_counter();continuation=runtime.run(128,7*86400);ongoing=time.perf_counter()-started
        saved=runtime.checkpoint();restored=MindRuntime.restore(saved,scorer)
        norm=[(r['context'],r['objective'],r['action'],r.get('receipt'),r['mind_after']) for r in continuation]
        state=deepcopy(saved);state.pop('batch')
        if reference_cont is None:reference_cont=norm;reference_cont_state=state
        elif norm!=reference_cont or state!=reference_cont_state:raise ValueError('population continuation batch equivalence')
        a,b=runtime.run(16,86400),restored.run(16,86400)
        if [(r['context'],r['action'],r['mind_after']) for r in a]!=[(r['context'],r['action'],r['mind_after']) for r in b]:raise ValueError('population resume differs')
        results['batch' if batched else 'serial']=dict(decisions=len(rows),distinct_actors=len({r['actor'] for r in rows}),
            wall_seconds=first,continuation_seconds=ongoing,continuation_decisions=len(continuation),batch_stats=runtime.batch_stats,
            first_simulated_seconds=first_time-start_time,continuation_simulated_seconds=saved['runtime']['world']['now']-first_time,
            input_choice_state_exact=True,exact_resume=True,total_budget_pass=first<=1,
            inference=first_inference,continuation_exact=True,
            segments={k:sum(r['profile_ms'].get(k,0) for r in rows)/1000 for k in ('observe_ms','mind_context_ms','choice_ms','inference_ms','submit_ms','finish_ms')})
        dump(root/('population500-'+('batch' if batched else 'serial')+'.json'),dict(initial_seed=89002,first=first_snapshot,after_continuation=saved,final=runtime.checkpoint()))
    results['speedup']=results['serial']['wall_seconds']/results['batch']['wall_seconds'];return results


def run(model,output):
    torch.set_num_threads(1);scorer=Scorer(model);old_scorer=MiddleScorer(PARENT);root=Path(output);root.mkdir(parents=True,exist_ok=False)
    reports=[];probes=[]
    dump(root/'frozen.json',dict(model_manifest_sha256=scorer.identity,seeds=list(SEEDS),profiles=list(PROFILES),cap=CAP,seconds=WINDOW))
    for seed in SEEDS:
        profile=PROFILES[(seed-SEEDS[0])%len(PROFILES)];runtimes=paired(seed,profile,scorer,old_scorer);summaries={}
        folder=root/str(seed);folder.mkdir()
        for version,runtime in runtimes.items():
            dump(folder/f'{version}-initial.json',runtime.checkpoint())
            with gzip.open(folder/f'{version}-trace.jsonl.gz','wt',encoding='utf8',compresslevel=1) as stream:
                summaries[version]=play(runtime,WINDOW,stream=stream,probes=probes if version=='v53' else None)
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
    selected_probes=probes[:28]
    from ..mind_initial_v53 import world as prepared
    phase_probes=[]
    for seed,stage in ((89010,'near_theory'),(89011,'fresh_practice'),(89012,'near_practice')):
        runtime=MindRuntime(prepared(seed,stage),scorer)
        for row in runtime.iter_run(8,7*86400):phase_probes.append(dict(seed=seed,stage=stage,context=row['context']))
    dump(root/'phase-probes.json',dict(controlled=True,selected_after_model_freeze=True,probes=phase_probes))
    selected_probes.extend(r['context'] for r in phase_probes)
    controlled=controls(scorer,root,selected_probes);controlled['probe_sources']=dict(natural=min(28,len(probes)),controlled_phase=len(phase_probes))
    timing=population(scorer,root)
    longitudinal=[]
    for group,dimension in DIMENSIONS:
        arms=[]
        for value in (20,80):
            r=MindRuntime(prepared(89008,'near_practice'),scorer);r.minds['actor.0'].state[group][dimension]=value
            initial=r.checkpoint();actions=Counter();objectives=Counter()
            for row in r.iter_run(64,60*86400):
                if row['actor']=='actor.0':actions[row['action']['verb']]+=1;objectives[row['objective']]+=1
            arms.append(dict(value=value,actions=dict(actions),objectives=dict(objectives),elapsed=r.world.state['now']-initial['runtime']['world']['now'],
                             money=r.world.state['actors']['actor.0']['money'],theory=r.world.state['continuation']['theory']['actor.0']))
        longitudinal.append(dict(dimension=dimension,controlled=True,arms=arms,changed=arms[0]['actions']!=arms[1]['actions'] or arms[0]['objectives']!=arms[1]['objectives']))
    report=dict(schema='mind-behavior/0.5.3',model=str(model),model_manifest_sha256=scorer.identity,
        evaluation_source_sha256=EVALUATION_SOURCE_SHA,
        batch_runtime_guard=dict(path='prototype/shared_world/mind_batch_v53.py',sha256=sha('prototype/shared_world/mind_batch_v53.py'),
            reason='shape-dependent floating-point ties require serial request verification',
            weights_changed=False,serial_reference_unchanged=True),
        baseline_manifest_sha256=old_scorer.identity,natural=reports,controls=controlled,longitudinal=longitudinal,population500=timing,
        baseline_manifests=dict(v52=old_scorer.identity,v51=FirstScorer('prototype/npc_policy/checkpoints/mind-v51-20261120/192x96-seed612.manifest.json').identity),
        blind_used_for_selection=False,full_product_acceptance=False)
    dump(root/'report.json',report);print('population '+json.dumps(timing),flush=True);return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--model',required=True);parser.add_argument('--output',required=True)
    run(**vars(parser.parse_args()))
