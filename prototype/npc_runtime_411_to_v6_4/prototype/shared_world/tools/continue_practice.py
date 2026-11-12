"""Explicit execution bridge from sealed400-day worlds to a600-day window."""
import argparse,copy,gzip,hashlib,json,time
from collections import Counter
from pathlib import Path
from prototype.shared_world.foundation_practice import World as Reference
from prototype.shared_world.practice_throughput import World as Indexed
from prototype.shared_world import metrics
from prototype.shared_world.tools import validate_unified_policy_v3 as frozen
from prototype.npc_policy import foundation_policy as scheduler
from prototype.npc_policy.unified_backend_v3 import Scorer
from prototype.npc_policy import unified_policy_v3 as policy
from prototype.npc_policy.g1_information_dataset import sha,dump

SCHEMA='practice-continuation-checkpoint/0.1'
ORIGINAL=Path('prototype/npc_policy/runs/unified-budget-joint-v1')
MODEL=Path('prototype/npc_policy/checkpoints/unified-budget-v1/64x32-seed411.manifest.json')

def load(path):return json.loads(Path(path).read_text(encoding='utf-8'))

def sources():
    return {**frozen.sources(),**{p:sha(p) for p in ('prototype/shared_world/practice_throughput.py',__file__)}}

def verified_parent(parent):
    parent=Path(parent);proof=load(ORIGINAL/'final-verification.json');name=parent.name
    if name not in ('4-neural','16-neural','16-rule') or proof['integrity_status']!='PASS':raise ValueError('continuation registered parent')
    check=next(row for row in proof['checks'] if row['id']==name)
    for file in ('checkpoint.json','initial.json','verification.json'):
        if sha(parent/file)!=check['artifacts'][file]:raise ValueError('continuation changed parent artifact')
    cp=load(parent/'checkpoint.json');initial=load(parent/'initial.json')
    if cp['config']['sources']!=frozen.sources() or any(sha(p)!=h for p,h in cp['config']['sources'].items()):raise ValueError('continuation frozen code binding')
    if json.loads(cp['world'])['now']!=initial['now']+400*86400:raise ValueError('continuation parent time')
    if cp['config']['policy']=='neural' and sha(MODEL)!=cp['config']['model_sha256']:raise ValueError('continuation model binding')
    return cp,initial['now']

def audit_tail(start,trace,neural,seed,end,native=None):
    replay=Reference(json.loads(start['world']),native);scorer=Scorer(MODEL) if neural else None
    prefs=start['preferences'];plans=copy.deepcopy(start['plans']);reviews=copy.deepcopy(start['reviews']);stats=Counter(start['stats'])
    counter=start['counter'];target=start['target_neural_choices']
    with gzip.open(trace,'rt',encoding='utf-8') as f:
        def expect(actual):
            line=f.readline()
            if not line or policy.digest(json.loads(line))!=policy.digest(actual):raise ValueError('continuation reference scheduler/K/choice/receipt/plan')
        zero=0
        while replay.state['now']<end:
            now=replay.state['now'];wakes=scheduler.deliver_wakes(replay,plans,reviews,True)
            expect(dict(op='deliveries',wakes=wakes))
            ordered=sorted(reviews,key=lambda actor:hashlib.sha256(f'{seed}/{now}/{actor}'.encode()).digest())
            for actor in ordered:
                if reviews[actor]>now:continue
                actual,counter=frozen.step(replay,actor,prefs[actor],copy.deepcopy(plans[actor]),scorer,counter);expect(actual)
                plans[actor]=actual['plan_after'];reviews[actor]=actual['review'];stats[actual['policy']['source']]+=1
                target+=int(actual['policy']['source']=='UNIFIED_NEURAL_POLICY_V3' and actual['policy']['new_goal_scope'])
            at=min(end,min(reviews.values()));delivery=replay.next_delivery()
            if delivery is not None:at=min(at,delivery)
            if any(m['received_at'] is not None and replay.state['responsive']['notices'][m['notice']]['order']>plans[actor].get('notice_cursor',0)
                for actor,box in replay.state['responsive']['inboxes'].items() for m in box):at=now
            zero=zero+1 if at==now else 0
            if zero>1000:raise ValueError('continuation reference zero-time loop')
            expect(dict(op='advance',seconds=at-now));replay.advance(at-now)
        if f.readline():raise ValueError('continuation reference extra trace')
    return dict(world=replay.dump(),preferences=prefs,plans=plans,reviews=reviews,stats=dict(stats),counter=counter,target_neural_choices=target),scorer.calls if scorer else 0

