"""Explicit day3->150 execution bridge; frozen world/policy/checkpoint format."""
import argparse,gzip,json,time,math
from collections import Counter
from pathlib import Path
from . import preflight_unified as frozen
from prototype.shared_world import unified_window as window,metrics

load,dump,sha,equal=frozen.load,frozen.dump,frozen.sha,frozen.equal
PARENTS=Path('prototype/npc_policy/runs/unified-preflight-v1')
PARENT_SEAL='1ee49ab51ba354870b1b1c0fa1b10bfd840247e191321968dd6fbf0d10d63029'
ORIGINS=tuple(f'{n}-{mode}' for n in (16,32,500) for mode in ('neural','rule'))

def sources():return {**frozen.sources(),__file__:sha(__file__)}

def origin(name):
    if name not in ORIGINS or sha(PARENTS/'verification.json')!=PARENT_SEAL:raise ValueError('midterm sealed origin')
    proof=load(PARENTS/'verification.json')
    if proof['integrity_status']!='PASS':raise ValueError('midterm parent integrity')
    for file,h in proof['sources'].items():
        if sha(file)!=h:raise ValueError('midterm changed sealed parent source')
    row=next(r for r in proof['results'] if r['id']==name)
    if len(row['segments'])!=1 or not row['complete']:raise ValueError('midterm parent shape')
    folder=PARENTS/name/'segment-0';seg=row['segments'][0]
    for file,h in seg['artifacts'].items():
        if sha(folder/file)!=h:raise ValueError('midterm changed parent artifact')
    cp=load(folder/'checkpoint.json');base=cp['machine'];count,mode=name.split('-')
    if (not equal(cp['config']['sources'],frozen.sources()) or cp['config']['count']!=int(count) or cp['config']['mode']!=mode or
        json.loads(base['world'])['now']!=base['t0']+3*window.DAY or base['cursor'] is not None):raise ValueError('midterm parent execution/time')
    for file,h in cp['config']['sources'].items():
        if sha(file)!=h:raise ValueError('midterm changed frozen source')
    frozen.frozen_model();return base

def configuration(a):
    if (a.origin not in ORIGINS or type(a.days) is not int or not 4<=a.days<=150 or
        type(a.budget) not in (int,float) or not 0<=a.budget<=300 or type(a.cut_reading) is not bool or
        (a.cut_decisions is not None and (type(a.cut_decisions) is not int or a.cut_decisions<=0)) or
        a.cut_reading and a.cut_decisions is not None):raise ValueError('midterm configuration')
    base=origin(a.origin);old=load(PARENTS/a.origin/'segment-0/checkpoint.json')['config']
    return dict(count=old['count'],seed=old['seed'],mode=old['mode'],days=a.days,sources=sources(),
        model_manifest_sha256=old['model_manifest_sha256'],model_checkpoint_sha256=old['model_checkpoint_sha256'],
        execution_schema='unified-midterm-execution/0.1',origin=a.origin,parent_seal=PARENT_SEAL,
        origin_checkpoint_sha256=sha(PARENTS/a.origin/'segment-0/checkpoint.json'),
        contract='sealed actual day3 state; original world/policy/checkpoint format; new tail only')

def check_binding(config):
    if not equal(config['sources'],sources()) or config['parent_seal']!=PARENT_SEAL:raise ValueError('midterm changed execution binding')
    origin(config['origin']);frozen.frozen_model()
    if config['mode']=='neural' and (config['model_manifest_sha256']!=frozen.MANIFEST_SHA or config['model_checkpoint_sha256']!=frozen.WEIGHT_SHA):raise ValueError('midterm changed frozen411')

def reading_inflight(machine,end=None):
    state=json.loads(machine['world']);now=state['now']
    if end is not None and now>=end:return None
    jobs=[j for j in state['continuation']['jobs'].values() if j['started']<now<j['due'] and j['price']>0]
    if not jobs:return None
    j=min(jobs,key=lambda j:j['id'])
    return dict(actor=j['actor'],work=j['id'],started=j['started'],at=now,due=j['due'],price=j['price'])

