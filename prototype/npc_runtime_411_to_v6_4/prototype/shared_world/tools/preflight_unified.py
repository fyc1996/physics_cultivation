"""Bounded real shared-world windows, exact cursor recovery and full audit."""
import argparse,copy,gzip,json,time,math
from collections import Counter
from pathlib import Path
from prototype.shared_world import unified_window as window,metrics
from prototype.shared_world.foundation_practice import World as Reference
from prototype.npc_policy.unified_backend_v3 import Scorer
from prototype.npc_policy.g1_information_dataset import sha,dump

MODEL=Path('prototype/npc_policy/checkpoints/unified-budget-v1/64x32-seed411.manifest.json')
SCHEMA='unified-preflight-checkpoint/0.1'
MANIFEST_SHA='c515b227d8a72dba435ad851f819974e0682e08677dae21290d16523f14f1b56'
WEIGHT_SHA='c9d199c59099f894bc8d10ff5cff41fda62914a2124559f2f40f2f6794f0f17f'
load=lambda p:json.loads(Path(p).read_text(encoding='utf-8'))
equal=lambda a,b:window.policy.digest(a)==window.policy.digest(b)

def frozen_model():
    if sha(MODEL)!=MANIFEST_SHA:raise ValueError('preflight frozen411 manifest')
    m=load(MODEL)
    if m['checkpoint_sha256']!=WEIGHT_SHA or sha(MODEL.parent/m['checkpoint'])!=WEIGHT_SHA:raise ValueError('preflight frozen411 weights')
    return m

def sources():
    return {**window.frozen.sources(),**{p:sha(p) for p in (__file__,'prototype/shared_world/unified_window.py',
        'prototype/shared_world/practice_throughput.py','prototype/shared_world/metrics.py')}}

def configuration(a):
    if (type(a.count) is not int or a.count not in (4,16,32,500) or type(a.seed) is not int or a.seed<0 or
        a.mode not in ('neural','rule') or type(a.days) is not int or not 1<=a.days<=3 or
        type(a.budget) not in (int,float) or not 0<=a.budget<=300 or
        (a.cut_decisions is not None and (type(a.cut_decisions) is not int or a.cut_decisions<=0))):raise ValueError('preflight configuration')
    m=frozen_model() if a.mode=='neural' else None
    return dict(count=a.count,seed=a.seed,mode=a.mode,days=a.days,sources=sources(),
        model_manifest_sha256=sha(MODEL) if m else None,model_checkpoint_sha256=m['checkpoint_sha256'] if m else None,
        contract='finite original unified fixture; controller reeval at day1; no player; fixed endpoint')

def check_binding(config):
    if sources()!=config['sources']:raise ValueError('preflight changed code sources')
    if config['mode']=='neural':
        frozen_model()
        if config['model_manifest_sha256']!=MANIFEST_SHA or config['model_checkpoint_sha256']!=WEIGHT_SHA:raise ValueError('preflight changed model')

def scorer(config):return Scorer(MODEL) if config['mode']=='neural' else None

def replay(start,trace,config):
    backend=scorer(config);m=window.Machine(start,backend,Reference);end=m.t0+config['days']*window.DAY
    with gzip.open(trace,'rt',encoding='utf-8') as f:
        for line in f:
            expected=m.next(end)
            if expected is None or window.policy.digest(expected)!=window.policy.digest(json.loads(line)):raise ValueError('preflight trace schedule/K/model/receipt/plan')
    return m.checkpoint(),backend.calls if backend else 0