def verified_resume(folder,base,config,visited=None):
    folder=Path(folder);visited=set() if visited is None else set(visited);resolved=str(folder.resolve())
    if resolved in visited or len(visited)>=64:raise ValueError('continuation cyclic/excessive lineage')
    visited.add(resolved);v=load(folder/'verification.json');cp=load(folder/'checkpoint.json');protocol=load(folder/'protocol.json')
    if (v['status']!='PASS' or v['checkpoint_sha256']!=sha(folder/'checkpoint.json') or v['trace_sha256']!=sha(folder/'trace.jsonl.gz') or
        cp.get('schema')!=SCHEMA or cp['config']!=config or protocol['config']!=config):raise ValueError('continuation resume binding')
    if protocol.get('resume'):
        previous,calls=verified_resume(protocol['resume'],base,config,visited)
    else:previous,calls=base,0
    if load(folder/'start-checkpoint.json')!=previous:raise ValueError('continuation verified-prefix starting state')
    days=protocol['end_days'];t0=json.loads(base['world'])['now']-400*86400
    if type(days) is not int or not 400<days<=600 or json.loads(previous['world'])['now']>=t0+days*86400:raise ValueError('continuation resume time')
    expected,audit_calls=audit_tail(previous,folder/'trace.jsonl.gz',base['config']['policy']=='neural',base['config']['seed'],t0+days*86400)
    if any(cp[key]!=value for key,value in expected.items()):raise ValueError('continuation verified-prefix state mismatch')
    return cp,calls+audit_calls