def verified(folder,config,base):
    result=frozen.verified(folder,config,base)
    chain=[];path=Path(folder)
    while True:
        p=load(path/'protocol.json');chain.append((path,p))
        if not p['resume']:break
        path=Path(p['resume'])
    prefix_calls=0
    for path,p in reversed(chain):
        v=load(path/'verification.json');cp=load(path/'checkpoint.json')['machine'];start=load(path/'start.json')
        state=json.loads(cp['world']);before=json.loads(start['world']);delta=Counter(cp['stats']['sources']);delta.subtract(Counter(start['stats']['sources']))
        calls=delta.get('UNIFIED_NEURAL_POLICY_V3',0)
        expected=dict(world_elapsed_days=(state['now']-cp['t0'])/window.DAY,world_start_day=(before['now']-cp['t0'])/window.DAY,
            new_target_neural_choices=cp['stats']['target_neural_choices']-start['stats']['target_neural_choices'],
            new_reviewed_people=sum(n>start['stats']['people'].get(a,0) for a,n in cp['stats']['people'].items()),
            new_model_people=sum(n>start['stats']['model_people'].get(a,0) for a,n in cp['stats']['model_people'].items()),
            new_model_calls=calls,replay_model_calls=calls,prefix_audit_model_calls=prefix_calls,segment_index=p['segment_index'],model_fallback=0,new_GPU_training_count=0,long500_validated=False)
        if any(not equal(v.get(k),value) for k,value in expected.items()):raise ValueError('midterm false derived metrics')
        if v.get('generation_memory_sha256')!=sha(path/'memory.json'):raise ValueError('midterm generation memory receipt')
        measured=load(path/'memory.json')
        exceeded=any(sum(x['rss_bytes'] for x in s.get('processes',{}).values())>2*1024**3 for s in measured['samples'])
        if v['completion_status']=='MEMORY_STOP' and not exceeded:raise ValueError('midterm false memory stop')
        if type(p.get('cut_reading')) is not bool:raise ValueError('midterm cut intent')
        if p['cut_reading'] and v['completion_status']=='CUT':
            witness=reading_inflight(cp,cp['t0']+config['days']*window.DAY)
            if witness is None or not equal(v.get('reading_cut'),witness):raise ValueError('midterm false reading cut')
        elif v.get('reading_cut') is not None:raise ValueError('midterm unsolicited reading cut')
        timing=list(v['phase_seconds'].values())
        if any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in timing) or sum(timing)>v['generation_seconds']+1e-6:raise ValueError('midterm invalid operation timing')
        if set(v['phase_wall_seconds'])-{'day3_to35','day35_to125','day125_onward'}:raise ValueError('midterm timing phases')
        if calls==0 and v['model_inference_seconds']!=0:raise ValueError('midterm false unused inference')
        prefix_calls+=calls
    return result

