"""Frozen multi-domain behavior, personality, persistence and population evidence."""
import argparse
from collections import Counter
from copy import deepcopy
import gzip
import json
from pathlib import Path
from time import perf_counter
import numpy as np

DAY=86400


def physical(world):
    s=world.state
    social=s.get('social_v54',{})
    people={actor:dict(cash=p['money'],control=p['control'],progress=p['progress'],stage=p['stage'],alive=p['alive'],
        theory=s['continuation']['theory'][actor],practice=s['practice']['progress'][actor],
        medium=sum(l['quantity'] for l in s['lots'].values() if l['owner']==actor and l['item']=='res.medium_g1'))
        for actor,p in s['actors'].items()}
    return dict(at=s['now'],cash=sum(a['money'] for a in s['actors'].values()),actors=people,
        theory=sum(s['continuation']['theory'].values()),practice=sum(s['practice']['progress'].values()),
        control=sum(a['control'] for a in s['actors'].values()),
        events=dict(Counter(e['kind'] for e in s['events'])),
        material_trades=sum(e['kind']=='Traded' and bool(e.get('item')) and e.get('quantity',0)>0 for e in s['events']),
        delivered_services=sum(bool(o.get('outputs')) for o in social.get('obligations',{}).values() if o['kind']=='service'),
        proposal_kinds=dict(Counter(p['kind'] for p in social.get('proposals',{}).values())),
        proposal_states=dict(Counter(p['status'] for p in social.get('proposals',{}).values())),
        unpaid_amount=sum(o['remaining'] for o in social.get('obligations',{}).values() if o['status'] not in ('settled','cancelled','released')),
        obligation_states=dict(Counter(o['status'] for o in social.get('obligations',{}).values())))


def replay_at(initial,path,elapsed):
    """Actual receipts at matched simulated time, without consulting a policy."""
    from prototype.shared_world.social_v54 import SocialWorld
    saved=initial['runtime']['world'];world=SocialWorld(deepcopy(saved));target=saved['now']+elapsed
    with gzip.open(path,'rt',encoding='utf-8') as stream:
        for line in stream:
            row=json.loads(line)
            if row['at']>target:break
            world.advance(row['at']-world.state['now'])
            action=row.get('action',{})
            if action.get('verb') in (None,'wait'):continue
            terms=deepcopy(action['terms'])
            if action['verb'] in ('grant_access','post_reading'):terms['expires']=world.state['now']+terms.pop('ttl')
            receipt=row['receipt'];cid=receipt['command_id'];actual=world.command(cid,row['actor'],action['verb'],**terms)
            if actual!=receipt:raise AssertionError(('command replay',cid,actual,receipt))
    world.advance(target-world.state['now']);world.validate();return physical(world)


class OldAdapter:
    source='NEURAL_V53_COMPATIBILITY_REFERENCE'
    def __init__(self):
        from prototype.npc_policy.model_v53 import Scorer
        from prototype.npc_policy.model_v54 import PARENT
        self.parent=Scorer(PARENT);self.identity=self.parent.identity
    def score(self,x):return self.parent.score(x[:,:280])


def compact_trace(row):
    """Keep every actual command/receipt; candidate inputs are replayable from saves."""
    result={k:v for k,v in row.items() if k not in ('context','mind_after','pursuit','mind_decision')}
    decision=row.get('mind_decision',{})
    result['mind_decision']={k:v for k,v in decision.items() if k!='trace'}
    result['search_audits']=[t['audit'] for t in decision.get('trace',[]) if 'audit' in t]
    result['candidate_counts']=[len(t.get('options',[])) for t in decision.get('trace',[])]
    return result


