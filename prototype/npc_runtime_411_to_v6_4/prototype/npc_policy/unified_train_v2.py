"""Audited bounded curriculum -> three real GPU runs, never auto-publish."""
import argparse,json,time
from pathlib import Path
import numpy as np
import torch_directml
from .train import train_experiments
from .unified_dataset_v2 import load_checked,sha,dump,bindings
from .unified_backend_v2 import Scorer
from . import unified_policy_v2 as policy


def run(dataset,output,config):
    load_checked(dataset,'train');valid=load_checked(dataset,'validation')
    result=train_experiments(dataset,output,config);root=Path(output)
    inference={p:sha(p) for p in ('prototype/npc_policy/unified_backend_v2.py','prototype/npc_policy/model.py')}
    for row in result:
        dump(root/(row['id']+'.manifest.json'),dict(schema='unified-checkpoint/0.2',feature_schema=policy.SCHEMA,
            feature_sha256=policy.FEATURE_SHA,feature_count=len(policy.FEATURES),sources=bindings(),inference_sources=inference,
            checkpoint=Path(row['checkpoint']).name,checkpoint_sha256=row['checkpoint_sha256'],
            dataset_manifest_sha256=sha(Path(dataset)/'manifest.json'),initialization_seed=row['initialization_seed'],actual_training_device=row['actual_device'],
            training_sources={p:sha(p) for p in ('prototype/npc_policy/unified_train_v2.py','prototype/npc_policy/train.py','prototype/policy_learning/round2/gpu/optimizer.py')},
            default_replaced=False,bounded_course_only=True))
    # Selection is predeclared first initialization, not a look at new worlds.
    manifest=root/(result[0]['id']+'.manifest.json');cpu=Scorer(manifest);gpu=Scorer(manifest,torch_directml.device(0));bench=[]
    for n in (2,24,500):
        x=np.resize(valid['x'][:32],(n,len(policy.FEATURES))).astype(np.float32);a,b=cpu.score(x),gpu.score(x)
        if not np.allclose(a,b,atol=1e-4,rtol=1e-4):raise ValueError('unified CPU/GPU parity')
        latencies={}
        for name,scorer in [('cpu',cpu),('directml_gpu',gpu)]:
            samples=[]
            for _ in range(15):
                start=time.perf_counter();scorer.score(x);samples.append((time.perf_counter()-start)*1000)
            latencies[name]=float(np.median(samples))
        bench.append(dict(candidate_rows=n,max_error=float(np.max(np.abs(a-b))),median_ms=latencies))
    registration=dict(status='PASS',formal_GPU_training_count=len(result),new_goal_neural_rollouts_not_yet_validated=True,
        device_name=torch_directml.device_name(0).rstrip('\x00'),selected_manifest=str(manifest),selection='predeclared first initialization; pending actual behavior',
        dataset_manifest_sha256=sha(Path(dataset)/'manifest.json'),sources=bindings(),benchmarks=bench,
        benchmark_500_rows_is_not_500_NPC_capacity=True,old_default_replaced=False)
    dump(root/'unified-registration.json',registration);return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--dataset',required=True);p.add_argument('--output',required=True);p.add_argument('--config',required=True);a=p.parse_args()
    run(a.dataset,a.output,json.loads(Path(a.config).read_text(encoding='utf-8')))
