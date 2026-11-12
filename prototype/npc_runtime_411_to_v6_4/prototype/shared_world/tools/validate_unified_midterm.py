"""Fixed midterm registration; bounded day3 tails and real paid-reading cut."""
import argparse,subprocess,sys,time,json
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import midterm_unified as runner
from .validate_unified_preflight import child,memory_peak

def bindings():return {**runner.sources(),__file__:runner.sha(__file__),
    'prototype/shared_world/tools/validate_unified_preflight.py':runner.sha('prototype/shared_world/tools/validate_unified_preflight.py')}

def definition():
    return dict(schema='unified-midterm-experiment/0.1',rows=[dict(id=o,origin=o) for o in runner.ORIGINS]+[dict(id='16-reading-resumed',origin='16-neural',cut_reading=True)],
        parent_seal=runner.PARENT_SEAL,sources=bindings(),end_day=150,small_budgets=[300,300,300],large_budgets=[60,300,300],
        max_workers=2,model_manifest_sha256=runner.frozen.MANIFEST_SHA,model_checkpoint_sha256=runner.frozen.WEIGHT_SHA,
        observed_RSS_limit_bytes=2*1024**3,new_GPU_training_count=0,new_blind_worlds=0,long500_validated=False)

def check(pre):
    if not runner.equal(pre,definition()):raise ValueError('midterm changed standard registration')
    if runner.sha(runner.PARENTS/'verification.json')!=runner.PARENT_SEAL:raise ValueError('midterm changed sealed parents')
    runner.frozen.frozen_model()

def expected_parents():
    if runner.sha(runner.PARENTS/'verification.json')!=runner.PARENT_SEAL:raise ValueError('midterm changed parent seal')
    proof=runner.load(runner.PARENTS/'verification.json')
    rows={row['id']:row for row in proof['results']}
    return {o:rows[o]['segments'][0]['artifacts']['checkpoint.json'] for o in runner.ORIGINS}

def check_parents(root):
    if not runner.equal(runner.load(Path(root)/'parents.json'),expected_parents()):raise ValueError('midterm incomplete/changed parent manifest')

def check_snapshots(root,pre):
    for file,h in pre['sources'].items():
        p=Path(file);rel=p.relative_to(Path.cwd()) if p.is_absolute() else p
        if runner.sha(Path(root)/'source_snapshot'/rel)!=h:raise ValueError('midterm changed registration snapshot')

def reading_attested(folder,v):
    if v['completion_status']!='CUT' or not v.get('reading_cut'):return False
    cp=runner.load(Path(folder)/'checkpoint.json')['machine'];actual=runner.reading_inflight(cp)
    return actual is not None and runner.equal(actual,v['reading_cut'])

def register(root):
    root=Path(root)
    if root.exists():raise ValueError('preserve midterm registration')
    pre=definition();check(pre)
    parents=expected_parents()
    root.mkdir(parents=True);runner.dump(root/'registration.json',pre);runner.dump(root/'parents.json',parents)
    for file in pre['sources']:
        p=Path(file);rel=p.relative_to(Path.cwd()) if p.is_absolute() else p;dest=root/'source_snapshot'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes())
    print('registered actual day3->150 paired worlds, paid-reading recovery and bounded500',flush=True)

def execute(root,row):
    pre=runner.load(root/'registration.json');check(pre);segments=[];previous=None;cut_seen=False
    budgets=pre['large_budgets'] if row['origin'].startswith('500-') else pre['small_budgets']
    for index,budget in enumerate(budgets):
        check(pre);check_parents(root);check_snapshots(root,pre);protocol=runner.load(root/'protocol.json')
        if protocol['registration_sha256']!=runner.sha(root/'registration.json') or protocol['parents_sha256']!=runner.sha(root/'parents.json'):raise ValueError('midterm changed registration files')
        parents=runner.load(root/'parents.json')
        if any(runner.sha(runner.PARENTS/o/'segment-0/checkpoint.json')!=h for o,h in parents.items()):raise ValueError('midterm changed registered parent')
        for prior in segments:
            if any(runner.sha(Path(prior['path'])/file)!=h for file,h in prior['artifacts'].items()):raise ValueError('midterm changed completed segment')
        folder=child(root,row['id'],f'segment-{index}');folder.parent.mkdir(parents=True,exist_ok=True)
        args=['--output',str(folder),'--origin',row['origin'],'--days','150','--budget',str(budget)]
        if previous:args+=['--resume',str(previous)]
        intended_reading=bool(row.get('cut_reading') and not cut_seen)
        if intended_reading:args+=['--cut-reading']
        started=time.perf_counter()
        with (folder.parent/f'segment-{index}.log').open('w',encoding='utf-8') as f:
            subprocess.run([sys.executable,'-X','utf8','-m','prototype.shared_world.tools.midterm_unified',*args],stdout=f,stderr=subprocess.STDOUT,check=True,timeout=5400)
        child_OS_seconds=time.perf_counter()-started
        v=runner.load(folder/'verification.json');check(pre)
        expected_config=runner.configuration(SimpleNamespace(origin=row['origin'],days=150,budget=budget,resume=str(previous) if previous else None,cut_reading=intended_reading,cut_decisions=None))
        if v['integrity_status']!='PASS' or not runner.equal(v['config'],expected_config):raise ValueError('midterm child binding')
        p=runner.load(folder/'protocol.json')
        expected_protocol=dict(config=expected_config,resume=str(previous) if previous else None,wall_budget_seconds=float(budget),
            effective_budget_seconds=float(budget),segment_index=index,cut_reading=intended_reading,
            parent_verification_sha256=segments[-1]['artifacts']['verification.json'] if previous else None,player_input=False)
        if any(not runner.equal(p.get(k),value) for k,value in expected_protocol.items()):raise ValueError('midterm child registered protocol')
        if not intended_reading and p.get('cut_decisions') is not None:raise ValueError('midterm unregistered decision cut')
        audit_started=time.perf_counter();audited=runner.verified(folder,expected_config,runner.origin(row['origin']));matrix_audit_seconds=time.perf_counter()-audit_started
        files=('checkpoint.json','verification.json','trace.jsonl.gz','initial.json','start.json','protocol.json','execution.json','memory.json','os-memory.json')
        segments.append(dict(path=str(folder),result=v,OS_seconds=child_OS_seconds,matrix_audit_seconds=matrix_audit_seconds,
            matrix_audit_model_calls=audited[2],artifacts={file:runner.sha(folder/file) for file in files}))
        if row.get('cut_reading') and reading_attested(folder,v):cut_seen=True
        print(row['id'],index,json.dumps({k:v[k] for k in ('completion_status','world_elapsed_days','new_choices','generation_seconds','replay_seconds')}),flush=True)
        previous=folder
        if v['completion_status'] in ('COMPLETE','MEMORY_STOP'):break
    result=dict(**row,segments=segments,final_path=str(previous),complete=segments[-1]['result']['completion_status']=='COMPLETE',paid_reading_cut_observed=cut_seen)
    runner.dump(root/row['id']/'result.json',result);return result

