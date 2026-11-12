"""Bounded mixed one-World trajectory, actual model/rule source and replay."""
import argparse,copy,gzip,json,random,time,hashlib
from collections import Counter
from pathlib import Path
from prototype.shared_world.continuation import World,DAY,TARGET
from prototype.npc_policy import continuation_policy as continuation
from prototype.shared_world.tools import validate_information_policy as old
from prototype.npc_policy.g1_information_dataset import dump,sha

MODEL='prototype/npc_policy/checkpoints/g1-information-d6-v1/64x32-seed131.manifest.json'

def sources():
    names=['prototype/shared_world/continuation.py','prototype/npc_policy/continuation_policy.py',__file__]
    return {**old.sources(),**{name:sha(name) for name in names}}

def decide(view,pref,plans,backend):
    p=copy.deepcopy(plans)
    action,review,nextplan=continuation.choose(view,pref,p['continuation'])
    if action or view['continuation']['ongoing'] or (view['self']['stage']==TARGET and not view['attempt']):
        p['continuation']=nextplan
        return action,review,p,dict(source=continuation.SOURCE,action=action,status=nextplan['status'])
    chosen,record=old.decide(view,pref,p['g1'],backend);p['g1']=chosen['plan']
    return chosen['action'],chosen['review'],p,record

