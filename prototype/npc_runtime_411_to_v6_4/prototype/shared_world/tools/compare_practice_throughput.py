"""Paired clone API checks and unprofiled timings, not autonomy or capacity."""
import argparse,json,statistics,time
from pathlib import Path
from prototype.shared_world.foundation_practice import World as Reference
from prototype.shared_world.practice_throughput import World as Indexed
from prototype.npc_policy.g1_information_dataset import sha,dump

def run(checkpoint,output):
    root=Path(output)
    if root.exists():raise ValueError('preserve API comparison')
    cp=json.loads(Path(checkpoint).read_text(encoding='utf-8'));a=Reference(json.loads(cp['world']));b=Indexed(json.loads(cp['world']),a.native)
    measurements=[];actors=list(cp['preferences'])
    operations=[('full_validate',lambda w,i:w.validate()),('transaction_backup',lambda w,i:w._transaction_backup()),
        ('observe_all',lambda w,i:[w.observe(actor) for actor in actors]),('advance_zero',lambda w,i:w.advance(0)),
        ('rejected_transaction',lambda w,i:w.command('paired-invalid.'+str(i),actors[0],'sell',lot='missing',quantity=1,price=1))]
    for n,(name,operation) in enumerate(operations):
        samples={'reference':[],'indexed':[]};values={}
        for i in range(5):
            order=[('reference',a),('indexed',b)] if (n+i)%2==0 else [('indexed',b),('reference',a)]
            for key,w in order:
                started=time.perf_counter();values[key]=operation(w,i);samples[key].append(time.perf_counter()-started)
            if values['reference']!=values['indexed'] or a.dump()!=b.dump():raise ValueError('API/state comparison '+name)
        medians={k:statistics.median(v) for k,v in samples.items()}
        measurements.append(dict(operation=name,seconds=samples,median_seconds=medians,speed_ratio=medians['reference']/medians['indexed']))
    root.mkdir(parents=True)
    result=dict(status='PASS',scope='same cloned final state, identical API return and full serialized W; not new autonomy or500 capacity',
        checkpoint_sha256=sha(checkpoint),sources={p:sha(p) for p in ('prototype/shared_world/practice_throughput.py',__file__)},
        measurements=measurements,new_autonomous_choices=0,full_state_K_receipts_equal=True)
    dump(root/'verification.json',result);print(json.dumps(measurements),flush=True);return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--checkpoint',required=True);p.add_argument('--output',required=True);a=p.parse_args();run(a.checkpoint,a.output)
