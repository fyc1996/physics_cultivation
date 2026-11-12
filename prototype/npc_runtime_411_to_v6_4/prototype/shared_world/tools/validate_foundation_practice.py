"""Shared-world responsive continuation paired rollout and full replay."""
import argparse,copy,gzip,hashlib,json,random,time
from collections import Counter
from pathlib import Path
from prototype.shared_world.foundation_practice import World,PROFILE
from prototype.shared_world.continuation import DAY,TARGET,THEORY
from prototype.npc_policy import foundation_policy as policy
from prototype.shared_world.tools import validate_continuation as engine
from prototype.npc_policy.g1_information_dataset import dump,sha

MODEL=engine.MODEL
BASE_SOURCES=engine.sources

def sources():return {**BASE_SOURCES(),**{n:sha(n) for n in (
    'prototype/shared_world/responsive_continuation.py','prototype/npc_policy/responsive_policy.py',
    'prototype/shared_world/foundation_practice.py','prototype/shared_world/foundation_preparation_validation.py',
    'prototype/npc_policy/foundation_policy.py',str(PROFILE),__file__)}}

def decide(view,pref,plans,backend):
    p=copy.deepcopy(plans);action,review,cont=policy.choose(view,pref,p['continuation']);p['continuation']=cont
    if not view['self']['alive']:return action,review,p,dict(source='PROGRAM_INACTIVE',action=None,status='inactive')
    if action or view['continuation']['ongoing'] or (view['self']['stage']==TARGET and not view['attempt']):
        return action,review,p,dict(source=policy.SOURCE,action=action,status=cont['status'])
    selected,record=engine.old.decide(view,pref,p['g1'],backend);p['g1']=selected['plan']
    return selected['action'],selected['review'],p,record

