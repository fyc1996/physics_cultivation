"""New148 model actual worlds, controlled pending generation and independent OS reference."""
import argparse,copy,gzip,io,json,math,os,subprocess,sys,time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from prototype.shared_world import audit_prefix_cache as old,metrics
from prototype.shared_world.message_throughput import World as Reference
from prototype.shared_world.personal_projection import World
from prototype.shared_world.access_runtime import Machine,initial
from prototype.npc_policy import unified_dataset_v4 as course
from prototype.npc_policy.unified_backend_v4 import Scorer,check_training_sources

ORIGINS=('16-neural','16-rule','32-neural','32-rule','500-neural','500-rule')
FILES=('start.json','protocol.json','checkpoint.json','trace.jsonl.gz','pending.json','memory.json','os-memory.json')
dump,load,sha,equal=old.dump,old.load,old.sha,old.equal
digest=old.AuditCache.digest

DATA=Path('prototype/npc_policy/datasets/unified-access-v1')
TRAINING=Path('prototype/npc_policy/checkpoints/unified-access-v1')
MODEL=TRAINING/'64x32-seed511.manifest.json'

def training_registration():
    r=load(TRAINING/'access-registration.json')
    if (r.get('schema')!='access-GPU-registration/0.1' or r.get('status')!='PASS' or r.get('formal_GPU_training_count')!=3 or r.get('selected_offline_gate_pass') is not True or
        Path(r['selected_manifest']).resolve()!=MODEL.resolve() or r['selected_manifest_sha256']!=sha(MODEL) or r['dataset_manifest_sha256']!=sha(DATA/'manifest.json') or r['sources']!=course.bindings()):raise ValueError('access trained model registration/gate')
    check_training_sources(r.get('training_sources'))
    m=load(MODEL);selected=r['experiments'][0]
    if selected['id']!='64x32-seed511' or selected['manifest_sha256']!=sha(MODEL) or selected['checkpoint_sha256']!=sha(MODEL.parent/m['checkpoint']):raise ValueError('access selected511 binding')
    return r

def scorer(cfg):return Scorer(MODEL) if cfg['mode']=='neural' else None

def paths():
    return [dict(id=n,origin=n,end_day=3 if n.startswith('500-') else 160) for n in ORIGINS]+[dict(id='500-cut-resumed',origin='500-neural',end_day=3,cut_decisions=250)]


def sources():
    reg=training_registration();manifest=load(MODEL)
    return {**course.bindings(),**{str(p):sha(p) for p in (Path(__file__),Path('prototype/shared_world/access_runtime.py'),Path('prototype/npc_policy/unified_backend_v4.py'),Path('prototype/npc_policy/unified_train_v4.py'),MODEL,MODEL.parent/manifest['checkpoint'],TRAINING/'access-registration.json',DATA/'manifest.json')}}

def check_sources(cfg):
    if cfg['sources']!=sources() or any(sha(p)!=h for p,h in cfg['sources'].items()):raise ValueError('access runtime sources/model changed')
    manifest=load(DATA/'manifest.json')
    for split in ('train','validation'):
        old.bound_bytes(DATA/f'{split}.npz',manifest['coverage'][split]['file_sha256']);old.bound_bytes(DATA/f'{split}.jsonl.gz',manifest['coverage'][split]['raw_sha256'])
    old.old.frozen.frozen_model()

def check_guards(guards):
    for file,h in guards.items():old.bound_bytes(file,h)

def origin(name):
    cfg=configuration(name);return initial(cfg['count'],cfg['seed'],cfg['mode']),cfg['sources']

def configuration(name):
    if name not in ORIGINS:raise ValueError('access registered world')
    count,mode=name.split('-');count=int(count)
    return dict(schema='access-policy-execution/0.1',origin=name,count=count,seed={16:66016,32:66032,500:66000}[count],mode=mode,end_day=3 if count==500 else 160,sources=sources())