def _run(root):
    root=Path(root);pre=runner.load(root/'registration.json');check(pre)
    check_parents(root);check_snapshots(root,pre)
    if (root/'protocol.json').exists():raise ValueError('preserve midterm experiment')
    runner.dump(root/'protocol.json',dict(registration_sha256=runner.sha(root/'registration.json'),parents_sha256=runner.sha(root/'parents.json'),sources=bindings()))
    results=[];large_launched=False
    for count in (16,32,500):
        if count==500 and any(not r['complete'] for r in results if not r.get('cut_reading')):break
        rows=[row for row in pre['rows'] if row['origin'].startswith(str(count)+'-')]
        if count==500:large_launched=True
        with ThreadPoolExecutor(max_workers=2) as pool:results.extend(pool.map(lambda row:execute(root,row),rows))
    check(pre);check_parents(root);check_snapshots(root,pre)
    for row in results:
        for seg in row['segments']:
            if any(runner.sha(Path(seg['path'])/file)!=h for file,h in seg['artifacts'].items()):raise ValueError('midterm changed final artifacts')
    byid={r['id']:r for r in results};full=byid['16-neural'];resumed=byid['16-reading-resumed']
    recovery=runner.equal(runner.load(Path(full['final_path'])/'checkpoint.json'),runner.load(Path(resumed['final_path'])/'checkpoint.json')) if full['complete'] and resumed['complete'] and resumed['paid_reading_cut_observed'] else None
    if recovery is False:raise ValueError('midterm paid-reading recovery mismatch')
    performance={}
    for row in results:
        peak=0;measured=True;sums={}
        for seg in row['segments']:
            for k,v in seg['result']['phase_wall_seconds'].items():sums[k]=sums.get(k,0)+v
            p=memory_peak(runner.load(Path(seg['path'])/'os-memory.json'))
            if p is None:measured=False
            else:peak=max(peak,p)
        budget=sum(pre['large_budgets'] if row['origin'].startswith('500-') else pre['small_budgets'])
        last=row['segments'][-1]['result'];passed=row['complete'] and measured and peak<=pre['observed_RSS_limit_bytes'] and last['cumulative_generation_seconds']<=budget
        performance[row['id']]=dict(phase_wall_seconds=sums,observed_OS_peak_RSS_bytes=peak if measured else None,memory_measured=measured,budget_pass=passed)
    runner.dump(root/'verification.json',dict(integrity_status='PASS',all_registered_paths_complete=len(results)==len(pre['rows']) and all(r['complete'] for r in results),
        performance_status='PASS' if len(results)==len(pre['rows']) and all(x['budget_pass'] for x in performance.values()) else 'LIMITS_NOT_MET',
        large_launched=large_launched,actual_OS_paths=sum(len(r['segments']) for r in results),paid_reading_recovery_exact=recovery,
        registration_sha256=runner.sha(root/'registration.json'),sources=bindings(),results=results,performance=performance,
        new_GPU_training_count=0,new_blind_worlds=0,long500_validated=False,old_default_replaced=False))

def run(root):
    sampler=runner.metrics.Sampler();sampler.start()
    try:_run(root)
    finally:memory=sampler.stop()
    root=Path(root);runner.dump(root/'machine-memory.json',memory);v=runner.load(root/'verification.json')
    v['whole_process_tree_memory_sha256']=runner.sha(root/'machine-memory.json');runner.dump(root/'verification.json',v)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('operation',choices=('register','run'));p.add_argument('--output',required=True);a=p.parse_args()
    register(a.output) if a.operation=='register' else run(a.output)
