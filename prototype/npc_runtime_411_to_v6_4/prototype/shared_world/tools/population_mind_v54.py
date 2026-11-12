"""Actual sustained population run, separately labelled message stress and process replay."""
import argparse
from collections import Counter
from copy import deepcopy
import gzip
import json
from pathlib import Path
from time import perf_counter
import numpy as np

DAY=86400


def write(path,value):
    Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')


class TimedScorer:
    def __init__(self,scorer):
        self.scorer=scorer;self.identity=scorer.identity;self.source=scorer.source;self.last_ms=0.;self.last_rows=0
    def score(self,x):
        start=perf_counter();result=self.scorer.score(x);self.last_ms=(perf_counter()-start)*1000;self.last_rows=len(x)
        return result


def percentiles(values):
    return dict(count=len(values),total=float(sum(values)),**{
        'p'+str(p):float(np.percentile(values,p)) if values else None for p in (50,95,99)})


def continuation(model,source,target,steps):
    from prototype.npc_policy.model_v54 import Scorer
    from prototype.npc_policy.mind_v5 import digest
    from prototype.shared_world.tools.event_runtime_v54 import EventRuntime as MindRuntime
    saved=json.loads(Path(source).read_text(encoding='utf-8'));runtime=MindRuntime.restore(saved,Scorer(model))
    rows=[{k:v for k,v in row.items() if k not in ('profile_ms','model_ms')}
          for row in runtime.iter_run(steps,14*DAY)]
    write(target,dict(rows_sha256=digest(rows),checkpoint_sha256=digest(runtime.checkpoint()),decisions=len(rows)))


