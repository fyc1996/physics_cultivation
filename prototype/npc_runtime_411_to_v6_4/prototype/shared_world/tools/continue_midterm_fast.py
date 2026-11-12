"""Generate pending tails in OS workers; controller admits each tail once."""
import argparse,copy,gzip,json,math,subprocess,sys,time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from prototype.shared_world import audit_prefix_cache as gate,metrics
from prototype.shared_world.message_throughput import World
from prototype.shared_world.unified_window import Machine
from .validate_unified_preflight import child,memory_peak

def generate(request):
    setup=time.perf_counter();cfg=request['config'];gate.check_sources(cfg)
    if not gate.equal(cfg,gate.configuration(cfg['origin'],cfg['end_day'])):raise ValueError('pending worker fixed configuration')
    source_seconds=time.perf_counter()-setup;start=request['start'];root=Path(request['output']);budget=request['budget'];cut=request['cut_decisions']
    if (root.exists() or gate.AuditCache.digest(start)!=request['start_digest'] or type(budget) not in (int,float) or not 0<=budget<=300 or
        (cut is not None and (type(cut) is not int or cut<=0))):raise ValueError('pending worker request')
    if any(start['config'][k]!=cfg[k] for k in ('count','seed','mode')):raise ValueError('pending worker origin mode')
    sampler=metrics.Sampler();sampler.start()
    try:
        import torch
        torch.set_num_threads(2);load_started=time.perf_counter();backend=gate.old.frozen.scorer(cfg);m=Machine(start,backend,World);load_seconds=time.perf_counter()-load_started;end=m.t0+cfg['end_day']*86400
        if m.world.state['now']>=end and m.cursor is None:raise ValueError('pending worker already complete')
        root.mkdir(parents=True);gate.dump(root/'start.json',start)
        gate.dump(root/'protocol.json',{k:v for k,v in request.items() if k!='start'})
        for file,h in cfg['sources'].items():
            p=Path(file);rel=p.relative_to(Path.cwd()) if p.is_absolute() else p;dest=root/'source_snapshot'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes())
        began=time.perf_counter();phase=Counter();n=0;status='COMPLETE';last=began
        with gzip.open(root/'trace.jsonl.gz','wt',encoding='utf-8') as f:
            while m.world.state['now']<end or m.cursor is not None:
                t=time.perf_counter()
                if t-began>=budget:status='BUDGET_STOP';break
                if cut is not None and n>=cut:status='CUT';break
                if any(sum(p['rss_bytes'] for p in s['processes'].values())>2*1024**3 for s in sampler.samples[-1:]):status='MEMORY_STOP';break
                row=m.next(end)
                if row is None:break
                f.write(json.dumps(row,separators=(',',':'))+'\n');n+=int(row['op']=='decision');phase[row['op']]+=time.perf_counter()-t
                if time.perf_counter()-last>=10:
                    gate.dump(root/'progress.json',dict(world_day=(m.world.state['now']-m.t0)/86400,new_decisions=n,generation_seconds=time.perf_counter()-began));last=time.perf_counter()
        seconds=time.perf_counter()-began
        save_started=time.perf_counter();gate.dump(root/'checkpoint.json',dict(schema='message-throughput-checkpoint/0.1',config=cfg,machine=m.checkpoint()));save_seconds=time.perf_counter()-save_started
        gate.dump(root/'execution.json',dict(generation_seconds=seconds,phase_wall_seconds=dict(phase),scope='worker observed generation wall time including trace writing'))
        gate.dump(root/'pending.json',dict(integrity_status='PENDING',completion_status=status,generation_seconds=seconds,model_inference_seconds=backend.seconds if backend else 0,
            source_validation_seconds=source_seconds,World_model_load_seconds=load_seconds,checkpoint_save_seconds=save_seconds,
            note='Not an admitted checkpoint; controller independently audits from a pinned prefix.'))
    finally:memory=sampler.stop()
    gate.dump(root/'memory.json',memory);gate.dump(root/'os-memory.json',memory)
    return gate.load(root/'pending.json')

