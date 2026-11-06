"""Preregister and execute bounded actual OS paths; never infer capacity."""
import argparse,json,subprocess,sys,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import preflight_unified as runner
from prototype.npc_policy.g1_information_dataset import sha,dump

def bindings():return {**runner.sources(),__file__:sha(__file__)}

def check(pre):
    runner.frozen_model()
    if not runner.equal(pre,definition()):raise ValueError('preflight experiment registration/binding')

def definition():
    rows=[dict(id=f'{n}-{mode}',count=n,seed=seed,mode=mode) for n,seed in ((16,63516),(32,63532),(500,63500)) for mode in ('neural','rule')]
    rows.append(dict(id='500-cut-resumed',count=500,seed=63500,mode='neural',cut_decisions=250))
    return dict(schema='unified-preflight-experiment/0.1',rows=rows,sources=bindings(),days=3,
        model_manifest_sha256=runner.MANIFEST_SHA,model_checkpoint_sha256=runner.WEIGHT_SHA,
        max_workers=2,max_segments=3,segment_generation_budget_s=300,total_generation_budget_s=900,
        gates=dict(cold_decision_sum_s=120,reassessment_decision_sum_s=120,full3day_generation_s=300,observed_RSS_bytes=2*1024**3),
        no_player=True,new_GPU_training_count=0,long500_validated=False)

def child(root,*parts):
    root=Path(root).resolve();path=root.joinpath(*parts).resolve()
    if path==root or root not in path.parents:raise ValueError('preflight output escapes root')
    return path

def memory_peak(memory):
    samples=memory.get('samples',[])
    if not samples or any(not s.get('processes') or s.get('unmeasured_pids') or s.get('process_enumeration_error') for s in samples):return None
    return max(max(sum(p['rss_bytes'] for p in s['processes'].values()),max(p['rss_highwater_bytes'] for p in s['processes'].values())) for s in samples)

def pending_cut(row,done,seen):
    if not row.get('cut_decisions') or seen:return None
    remaining=row['cut_decisions']-done
    if remaining<=0:raise ValueError('preflight missed registered cut')
    return remaining

def register(root):
    root=Path(root)
    if root.exists():raise ValueError('preserve preflight registration')
    root.mkdir(parents=True)
    runner.frozen_model();dump(root/'registration.json',definition())
    print('registered16/32/500 paired3day windows and real500midround recovery',flush=True)

def execute(root,row):
    pre=runner.load(root/'registration.json');check(pre);segments=[];previous=None;cut_seen=False;done_decisions=0
    for index in range(pre['max_segments']):
        check(pre)
        if runner.load(root/'protocol.json')['registration_sha256']!=sha(root/'registration.json'):raise ValueError('preflight changed registration file')
        folder=child(root,row['id'],f'segment-{index}')
        args=['--output',str(folder),'--count',str(row['count']),'--seed',str(row['seed']),'--mode',row['mode'],'--days','3','--budget','300']
        if previous:args+=['--resume',str(previous)]
        remaining=pending_cut(row,done_decisions,cut_seen)
        if remaining is not None:args+=['--cut-decisions',str(remaining)]
        folder.parent.mkdir(parents=True,exist_ok=True);started=time.perf_counter()
        with (folder.parent/f'segment-{index}.log').open('w',encoding='utf-8') as f:
            subprocess.run([sys.executable,'-X','utf8','-m','prototype.shared_world.tools.preflight_unified',*args],stdout=f,stderr=subprocess.STDOUT,check=True,timeout=2400)
        v=runner.load(folder/'verification.json');check(pre)
        if v['integrity_status']!='PASS' or v['config']['sources']!=runner.sources():raise ValueError('preflight child integrity')
        if v['config']['count']!=row['count'] or v['config']['seed']!=row['seed'] or v['config']['mode']!=row['mode'] or v['config']['days']!=3:raise ValueError('preflight child registration')
        if row['mode']=='neural' and (v['config']['model_manifest_sha256']!=pre['model_manifest_sha256'] or v['config']['model_checkpoint_sha256']!=pre['model_checkpoint_sha256']):raise ValueError('preflight child weights')
        files=('verification.json','checkpoint.json','trace.jsonl.gz','initial.json','start.json','protocol.json','memory.json','os-memory.json','execution.json')
        segments.append(dict(path=str(folder),result=v,OS_seconds=time.perf_counter()-started,artifacts={file:sha(folder/file) for file in files}))
        print(row['id'],index,json.dumps({k:v[k] for k in ('completion_status','world_elapsed_days','new_choices','generation_seconds','replay_seconds')}),flush=True)
        previous=folder
        done_decisions+=sum(v['new_choices'].values())
        if row.get('cut_decisions') and v['completion_status']=='CUT':
            cp=runner.load(folder/'checkpoint.json')['machine'];c=cp['cursor']
            cut_seen=done_decisions==250 and cp['world'] and c is not None and c['index']==250 and runner.window.json.loads(cp['world'])['now']==cp['t0']
            if not cut_seen:raise ValueError('preflight actual250 cut missing')
        if v['completion_status'] in ('COMPLETE','MEMORY_STOP') or v['cumulative_generation_seconds']>=900:break
    result=dict(**row,segments=segments,final_path=str(previous),complete=segments[-1]['result']['completion_status']=='COMPLETE',actual250_cut_observed=bool(cut_seen))
    dump(root/row['id']/'result.json',result);return result