def run(a):
    import torch
    torch.set_num_threads(2)
    if not 1<=a.days<=400:raise ValueError('duration bounds')
    root=Path(a.output)
    if root.exists():raise ValueError('preserve original run')
    owner=random.Random(a.seed+901).choice([f'actor.{i}' for i in range(2,a.count)])
    binding=sources();config=dict(count=a.count,seed=a.seed,mode=a.mode,delay=a.delay,book_owner=owner,practice_source=a.practice_source,access_mode=a.access_mode,model_sha=sha(MODEL),sources=binding)
    w=World.fixture(count=a.count,seed=a.seed,rooms=a.count//2,world_id=f'foundation.{a.count}.{a.seed}.{a.practice_source}',notice_delay=a.delay,owner=owner,redistribute=True,practice_source=a.practice_source)
    initial=w.dump();t0=w.state['now'];end=t0+a.days*DAY
    rng=random.Random(a.seed+77);prefs={actor:dict(preparation=rng.randrange(101),standing_access=a.access_mode=='standing') for actor in w.state['actors']}
    plans={actor:dict(g1=dict(goal='prepare_G1_and_respond_to_actual_feedback',status='unstarted'),continuation={}) for actor in prefs}
    reviews=dict.fromkeys(prefs,t0);stats=Counter();counter=0
    if a.resume:
        cp=json.loads((Path(a.resume)/'checkpoint.json').read_text())
        if cp['config']!=config or end<=json.loads(cp['world'])['now']:raise ValueError('responsive resume binding/end')
        w.restore(cp['world']);prefs=cp['preferences'];plans=cp['plans'];reviews=cp['reviews'];stats=Counter(cp['stats']);counter=cp['counter']
    before=dict(stats);root.mkdir(parents=True);backend=engine.old.load_model(MODEL)
    dump(root/'protocol.json',dict(config=config,days=a.days,cut_after=a.cut_after,resume=a.resume,player_input=False))
    dump(root/'initial.json',json.loads(initial))
    for name in binding:
        p=Path(name);rel=p.relative_to(Path.cwd()) if p.is_absolute() else p
        target=root/'source_snapshot'/rel;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(p.read_bytes())
    triggered=False;started=time.perf_counter();wake_count=0;zero=0
    with gzip.open(root/'trace.jsonl.gz','wt',encoding='utf-8') as f:
        if a.resume:
            with gzip.open(Path(a.resume)/'trace.jsonl.gz','rt',encoding='utf-8') as prior:
                for line in prior:f.write(line)
        while w.state['now']<end:
            now=w.state['now'];wakes=policy.deliver_wakes(w,plans,reviews,a.mode=='notice');wake_count+=len(wakes)
            f.write(json.dumps(dict(op='deliveries',wakes=wakes))+'\n')
            ordered=sorted(reviews,key=lambda actor:hashlib.sha256(f'{a.seed}/{now}/{actor}'.encode()).digest())
            for actor in ordered:
                if reviews[actor]>now:continue
                view=w.observe(actor);prior=copy.deepcopy(plans[actor]);action,review,plan,record=decide(view,prefs[actor],prior,backend)
                receipt=cid=None
                if action:
                    cid=f'foundation-command.{counter}';counter+=1;receipt=w.command(cid,actor,action[0],**action[1])
                    plan['continuation' if record['source']==policy.SOURCE else 'g1']['last_receipt']=receipt
                    if not receipt['accepted']:review=now+DAY
                if review<=now:raise ValueError('non-progressing review')
                plan['watch_kinds']=policy.watch_kinds(view,action,receipt)
                plans[actor]=plan;reviews[actor]=review;stats[record['source']]+=1
                f.write(json.dumps(dict(op='decision',actor=actor,view=view,preferences=prefs[actor],plan_before=prior,
                    action=action,review=review,policy=record,cid=cid,receipt=receipt,plan_after=plan),separators=(',',':'))+'\n')
            if a.cut_after is not None and not triggered and now>=t0+a.cut_after*DAY:
                jobs=list(w.state['practice']['jobs'].values())
                if jobs and jobs[0]['due']-now>=2:end=min(end,now+min(4*3600,(jobs[0]['due']-now)//2));triggered=True
            at=min(end,min(reviews.values()));delivery=w.next_delivery()
            if delivery is not None:at=min(at,delivery)
            pending=a.mode=='notice' and any(m['received_at'] is not None and w.state['responsive']['notices'][m['notice']]['order']>plans[actor].get('notice_cursor',0)
                for actor,box in w.state['responsive']['inboxes'].items() for m in box)
            if pending:at=now
            zero=zero+1 if at==now else 0
            if zero>1000:raise ValueError('notification zero-time loop')
            w.advance(at-now);f.write(json.dumps(dict(op='advance',seconds=at-now))+'\n')
            if time.perf_counter()-started>900:raise TimeoutError('responsive wall bound')
    generation=time.perf_counter()-started
    cp=dict(config=config,world=w.dump(),preferences=prefs,plans=plans,reviews=reviews,counter=counter,stats=dict(stats))
    dump(root/'checkpoint.json',cp);dump(root/'final.json',w.state)
    replay=World(json.loads(initial),w.native);scorer=engine.old.load_model(MODEL)
    rp={actor:dict(g1=dict(goal='prepare_G1_and_respond_to_actual_feedback',status='unstarted'),continuation={}) for actor in prefs}
    rr=dict.fromkeys(prefs,t0);rs=Counter();serial=0
    with gzip.open(root/'trace.jsonl.gz','rt',encoding='utf-8') as f:
        for line in f:
            row=json.loads(line)
            if row['op']=='advance':replay.advance(row['seconds']);continue
            if row['op']=='deliveries':assert policy.deliver_wakes(replay,rp,rr,a.mode=='notice')==row['wakes'];continue
            actor=row['actor'];view=replay.observe(actor);assert view==row['view'] and rp[actor]==row['plan_before']
            action,review,plan,record=decide(view,prefs[actor],rp[actor],scorer)
            assert json.loads(json.dumps(record))==row['policy'] and json.loads(json.dumps(action))==row['action']
            if action:
                cid=f'foundation-command.{serial}';serial+=1;receipt=replay.command(cid,actor,action[0],**action[1]);assert receipt==row['receipt'] and cid==row['cid']
                plan['continuation' if record['source']==policy.SOURCE else 'g1']['last_receipt']=receipt
                if not receipt['accepted']:review=view['at']+DAY
            plan['watch_kinds']=policy.watch_kinds(view,action,row['receipt'])
            assert plan==row['plan_after'] and review==row['review'];rp[actor]=plan;rr[actor]=review;rs[record['source']]+=1
    assert replay.dump()==w.dump() and rp==plans and rr==reviews and rs==stats and serial==counter
    c=w.state['continuation'];history=list(c['history'].values());self_jobs=[j for j in history if j['actor']==j['owner']]
    result=dict(status='PASS',config=config,elapsed_seconds=w.state['now']-t0,cut_triggered=triggered,
        active_readers=len(c['jobs']),active_practitioners=len(w.state['practice']['jobs']),
        practice_hours=sum(w.state['practice']['progress'].values())/3600,
        proficient=sum(p['stage']==TARGET and p['chapter_learned'] for p in w.state['actors'].values()),
        controlled=sum(p['stage']==TARGET and p['control']>=20 for p in w.state['actors'].values()),
        growing=sum(p['stage']==TARGET and p['chapter_learned'] and p['progress']>0 for p in w.state['actors'].values()),
        access_uses=len(w.state['practice']['uses']),learners=sum(n>0 for n in c['theory'].values()),theory_complete=sum(n==THEORY for n in c['theory'].values()),
        theory_hours=sum(c['theory'].values())/3600,reading_sessions=len(history),self_study_sessions=len(self_jobs),paid=sum(j['charged'] for j in history),
        auxiliary_trades=sum(e['kind']=='Traded' and e['item'] in ('res.g1_focus_draught','res.g1_channel_guard') for e in w.state['events']),
        notices=len(w.state['responsive']['notices']),new_wakes=wake_count,stats=dict(stats),new_choices={k:stats[k]-before.get(k,0) for k in stats},
        generation_seconds=generation,full_World_K_choices_plans_delivery_replay=True,trace_sha256=sha(root/'trace.jsonl.gz'),
        checkpoint_sha256=sha(root/'checkpoint.json'),new_goal_neural_choices=0,new_GPU_training_count=0,model_fallback=0,full_D72_complete=False)
    dump(root/'verification.json',result);print(json.dumps({k:result[k] for k in ('status','learners','theory_complete','practice_hours','proficient','controlled','growing','access_uses','generation_seconds') }),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--count',type=int,choices=(16,32),default=16)
    p.add_argument('--seed',type=int,default=57116);p.add_argument('--mode',choices=('polling','notice'),default='notice')
    p.add_argument('--practice-source',action='store_true');p.add_argument('--access-mode',choices=('standing','segment'),default='standing')
    p.add_argument('--delay',type=int,default=300);p.add_argument('--days',type=int,default=400);p.add_argument('--cut-after',type=int);p.add_argument('--resume')
    run(p.parse_args())