def run_world(world,scorer,*,turns,days,new_interactions=True,trace=None,wall_seconds=300):
    from prototype.shared_world.tools.event_runtime_v54 import EventRuntime as MindRuntime
    runtime=MindRuntime(world,scorer,new_interactions=new_interactions)
    initial=runtime.checkpoint();start=world.state['now'];end=start+days*DAY
    counts=Counter();failures=Counter();domains=Counter();actors=Counter();responses=Counter();initiatives=Counter();timing=[];rows=[];wall=perf_counter()
    wall_limited=False
    while world.state['now']<end and sum(counts.values())<turns:
        if perf_counter()-wall>=wall_seconds:wall_limited=True;break
        limit=min(1000,turns-sum(counts.values()))
        progress=False
        for row in runtime.iter_run(limit,max(1,end-world.state['now'])):
            progress=True
            if 'action' not in row:continue
            counts[row['action']['verb']]+=1;actors[row['actor']]+=1;domains[row['domain']]+=1
            if row['action']['verb']=='social_respond':responses[row['action']['terms']['decision']]+=1
            if row['action']['verb']=='social_propose':initiatives[row['action']['terms']['kind']]+=1
            if row.get('receipt',{}).get('accepted') is False:failures[row['receipt']['reason']]+=1
            timing.append(row['profile_ms']);rows=(rows+[row])[-64:]
            if trace:trace.write(json.dumps(compact_trace(row),separators=(',',':'))+'\n')
            if perf_counter()-wall>=wall_seconds:wall_limited=True;break
        if not progress:break
        print(json.dumps(dict(progress_decisions=sum(counts.values()),elapsed_days=(world.state['now']-start)/DAY,
                              wall_seconds=perf_counter()-wall)),flush=True)
    elapsed=perf_counter()-wall;world.validate()
    result=dict(elapsed_seconds=world.state['now']-start,requested_seconds=days*DAY,
        stop='time_window' if world.state['now']>=end else 'wall_budget' if wall_limited else 'decision_cap',decisions=sum(counts.values()),
        wall_budget_seconds=wall_seconds,trace_format='all actual commands/receipts, personal input digest and search counts; full initial/final saves',
        unique_actors=len(actors),actor_decisions=dict(actors),actions=dict(counts),domains=dict(domains),
        rejections=dict(failures),wall_seconds=elapsed,physical=physical(world),
        voluntary_responses=dict(responses),initiated_proposals=dict(initiatives),
        personal_goals=dict(Counter(g['objective']+':'+g['status'] for m in runtime.minds.values()
                            for g in m.state.get('social_agenda',[]))),
        profile_ms={k:dict(total=sum(r[k] for r in timing),p50=float(np.percentile([r[k] for r in timing],50)),
            p95=float(np.percentile([r[k] for r in timing],95)),p99=float(np.percentile([r[k] for r in timing],99)))
            for k in timing[0]} if timing else {})
    return result,runtime,initial,rows


def persistence(runtime,steps=12):
    from prototype.shared_world.tools.event_runtime_v54 import EventRuntime as MindRuntime
    from prototype.npc_policy.mind_v5 import digest
    saved=runtime.checkpoint();a=MindRuntime.restore(saved,runtime.scorer);b=MindRuntime.restore(saved,runtime.scorer)
    def semantic(r):return {k:v for k,v in r.items() if k not in ('profile_ms','model_ms')}
    left=list(a.iter_run(steps,7*DAY));right=list(b.iter_run(steps,7*DAY))
    same=[semantic(r) for r in left]==[semantic(r) for r in right] and a.checkpoint()==b.checkpoint()
    if not same:raise AssertionError('mind54 continuation differs')
    return dict(exact=True,decisions=len(left),checkpoint_sha256=digest(saved),continuation_sha256=digest(a.checkpoint()))


