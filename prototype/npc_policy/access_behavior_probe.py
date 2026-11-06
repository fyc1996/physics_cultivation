"""New/old real-network choices on independently replayed finite fixtures."""
import argparse,copy,json
from pathlib import Path
from . import unified_dataset_v4 as course,unified_policy_v4 as policy,foundation_policy as scheduler
from .unified_backend_v4 import Scorer
from .unified_backend_v3 import Scorer as OldScorer
from prototype.shared_world.personal_projection import World
from prototype.shared_world.message_throughput import World as Reference
from prototype.shared_world.access_runtime import step
from prototype.shared_world.tools.validate_unified_policy_v3 import step as old_step

SEEDS=tuple(range(66111,66119))
OLD=Path('prototype/npc_policy/checkpoints/unified-budget-v1/64x32-seed411.manifest.json')

def prefix(seed,phase='expired_quote_still_running'):
    _,trace=course.scripted(seed);w=None
    for s in trace:
        if s['op']=='initial':w=Reference(copy.deepcopy(s['state']))
        elif s['op']=='advance':w.advance(s['seconds'])
        elif s['op']=='command':
            if w.command(s['cid'],s['actor'],s['verb'],**s['terms'])!=s['receipt']:raise ValueError('probe command prefix')
        elif s['op']=='observe':
            if w.observe(s['actor'])!=s['view']:raise ValueError('probe K prefix')
            if s['actor']=='actor.2' and s['phase']==phase:return dict(world=json.loads(w.dump()),preferences=s['preferences'],plan=s['plan_before'],seed=seed,phase=phase)
    raise ValueError('probe missing actual phase')

def simulate(start,scorer,stepper,authority):
    w=authority(copy.deepcopy(start['world']));actor='actor.2';plans={a:policy.initial_plan() for a in w.state['actors']};plans[actor]=copy.deepcopy(start['plan']);counter=0
    operations=[];first,counter=stepper(w,actor,start['preferences'],plans[actor],scorer,counter);plans[actor]=first['plan_after'];operations.append(dict(op='decision',row=first))
    reviews=dict.fromkeys(plans,w.state['now']+365*86400);reviews[actor]=first['review']
    jobs=[j for a,j in w.state['continuation']['jobs'].items() if a!=actor]
    if not jobs:raise ValueError('probe must start with another actual reader')
    n=min(j['due'] for j in jobs)-w.state['now']+w.state['responsive']['initial']['delay'];w.advance(n);operations.append(dict(op='advance',seconds=n))
    wakes=scheduler.deliver_wakes(w,plans,reviews,True);operations.append(dict(op='deliveries',wakes=wakes))
    if reviews[actor]<=w.state['now']:
        second,counter=stepper(w,actor,start['preferences'],plans[actor],scorer,counter);plans[actor]=second['plan_after'];operations.append(dict(op='decision',row=second))
        job=w.state['continuation']['jobs'].get(actor)
        if job:n=job['due']-w.state['now'];w.advance(n);operations.append(dict(op='advance',seconds=n))
    final=w.observe(actor);operations.append(dict(op='final_observe',view=final));w.validate()
    return dict(operations=operations,world_sha256=policy.digest(w.state),plans=plans,counter=counter,final_personal_view=final,actual_model_calls=scorer.calls,model_inference_seconds=scorer.seconds)

def run(model,output):
    from prototype.shared_world.tools import access_experiment as experiment
    if Path(model).resolve()!=experiment.MODEL.resolve():raise ValueError('probe requires preselected registered511')
    experiment.training_registration();experiment.old.old.frozen.frozen_model()
    old_manifest=json.loads(OLD.read_bytes())
    source={**experiment.sources(),__file__:course.sha(__file__),str(OLD):course.sha(OLD),str(OLD.parent/old_manifest['checkpoint']):course.sha(OLD.parent/old_manifest['checkpoint'])}
    experiment.check_guards(source)
    root=Path(output)
    if root.exists():raise ValueError('preserve actual access probe')
    root.mkdir(parents=True);rows=[]
    for seed in SEEDS:
        experiment.check_guards(source)
        start=prefix(seed);pair={}
        for name,cls,stepper,path in [('old411',OldScorer,old_step,OLD),('new511',Scorer,step,Path(model))]:
            actual=simulate(start,cls(path),stepper,World);reference=simulate(start,cls(path),stepper,Reference)
            for key in ('operations','world_sha256','plans','counter','final_personal_view','actual_model_calls'):
                if policy.digest(actual[key])!=policy.digest(reference[key]):raise ValueError('actual probe independent replay mismatch '+key)
            actual['independent_replay_model_calls']=reference['actual_model_calls'];actual['full_replay_equal']=True;pair[name]=actual
        rows.append(dict(seed=seed,initial=start,**pair));course.dump(root/f'seed-{seed}.json',rows[-1])
    summary={}
    for name in ('old411','new511'):
        decisions=[op['row'] for r in rows for op in r[name]['operations'] if op['op']=='decision']
        first=[r[name]['operations'][0]['row'] for r in rows]
        summary[name]=dict(actual_model_calls=sum(r[name]['actual_model_calls'] for r in rows),independent_replay_model_calls=sum(r[name]['independent_replay_model_calls'] for r in rows),
            initial_copy_busy_refusals=sum(bool(r['receipt'] and not r['receipt']['accepted'] and r['receipt']['reason']=='copy_unavailable') for r in first),
            successful_reads_after_release=sum(bool(d['receipt'] and d['receipt']['accepted'] and d['selected']['action'] and d['selected']['action'][0] in ('use_access','accept_reading')) for d in decisions),
            total_final_theory_seconds=sum(r[name]['final_personal_view']['continuation']['theory_seconds'] for r in rows),
            actual_sources=sorted({d['policy']['source'] for d in decisions}))
    passed=summary['new511']['initial_copy_busy_refusals']==0 and summary['new511']['successful_reads_after_release']>0
    result=dict(schema='access-real-model-probe/0.1',status='PASS',behavior_gate_pass=passed,paired_worlds=len(rows),summaries=summary,
        source_bindings=source,
        model_manifest_sha256=source[str(experiment.MODEL)],original_manifest_sha256=source[str(OLD)],artifacts={f'seed-{s}.json':course.sha(root/f'seed-{s}.json') for s in SEEDS},
        scope='8 predeclared new finite4-person fixtures,actual old/new model choices,not long autonomous500',old_default_replaced=False)
    experiment.check_guards(source);course.dump(root/'verification.json',result);print(json.dumps(summary,ensure_ascii=False),flush=True);return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',required=True);p.add_argument('--output',required=True);a=p.parse_args();run(a.model,a.output)