def check_budget(budget):
    if type(budget) not in (int,float) or not math.isfinite(budget) or not 0<=budget<=300:raise ValueError('projection bounded budget')

def remaining_budget(results):return max(0,300-sum(r['generation_seconds'] for r in results))

def request(cfg,start,folder,budget,cut,parent):
    check_budget(budget)
    if cut is not None and (type(cut) is not int or not 0<cut<=250):raise ValueError('projection cut')
    return dict(config=cfg,start=start,start_digest=digest(start),output=str(folder),budget=budget,cut_decisions=cut,parent_key=parent)

def protocol(req):return {k:v for k,v in req.items() if k not in ('start','worker_receipt')}

def check_request(req):
    cfg=req['config'];check_sources(cfg);check_budget(req['budget'])
    if not equal(cfg,configuration(cfg['origin'])) or digest(req['start'])!=req['start_digest']:raise ValueError('projection fixed configuration/start')
    if req['start']['config']!={k:cfg[k] for k in ('count','seed','mode')}:raise ValueError('projection start mode')
    if req['cut_decisions'] is not None and (type(req['cut_decisions']) is not int or not 0<req['cut_decisions']<=250):raise ValueError('projection cut')

def snapshots(folder,cfg,write=False):
    guards={}
    for file,h in cfg['sources'].items():
        p=Path(file);rel=p.relative_to(Path.cwd()) if p.is_absolute() else p;dest=Path(folder)/'source_snapshot'/rel
        if write:dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(old.bound_bytes(p,h))
        old.bound_bytes(dest,h);guards[str(dest)]=h
    return guards

def generate(req):
    worker_started=time.time();setup=time.perf_counter();check_request(req);source_s=time.perf_counter()-setup
    folder=Path(req['output'])
    if folder.exists():raise ValueError('preserve projection segment')
    sampler=metrics.Sampler();sampler.start()
    try:
        import torch
        torch.set_num_threads(2);t=time.perf_counter();backend=scorer(req['config']);m=Machine(req['start'],backend,World);load_s=time.perf_counter()-t
        end=m.t0+req['config']['end_day']*86400
        if m.world.state['now']>=end and m.cursor is None:raise ValueError('projection already complete')
        folder.mkdir(parents=True);dump(folder/'start.json',req['start']);dump(folder/'protocol.json',protocol(req));snapshots(folder,req['config'],True)
        began=time.perf_counter();began_cpu=time.process_time();phase=Counter();cpu=Counter();n=0;status='COMPLETE';last=began
        with gzip.open(folder/'trace.jsonl.gz','wt',encoding='utf-8') as trace:
            while m.world.state['now']<end or m.cursor is not None:
                t=time.perf_counter();c=time.process_time()
                if t-began>=req['budget']:status='BUDGET_STOP';break
                if req['cut_decisions'] is not None and n>=req['cut_decisions']:status='CUT';break
                if any(sum(p['rss_bytes'] for p in s['processes'].values())>2*1024**3 for s in sampler.samples[-1:]):status='MEMORY_STOP';break
                row=m.next(end)
                if row is None:break
                trace.write(json.dumps(row,separators=(',',':'))+'\n');n+=int(row['op']=='decision');phase[row['op']]+=time.perf_counter()-t;cpu[row['op']]+=time.process_time()-c
                if time.perf_counter()-last>=10:dump(folder/'progress.json',dict(world_day=(m.world.state['now']-m.t0)/86400,new_decisions=n,generation_seconds=time.perf_counter()-began));last=time.perf_counter()
        elapsed=time.perf_counter()-began;elapsed_cpu=time.process_time()-began_cpu;t=time.perf_counter()
        dump(folder/'checkpoint.json',dict(schema='access-policy-checkpoint/0.1',config=req['config'],machine=m.checkpoint()));save_s=time.perf_counter()-t
        dump(folder/'pending.json',dict(status='PENDING',completion_status=status,generation_seconds=elapsed,generation_CPU_seconds=elapsed_cpu,
            model_inference_seconds=backend.seconds if backend else 0,phase_wall_seconds=dict(phase),phase_CPU_seconds=dict(cpu),
            source_validation_seconds=source_s,World_model_load_seconds=load_s,checkpoint_save_seconds=save_s,torch_threads=2))
    finally:memory=sampler.stop()
    dump(folder/'memory.json',memory);dump(folder/'os-memory.json',memory)
    return dict(status='PENDING',process_id=os.getpid(),worker_started_wall=worker_started,worker_ended_wall=time.time(),
        request_digest=digest(protocol(req)),pending=load(folder/'pending.json'),artifacts={str(folder/f):sha(folder/f) for f in FILES})