def run(args):
    import torch
    if not 1<=args.days<=400 or not 0<=args.tail_hours<24 or args.days==400 and args.tail_hours:raise ValueError('bounded duration')
    torch.set_num_threads(2);root=Path(args.output)
    if root.exists():raise ValueError('preserve original run')
    root.mkdir(parents=True);source=sources();backend=old.load_model(MODEL)
    config=dict(count=args.count,seed=args.seed,model_sha256=sha(MODEL),sources=source)
    dump(root/'protocol.json',dict(config=config,days=args.days,tail_hours=args.tail_hours,cut_on_reading_after_day=args.cut_on_reading_after_day,resume=args.resume,player_input=False,new_goal_source=continuation.SOURCE))
    for name in source:
        path=Path(name);rel=path.relative_to(Path.cwd()) if path.is_absolute() else path
        target=root/'source_snapshot'/rel;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(path.read_bytes())
    w=World.fixture(count=args.count,seed=args.seed,rooms=args.count//2,world_id=f'continuation.{args.count}.{args.seed}')
    initial=w.dump();t0=w.state['now'];rng=random.Random(args.seed+77)
    prefs={a:dict(preparation=rng.randrange(101)) for a in w.state['actors']}
    plans={a:dict(g1=dict(goal='prepare_G1_and_respond_to_actual_feedback',status='unstarted'),continuation={}) for a in prefs}
    reviews=dict.fromkeys(prefs,t0);counter=0;stats=Counter()
    if args.resume:
        cp=json.loads((Path(args.resume)/'checkpoint.json').read_text(encoding='utf-8'))
        if cp['config']!=config:raise ValueError('continuation resume binding')
        w.restore(cp['world']);prefs=cp['preferences'];plans=cp['plans'];reviews=cp['reviews'];counter=cp['counter'];stats=Counter(cp['stats'])
        if t0+args.days*DAY+args.tail_hours*3600<=w.state['now']:raise ValueError('resume endpoint must advance existing clock')
    before=dict(stats);dump(root/'initial.json',json.loads(initial));started=time.perf_counter()
    with gzip.open(root/'trace.jsonl.gz','wt',encoding='utf-8') as f:
        if args.resume:
            with gzip.open(Path(args.resume)/'trace.jsonl.gz','rt',encoding='utf-8') as prior:
                for line in prior:f.write(line)
        end=t0+args.days*DAY+args.tail_hours*3600
        cut_triggered=False
        while w.state['now']<end:
            now=w.state['now']
            ordered=sorted(reviews,key=lambda actor:hashlib.sha256(f'{args.seed}/{now}/{actor}'.encode()).digest())
            for actor in ordered:
                if reviews[actor]>now:continue
                view=w.observe(actor);prior=copy.deepcopy(plans[actor]);action,review,plan,record=decide(view,prefs[actor],prior,backend)
                receipt=cid=None
                if action:
                    cid=f'continuation-command.{counter}';counter+=1
                    receipt=w.command(cid,actor,action[0],**action[1]);plan['g1' if record['source']!=continuation.SOURCE else 'continuation']['last_receipt']=receipt
                    if not receipt['accepted']:review=now+DAY
                if review<=now:raise ValueError('non-progressing review')
                plans[actor]=plan;reviews[actor]=review;stats[record['source']]+=1
                row=dict(op='decision',actor=actor,view=view,preferences=prefs[actor],plan_before=prior,action=action,
                    review=review,policy=record,cid=cid,receipt=receipt,plan_after=plan)
                f.write(json.dumps(row,separators=(',',':'))+'\n')
            if args.cut_on_reading_after_day is not None and not cut_triggered and now>=t0+args.cut_on_reading_after_day*DAY:
                jobs=[j for j in w.state['continuation']['jobs'].values() if j['due']-now>=2]
                if jobs:
                    end=min(end,now+min(4*3600,(jobs[0]['due']-now)//2));cut_triggered=True
            at=min(end,min(reviews.values()));w.advance(at-now)
            f.write(json.dumps(dict(op='advance',seconds=at-now))+'\n')
            if time.perf_counter()-started>900:raise TimeoutError('bounded continuation run')
    cp=dict(config=config,world=w.dump(),preferences=prefs,plans=plans,reviews=reviews,counter=counter,stats=dict(stats))
    dump(root/'checkpoint.json',cp);dump(root/'final.json',w.state)
    # Fresh World and fresh model: every K, choice, receipt, plan and event replays.
    replay=World(json.loads(initial),w.native);scorer=old.load_model(MODEL)
    replay_plans={a:dict(g1=dict(goal='prepare_G1_and_respond_to_actual_feedback',status='unstarted'),continuation={}) for a in prefs}
    replay_reviews=dict.fromkeys(prefs,t0);replay_stats=Counter();serial=0
    with gzip.open(root/'trace.jsonl.gz','rt',encoding='utf-8') as f:
        for line in f:
            row=json.loads(line)
            if row['op']=='advance':replay.advance(row['seconds']);continue
            actor=row['actor'];view=replay.observe(actor)
            assert view==row['view'] and replay_plans[actor]==row['plan_before']
            action,review,plan,record=decide(view,prefs[actor],replay_plans[actor],scorer)
            assert json.loads(json.dumps(action))==row['action'] and json.loads(json.dumps(record))==row['policy']
            if action:
                cid=f'continuation-command.{serial}';serial+=1
                receipt=replay.command(cid,actor,action[0],**action[1]);assert receipt==row['receipt'] and cid==row['cid']
                plan['g1' if record['source']!=continuation.SOURCE else 'continuation']['last_receipt']=receipt
                if not receipt['accepted']:review=view['at']+DAY
            assert plan==row['plan_after'] and review==row['review']
            replay_plans[actor]=plan;replay_reviews[actor]=review;replay_stats[record['source']]+=1
    assert replay.dump()==w.dump() and replay_plans==plans and replay_reviews==reviews and replay_stats==stats and serial==counter
    c=w.state['continuation'];ended=list(c['history'].values())
    result=dict(status='PASS',count=args.count,days=args.days,tail_hours=args.tail_hours,elapsed_world_seconds=w.state['now']-t0,
        cut_triggered=cut_triggered,active_readers_at_stop=len(w.state['continuation']['jobs']),full_World_K_policy_and_plan_replay=True,
        stats=dict(stats),new_choices={k:stats[k]-before.get(k,0) for k in stats},new_goal_neural_choices=0,
        actual_D6_neural_choices=stats['G1_NEURAL_POLICY'],new_training_count=0,
        stable_people=sum(p['stage']==TARGET and not p['active_attempt'] for p in w.state['actors'].values()),
        learners=sum(n>0 for n in c['theory'].values()),theory_completed=sum(n==160*3600 for n in c['theory'].values()),
        reading_sessions=len(ended),paid=sum(j['charged'] for j in ended),max_theory_seconds=max(c['theory'].values()),
        actual_operational_chapters_granted=0,model_fallback=0,sources=source,
        trace_sha256=sha(root/'trace.jsonl.gz'),checkpoint_sha256=sha(root/'checkpoint.json'),full_D7_complete=False)
    dump(root/'verification.json',result);print(json.dumps(result,ensure_ascii=False),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--count',type=int,choices=(16,32),default=16)
    p.add_argument('--seed',type=int,default=56116);p.add_argument('--days',type=int,default=400);p.add_argument('--tail-hours',type=int,default=0);p.add_argument('--resume')
    p.add_argument('--cut-on-reading-after-day',type=int)
    run(p.parse_args())
