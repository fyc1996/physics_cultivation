"""Actual G1 model decisions in one no-player World, trace replay and OS resume."""
import argparse
from collections import Counter
import copy
import gzip
import hashlib
import json
from pathlib import Path
import random
import time

import numpy as np
import torch
from prototype.npc_policy.g1_contract import options,encode,project,DAY,SCHEMA
from prototype.npc_policy.g1_dataset import bindings,sha,dump
from prototype.npc_policy.g1_backend import Scorer
from prototype.shared_world.g1_procurement import World
from prototype.shared_world.g1_execution import MEDIUM
from prototype.shared_world.procurement_policy import choose as rule_choose
from prototype.shared_world.metrics import Sampler


def runtime_sources():
    return {**bindings(),**{p:sha(p) for p in (__file__,
        'prototype/npc_policy/model.py','prototype/shared_world/metrics.py')}}


def medium_balances(state,actor):
    return {key:lot['quantity'] for key,lot in state['lots'].items() if lot['owner']==actor and lot['item']==MEDIUM}


def consumption_delta(before,state,actor):
    after=medium_balances(state,actor)
    return [dict(lot=key,quantity=value-after.get(key,0)) for key,value in sorted(before.items()) if value>after.get(key,0)]


def decide(view,pref,plan,backend):
    if backend is None:
        after=copy.deepcopy(plan);action,review,status=rule_choose(view,pref,after,DAY);after['status']=status
        return dict(kind='rule',action=action,review=review,status=status,plan=after),dict(source='RULE_PROCUREMENT_BASELINE')
    candidates=options(view,pref,plan)
    brief=[{k:c[k] for k in ('kind','action','review','status')} for c in candidates]
    if len(candidates)==1:
        return candidates[0],dict(source='PROGRAM_TERMINAL',candidates=brief,selected=0,features=[],scores=[])
    x=encode(view,pref,plan,candidates);scores=backend.score(x)
    selected=int(np.argmax(scores))
    return candidates[selected],dict(source='G1_NEURAL_POLICY',candidates=brief,selected=selected,
        features=x.tolist(),scores=scores.tolist())


