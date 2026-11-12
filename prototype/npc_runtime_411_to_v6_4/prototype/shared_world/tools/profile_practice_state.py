"""Clone-only late-state diagnostics, not extra autonomous world execution."""
import argparse,cProfile,io,json,pstats,time
from pathlib import Path
from prototype.shared_world.foundation_practice import World
from prototype.npc_policy import unified_policy_v3 as policy
from prototype.npc_policy.unified_backend_v3 import choose,Scorer
from prototype.npc_policy.g1_information_dataset import sha,dump


def run(checkpoint,output):
    root=Path(output)
    if root.exists():raise ValueError('preserve state profile')
    cp=json.loads(Path(checkpoint).read_text(encoding='utf-8'));world=World(json.loads(cp['world']))
    model=Scorer('prototype/npc_policy/checkpoints/unified-budget-v1/64x32-seed411.manifest.json') if cp['config']['policy']=='neural' else None
    results={}
    def measured(name,fn):
        samples=[]
        for _ in range(3):
            started=time.perf_counter();fn();samples.append(time.perf_counter()-started)
        profiler=cProfile.Profile();profiler.enable();fn();profiler.disable()
        stats=pstats.Stats(profiler);rows=[]
        for (file,line,func),(primitive,calls,self_s,total_s,callers) in stats.stats.items():
            rows.append(dict(file=file,line=line,function=func,calls=calls,self_seconds=self_s,cumulative_seconds=total_s))
        results[name]=dict(unprofiled_seconds=samples,profile_seconds=stats.total_tt,
            top_self=sorted(rows,key=lambda r:r['self_seconds'],reverse=True)[:18],
            top_cumulative=sorted(rows,key=lambda r:r['cumulative_seconds'],reverse=True)[:18])
    measured('full_validate',world.validate)
    measured('transaction_backup',world._transaction_backup)
    measured('observe_all',lambda:[world.observe(a) for a in cp['preferences']])
    measured('advance_zero',lambda:world.advance(0))
    views={a:world.observe(a) for a in cp['preferences']}
    measured('choose_all',lambda:[choose(views[a],p,cp['plans'][a],model) for a,p in cp['preferences'].items()])
    root.mkdir(parents=True)
    result=dict(status='MEASURED',scope='cloned checkpoint profile, no commands/no new world time; scorer probes not autonomy',
        checkpoint_sha256=sha(checkpoint),source_sha256=sha(__file__),results=results,new_autonomous_choices=0,new_GPU_training_count=0)
    dump(root/'profile.json',result)
    print(json.dumps({k:v['unprofiled_seconds'] for k,v in results.items()}),flush=True)
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--checkpoint',required=True);p.add_argument('--output',required=True);a=p.parse_args();run(a.checkpoint,a.output)