def finite(x):return type(x) in (int,float) and math.isfinite(x) and x>=0

def check_worker_receipt(req,raw):
    receipt=req.get('worker_receipt')
    if not isinstance(receipt,dict) or receipt.get('status')!='PENDING' or receipt.get('request_digest')!=digest(protocol(req)):raise ValueError('projection missing controlled worker IPC')
    expected={str(Path(req['output'])/f):old.fingerprint(raw[f]) for f in FILES}
    if receipt.get('artifacts')!=expected or not equal(receipt.get('pending'),json.loads(raw['pending.json'])):raise ValueError('projection disk differs from actual worker IPC')
    if type(receipt.get('process_id')) is not int or receipt['process_id']<=0:raise ValueError('projection worker identity')
    keys=('worker_started_wall','worker_ended_wall','host_started_wall','host_ended_wall','host_OS_seconds')
    if any(not finite(receipt.get(k)) for k in keys):raise ValueError('projection worker interval')
    if not receipt['host_started_wall']<=receipt['worker_started_wall']<=receipt['worker_ended_wall']<=receipt['host_ended_wall']:raise ValueError('projection worker scope')
    if not finite(receipt['pending']['generation_seconds']) or receipt['pending']['generation_seconds']>receipt['host_OS_seconds']+1e-6:raise ValueError('projection impossible generation wall')
    memory=json.loads(raw['memory.json']);last=receipt['worker_started_wall'];pid=str(receipt['process_id'])
    for sample in memory['samples']:
        at=sample.get('wall_time');seen=set(sample.get('processes',{}))|{str(p) for p in sample.get('unmeasured_pids',[])}
        if not finite(at) or not last<=at<=receipt['worker_ended_wall'] or seen!={pid}:raise ValueError('projection memory process/interval mismatch')
        last=at
    return receipt