def run(a):
    import torch
    torch.set_num_threads(2)
    if a.engine not in ('indexed','reference') or type(a.end_days) is not int or not 400<a.end_days<=600:raise ValueError('continuation scope')
    root=Path(a.output)
    if root.exists():raise ValueError('preserve continuation')
    parent=Path(a.parent);base,t0=verified_parent(parent)
    neural=base['config']['policy']=='neural';model_meta=load(MODEL) if neural else None
    config=dict(parent=str(parent),parent_checkpoint_sha256=sha(parent/'checkpoint.json'),parent_verification_sha256=sha(ORIGINAL/'final-verification.json'),
        original_config=base['config'],execution_schema='practice-continuation-execution/0.1',engine=a.engine,execution_sources=sources(),
        model_manifest_sha256=sha(MODEL) if neural else None,model_checkpoint_sha256=model_meta['checkpoint_sha256'] if neural else None)
    start=base;resume_audit_calls=0
    if a.resume:
        start,resume_audit_calls=verified_resume(a.resume,base,config)
    end=t0+a.end_days*86400
    if json.loads(start['world'])['now']>=end:raise ValueError('continuation reverse end')
    cls=Indexed if a.engine=='indexed' else Reference;w=cls(json.loads(start['world']))
    prefs=copy.deepcopy(start['preferences']);plans=copy.deepcopy(start['plans']);reviews=copy.deepcopy(start['reviews']);stats=Counter(start['stats'])
    serial=start['counter'];target=start['target_neural_choices'];before=dict(stats);before_target=target
    backend=Scorer(MODEL) if base['config']['policy']=='neural' else None
    root.mkdir(parents=True);dump(root/'start-checkpoint.json',start)
    dump(root/'protocol.json',dict(config=config,end_days=a.end_days,resume=a.resume,player_input=False,
        scope='new tail only; original400-day evidence retained; no new weights or altered physics'))
    for file in config['execution_sources']:
        p=Path(file);rel=p.relative_to(Path.cwd()) if p.is_absolute() else p;dst=root/'source_snapshot'/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(p.read_bytes())
    sampler=metrics.Sampler();sampler.start();timing=Counter();started=time.perf_counter();zero=0;new_wakes=0
    try:
        with gzip.open(root/'trace.jsonl.gz','wt',encoding='utf-8') as f:
            def write(row):
                t=time.perf_counter();f.write(json.dumps(row,separators=(',',':'))+'\n');timing['record_seconds']+=time.perf_counter()-t
            while w.state['now']<end:
                now=w.state['now'];t=time.perf_counter();wakes=scheduler.deliver_wakes(w,plans,reviews,True)
                timing['delivery_seconds']+=time.perf_counter()-t;new_wakes+=len(wakes);write(dict(op='deliveries',wakes=wakes))
                ordered=sorted(reviews,key=lambda actor:hashlib.sha256(f"{base['config']['seed']}/{now}/{actor}".encode()).digest())
                for actor in ordered:
                    if reviews[actor]>now:continue
                    t=time.perf_counter();row,serial=frozen.step(w,actor,prefs[actor],copy.deepcopy(plans[actor]),backend,serial)
                    timing['observe_choose_execute_seconds']+=time.perf_counter()-t;plans[actor]=row['plan_after'];reviews[actor]=row['review']
                    stats[row['policy']['source']]+=1;target+=int(row['policy']['source']=='UNIFIED_NEURAL_POLICY_V3' and row['policy']['new_goal_scope']);write(row)
                at=min(end,min(reviews.values()));delivery=w.next_delivery()
                if delivery is not None:at=min(at,delivery)
                if any(m['received_at'] is not None and w.state['responsive']['notices'][m['notice']]['order']>plans[actor].get('notice_cursor',0)
                    for actor,box in w.state['responsive']['inboxes'].items() for m in box):at=now
                zero=zero+1 if at==now else 0
                if zero>1000:raise ValueError('continuation zero-time loop')
                t=time.perf_counter();w.advance(at-now);timing['advance_seconds']+=time.perf_counter()-t;write(dict(op='advance',seconds=at-now))
                if time.perf_counter()-started>2400:raise TimeoutError('continuation generation wall guard')
    finally:
        memory=sampler.stop();dump(root/'memory.json',memory)
    generation=time.perf_counter()-started
    cp=dict(schema=SCHEMA,config=config,world=w.dump(),preferences=prefs,plans=plans,reviews=reviews,counter=serial,stats=dict(stats),target_neural_choices=target)
    dump(root/'checkpoint.json',cp);dump(root/'final.json',w.state)
    # Reference audit executes every new choice from the real donor state.
    # It does not generate a second set of world decisions or a400-day prefix.
    replay_start=time.perf_counter();expected,_=audit_tail(start,root/'trace.jsonl.gz',neural,base['config']['seed'],end,w.native)
    if any(cp[key]!=value for key,value in expected.items()):raise ValueError('continuation final reference equality')
    if sources()!=config['execution_sources']:raise ValueError('continuation source changed during run')
    if neural and (sha(MODEL)!=config['model_manifest_sha256'] or sha(MODEL.parent/model_meta['checkpoint'])!=config['model_checkpoint_sha256']):raise ValueError('continuation model changed during run')
    s=w.state;qualified=[(actor,p) for actor,p in s['actors'].items() if p['stage']=='realm.foundation.early' and not p['active_attempt']]
    result=dict(status='PASS',config=config,start_elapsed_days=(json.loads(start['world'])['now']-t0)/86400,end_elapsed_days=a.end_days,
        new_choices={k:stats[k]-before.get(k,0) for k in stats},new_target_neural_choices=target-before_target,model_calls=backend.calls if backend else 0,
        model_inference_seconds=backend.seconds if backend else 0,generation_seconds=generation,reference_replay_seconds=time.perf_counter()-replay_start,phase_seconds=dict(timing),
        new_wakes=new_wakes,full_reference_World_K_choice_plan_delivery_equal=True,
        resume_prefix_audit_model_calls=resume_audit_calls,
        stable=len(qualified),theory_complete=sum(s['continuation']['theory'][actor]==160*3600 for actor in s['actors']),
        proficient=sum(p['chapter_learned'] for actor,p in qualified),growing=sum(p['chapter_learned'] and p['progress']>0 for actor,p in qualified),
        practice_hours=sum(s['practice']['progress'].values())/3600,active_work=len(s['preparation']['jobs'])+len(s['practice']['jobs'])+len(s['continuation']['jobs']),
        checkpoint_sha256=sha(root/'checkpoint.json'),trace_sha256=sha(root/'trace.jsonl.gz'),model_fallback=0,new_GPU_training_count=0,
        old_default_replaced=False,new_500_validated=False,full_product_acceptance=False)
    if result['model_calls']!=result['new_choices'].get('UNIFIED_NEURAL_POLICY_V3',0):raise ValueError('continuation model coverage count')
    dump(root/'verification.json',result)
    print(json.dumps({k:result[k] for k in ('status','start_elapsed_days','end_elapsed_days','theory_complete','proficient','growing','new_choices','generation_seconds','reference_replay_seconds')}),flush=True)
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--parent',required=True);p.add_argument('--output',required=True);p.add_argument('--end-days',required=True,type=int)
    p.add_argument('--engine',choices=('indexed','reference'),default='indexed');p.add_argument('--resume');a=p.parse_args();run(a)
