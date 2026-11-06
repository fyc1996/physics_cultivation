"""One authority, one mixed scorer, explicit provenance and deterministic replay."""
import argparse,copy,gzip,hashlib,json,random,time
from collections import Counter
from pathlib import Path
from prototype.shared_world.foundation_practice import World
from prototype.shared_world.continuation import DAY,TARGET,THEORY
from prototype.npc_policy import foundation_policy as scheduler
from prototype.npc_policy import unified_policy_v2 as policy
from prototype.npc_policy.unified_backend_v2 import Scorer,choose
from prototype.npc_policy.unified_dataset_v2 import bindings,sha,dump


def sources():
    return {**bindings(),**{p:sha(p) for p in ('prototype/npc_policy/unified_backend_v2.py',__file__)}}


def make_world(a):
    owner=random.Random(a.seed+901).choice([f'actor.{i}' for i in range(2,a.count)])
    w=World.fixture(count=a.count,seed=a.seed,rooms=max(2,a.count//2),owner=owner,notice_delay=a.delay,practice_source=a.source=='bound',
        unknown_labels=[f'actor.{i}' for i in range(2,a.count,4)],world_id=f'unified.{a.count}.{a.seed}.{a.source}')
    rng=random.Random(a.seed+441)
    for lot in w.state['lots'].values():
        if lot['item']=='res.medium_g1' and rng.randrange(100)<5:lot['effective']=False
    w.state['unified_fixture_origin']='declared finite T0, quarter unknown medium marks and5percent latent bad batches; no runtime replenishment'
    w.validate();return w


def step(w,actor,pref,plans,backend,counter):
    v=w.observe(actor);chosen,record=choose(v,pref,plans,backend);action=chosen['action'];review=chosen['review'];receipt=cid=None
    p=copy.deepcopy(chosen['plan'])
    if action:
        cid=f'unified-command.{counter}';counter+=1;receipt=w.command(cid,actor,action[0],**action[1]);p=policy.feedback(chosen,receipt)
        if not receipt['accepted']:review=v['at']+DAY
    p['watch_kinds']=scheduler.watch_kinds(v,action,receipt)
    record['new_goal_scope']=bool((v['self']['stage']==TARGET and not v['attempt']) or (action and action[0] in policy.NEW_VERBS))
    return dict(op='decision',actor=actor,view=v,preferences=pref,plan_before=plans,selected=chosen,policy=record,
        cid=cid,receipt=receipt,plan_after=p,review=review),counter


def run(a):
    import torch
    torch.set_num_threads(2)
    if not 1<=a.days<=400 or a.policy not in ('rule','neural') or (a.policy=='neural' and not a.model):raise ValueError('unified run configuration')
    root=Path(a.output)
    if root.exists():raise ValueError('preserve unified run')
    cold=time.perf_counter();w=make_world(a);initial=w.dump();t0=w.state['now'];backend=Scorer(a.model) if a.policy=='neural' else None
    config=dict(count=a.count,seed=a.seed,source=a.source,policy=a.policy,delay=a.delay,sources=sources(),model_sha256=sha(a.model) if a.model else None)
    cold=time.perf_counter()-cold;rng=random.Random(a.seed+77)
    prefs={actor:dict(preparation=rng.randrange(101),standing_access=True) for actor in w.state['actors']}
    plans={actor:policy.initial_plan() for actor in prefs};reviews=dict.fromkeys(prefs,t0);stats=Counter();counter=0;target_nn=0
    if a.resume:
        cp=json.loads((Path(a.resume)/'checkpoint.json').read_text(encoding='utf-8'))
        if cp['config']!=config or t0+a.days*DAY<=json.loads(cp['world'])['now']:raise ValueError('unified resume binding/end')
        w.restore(cp['world']);prefs=cp['preferences'];plans=cp['plans'];reviews=cp['reviews'];stats=Counter(cp['stats']);counter=cp['counter'];target_nn=cp['target_neural_choices']
    before=dict(stats);before_target=target_nn;end=t0+a.days*DAY;triggered=False;zero=0;timing=Counter();started=time.perf_counter();wakes_count=0
    root.mkdir(parents=True);dump(root/'initial.json',json.loads(initial));dump(root/'protocol.json',dict(config=config,days=a.days,cut_after=a.cut_after,resume=a.resume,player_input=False,
        controller='unified K-only scorer; no frozen D6-net or rule fallback',fixture='explicit finite source supplement, original missing-source branch retained'))
    for name in config['sources']:
        path=Path(name);relative=path.relative_to(Path.cwd()) if path.is_absolute() else path
        target=root/'source_snapshot'/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(path.read_bytes())
    with gzip.open(root/'trace.jsonl.gz','wt',encoding='utf-8') as f:
        def write(row):
            t=time.perf_counter();f.write(json.dumps(row,separators=(',',':'))+'\n');timing['record_seconds']+=time.perf_counter()-t
        if a.resume:
            with gzip.open(Path(a.resume)/'trace.jsonl.gz','rt',encoding='utf-8') as prior:
                for line in prior:f.write(line)
        while w.state['now']<end:
            now=w.state['now'];t=time.perf_counter();wakes=scheduler.deliver_wakes(w,plans,reviews,True);timing['delivery_seconds']+=time.perf_counter()-t;wakes_count+=len(wakes)
            write(dict(op='deliveries',wakes=wakes))
            ordered=sorted(reviews,key=lambda actor:hashlib.sha256(f'{a.seed}/{now}/{actor}'.encode()).digest())
            for actor in ordered:
                if reviews[actor]>now:continue
                t=time.perf_counter();row,counter=step(w,actor,prefs[actor],copy.deepcopy(plans[actor]),backend,counter);timing['observe_choose_execute_seconds']+=time.perf_counter()-t
                plans[actor]=row['plan_after'];reviews[actor]=row['review'];stats[row['policy']['source']]+=1
                target_nn+=int(row['policy']['source']=='UNIFIED_NEURAL_POLICY_V2' and row['policy']['new_goal_scope']);write(row)
            if a.cut_after is not None and not triggered and now>=t0+a.cut_after*DAY:
                jobs=[j for j in w.state['practice']['jobs'].values() if j['due']-now>=2]
                if jobs:end=min(end,now+min(4*3600,(jobs[0]['due']-now)//2));triggered=True
            at=min(end,min(reviews.values()));delivery=w.next_delivery()
            if delivery is not None:at=min(at,delivery)
            if any(m['received_at'] is not None and w.state['responsive']['notices'][m['notice']]['order']>plans[actor].get('notice_cursor',0)
                   for actor,box in w.state['responsive']['inboxes'].items() for m in box):at=now
            zero=zero+1 if at==now else 0
            if zero>1000:raise ValueError('unified zero-time loop')
            t=time.perf_counter();w.advance(at-now);timing['advance_seconds']+=time.perf_counter()-t;write(dict(op='advance',seconds=at-now))
            if time.perf_counter()-started>2400:raise TimeoutError('unified generation wall bound')
    generation=time.perf_counter()-started
    cp=dict(config=config,world=w.dump(),preferences=prefs,plans=plans,reviews=reviews,counter=counter,stats=dict(stats),target_neural_choices=target_nn)
    dump(root/'checkpoint.json',cp);dump(root/'final.json',w.state)
    replay_started=time.perf_counter();replay=World(json.loads(initial),w.native);scorer=Scorer(a.model) if a.policy=='neural' else None
    rp={actor:policy.initial_plan() for actor in prefs};rr=dict.fromkeys(prefs,t0);rs=Counter();serial=0;targets=0
    with gzip.open(root/'trace.jsonl.gz','rt',encoding='utf-8') as f:
        for line in f:
            row=json.loads(line)
            if row['op']=='advance':replay.advance(row['seconds']);continue
            if row['op']=='deliveries':
                if scheduler.deliver_wakes(replay,rp,rr,True)!=row['wakes']:raise ValueError('unified replay delivery')
                continue
            actor=row['actor'];actual,serial=step(replay,actor,prefs[actor],rp[actor],scorer,serial)
            if policy.digest(actual)!=policy.digest(row):raise ValueError('unified replay K/choice/receipt/plan')
            rp[actor]=actual['plan_after'];rr[actor]=actual['review'];rs[actual['policy']['source']]+=1
            targets+=int(actual['policy']['source']=='UNIFIED_NEURAL_POLICY_V2' and actual['policy']['new_goal_scope'])
    if replay.dump()!=w.dump() or rp!=plans or rr!=reviews or rs!=stats or serial!=counter or targets!=target_nn:raise ValueError('unified replay final')
    s=w.state;q=s['practice'];c=s['continuation']
    result=dict(status='PASS',config=config,elapsed_seconds=s['now']-t0,cut_triggered=triggered,active_practitioners=len(q['jobs']),
        theory_complete=sum(n==THEORY for n in c['theory'].values()),practice_hours=sum(q['progress'].values())/3600,
        proficient=sum(p['stage']==TARGET and p['chapter_learned'] for p in s['actors'].values()),
        growing=sum(p['stage']==TARGET and p['chapter_learned'] and p['progress']>0 for p in s['actors'].values()),
        stable=sum(p['stage']==TARGET and not p['active_attempt'] for p in s['actors'].values()),stats=dict(stats),new_choices={k:stats[k]-before.get(k,0) for k in stats},
        target_neural_choices=target_nn,new_target_neural_choices=target_nn-before_target,model_calls=backend.calls if backend else 0,
        model_inference_seconds=backend.seconds if backend else 0,cold_World_model_load_seconds=cold,
        generation_seconds=generation,replay_seconds=time.perf_counter()-replay_started,phase_seconds=dict(timing),new_wakes=wakes_count,
        full_World_K_choices_plans_delivery_replay=True,trace_sha256=sha(root/'trace.jsonl.gz'),checkpoint_sha256=sha(root/'checkpoint.json'),
        model_fallback=0,old_default_replaced=False,new_500_validated=False,full_product_acceptance=False)
    dump(root/'verification.json',result);print(json.dumps({k:result[k] for k in ('status','stable','theory_complete','practice_hours','proficient','growing','new_target_neural_choices','generation_seconds')}),flush=True)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--count',type=int,choices=(4,16,32),default=4);p.add_argument('--seed',type=int,default=60404)
    p.add_argument('--days',type=int,default=400);p.add_argument('--policy',choices=('rule','neural'),default='neural');p.add_argument('--model')
    p.add_argument('--source',choices=('bound','absent'),default='bound');p.add_argument('--delay',type=int,default=300);p.add_argument('--resume');p.add_argument('--cut-after',type=int)
    run(p.parse_args())