def verified(folder,config,base,visited=None):
    folder=Path(folder);visited=set() if visited is None else set(visited);key=str(folder.resolve())
    if key in visited or len(visited)>=3:raise ValueError('preflight invalid lineage/segment limit')
    visited.add(key);v=load(folder/'verification.json');cp=load(folder/'checkpoint.json');p=load(folder/'protocol.json')
    if (v['integrity_status']!='PASS' or cp.get('schema')!=SCHEMA or not equal(cp['config'],config) or not equal(p['config'],config) or
        v['checkpoint_sha256']!=sha(folder/'checkpoint.json') or v['trace_sha256']!=sha(folder/'trace.jsonl.gz')):raise ValueError('preflight resume binding')
    if p['resume']:
        if p['parent_verification_sha256']!=sha(Path(p['resume'])/'verification.json'):raise ValueError('preflight changed parent receipt')
        previous,seconds,calls,segments,reserved=verified(p['resume'],config,base,visited)
    else:previous,seconds,calls,segments,reserved=base,0,0,0,0
    if not equal(previous,load(folder/'start.json')) or not equal(load(folder/'initial.json'),base):raise ValueError('preflight initial/parent state')
    for file,h in config['sources'].items():
        source=Path(file);rel=source.relative_to(Path.cwd()) if source.is_absolute() else source
        if sha(folder/'source_snapshot'/rel)!=h:raise ValueError('preflight altered source snapshot')
    expected,n=replay(previous,folder/'trace.jsonl.gz',config)
    if not equal(cp['machine'],expected):raise ValueError('preflight verified prefix mismatch')
    measured=load(folder/'execution.json')
    if v['measurement_sha256']!=sha(folder/'execution.json') or v['os_memory_sha256']!=sha(folder/'os-memory.json'):raise ValueError('preflight measurement receipt')
    g=v['generation_seconds'];budget=p['wall_budget_seconds'];cut=p['cut_decisions']
    if (type(g) not in (float,int) or not math.isfinite(g) or g<0 or type(budget) not in (float,int) or not 0<=budget<=300 or
        type(p['segment_index']) is not int or p['segment_index']!=segments or p['effective_budget_seconds']!=min(budget,900-reserved) or
        not equal(g,measured['generation_seconds']) or not equal(v['phase_wall_seconds'],measured['phase_wall_seconds']) or
        abs(v['cumulative_generation_seconds']-(seconds+g))>1e-6):raise ValueError('preflight invalid measured budget')
    timing=[v[k] for k in ('cumulative_generation_seconds','cold_World_model_seconds','prefix_audit_seconds','replay_seconds','checkpoint_save_seconds','model_inference_seconds')]+list(v['phase_wall_seconds'].values())
    if any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in timing) or sum(v['phase_wall_seconds'].values())>g+1e-6:raise ValueError('preflight invalid timing fields')
    delta=Counter(expected['stats']['sources']);delta.subtract(Counter(previous['stats']['sources']))
    if not equal(v['new_choices'],dict(delta)) or not equal(v['stats'],expected['stats']) or type(v['new_model_calls']) is not int or v['new_model_calls']!=n:raise ValueError('preflight invalid measured counts')
    done=json.loads(expected['world'])['now']==base['t0']+config['days']*window.DAY and expected['cursor'] is None
    status=v['completion_status']
    if (status=='COMPLETE' and not done or status!='COMPLETE' and done or status not in ('COMPLETE','CUT','BUDGET_STOP','MEMORY_STOP') or
        status=='CUT' and (type(cut) is not int or sum(delta.values())!=cut) or
        status=='BUDGET_STOP' and g+1e-6<p['effective_budget_seconds']):raise ValueError('preflight false completion/cut/budget')
    return expected,seconds+g,calls+n,segments+1,reserved+budget

