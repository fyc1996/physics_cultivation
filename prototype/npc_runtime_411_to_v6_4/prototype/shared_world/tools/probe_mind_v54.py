"""Explicitly controlled model probes; never counted as natural initiation."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--model',required=True);p.add_argument('--output',required=True)
    p.add_argument('--turns',type=int,default=96);args=p.parse_args()
    from prototype.npc_policy.model_v54 import Scorer,bindings
    from prototype.npc_policy import course_v54 as c
    from prototype.shared_world.tools.event_runtime_v54 import upgrade,replay as replay_events,binding
    from prototype.shared_world.tools.evaluate_mind_v54 import physical,persistence
    scorer=Scorer(args.model);sources=bindings();root=Path(args.output);root.mkdir(parents=True,exist_ok=False);results=[]
    for seed in (95000,95001):
        for profile in ('informed','loan_due','service_accepted','service_working','permission','service_completed','growth_ready'):
            runtime,prep=c.initial(seed,profile);runtime.scorer=scorer;runtime.planner=scorer;runtime=upgrade(runtime)
            # Probe the complete brain, including interactions that were
            # disabled only in the explicitly controlled legacy rehearsal.
            runtime.new_interactions=True
            prep=dict(prep,probe_new_interactions_enabled=True)
            start=runtime.world.state['now'];trajectory=c.rollout(runtime,turns=args.turns,seconds=30*86400,preparation=prep)
            name=f'{seed}-{profile}.json.gz';c.save_trajectory(root/name,trajectory);replay=replay_events(trajectory)
            groups=trajectory['groups'];before=trajectory['initial']['runtime']['world']['social_v54'];after=runtime.world.state['social_v54']
            busy=[g['execution'] for g in groups if g['execution'].get('work_before')]
            result=dict(seed=seed,profile=profile,controlled=True,preparation=prep,trace=name,replay=replay,
                elapsed_seconds=runtime.world.state['now']-start,decisions=len(groups),
                actions=dict(Counter(g['execution']['action']['verb'] for g in groups)),
                domains=dict(Counter(g['options'][g['selected']]['domain'] for g in groups)),
                completion_labels=sum(g['outcome'][5]>0 for g in groups),
                busy_choices=[dict(actor=r['actor'],at=r['at'],action=r['action'],work_before=r['work_before'],
                                  work_after=r.get('work_after'),receipt=r.get('receipt')) for r in busy[:32]],
                proposed_after_T0=len(after['proposals'])-len(before['proposals']),physical=physical(runtime.world),
                delivered_before_T0=sum(bool(o.get('outputs')) for o in before['obligations'].values() if o['kind']=='service'),
                delivered_after_T0=(sum(bool(o.get('outputs')) for o in after['obligations'].values() if o['kind']=='service')
                    -sum(bool(o.get('outputs')) for o in before['obligations'].values() if o['kind']=='service')),
                persistence=persistence(runtime))
            results.append(result);print(json.dumps({k:result[k] for k in ('seed','profile','elapsed_seconds','decisions','actions')}),flush=True)
            del trajectory,runtime
    if sources!=bindings():raise ValueError('probe sources changed')
    (root/'report.json').write_text(json.dumps(dict(schema='mind-controlled-probes/0.5.4',model=scorer.identity,
        sources=sources,results=results,natural_evidence=False,execution_driver=binding()),ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':main()