def definition():
    rows=[dict(id=o,origin=o,end_day=150 if o.startswith('500-') else 155) for o in gate.old.ORIGINS]
    rows.append(dict(id='16-cut-resumed',origin='16-neural',end_day=155,cut_decisions=20))
    return dict(schema='message-throughput-experiment/0.1',rows=rows,root_sha256=gate.ROOT_SHA,sources=gate.sources(),budgets=[300,300,300],max_workers=2,
        model_manifest_sha256=gate.old.frozen.MANIFEST_SHA,model_checkpoint_sha256=gate.old.frozen.WEIGHT_SHA,new_GPU_training_count=0,long500_validated=False)

def check(pre):
    if not gate.equal(pre,definition()):raise ValueError('fast continuation registration changed')
    gate.check_sources(dict(sources=pre['sources']))

def check_archive(root,pre):
    for file,h in pre['sources'].items():
        p=Path(file);rel=p.relative_to(Path.cwd()) if p.is_absolute() else p
        gate.bound_bytes(Path(root)/'source_snapshot'/rel,h)

def remaining_cut(row,done,seen):
    if not row.get('cut_decisions') or seen:return None
    left=row['cut_decisions']-done
    if left<=0:raise ValueError('missed fast cut witness')
    return left

def register(root):
    root=Path(root)
    if root.exists():raise ValueError('preserve fast continuation')
    pre=definition();check(pre);root.mkdir(parents=True);gate.dump(root/'registration.json',pre)
    for file in pre['sources']:
        p=Path(file);rel=p.relative_to(Path.cwd()) if p.is_absolute() else p;dest=root/'source_snapshot'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes())
    print('registered same-weight immutable129->150 tails and admitted-prefix cache',flush=True)

def execute(root,row):
    pre=gate.load(root/'registration.json');check(pre);cache=gate.AuditCache(gate.configuration(row['origin'],row['end_day']));key=None;segments=[];new_counts=Counter();cut_witness=None;cut_key=None;cut_resumed=False
    for index,budget in enumerate(pre['budgets']):
        check(pre);check_archive(root,pre)
        if gate.load(root/'protocol.json')['registration_sha256']!=gate.sha(root/'registration.json'):raise ValueError('changed fast registration file')
        start=cache.load(key);folder=child(root,row['id'],f'segment-{index}');folder.parent.mkdir(parents=True,exist_ok=True)
        request=dict(config=cache.config,start=start,start_digest=cache.digest(start),parent_key=key,output=str(folder),budget=budget,cut_decisions=remaining_cut(row,sum(new_counts.values()),cut_witness is not None))
        t=time.perf_counter()
        with (folder.parent/f'segment-{index}.log').open('w',encoding='utf-8') as f:
            subprocess.run([sys.executable,'-X','utf8','-m','prototype.shared_world.tools.continue_midterm_fast','worker'],input=json.dumps(request),encoding='utf-8',stdout=f,stderr=subprocess.STDOUT,check=True,timeout=600)
        worker_seconds=time.perf_counter()-t;parent=key;key=cache.audit(folder,parent,request);v=gate.load(folder/'verification.json');new_counts.update(v['new_choices'])
        if cut_key is not None and parent==cut_key:cut_resumed=True
        if row.get('cut_decisions') and v['completion_status']=='CUT':
            cp=cache.load(key);cursor=cp['cursor']
            if sum(new_counts.values())!=row['cut_decisions'] or cursor is None:raise ValueError('fast missing actual decision cut')
            cut_witness=dict(decisions=sum(new_counts.values()),at=gate.json.loads(cp['world'])['now'],cursor=copy.deepcopy(cursor));cut_key=key
        segments.append(dict(path=str(folder),key=key,parent_key=parent,result=v,worker_OS_seconds=worker_seconds,artifacts=copy.deepcopy(cache._entries[key]['artifacts'])))
        print(row['id'],index,json.dumps({k:v[k] for k in ('completion_status','end_day','new_choices','generation_seconds','audit_seconds')}),flush=True)
        if v['completion_status'] in ('COMPLETE','MEMORY_STOP'):break
    cache.load(key) # Recheck the final admitted artifact set too.
    result=dict(**row,config=cache.config,segments=segments,complete=segments[-1]['result']['completion_status']=='COMPLETE',final_path=segments[-1]['path'],
        cache_hits=cache.cache_hits,cache_lookups=cache.cache_lookups,cache_check_seconds=cache.cache_check_seconds,
        reused_prefix_worker_segments=sum(s['parent_key'] is not None for s in segments),cut_witness=cut_witness,cut_resumed=cut_resumed,
        independent_audits=cache.audit_count,audit_model_calls=cache.audit_model_calls,new_choices=dict(new_counts))
    gate.dump(root/row['id']/'result.json',result);return result

