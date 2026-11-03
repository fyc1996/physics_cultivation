"""GPU-first information course; independent checkpoints and source bindings."""
import argparse
import json
from pathlib import Path
import time
import numpy as np
import torch_directml
from .train import train_experiments
from .g1_information_dataset import load_checked,sha,dump,bindings
from .g1_information_policy import FEATURES,FEATURE_SHA,SCHEMA
from .g1_information_backend import Scorer


def run(dataset,output,config):
    load_checked(dataset,'train');valid=load_checked(dataset,'validation')
    results=train_experiments(dataset,output,config);root=Path(output)
    for result in results:
        dump(root/(result['id']+'.manifest.json'),dict(schema='g1-information-checkpoint/0.1',
            feature_schema=SCHEMA,feature_sha256=FEATURE_SHA,feature_count=len(FEATURES),sources=bindings(),
            checkpoint=Path(result['checkpoint']).name,checkpoint_sha256=result['checkpoint_sha256'],
            dataset_manifest_sha256=sha(Path(dataset)/'manifest.json'),initialization_seed=result['initialization_seed'],
            actual_training_device=result['actual_device'],
            training_sources={name:sha(name) for name in ('prototype/npc_policy/g1_information_train.py',
                'prototype/npc_policy/train.py','prototype/policy_learning/round2/gpu/optimizer.py')}))
    path=root/(results[0]['id']+'.manifest.json');cpu=Scorer(path);gpu=Scorer(path,torch_directml.device(0));bench=[]
    for n in (2,5,500):
        x=np.resize(valid['x'][:64],(n,len(FEATURES))).astype(np.float32)
        a,b=cpu.score(x),gpu.score(x)
        if not np.allclose(a,b,atol=1e-4,rtol=1e-4):raise ValueError('information CPU/GPU parity')
        times={}
        for name,backend in (('cpu',cpu),('directml_gpu',gpu)):
            backend.score(x);latency=[]
            for _ in range(15):
                t=time.perf_counter();backend.score(x);latency.append((time.perf_counter()-t)*1000)
            times[name]=float(np.median(latency))
        bench.append(dict(candidate_rows=n,max_error=float(np.max(np.abs(a-b))),median_ms=times))
    dump(root/'information-registration.json',dict(status='PASS',training_count=len(results),
        training_device=torch_directml.device_name(0).rstrip('\x00'),dataset_manifest_sha256=sha(Path(dataset)/'manifest.json'),
        sources=bindings(),benchmarks=bench,validation_deployment='cpu',old_default_replaced=False))
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--dataset',required=True);p.add_argument('--output',required=True);p.add_argument('--config',required=True)
    a=p.parse_args();run(a.dataset,a.output,json.loads(Path(a.config).read_text(encoding='utf-8')))
