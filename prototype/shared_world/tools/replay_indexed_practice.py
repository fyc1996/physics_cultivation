"""Indexed re-execution of a sealed recorded trajectory; audit calls only."""
import argparse,gzip,json,time
from collections import Counter
from pathlib import Path
from prototype.shared_world.practice_throughput import World
from prototype.shared_world.tools import validate_unified_policy_v3 as frozen
from prototype.npc_policy import foundation_policy as scheduler
from prototype.npc_policy.unified_backend_v3 import Scorer
from prototype.npc_policy import unified_policy_v3 as policy
from prototype.npc_policy.g1_information_dataset import sha,dump

def run(parent,output):
    import torch
    torch.set_num_threads(2);parent=Path(parent);root=Path(output)
    if root.exists():raise ValueError('preserve indexed replay')
    proof=json.loads((parent.parent/'final-verification.json').read_text(encoding='utf-8'));check=next(r for r in proof['checks'] if r['id']==parent.name)
    for file in ('trace.jsonl.gz','checkpoint.json','initial.json'):
        if sha(parent/file)!=check['artifacts'][file]:raise ValueError('indexed replay parent artifact')
    cp=json.loads((parent/'checkpoint.json').read_text(encoding='utf-8'));initial=json.loads((parent/'initial.json').read_text(encoding='utf-8'))
    if cp['config']['sources']!=frozen.sources():raise ValueError('indexed replay source binding')
    w=World(initial);prefs=cp['preferences'];plans={a:policy.initial_plan() for a in prefs};reviews=dict.fromkeys(prefs,initial['now'])
    scorer=Scorer('prototype/npc_policy/checkpoints/unified-budget-v1/64x32-seed411.manifest.json') if cp['config']['policy']=='neural' else None
    stats=Counter();counter=targets=0;started=time.perf_counter()
    with gzip.open(parent/'trace.jsonl.gz','rt',encoding='utf-8') as f:
        for line in f:
            row=json.loads(line)
            if row['op']=='advance':w.advance(row['seconds']);continue
            if row['op']=='deliveries':
                if scheduler.deliver_wakes(w,plans,reviews,True)!=row['wakes']:raise ValueError('indexed replay delivered knowledge')
                continue
            a=row['actor'];actual,counter=frozen.step(w,a,prefs[a],plans[a],scorer,counter)
            if policy.digest(actual)!=policy.digest(row):raise ValueError('indexed replay personal K/model/receipt/plan')
            plans[a]=actual['plan_after'];reviews[a]=actual['review'];stats[actual['policy']['source']]+=1
            targets+=int(actual['policy']['source']=='UNIFIED_NEURAL_POLICY_V3' and actual['policy']['new_goal_scope'])
    if w.dump()!=cp['world'] or plans!=cp['plans'] or reviews!=cp['reviews'] or dict(stats)!=cp['stats'] or counter!=cp['counter'] or targets!=cp['target_neural_choices']:raise ValueError('indexed full400-day state mismatch')
    root.mkdir(parents=True)
    result=dict(status='PASS',scope='existing recorded choices reexecuted with indexed authority; no new autonomy',parent_checkpoint_sha256=sha(parent/'checkpoint.json'),
        sources={p:sha(p) for p in ('prototype/shared_world/practice_throughput.py',__file__)},elapsed_seconds=time.perf_counter()-started,
        audited_decisions=sum(stats.values()),audit_model_calls=scorer.calls if scorer else 0,new_autonomous_choices=0,full_World_K_choices_plans_receipts_equal=True)
    dump(root/'verification.json',result);print(json.dumps(result),flush=True);return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--parent',required=True);p.add_argument('--output',required=True);a=p.parse_args();run(a.parent,a.output)