def run(root):
    root=Path(root);pre=runner.load(root/'registration.json');check(pre)
    if (root/'protocol.json').exists():raise ValueError('preserve experiment execution')
    dump(root/'protocol.json',dict(registration_sha256=sha(root/'registration.json'),sources=bindings()))
    results=[]
    # Small tiers precede large tiers; never start an unbudgeted large world.
    for count in (16,32,500):
        rows=[r for r in pre['rows'] if r['count']==count]
        with ThreadPoolExecutor(max_workers=2) as pool:results.extend(pool.map(lambda r:execute(root,r),rows))
    check(pre);byid={r['id']:r for r in results};full=runner.load(Path(byid['500-neural']['final_path'])/'checkpoint.json');resume=runner.load(Path(byid['500-cut-resumed']['final_path'])/'checkpoint.json')
    recovery=runner.equal(full,resume) if byid['500-neural']['complete'] and byid['500-cut-resumed']['complete'] and byid['500-cut-resumed']['actual250_cut_observed'] else None
    if recovery is False:raise ValueError('500continuous/resumed mismatch')
    phases={}
    for row in results:
        sums={};peak=0;measured=True
        for seg in row['segments']:
            for k,v in seg['result']['phase_wall_seconds'].items():sums[k]=sums.get(k,0)+v
            observed=memory_peak(runner.load(Path(seg['path'])/'os-memory.json'))
            if observed is None:measured=False
            else:peak=max(peak,observed)
        last=row['segments'][-1]['result'];g=pre['gates'];stats=last['stats']
        coverage=all(len(stats['phases'].get(k,{}).get('people',{}))==row['count'] for k in ('cold','reassessment'))
        passed=row['complete'] and coverage and measured and sums.get('cold',0)<=g['cold_decision_sum_s'] and sums.get('reassessment',0)<=g['reassessment_decision_sum_s'] and last['cumulative_generation_seconds']<=g['full3day_generation_s'] and peak<=g['observed_RSS_bytes']
        phases[row['id']]=dict(phase_wall_seconds=sums,observed_OS_peak_RSS_bytes=peak if measured else None,memory_measured=measured,full_cold_and_reevaluation_coverage=coverage,budget_pass=passed)
    dump(root/'verification.json',dict(integrity_status='PASS',all_short_windows_complete=all(r['complete'] for r in results),
        performance_status='PASS' if all(p['budget_pass'] for p in phases.values()) else 'LIMITS_NOT_MET',
        actual_OS_paths=sum(len(r['segments']) for r in results),recovery_exact=recovery,
        registration_sha256=sha(root/'registration.json'),sources=bindings(),results=results,phases=phases,
        new_GPU_training_count=0,long500_validated=False,old_default_replaced=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('operation',choices=('register','run'));p.add_argument('--output',required=True);a=p.parse_args()
    register(a.output) if a.operation=='register' else run(a.output)