def audit(req):
    check_request(req);folder=Path(req['output']);cfg=req['config'];raw={f:(folder/f).read_bytes() for f in FILES};fingerprints={str(folder/f):old.fingerprint(b) for f,b in raw.items()}
    snapshot_guards=snapshots(folder,cfg);worker_receipt=check_worker_receipt(req,raw)
    if not equal(json.loads(raw['start.json']),req['start']) or not equal(json.loads(raw['protocol.json']),protocol(req)):raise ValueError('projection protocol/start')
    pending=json.loads(raw['pending.json']);cp=json.loads(raw['checkpoint.json'])
    if pending['status']!='PENDING' or cp.get('schema')!='access-policy-checkpoint/0.1' or not equal(cp.get('config'),cfg):raise ValueError('projection pending/version')
    if raw['memory.json']!=raw['os-memory.json']:raise ValueError('projection worker memory receipt mismatch')
    memory=json.loads(raw['memory.json']);peak=old.measured_peak(memory)
    g=pending['generation_seconds'];gcpu=pending['generation_CPU_seconds']
    if not finite(g) or not finite(gcpu) or pending['torch_threads']!=2:raise ValueError('projection timing/threads')
    for key in ('phase_wall_seconds','phase_CPU_seconds'):
        if set(pending[key])-{'decision','advance','deliveries','reevaluation'} or any(not finite(x) for x in pending[key].values()):raise ValueError('projection phase')
    if sum(pending['phase_wall_seconds'].values())>g+1e-6 or sum(pending['phase_CPU_seconds'].values())>gcpu+1e-6:raise ValueError('projection phase timing')
    if any(not finite(pending[k]) for k in ('model_inference_seconds','source_validation_seconds','World_model_load_seconds','checkpoint_save_seconds')) or pending['model_inference_seconds']>g+1e-6:raise ValueError('projection timing')
    sampler=metrics.Sampler();sampler.start()
    try:
        import torch
        torch.set_num_threads(2);began=time.perf_counter();began_cpu=time.process_time();t=time.perf_counter()
        backend=scorer(cfg);m=Machine(req['start'],backend,Reference);load_s=time.perf_counter()-t;end=m.t0+cfg['end_day']*86400;phase=Counter();cpu=Counter()
        with gzip.open(io.BytesIO(raw['trace.jsonl.gz']),'rt',encoding='utf-8') as trace:
            for line in trace:
                t=time.perf_counter();c=time.process_time();row=m.next(end)
                if row is None or not equal(row,json.loads(line)):raise ValueError('projection independent scheduling/K/choice/receipt mismatch')
                phase[row['op']]+=time.perf_counter()-t;cpu[row['op']]+=time.process_time()-c
        if not equal(cp.get('machine'),m.checkpoint()):raise ValueError('projection independent final state mismatch')
        wall=time.perf_counter()-began;cpu_s=time.process_time()-began_cpu
    finally:audit_memory=sampler.stop()
    counts=Counter(m.stats['sources']);counts.subtract(Counter(req['start']['stats']['sources']))
    if any(n<0 for n in counts.values()):raise ValueError('projection decreasing choice counters')
    counts=+counts;calls=backend.calls if backend else 0
    if calls!=counts.get('UNIFIED_NEURAL_POLICY_V4',0) or calls==0 and pending['model_inference_seconds']!=0:raise ValueError('projection actual model calls')
    complete=m.world.state['now']==end and m.cursor is None;status=pending['completion_status']
    over=any(sum(p['rss_bytes'] for p in s['processes'].values())>2*1024**3 for s in memory['samples'])
    if (status not in ('COMPLETE','CUT','BUDGET_STOP','MEMORY_STOP') or (status=='COMPLETE')!=complete or
        status=='CUT' and (req['cut_decisions'] is None or sum(counts.values())!=req['cut_decisions'] or m.cursor is None) or
        status=='BUDGET_STOP' and g+1e-6<req['budget'] or status=='MEMORY_STOP' and not over):raise ValueError('projection false stopping reason')
    check_sources(cfg);check_guards(fingerprints);check_guards(snapshot_guards)
    return dict(status='MATCHED_REQUEST_PREFIX',request_digest=digest(protocol(req)),artifacts={**fingerprints,**snapshot_guards},
        config=cfg,start_digest=req['start_digest'],parent_key=req['parent_key'],new_choices=dict(counts),new_model_calls=calls,
        worker_receipt_digest=digest(worker_receipt),worker_process_id=worker_receipt['process_id'],worker_OS_receipt=worker_receipt,
        new_target_neural_choices=m.stats['target_neural_choices']-req['start']['stats']['target_neural_choices'],
        start_day=(json.loads(req['start']['world'])['now']-m.t0)/86400,end_day=(m.world.state['now']-m.t0)/86400,
        **{k:v for k,v in pending.items() if k!='status'},audit_status='MATCHED_REQUEST_PREFIX',reference='frozen message_throughput.World',
        audit_seconds=wall,audit_CPU_seconds=cpu_s,audit_phase_wall_seconds=dict(phase),audit_phase_CPU_seconds=dict(cpu),
        audit_model_inference_seconds=backend.seconds if backend else 0,audit_model_calls=calls,audit_load_seconds=load_s,
        audit_memory=audit_memory,observed_worker_peak_RSS_bytes=peak,full_World_K_choice_receipt_plan_cursor_equal=True)

