"""Read-only counterfactual label audit of already opened actual trajectories."""
import argparse,gzip,json
from collections import Counter
from pathlib import Path
from . import learning_budget_policy as policy
from .g1_information_dataset import sha,dump

PARENT=Path('prototype/npc_policy/runs/d73-unified-joint-v2')


def run(output):
    root=Path(output)
    if root.exists():raise ValueError('preserve learning-budget audit')
    proof_file=PARENT/'final-verification-v2.json';proof=json.loads(proof_file.read_text(encoding='utf-8'))
    if proof['status']!='PASS':raise ValueError('missing original verification')
    if any(sha(p)!=h for p,h in proof['sources'].items()):raise ValueError('changed frozen source')
    checks={r['id']:r for r in proof['checks']};results=[];examples=[]
    for name in ('4-neural','16-neural'):
        path=PARENT/name/'trace.jsonl.gz'
        if sha(path)!=checks[name]['artifacts']['trace.jsonl.gz']:raise ValueError('changed original trajectory')
        stats=Counter();actors=set()
        with gzip.open(path,'rt',encoding='utf-8') as f:
            for lineno,line in enumerate(f,1):
                row=json.loads(line)
                if row['op']!='decision':continue
                v,p,plan=row['view'],row['preferences'],row['plan_before'];c=policy.prior.options(v,p,plan)
                old,old_ok=policy.prior.targets(v,p,plan,c);new,new_ok=policy.targets(v,p,plan,c)
                selected=next(i for i,q in enumerate(c) if q['id']==row['selected']['id'])
                stats['actual_prior_decisions']+=1
                for i,q in enumerate(c):
                    facts=policy.facts(v,q)
                    if not(facts['short_fee_trap'] and facts['can_wait_for_full_segment']):continue
                    stats['trap_candidate_frames']+=1
                    stats['old_acceptable_trap_frames']+=int(old_ok[i]);stats['new_acceptable_trap_frames']+=int(new_ok[i])
                    if i==selected and row['receipt'] and row['receipt']['accepted']:
                        stats['actual_accepted_traps']+=1
                        stats['actual_accepted_old_acceptable']+=int(old_ok[i])
                        stats['actual_accepted_new_acceptable']+=int(new_ok[i]);actors.add(row['actor'])
                        if len(examples)<16:examples.append(dict(path=name,line=lineno,actor=row['actor'],
                            observation_sha256=policy.prior.digest(v),source_row_sha256=policy.prior.digest(row),
                            facts=facts,original_receipt=row['receipt'],old_acceptable=bool(old_ok[i]),new_acceptable=bool(new_ok[i]),
                            counterfactual_best=c[int(new.argmax())]['action']))
        results.append(dict(path=name,trace_sha256=sha(path),counters=dict(stats),actors_with_actual_trap=sorted(actors)))
    root.mkdir(parents=True)
    result=dict(schema='learning-budget-audit/0.1',status='PASS',scope='counterfactual labels, not new world execution',
        original_final_sha256=sha(proof_file),sources={p:sha(p) for p in ('prototype/npc_policy/learning_budget_policy.py',__file__)},
        results=results,examples=examples,new_autonomous_choices=0,new_GPU_training_count=0,
        prior_frozen_sources_unchanged=True,old_default_replaced=False,actual_budget_stall_resolved=False)
    dump(root/'verification.json',result)
    print(json.dumps({k:result[k] for k in ('status','results','actual_budget_stall_resolved')}),flush=True)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args();run(a.output)