def compare_recovery(results):
    byid={r['id']:r for r in results};full=byid.get('16-neural');tail=byid.get('16-cut-resumed')
    if not full or not tail or not full['complete'] or not tail['complete'] or not tail['cut_witness'] or not tail['cut_resumed']:return None
    result=gate.equal(gate.load(Path(full['final_path'])/'checkpoint.json'),gate.load(Path(tail['final_path'])/'checkpoint.json'))
    if result is False:raise ValueError('fast in-round recovery mismatch')
    return result

def _run(root):
    root=Path(root);pre=gate.load(root/'registration.json');check(pre);check_archive(root,pre)
    if (root/'protocol.json').exists():raise ValueError('preserve fast execution')
    gate.dump(root/'protocol.json',dict(registration_sha256=gate.sha(root/'registration.json'),sources=gate.sources()))
    results=[];recovery=None
    for n in (16,32,500):
        if n==500 and (any(not r['complete'] for r in results) or recovery is not True):break
        rows=[r for r in pre['rows'] if r['origin'].startswith(str(n)+'-')]
        with ThreadPoolExecutor(max_workers=2) as pool:results.extend(pool.map(lambda row:execute(root,row),rows))
        recovery=compare_recovery(results)
    check(pre);check_archive(root,pre)
    perf={}
    for row in results:
        peaks=[s['result']['observed_worker_peak_RSS_bytes'] for s in row['segments']];total=sum(s['result']['generation_seconds'] for s in row['segments'])
        for seg in row['segments']:
            if any(gate.sha(Path(seg['path'])/f)!=h for f,h in seg['artifacts'].items()):raise ValueError('fast final artifacts changed')
        perf[row['id']]=dict(generation_seconds=total,observed_worker_peak_RSS_bytes=max(peaks) if all(p is not None for p in peaks) else None,
            budget_pass=row['complete'] and total<=900 and all(p is not None and p<=2*1024**3 for p in peaks))
    gate.dump(root/'verification.json',dict(integrity_status='PASS',all_registered_paths_complete=len(results)==len(pre['rows']) and all(r['complete'] for r in results),
        performance_status='PASS' if len(results)==len(pre['rows']) and all(p['budget_pass'] for p in perf.values()) else 'LIMITS_NOT_MET',
        actual_worker_OS_paths=sum(len(r['segments']) for r in results),recovery_exact=recovery,results=results,performance=perf,
        registration_sha256=gate.sha(root/'registration.json'),sources=gate.sources(),new_GPU_training_count=0,old_default_replaced=False,long500_validated=False))

def run(root):
    sampler=metrics.Sampler();sampler.start()
    try:_run(root)
    finally:memory=sampler.stop()
    gate.dump(Path(root)/'machine-memory.json',memory)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('operation',choices=('register','run','worker'));p.add_argument('--output');a=p.parse_args()
    if a.operation=='worker':generate(json.load(sys.stdin))
    elif not a.output:p.error('--output required')
    elif a.operation=='register':register(a.output)
    else:run(a.output)
