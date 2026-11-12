"""Register/follow the indexed continuation experiment, at most two workers."""
import argparse,json,subprocess,sys
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
from pathlib import Path
from prototype.shared_world.tools import continue_practice as bridge
from prototype.npc_policy.g1_information_dataset import sha,dump

root=Path('prototype/npc_policy/runs/practice-throughput-joint-v1')
load=lambda p:json.loads(Path(p).read_text(encoding='utf-8'))

def experiment_sources():
    return {**bridge.sources(),**{p:sha(p) for p in (__file__,'prototype/shared_world/tools/replay_indexed_practice.py')}}

def validate_registration(pre):
    if pre['sources']!=experiment_sources():raise ValueError('experiment changed sources')
    if sha(bridge.ORIGINAL/'final-verification.json')!=pre['original_final_sha256']:raise ValueError('experiment changed registered proof')
    if any(sha(bridge.ORIGINAL/name/'checkpoint.json')!=h for name,h in pre['parents'].items()):raise ValueError('experiment changed registered parent')
    if sha(bridge.MODEL)!=pre['model_manifest_sha256']:raise ValueError('experiment changed registered model manifest')
    if sha(bridge.MODEL.parent/load(bridge.MODEL)['checkpoint'])!=pre['model_checkpoint_sha256']:raise ValueError('experiment changed registered model weights')

def validate_result(result,pre,row):
    if row.get('audit'):
        if result['parent_checkpoint_sha256']!=pre['parents']['16-neural']:raise ValueError('experiment audit donor')
        return
    config=result['config']
    expected=dict(parent_checkpoint_sha256=pre['parents'][row['parent']],parent_verification_sha256=pre['original_final_sha256'],
        execution_sources=bridge.sources(),engine=row.get('engine','indexed'),
        model_manifest_sha256=pre['model_manifest_sha256'] if row['parent'].endswith('neural') else None,
        model_checkpoint_sha256=pre['model_checkpoint_sha256'] if row['parent'].endswith('neural') else None)
    if any(config[k]!=v for k,v in expected.items()):raise ValueError('experiment child registration mismatch')

def register():
    if root.exists():raise ValueError('preserve throughput pre-registration')
    root.mkdir(parents=True)
    rows=[dict(id='16-neural-600',parent='16-neural',end=600),dict(id='16-rule-600',parent='16-rule',end=600),
        dict(id='4-full-430',parent='4-neural',end=430),dict(id='4-cut-406',parent='4-neural',end=406),
        dict(id='4-resumed-430',parent='4-neural',end=430,resume='4-cut-406'),
        dict(id='4-reference-430',parent='4-neural',end=430,engine='reference')]
    parents={name:sha(bridge.ORIGINAL/name/'checkpoint.json') for name in ('16-neural','16-rule','4-neural')}
    dump(root/'pre-registration.json',dict(schema='practice-throughput-experiment/0.1',rows=rows,sources=experiment_sources(),
        parents=parents,original_final_sha256=sha(bridge.ORIGINAL/'final-verification.json'),model_manifest_sha256=sha(bridge.MODEL),
        model_checkpoint_sha256=sha(bridge.MODEL.parent/load(bridge.MODEL)['checkpoint']),
        max_workers=2,new_GPU_training_count=0,original400_not_replaced=True,world_rules_unchanged=True,
        audit='every new tail replayed with frozen reference authority and actual model; no prefix counted new',
        extra_diagnostic_generation='state-bridge-smoke-v1:400to401,1 real neural choice separately recorded',new_500_validated=False))
    print('registered600-day tails and406/430OS recovery')

def execute(row):
    pre=load(root/'pre-registration.json');validate_registration(pre)
    if row.get('audit'):
        module='prototype.shared_world.tools.replay_indexed_practice';args=['--parent',str(bridge.ORIGINAL/'16-neural'),'--output',str(root/row['id'])]
    else:
        module='prototype.shared_world.tools.continue_practice'
        args=['--parent',str(bridge.ORIGINAL/row['parent']),'--output',str(root/row['id']),'--end-days',str(row['end']),'--engine',row.get('engine','indexed')]
        if row.get('resume'):args+=['--resume',str(root/row['resume'])]
    with (root/(row['id']+'.log')).open('w',encoding='utf-8') as f:
        subprocess.run([sys.executable,'-X','utf8','-m',module,*args],stdout=f,stderr=subprocess.STDOUT,check=True,timeout=5400)
    result=load(root/row['id']/'verification.json');assert result['status']=='PASS';validate_registration(pre);validate_result(result,pre,row)
    keys=('audited_decisions','elapsed_seconds') if row.get('audit') else ('end_elapsed_days','theory_complete','proficient','growing','new_choices','generation_seconds','reference_replay_seconds')
    print(row['id'],json.dumps({k:result[k] for k in keys}),flush=True)

def run():
    pre=load(root/'pre-registration.json');validate_registration(pre)
    assert not(root/'protocol.json').exists()
    dump(root/'protocol.json',dict(**pre,pre_registration_sha256=sha(root/'pre-registration.json')))
    rows={r['id']:r for r in pre['rows']};queue=[dict(id='indexed400-shadow',audit=True),rows['4-cut-406'],rows['16-neural-600'],rows['16-rule-600'],rows['4-full-430'],rows['4-reference-430']]
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending={}
        while queue or pending:
            while queue and len(pending)<2:
                row=queue.pop(0);pending[pool.submit(execute,row)]=row
            done,_=wait(pending,return_when=FIRST_COMPLETED)
            for future in done:
                row=pending.pop(future);future.result()
                if row['id']=='4-cut-406':queue.insert(0,rows['4-resumed-430'])
    full=load(root/'4-full-430/checkpoint.json');resumed=load(root/'4-resumed-430/checkpoint.json');ref=load(root/'4-reference-430/checkpoint.json')
    assert full==resumed
    for key in ('world','preferences','plans','reviews','counter','stats','target_neural_choices'):assert full[key]==ref[key]
    cut=load(root/'4-cut-406/verification.json');assert cut['active_work']>0
    tail=load(root/'4-resumed-430/verification.json');continuous=load(root/'4-full-430/verification.json')
    for key,n in continuous['new_choices'].items():assert cut['new_choices'].get(key,0)+tail['new_choices'].get(key,0)==n
    validate_registration(pre)
    checks=[]
    for row in [*pre['rows'],dict(id='indexed400-shadow',audit=True)]:
        folder=root/row['id'];result=load(folder/'verification.json');validate_result(result,pre,row)
        files=['verification.json'] if row.get('audit') else ['verification.json','checkpoint.json','start-checkpoint.json','protocol.json','final.json','trace.jsonl.gz','memory.json']
        checks.append(dict(id=row['id'],result=result,artifacts={file:sha(folder/file) for file in files}))
    dump(root/'verification.json',dict(status='PASS',actual_generation_OS_paths=6,additional_audit_OS_paths=1,
        complete400_day_indexed_replay_equal=True,all_new_tails_reference_replayed=True,real_inflight_growth_cut=True,
        recovery_exact=True,reference_and_indexed_authoritative_state_equal=True,new_GPU_training_count=0,new_500_validated=False,
        pre_registration_sha256=sha(root/'pre-registration.json'),protocol_sha256=sha(root/'protocol.json'),checks=checks))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('operation',choices=('register','run'));a=p.parse_args();register() if a.operation=='register' else run()