def admit(matched,req,guards):
    if matched.get('status')!='MATCHED_REQUEST_PREFIX' or matched.get('audit_status')!='MATCHED_REQUEST_PREFIX' or matched.get('request_digest')!=digest(protocol(req)):raise ValueError('projection no independent IPC match')
    check_request(req);check_guards(guards)
    if not equal(matched.get('config'),req['config']) or matched['start_digest']!=req['start_digest'] or matched['parent_key']!=req['parent_key']:raise ValueError('projection wrong matched prefix')
    if matched.get('worker_receipt_digest')!=digest(req.get('worker_receipt')):raise ValueError('projection wrong IPC evidence')
    expected={str(Path(req['output'])/f) for f in FILES}|set(snapshots(req['output'],req['config']))
    if set(matched['artifacts'])!=expected:raise ValueError('projection missing audited artifacts')
    check_guards(matched['artifacts']);path=str(Path(req['output'])/'checkpoint.json');cp=json.loads(old.bound_bytes(path,matched['artifacts'][path]))['machine']
    # The caller is the fixed host loop. Disk PASS is never read for admission.
    return cp,{**guards,**matched['artifacts']}

def definition():
    return dict(schema='access-policy-experiment/0.1',sources=sources(),rows=paths(),generation_budget_seconds=300,max_workers=2,
        selected_manifest_sha256=sha(MODEL),training_registration_sha256=sha(TRAINING/'access-registration.json'),benchmark_scope='new development worlds,500 three days only,not full long500')

def check_registration(root,pin=None):
    if pin is not None and (sha(Path(root)/'registration.json')!=pin or not equal(load(Path(root)/'protocol.json'),dict(registration_sha256=pin))):raise ValueError('projection run/registration bytes changed')
    pre=load(Path(root)/'registration.json')
    if not equal(pre,definition()):raise ValueError('projection registration changed')
    check_sources(dict(sources=pre['sources']));snapshots(root,dict(sources=pre['sources']));return pre

def register(root):
    root=Path(root)
    if root.exists():raise ValueError('preserve projection experiment')
    pre=definition();root.mkdir(parents=True);dump(root/'registration.json',pre);snapshots(root,dict(sources=pre['sources']),True)

def process(op,req,log):
    t=time.perf_counter();started=time.time()
    with Path(log).open('w',encoding='utf-8') as f:
        result=subprocess.run([sys.executable,'-X','utf8','-m','prototype.shared_world.tools.access_experiment',op],input=json.dumps(req),encoding='utf-8',stdout=subprocess.PIPE,stderr=f,check=True,timeout=900)
    elapsed=time.perf_counter()-t;receipt=json.loads(result.stdout)
    if op=='worker':receipt.update(host_started_wall=started,host_ended_wall=time.time(),host_OS_seconds=elapsed)
    return receipt,elapsed

def execute(root,row,pin):
    pre=check_registration(root,pin);cfg=configuration(row['origin']);start,guards=origin(row['origin']);segments=[];parent=None;witness=None
    for index in range(2 if row.get('cut_decisions') else 1):
        check_registration(root,pin);check_guards(guards);budget=remaining_budget([s['result'] for s in segments])
        if index and (witness is None or budget<=0):break
        folder=Path(root)/row['id']/f'segment-{index}';folder.parent.mkdir(parents=True,exist_ok=True)
        req=request(cfg,start,folder,budget,row.get('cut_decisions') if index==0 else None,parent)
        receipt,worker_s=process('worker',req,folder.parent/f'worker-{index}.log');req['worker_receipt']=receipt
        matched,audit_os=process('audit',req,folder.parent/f'audit-{index}.log')
        start,guards=admit(matched,req,guards);matched['status']='PASS';matched['worker_OS_seconds']=worker_s;matched['audit_OS_seconds']=audit_os
        dump(folder/'verification.json',matched);guards[str(folder/'verification.json')]=sha(folder/'verification.json');parent=digest(dict(config=cfg,artifacts=guards))
        segments.append(dict(path=str(folder),key=parent,result=matched,artifacts={**matched['artifacts'],str(folder/'verification.json'):guards[str(folder/'verification.json')]}))
        if matched['completion_status']=='CUT':
            if sum(matched['new_choices'].values())!=row['cut_decisions'] or start['cursor'] is None:raise ValueError('projection actual20 cut required')
            witness=dict(decisions=row['cut_decisions'],cursor=copy.deepcopy(start['cursor']),at=json.loads(start['world'])['now'])
        print(row['id'],index,json.dumps({k:matched[k] for k in ('completion_status','end_day','new_choices','generation_seconds','audit_seconds')}),flush=True)
        if matched['completion_status']!='CUT':break
    check_guards(guards);result=dict(**row,config=cfg,segments=segments,lineage_guards=guards,complete=segments[-1]['result']['completion_status']=='COMPLETE',final_path=segments[-1]['path'],cut_witness=witness,cut_resumed=len(segments)==2 and witness is not None)
    dump(Path(root)/row['id']/'result.json',result);return result