def run(args):
    from prototype.npc_policy.model_v54 import Scorer,bindings
    from prototype.shared_world.social_v54 import SocialWorld
    from prototype.shared_world.tools.event_runtime_v54 import EventRuntime as MindRuntime
    from prototype.shared_world.tools.evaluate_mind_v54 import physical
    root=Path(args.output);root.mkdir(parents=True,exist_ok=False)
    load_started=perf_counter();scorer=TimedScorer(Scorer(args.model));sources=bindings();started=perf_counter()
    runtime_phases=dict(model_load_ms=(started-load_started)*1000,advance_ms=0.,advance_calls=0)
    world=SocialWorld.fixture(count=args.count,seed=args.seed,rooms=max(2,args.count//4),
                             notice_delay=300,practice_source=True,redistribute=True)
    runtime_phases['fixture_ms']=(perf_counter()-started)*1000
    original_advance=world.advance
    def timed_advance(seconds):
        t=perf_counter()
        try:return original_advance(seconds)
        finally:
            runtime_phases['advance_ms']+=(perf_counter()-t)*1000;runtime_phases['advance_calls']+=1
    world.advance=timed_advance
    t=perf_counter()
    runtime=MindRuntime(world,scorer);start=world.state['now'];deadline=start+args.days*DAY
    runtime_phases['runtime_initialization_ms']=(perf_counter()-t)*1000
    t=perf_counter();initial=runtime.checkpoint();runtime_phases['initial_checkpoint_build_ms']=(perf_counter()-t)*1000
    t=perf_counter();write(root/'initial.json',initial);runtime_phases['initial_checkpoint_write_ms']=(perf_counter()-t)*1000
    del initial
    counts=Counter();actors=Counter();domains=Counter();failures=Counter()
    phase_times={k:[] for k in ('observe','context','choice','submit','total','network','choice_without_network')}
    sizes=[];busy=Counter();busy_examples=[];cold=None;trace_path=root/'natural.jsonl.gz'
    with gzip.open(trace_path,'wt',encoding='utf-8',compresslevel=1) as stream:
        wall_limited=False
        while world.state['now']<deadline and sum(counts.values())<args.turns:
            if perf_counter()-started>=args.wall_seconds:wall_limited=True;break
            n=sum(counts.values());limit=min(500,args.turns-n);progress=False
            for row in runtime.iter_run(limit,max(1,deadline-world.state['now'])):
                if 'action' not in row:continue
                progress=True;verb=row['action']['verb'];counts[verb]+=1;actors[row['actor']]+=1;domains[row['domain']]+=1
                receipt=row.get('receipt',{})
                if receipt.get('accepted') is False:failures[receipt['reason']]+=1
                for key,value in row['profile_ms'].items():phase_times[key].append(value)
                phase_times['network'].append(scorer.last_ms)
                phase_times['choice_without_network'].append(max(0,row['profile_ms']['choice']-scorer.last_ms));sizes.append(scorer.last_rows)
                if row.get('work_before'):
                    busy['reviews']+=1
                    if row.get('stimuli'):busy['with_stimuli']+=1
                    busy['chosen_'+verb]+=1
                    incoming=[s for s in row.get('stimuli',[]) if s.get('other')==row['actor']
                              and s.get('actor') not in (None,row['actor'])]
                    if incoming:
                        busy['incoming_private_events']+=1
                        before=row['work_before'];after=row.get('work_after')
                        same=bool(after and (before['id'],before['kind'])==(after['id'],after['kind']))
                        if same:busy['incoming_same_work']+=1
                        if verb in ('cancel','pause_recovery') and receipt.get('accepted') and not same:
                            busy['incoming_explicit_interrupt']+=1
                        if len(busy_examples)<16:busy_examples.append(dict(actor=row['actor'],at=row['at'],
                            incoming=[s['kind'] for s in incoming],action=row['action'],receipt=receipt,
                            work_before=before,work_after=after))
                # Population evidence retains every actual command and receipt;
                # avoid repeatedly serializing 500-person observation trees.
                # Initial/final saves retain full state; behavior runs retain
                # their full candidate traces in the separate evaluation tool.
                recorded={k:v for k,v in row.items() if k not in ('context','mind_after','pursuit','mind_decision')}
                recorded['mind_decision']={k:v for k,v in row['mind_decision'].items() if k!='trace'}
                recorded['search_audits']=[t['audit'] for t in row['mind_decision']['trace'] if 'audit' in t]
                stream.write(json.dumps(recorded,separators=(',',':'))+'\n')
                if sum(counts.values())==args.count:
                    cold=dict(wall_seconds=perf_counter()-started,actors=len(actors),elapsed_seconds=world.state['now']-start,
                              network_ms=sum(phase_times['network']))
                if perf_counter()-started>=args.wall_seconds:wall_limited=True;break
            if not progress:break
            print(json.dumps(dict(decisions=sum(counts.values()),actors=len(actors),elapsed_days=(world.state['now']-start)/DAY,
                                  wall_seconds=perf_counter()-started)),flush=True)
            write(root/'progress.json',dict(model=scorer.identity,decisions=sum(counts.values()),actors=len(actors),
                elapsed_seconds=world.state['now']-start,wall_seconds=perf_counter()-started,complete=False))
    t=perf_counter();world.validate();runtime_phases['final_validation_ms']=(perf_counter()-t)*1000
    t=perf_counter();saved=runtime.checkpoint();runtime_phases['final_checkpoint_build_ms']=(perf_counter()-t)*1000
    t=perf_counter();write(root/'final.json',saved);runtime_phases['final_checkpoint_write_ms']=(perf_counter()-t)*1000
    natural_wall=perf_counter()-started
    report=dict(schema='mind-population/0.5.4',model=scorer.identity,sources=sources,population=args.count,
                requested_seconds=args.days*DAY,elapsed_seconds=world.state['now']-start,
                stop='time_window' if world.state['now']>=deadline else 'wall_budget' if wall_limited else 'decision_cap',wall_seconds=natural_wall,
                wall_budget_seconds=args.wall_seconds,
                first_population_decisions=cold,decisions=sum(counts.values()),unique_actors=len(actors),
                actor_decisions=dict(actors),actions=dict(counts),domains=dict(domains),rejections=dict(failures),
                busy=dict(busy),busy_examples=busy_examples,profile_ms={k:percentiles(v) for k,v in phase_times.items()},
                steady_ms={k:percentiles(v[args.count:]) for k,v in phase_times.items()},
                options=percentiles(sizes),physical=physical(world),native_cache=False,runtime_phases_ms=runtime_phases,
                one_second_first_round_passed=bool(cold and cold['wall_seconds']<=1),scripted_interaction_tasks=False)
    from prototype.shared_world.tools.event_runtime_v54 import binding
    report['execution_driver']=binding()
    # A separate clone receives one actual private inquiry per NPC. This is load
    # testing, not evidence that natural NPCs initiated those messages themselves.
    stress=MindRuntime.restore(saved,scorer);stress_start=perf_counter();event_start=len(stress.world.state['events'])
    people=sorted(stress.minds);receipts=[]
    for i,actor in enumerate(people):
        if perf_counter()-stress_start>=args.stress_wall_seconds:break
        receipts.append(stress.world.command('v54.stress.'+actor,actor,'inquire',to=people[(i+1)%len(people)],topic='work'))
    stress._wake_events(stress.world.state['events'][event_start:]);reviewed=Counter();latencies=[]
    review_rows=() if perf_counter()-stress_start>=args.stress_wall_seconds else stress.iter_run(args.count,DAY)
    for row in review_rows:
        reviewed[row['actor']]+=1
        if 'profile_ms' in row:latencies.append(row['profile_ms']['total'])
        if perf_counter()-stress_start>=args.stress_wall_seconds:break
    stress.world.validate()
    report['controlled_message_stress']=dict(requested_inquiries=len(people),inquiries=len(receipts),accepted=sum(r['accepted'] for r in receipts),
        decisions=sum(reviewed.values()),unique_actors=len(reviewed),wall_seconds=perf_counter()-stress_start,
        decision_ms=percentiles(latencies),natural_evidence=False)
    report['controlled_message_stress']['wall_budget_seconds']=args.stress_wall_seconds
    report['controlled_message_stress']['stop']='decision_cap' if sum(reviewed.values())>=args.count else 'wall_budget'
    if sources!=bindings():raise ValueError('sources changed during population run')
    write(root/'report.json',report);print(json.dumps(report,ensure_ascii=False),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--model',required=True);p.add_argument('--output',required=True)
    p.add_argument('--count',type=int,default=500);p.add_argument('--days',type=int,default=30);p.add_argument('--turns',type=int,default=15000)
    p.add_argument('--seed',type=int,default=94000);p.add_argument('--resume-checkpoint');p.add_argument('--resume-steps',type=int,default=16)
    p.add_argument('--wall-seconds',type=float,default=600);p.add_argument('--stress-wall-seconds',type=float,default=120)
    args=p.parse_args()
    if args.resume_checkpoint:continuation(args.model,args.resume_checkpoint,args.output,args.resume_steps)
    else:run(args)


if __name__=='__main__':main()