def _run(a):
    import torch
    torch.set_num_threads(2);config=configuration(a);root=Path(a.output)
    if root.exists():raise ValueError('preserve midterm output')
    check_binding(config);t=time.perf_counter();base=origin(a.origin);start=base;prior_seconds=0;prefix_calls=0;segments=reserved=0
    load_seconds=time.perf_counter()-t;t=time.perf_counter()
    if a.resume:start,prior_seconds,prefix_calls,segments,reserved=verified(a.resume,config,base)
    prefix_seconds=time.perf_counter()-t
    if segments>=3 or reserved>=900:raise ValueError('midterm total budget/segments exhausted')
    t=time.perf_counter();backend=frozen.scorer(config);m=window.Machine(start,backend);load_seconds+=time.perf_counter()-t
    end=m.t0+a.days*window.DAY
    if m.world.state['now']>=end and m.cursor is None:raise ValueError('midterm already complete')
    root.mkdir(parents=True);dump(root/'initial.json',base);dump(root/'start.json',start)
    protocol=dict(config=config,resume=a.resume,wall_budget_seconds=a.budget,effective_budget_seconds=min(a.budget,900-reserved),
        segment_index=segments,cut_decisions=a.cut_decisions,cut_reading=a.cut_reading,
        parent_verification_sha256=sha(Path(a.resume)/'verification.json') if a.resume else None,player_input=False)
    dump(root/'protocol.json',protocol)
    for file in config['sources']:
        p=Path(file);rel=p.relative_to(Path.cwd()) if p.is_absolute() else p;dst=root/'source_snapshot'/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(p.read_bytes())
    sampler=metrics.Sampler();sampler.start();before=Counter(start['stats']['sources']);phase=Counter();wall_phase=Counter();decisions=0;status='COMPLETE';cut=None;started=time.perf_counter();last_progress=started
    try:
        with gzip.open(root/'trace.jsonl.gz','wt',encoding='utf-8') as f:
            while m.world.state['now']<end or m.cursor is not None:
                begin=time.perf_counter();days=(m.world.state['now']-m.t0)/window.DAY
                label='day3_to35' if days<35 else 'day35_to125' if days<125 else 'day125_onward'
                if begin-started>=min(a.budget,900-reserved):status='BUDGET_STOP';break
                if a.cut_decisions is not None and decisions>=a.cut_decisions:status='CUT';break
                if any(sum(p['rss_bytes'] for p in s['processes'].values())>2*1024**3 for s in sampler.samples[-1:]):status='MEMORY_STOP';break
                t=time.perf_counter();row=m.next(end);elapsed=time.perf_counter()-t
                if row is None:break
                phase[row['phase'] if row['op']=='decision' else row['op']]+=elapsed;decisions+=int(row['op']=='decision')
                f.write(json.dumps(row,separators=(',',':'))+'\n');wall_phase[label]+=time.perf_counter()-begin
                if a.cut_reading:
                    # Read only current jobs; no invented time boundary or action.
                    now=m.world.state['now'];jobs=m.world.state['continuation']['jobs'].values()
                    if now<end and any(j['started']<now<j['due'] and j['price']>0 for j in jobs):cut=reading_inflight(m.checkpoint(),end);status='CUT';break
                if time.perf_counter()-last_progress>=10:
                    dump(root/'progress.json',dict(world_day=(m.world.state['now']-m.t0)/window.DAY,new_decisions=decisions,generation_seconds=time.perf_counter()-started));last_progress=time.perf_counter()
    finally:memory=sampler.stop();dump(root/'memory.json',memory)
    generation=time.perf_counter()-started
    if cut:
        protocol['cut_decisions']=decisions;dump(root/'protocol.json',protocol)
    dump(root/'execution.json',dict(generation_seconds=generation,phase_wall_seconds=dict(wall_phase),scope='observed local clock, not reconstructed historical time'))
    t=time.perf_counter();cp=dict(schema=frozen.SCHEMA,config=config,machine=m.checkpoint());dump(root/'checkpoint.json',cp);save_seconds=time.perf_counter()-t
    t=time.perf_counter();expected,audit_calls=frozen.replay(start,root/'trace.jsonl.gz',config)
    if not equal(expected,cp['machine']):raise ValueError('midterm reference World/K/choice/plan/cursor mismatch')
    replay_seconds=time.perf_counter()-t;check_binding(config);s=m.world.state;new=Counter(m.stats['sources']);new.subtract(before);calls=backend.calls if backend else 0
    if calls!=new['UNIFIED_NEURAL_POLICY_V3']:raise ValueError('midterm model coverage')
    result=dict(integrity_status='PASS',completion_status=status,config=config,world_elapsed_days=(s['now']-m.t0)/window.DAY,
        world_start_day=(json.loads(start['world'])['now']-m.t0)/window.DAY,
        new_reviewed_people=sum(n>start['stats']['people'].get(a,0) for a,n in m.stats['people'].items()),
        new_model_people=sum(n>start['stats']['model_people'].get(a,0) for a,n in m.stats['model_people'].items()),
        stats=m.stats,new_choices=dict(new),new_model_calls=calls,new_target_neural_choices=m.stats['target_neural_choices']-start['stats']['target_neural_choices'],
        generation_seconds=generation,cumulative_generation_seconds=prior_seconds+generation,cold_World_model_seconds=load_seconds,
        prefix_audit_seconds=prefix_seconds,prefix_audit_model_calls=prefix_calls,replay_seconds=replay_seconds,replay_model_calls=audit_calls,
        checkpoint_save_seconds=save_seconds,phase_seconds=dict(phase),phase_wall_seconds=dict(wall_phase),model_inference_seconds=backend.seconds if backend else 0,
        reserved_generation_budget_seconds=reserved+a.budget,segment_index=segments,reading_cut=cut,
        checkpoint_sha256=sha(root/'checkpoint.json'),trace_sha256=sha(root/'trace.jsonl.gz'),measurement_sha256=sha(root/'execution.json'),
        generation_memory_sha256=sha(root/'memory.json'),
        full_World_K_plans_cursor_counts_equal=True,model_fallback=0,new_GPU_training_count=0,long500_validated=False)
    dump(root/'verification.json',result)
    print(json.dumps({k:result[k] for k in ('integrity_status','completion_status','world_elapsed_days','new_choices','new_target_neural_choices','generation_seconds','replay_seconds')}),flush=True)
    return result

def run(a):
    sampler=metrics.Sampler();sampler.start()
    try:result=_run(a)
    finally:memory=sampler.stop()
    root=Path(a.output);dump(root/'os-memory.json',memory);result['os_memory_sha256']=sha(root/'os-memory.json');dump(root/'verification.json',result);return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--origin',choices=ORIGINS,required=True)
    p.add_argument('--days',type=int,default=150);p.add_argument('--budget',type=float,default=300);p.add_argument('--resume');p.add_argument('--cut-reading',action='store_true');p.add_argument('--cut-decisions',type=int)
    run(p.parse_args())