def verify_lineages(rows):
    for row in rows:check_guards(row['lineage_guards'])

def run(root):
    root=Path(root);pre=check_registration(root)
    if (root/'protocol.json').exists():raise ValueError('preserve access experiment')
    pin=sha(root/'registration.json');dump(root/'protocol.json',dict(registration_sha256=pin));sampler=metrics.Sampler();sampler.start();results=[];recovery=None
    try:
        for count in (16,32,500):
            if count==500 and not all(r['complete'] for r in results):break
            with ThreadPoolExecutor(max_workers=2) as pool:results.extend(pool.map(lambda r:execute(root,r,pin),[r for r in pre['rows'] if r['origin'].startswith(str(count)+'-')]))
            if count==500:
                byid={r['id']:r for r in results};full=byid['500-neural'];cut=byid['500-cut-resumed']
                recovery=cut['complete'] and cut['cut_resumed'] and cut['cut_witness']['decisions']==250 and equal(load(Path(full['final_path'])/'checkpoint.json'),load(Path(cut['final_path'])/'checkpoint.json'))
                if not recovery:raise ValueError('access500 in-round recovery mismatch')
        check_registration(root,pin);verify_lineages(results);perf={}
        for r in results:
            for s in r['segments']:check_guards(s['artifacts'])
            peaks=[s['result']['observed_worker_peak_RSS_bytes'] for s in r['segments']];g=sum(s['result']['generation_seconds'] for s in r['segments'])
            perf[r['id']]=dict(generation_seconds=g,budget_pass=r['complete'] and g<=300 and all(p is not None and p<=2*1024**3 for p in peaks))
        dump(root/'verification.json',dict(integrity_status='PASS',performance_status='PASS' if len(results)==len(pre['rows']) and all(p['budget_pass'] for p in perf.values()) else 'LIMITS_NOT_MET',
            all_registered_paths_complete=len(results)==len(pre['rows']) and all(r['complete'] for r in results),results=results,performance=perf,recovery_exact=recovery,
            actual_worker_OS_paths=sum(len(r['segments']) for r in results),actual_independent_audit_OS_paths=sum(len(r['segments']) for r in results),sources=sources(),registration_sha256=pin,
            training_registration_sha256=sha(TRAINING/'access-registration.json'),old_default_replaced=False,new_GPU_training_count=0,model_fallback=0,long500_validated=False))
    finally:memory=sampler.stop()
    dump(root/'machine-memory.json',memory)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('operation',choices=('register','run','worker','audit'));p.add_argument('--output');a=p.parse_args()
    if a.operation in ('worker','audit'):print(json.dumps(generate(json.load(sys.stdin)) if a.operation=='worker' else audit(json.load(sys.stdin))),flush=True)
    elif not a.output:p.error('--output required')
    elif a.operation=='register':register(a.output)
    else:run(a.output)