def probes(runtime):
    from prototype.npc_policy.mind_v54 import Mind
    from prototype.npc_policy.policy_v54 import choose,options,encode
    from prototype.npc_policy.mind_v5 import TRAITS,VALUES
    result=[]
    for actor in sorted(runtime.minds)[:4]:
        context=runtime.context(actor);mind=Mind.load(runtime.minds[actor].dump());mind.observe(context)
        for group,names in (('traits',TRAITS),('values',VALUES)):
            for name in names:
                choices=[]
                for value in (20,80):
                    changed=Mind.load(mind.dump());changed.state[group][name]=value
                    selected,_=choose(context,changed,runtime.scorer)
                    choices.append(dict(domain=selected['domain'],objective=selected['objective'],action=selected['action']))
                result.append(dict(actor=actor,dimension=group+'.'+name,choices=choices,different=choices[0]!=choices[1]))
    return result


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--model',required=True);p.add_argument('--output',required=True)
    p.add_argument('--population',type=int,default=8);p.add_argument('--days',type=int,default=180);p.add_argument('--turns',type=int,default=6000)
    p.add_argument('--seeds',type=int,nargs='+',default=list(range(93000,93006)));p.add_argument('--compare',action='store_true')
    p.add_argument('--probes',action='store_true');p.add_argument('--wall-seconds',type=float,default=300)
    p.add_argument('--resume-from');args=p.parse_args(argv)
    from prototype.npc_policy.model_v54 import Scorer,bindings
    from prototype.shared_world.tools.event_runtime_v54 import binding as driver_binding
    from prototype.shared_world.social_v54 import SocialWorld
    root=Path(args.output);root.mkdir(parents=True,exist_ok=False);model=Scorer(args.model);sources=bindings();results=[]
    resumed=None
    if args.resume_from:
        import os,shutil
        from prototype.npc_policy.model_v52 import sha
        prior=Path(args.resume_from);saved=json.loads((prior/'progress.json').read_text(encoding='utf-8'))
        if saved['model']!=model.identity or saved['sources']!=sources or saved.get('execution_driver')!=driver_binding():
            raise ValueError('resume evaluation model/core/driver identity')
        results=deepcopy(saved['results']);resumed=dict(progress=str(prior/'progress.json'),sha256=sha(prior/'progress.json'),files={})
        for result in results:
            for suffix in ('initial.json','final.json','jsonl.gz'):
                name=f"{result['seed']}-{result['mode']}-"+suffix if suffix!='jsonl.gz' else f"{result['seed']}-{result['mode']}.jsonl.gz"
                resumed['files'][name]=sha(prior/name)
                try:os.link(prior/name,root/name)
                except OSError:shutil.copy2(prior/name,root/name)
    for seed in args.seeds:
        fixture=SocialWorld.fixture(count=args.population,seed=seed,rooms=max(2,args.population//4),practice_source=True,notice_delay=300,redistribute=True)
        modes=[('v53',OldAdapter(),False),('v54_without_social',model,False),('v54',model,True)] if args.compare else [('v54',model,True)]
        for name,scorer,new in modes:
            if any(r['seed']==seed and r['mode']==name for r in results):continue
            world=SocialWorld(deepcopy(fixture.state),fixture.native)
            with gzip.open(root/f'{seed}-{name}.jsonl.gz','wt',encoding='utf-8',compresslevel=1) as trace:
                result,runtime,initial,rows=run_world(world,scorer,turns=args.turns,days=args.days,new_interactions=new,trace=trace,wall_seconds=args.wall_seconds)
            for suffix,state in (('initial',initial),('final',runtime.checkpoint())):
                (root/f'{seed}-{name}-{suffix}.json').write_text(json.dumps(state,separators=(',',':')),encoding='utf-8')
            result.update(seed=seed,mode=name,model=getattr(scorer,'identity',None))
            result['persistence']=persistence(runtime)
            if args.probes and name=='v54':result['personality']=probes(runtime)
            results.append(result);print(json.dumps({k:result[k] for k in ('seed','mode','decisions','elapsed_seconds','stop','domains','wall_seconds')}),flush=True)
            (root/'progress.json').write_text(json.dumps(dict(model=model.identity,sources=sources,execution_driver=driver_binding(),results=results,complete=False),
                ensure_ascii=False,indent=2),encoding='utf-8')
            del rows
        paired=[r for r in results if r['seed']==seed];common=min(r['elapsed_seconds'] for r in paired)
        for result in paired:
            if result.get('common_elapsed_seconds')==common and 'common_physical' in result:continue
            initial=json.loads((root/f"{seed}-{result['mode']}-initial.json").read_text(encoding='utf-8'))
            result['common_elapsed_seconds']=common
            result['common_physical']=(deepcopy(result['physical']) if result['elapsed_seconds']==common else
                replay_at(initial,root/f"{seed}-{result['mode']}.jsonl.gz",common))
    if bindings()!=sources:raise ValueError('model sources changed during evaluation')
    output=dict(schema='mind-evaluation/0.5.4',model=model.identity,sources=sources,results=results,
                default_replaced=False,scripted_interaction_tasks=False,wall_budget_per_world=args.wall_seconds,resumed_completed=resumed)
    from prototype.shared_world.tools.event_runtime_v54 import binding
    output['execution_driver']=binding()
    (root/'report.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':main()