def make_world(count,seed,scarcity):
    rng=random.Random(seed+100);ids=[f'actor.{i}' for i in range(count)];rng.shuffle(ids)
    w=World.fixture(count=count,seed=seed,rooms=max(2,min(210,count//2)),
        world_id=f'g1-neural-world-{count}-{seed}-{scarcity}',plants=max(1,min(32,count//2)//scarcity),grower=ids[0],maker=ids[1])
    rperson=random.Random(seed+300);rpref=random.Random(seed+200)
    prefs={}
    for actor,p in w.state['actors'].items():
        p['control']=rperson.choice((40,60,80));prefs[actor]={'preparation':rpref.randrange(101)}
    w.validate();return w,prefs


def empty_stats():
    return dict(decisions=0,model_choices=0,rule_choices=0,terminal=0,fallback=0,model_people={},phases={})


def count_decision(stats,source,actor,phase):
    stats['decisions']+=1
    key={'G1_NEURAL_POLICY':'model_choices','RULE_PROCUREMENT_BASELINE':'rule_choices','PROGRAM_TERMINAL':'terminal'}[source]
    stats[key]+=1
    p=stats['phases'].setdefault(phase,dict(reviews=0,model_choices=0,rule_choices=0,terminal=0))
    p['reviews']+=1;p[key]+=1
    if source=='G1_NEURAL_POLICY':stats['model_people'][actor]=stats['model_people'].get(actor,0)+1


def audit(root,backend):
    root=Path(root);checkpoint=json.loads((root/'checkpoint.json').read_text(encoding='utf-8'))
    w=World(json.loads((root/'initial.json').read_text(encoding='utf-8')))
    prefs=checkpoint['preferences'];plans={actor:dict(goal='prepare_G1_and_respond_to_actual_feedback',status='unstarted') for actor in prefs}
    reviews=dict.fromkeys(prefs,w.state['now']);counter=0;stats=empty_stats();consumed={};reeval_seen=set()
    reeval=w.state['now']+200*DAY;reeval_done=False;t0=w.state['now']
    erase=checkpoint['contract']['erase_dates']
    with gzip.open(root/'trace.jsonl.gz','rt',encoding='utf-8') as trace:
        for line in trace:
            row=json.loads(line)
            if row['op']=='advance':w.advance(row['seconds']);continue
            if w.state['now']==reeval and not reeval_done:
                reviews=dict.fromkeys(reviews,reeval);reeval_done=True
            actor=row['actor'];raw=w.observe(actor);view=project(raw,erase)
            assert (raw if erase else None)==row.get('world_observation')
            assert view==row['view'] and plans[actor]==row['plan_before'] and prefs[actor]==row['preferences']
            phase='cold' if view['at']==t0 else 'reevaluation' if view['at']==reeval and actor not in reeval_seen else 'steady'
            if phase=='reevaluation':reeval_seen.add(actor)
            assert phase==row['phase']
            selected,expected=decide(view,prefs[actor],plans[actor],backend)
            # JSON canonicalization treats tuple action objects consistently.
            if expected.get('scores'):
                assert np.allclose(expected['scores'],row['policy']['scores'],atol=1e-6,rtol=1e-6)
                expected['scores']=row['policy']['scores']
            assert json.loads(json.dumps(expected))==row['policy']
            plans[actor]=copy.deepcopy(selected['plan']);review=selected['review']
            delta=[]
            if selected['action'] is not None:
                verb,terms=selected['action'];cid='g1-command.'+str(counter);counter+=1
                before=medium_balances(w.state,actor) if verb=='start' else {}
                receipt=w.command(cid,actor,verb,**terms)
                assert cid==row['cid'] and receipt==row['receipt'];plans[actor]['last_receipt']=receipt
                if verb=='start' and receipt['accepted']:
                    delta=consumption_delta(before,w.state,actor)
                    assert sum(d['quantity'] for d in delta)==4
                    consumed[receipt['reference']]=dict(actor=actor,at=view['at'],lots=delta,cid=cid)
                if not receipt['accepted']:review=view['at']+(30 if receipt['reason']=='missing_qualified_inputs' else 7)*DAY
            assert delta==row['consumed_medium']
            reviews[actor]=review;count_decision(stats,expected['source'],actor,phase)
    assert w.dump()==checkpoint['world'] and w.state==json.loads((root/'final.json').read_text(encoding='utf-8'))
    assert plans==checkpoint['plans'] and reviews==checkpoint['reviews'] and counter==checkpoint['counter'] and stats==checkpoint['stats']
    assert reeval_done==checkpoint['reeval_done']
    from .audit_procurement import root_lot
    retries=[];previous={}
    for attempt in sorted(w.state['attempts'].values(),key=lambda a:a['order']):
        old=previous.get(attempt['actor']);previous[attempt['actor']]=attempt
        if not old or old['outcome']!='backlash':continue
        used=consumed[attempt['id']];chain=[]
        for entry in used['lots']:
            lot=root_lot(w.state,entry['lot'])
            origin=next((e for e in w.state['events'] if e['kind']=='SupplyProduced' and e['lot']==lot['id']),None)
            if not origin:continue
            job=w.state['supply']['history'][origin['origin']]
            assert job['verb']=='make' and job['terms']['recipe']=='proc.medium1' and job['outcome']=='completed'
            assert lot['expires']>attempt['started']
            chain.append(dict(consumed_lot=entry,root_lot=lot['id'],production_job=job['id']))
        if sum(x['consumed_lot']['quantity'] for x in chain)==4:
            retries.append(dict(actor=attempt['actor'],previous=old['id'],attempt=attempt['id'],outcome=attempt['outcome'],
                actual_consumed=used,production_chain=chain))
    return dict(status='PASS',world_K_and_policy_replay=True,exact_consumed_batches=True,
        checkpoint_readback=True,model_replay_is_new_autonomy=False,retries=retries,
        trace_sha256=sha(root/'trace.jsonl.gz'),checkpoint_sha256=sha(root/'checkpoint.json'))


def run(args):
    torch.set_num_threads(2);root=Path(args.output)
    if root.exists():raise ValueError('preserve original run')
    root.mkdir(parents=True)
    model_sha=sha(args.model) if args.model else None
    contract=dict(schema=SCHEMA,seed=args.seed,count=args.count,scarcity=args.scarcity,model_sha=model_sha,reeval_day=200,erase_dates=args.erase_dates)
    dump(root/'protocol.json',dict(contract=contract,end_day=args.days,runtime_sources=runtime_sources(),
         model=args.model,inference_backend='torch_cpu' if args.model else 'rule',player_input=False,wall_limit_seconds=1800))
    for name in runtime_sources():
        path=Path(name);relative=path.relative_to(Path.cwd()) if path.is_absolute() else path
        target=root/'source_snapshot'/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(path.read_bytes())
    backend=Scorer(args.model) if args.model else None
    w,prefs=make_world(args.count,args.seed,args.scarcity);initial=w.dump();t0=w.state['now']
    plans={actor:dict(goal='prepare_G1_and_respond_to_actual_feedback',status='unstarted') for actor in prefs}
    reviews=dict.fromkeys(prefs,t0);counter=0;stats=empty_stats();reeval_done=False;reeval_seen=set()
    if args.resume:
        old=json.loads((Path(args.resume)/'checkpoint.json').read_text(encoding='utf-8'))
        if old['contract']!=contract:raise ValueError('G1 resume model/config binding')
        w.restore(old['world']);prefs=old['preferences'];plans=old['plans'];reviews=old['reviews']
        counter=old['counter'];stats=old['stats'];reeval_done=old['reeval_done'];reeval_seen=set(old['reeval_seen'])
    historical=stats['model_choices'];oldcounter=counter
    dump(root/'initial.json',json.loads(initial));sampler=Sampler();sampler.start();started=time.perf_counter()
    end=t0+args.days*DAY;reeval=t0+200*DAY
    with gzip.open(root/'trace.jsonl.gz','wt',encoding='utf-8') as trace:
        if args.resume:
            with gzip.open(Path(args.resume)/'trace.jsonl.gz','rt',encoding='utf-8') as prefix:
                for line in prefix:trace.write(line)
        while w.state['now']<end:
            if time.perf_counter()-started>1800:raise TimeoutError('G1 bounded simulation wall limit')
            now=w.state['now']
            if now==reeval and not reeval_done:reviews=dict.fromkeys(reviews,now);reeval_done=True
            ready=[actor for actor in reviews if reviews[actor]<=now]
            ready.sort(key=lambda actor:hashlib.sha256(f'{w.state["seed"]}/{now}/{actor}'.encode()).digest())
            for actor in ready:
                raw=w.observe(actor);view=project(raw,args.erase_dates);before_plan=copy.deepcopy(plans[actor])
                selected,policy=decide(view,prefs[actor],before_plan,backend)
                plans[actor]=copy.deepcopy(selected['plan']);review=selected['review'];cid=None;receipt=None;delta=[]
                if selected['action'] is not None:
                    verb,terms=selected['action'];cid='g1-command.'+str(counter);counter+=1
                    before=medium_balances(w.state,actor) if verb=='start' else {}
                    receipt=w.command(cid,actor,verb,**terms);plans[actor]['last_receipt']=receipt
                    if verb=='start' and receipt['accepted']:delta=consumption_delta(before,w.state,actor)
                    if not receipt['accepted']:review=now+(30 if receipt['reason']=='missing_qualified_inputs' else 7)*DAY
                if review<=now:raise ValueError('G1 review must progress')
                phase='cold' if now==t0 else 'reevaluation' if now==reeval and actor not in reeval_seen else 'steady'
                if phase=='reevaluation':reeval_seen.add(actor)
                row=dict(op='decision',actor=actor,view=view,world_observation=raw if args.erase_dates else None,
                    preferences=prefs[actor],plan_before=before_plan,
                    policy=policy,phase=phase,cid=cid,receipt=receipt,consumed_medium=delta)
                trace.write(json.dumps(row,separators=(',',':'))+'\n')
                reviews[actor]=review;count_decision(stats,policy['source'],actor,phase)
                if stats['decisions']%1024==0:
                    trace.flush();print(json.dumps(dict(decisions=stats['decisions'],model_choices=stats['model_choices'],
                        day=(now-t0)//DAY,wall=time.perf_counter()-started)),flush=True)
            next_at=min(end,min(reviews.values()),reeval if not reeval_done else end)
            if next_at<=now:raise ValueError('G1 scheduler did not progress')
            w.advance(next_at-now);trace.write(json.dumps(dict(op='advance',seconds=next_at-now))+'\n')
    generation=time.perf_counter()-started
    dump(root/'memory.json',sampler.stop())
    checkpoint=dict(contract=contract,world=w.dump(),preferences=prefs,plans=plans,reviews=reviews,counter=counter,
        stats=stats,reeval_done=reeval_done,reeval_seen=sorted(reeval_seen))
    dump(root/'checkpoint.json',checkpoint);dump(root/'final.json',w.state)
    infer_seconds=backend.seconds if backend else 0.
    audit_start=time.perf_counter();verified=audit(root,Scorer(args.model) if args.model else None)
    dump(root/'audit.json',verified)
    result=dict(status='PASS',stats=stats,new_model_choices=stats['model_choices']-historical,new_commands=counter-oldcounter,
        generation_wall_seconds=generation,model_inference_seconds=infer_seconds,full_audit_wall_seconds=time.perf_counter()-audit_start,
        outcomes=dict(Counter(a['outcome'] or a['phase'] for a in w.state['attempts'].values())),
        fresh_source_retries=len(verified['retries']),new_medium=w.state['supply']['produced'][MEDIUM],
        actual_trades=sum(e['kind']=='Traded' for e in w.state['events']),model_coverage_people=len(stats['model_people']),
        runtime_sources=runtime_sources(),actual_fallback=0,old_default_replaced=False,full_native_state=False,
        annual_acceptance=False,complete_product_acceptance=False)
    dump(root/'verification.json',result)
    print(json.dumps({k:result[k] for k in ('status','new_model_choices','new_commands','outcomes','fresh_source_retries','generation_wall_seconds')}),flush=True)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--model')
    p.add_argument('--seed',type=int,default=53101);p.add_argument('--count',type=int,default=500,choices=(16,32,500))
    p.add_argument('--scarcity',type=int,default=1,choices=(1,2,4));p.add_argument('--days',type=int,default=400)
    p.add_argument('--resume');p.add_argument('--erase-dates',action='store_true');a=p.parse_args();run(a)