def _run(a):
    import torch
    torch.set_num_threads(2);config=configuration(a);root=Path(a.output)
    if root.exists():raise ValueError('preserve preflight output')
    check_binding(config);cold=time.perf_counter();base=window.initial(a.count,a.seed,a.mode);start=base;prior_seconds=0;prefix_calls=0;segments=0;reserved=0
    load_seconds=time.perf_counter()-cold;prefix_started=time.perf_counter()
    if a.resume:start,prior_seconds,prefix_calls,segments,reserved=verified(a.resume,config,base)
    prefix_seconds=time.perf_counter()-prefix_started
    if reserved>=900 or segments>=3:raise ValueError('preflight total generation/segment budget exhausted')
    t=time.perf_counter();backend=scorer(config);m=window.Machine(start,backend);load_seconds+=time.perf_counter()-t
    end=m.t0+a.days*window.DAY
    if m.world.state['now']>=end and m.cursor is None:raise ValueError('preflight already complete')
    root.mkdir(parents=True);dump(root/'initial.json',base);dump(root/'start.json',start)
    dump(root/'protocol.json',dict(config=config,resume=a.resume,wall_budget_seconds=a.budget,cut_decisions=a.cut_decisions,
        segment_index=segments,effective_budget_seconds=min(a.budget,900-reserved),
        parent_verification_sha256=sha(Path(a.resume)/'verification.json') if a.resume else None,player_input=False))
    for file in config['sources']:
        p=Path(file);rel=p.relative_to(Path.cwd()) if p.is_absolute() else p;dest=root/'source_snapshot'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes())
    sampler=metrics.Sampler();sampler.start();before=Counter(start['stats']['sources']);phase=Counter();wall_phase=Counter();decision_times=[];decisions=0;status='COMPLETE';started=time.perf_counter()
    try:
        with gzip.open(root/'trace.jsonl.gz','wt',encoding='utf-8') as f:
            while m.world.state['now']<end or m.cursor is not None:
                loop_start=time.perf_counter();at=m.world.state['now'];wall_label='cold' if at==m.t0 else 'reassessment' if at==m.t0+window.DAY else 'steady'
                if time.perf_counter()-started>=min(a.budget,900-reserved):status='BUDGET_STOP';break
                if a.cut_decisions is not None and decisions>=a.cut_decisions:status='CUT';break
                if any(sum(p['rss_bytes'] for p in sample['processes'].values())>2*1024**3 for sample in sampler.samples[-1:]):status='MEMORY_STOP';break
                t=time.perf_counter();row=m.next(end);elapsed=time.perf_counter()-t
                if row is None:break
                if row['op']=='decision':phase[row['phase']]+=elapsed;decision_times.append(elapsed);decisions+=1
                else:phase[row['op']]+=elapsed
                f.write(json.dumps(row,separators=(',',':'))+'\n')
                wall_phase[wall_label]+=time.perf_counter()-loop_start
    finally:memory=sampler.stop();dump(root/'memory.json',memory)
    generation=time.perf_counter()-started
    dump(root/'execution.json',dict(generation_seconds=generation,phase_wall_seconds=dict(wall_phase),
        scope='observed local monotonic timing; original receipts retained; not reconstructed historical clock'))
    t=time.perf_counter();cp=dict(schema=SCHEMA,config=config,machine=m.checkpoint())
    dump(root/'checkpoint.json',cp);save_seconds=time.perf_counter()-t
    replay_started=time.perf_counter();expected,audit_calls=replay(start,root/'trace.jsonl.gz',config)
    if not equal(cp['machine'],expected):raise ValueError('preflight whole World/controller replay mismatch')
    replay_seconds=time.perf_counter()-replay_started;check_binding(config)
    s=m.world.state;new=Counter(m.stats['sources']);new.subtract(before);calls=backend.calls if backend else 0
    if calls!=new['UNIFIED_NEURAL_POLICY_V3']:raise ValueError('preflight neural coverage')
    result=dict(integrity_status='PASS',completion_status=status,config=config,world_elapsed_days=(s['now']-m.t0)/window.DAY,
        state_people=len(s['actors']),known_people=sum(p['K'] is not None for p in s['actors'].values()),
        actual_model_people=len(m.stats['model_people']),
        stats=m.stats,new_choices=dict(new),new_model_calls=calls,new_target_neural_choices=m.stats['target_neural_choices']-start['stats']['target_neural_choices'],
        generation_seconds=generation,cumulative_generation_seconds=prior_seconds+generation,cold_World_model_seconds=load_seconds,
        reserved_generation_budget_seconds=reserved+a.budget,segment_index=segments,phase_wall_seconds=dict(wall_phase),
        prefix_audit_seconds=prefix_seconds,prefix_audit_model_calls=prefix_calls,replay_seconds=replay_seconds,replay_model_calls=audit_calls,
        checkpoint_save_seconds=save_seconds,phase_seconds=dict(phase),max_decision_seconds=max(decision_times,default=0),
        model_inference_seconds=backend.seconds if backend else 0,checkpoint_sha256=sha(root/'checkpoint.json'),trace_sha256=sha(root/'trace.jsonl.gz'),
        measurement_sha256=sha(root/'execution.json'),
        full_World_K_plans_cursor_counts_equal=True,model_fallback=0,new_GPU_training_count=0,long500_validated=False)
    dump(root/'verification.json',result);print(json.dumps({k:result[k] for k in ('integrity_status','completion_status','state_people','world_elapsed_days','new_choices','generation_seconds','replay_seconds')}),flush=True)
    return result

def run(a):
    sampler=metrics.Sampler();sampler.start();result=None
    try:result=_run(a)
    finally:memory=sampler.stop()
    root=Path(a.output);dump(root/'os-memory.json',memory)
    result['os_memory_sha256']=sha(root/'os-memory.json')
    dump(root/'verification.json',result);return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--count',type=int,choices=(16,32,500),required=True)
    p.add_argument('--seed',type=int,required=True);p.add_argument('--mode',choices=('rule','neural'),default='neural');p.add_argument('--days',type=int,default=3)
    p.add_argument('--budget',type=float,default=300);p.add_argument('--cut-decisions',type=int);p.add_argument('--resume');run(p.parse_args())
