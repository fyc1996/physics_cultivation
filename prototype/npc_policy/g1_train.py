"""Reuse validated GPU training; register independent G1 weights, benchmark both devices."""
import argparse
import json
from pathlib import Path
import time

import numpy as np
import torch
from .g1_contract import FEATURES,FEATURE_SHA,SCHEMA
from .g1_dataset import load_checked,sha,dump,bindings
from .g1_backend import Scorer
from .train import train_experiments


def run(dataset,output,config):
    data=load_checked(dataset,'train');valid=load_checked(dataset,'validation')
    results=train_experiments(dataset,output,config)
    root=Path(output);dataset_sha=sha(Path(dataset)/'manifest.json')
    for result in results:
        path=root/(result['id']+'.manifest.json')
        dump(path,dict(schema='g1-checkpoint/0.1',feature_schema=SCHEMA,feature_sha256=FEATURE_SHA,
            feature_count=len(FEATURES),checkpoint=Path(result['checkpoint']).name,
            checkpoint_sha256=result['checkpoint_sha256'],dataset_manifest_sha256=dataset_sha,
            sources=bindings(),initialization_seed=result['initialization_seed'],actual_training_device=result['actual_device']))
        manifest=json.loads(path.read_text(encoding='utf-8'))
        manifest['training_sources']={name:sha(name) for name in ('prototype/npc_policy/g1_train.py',
            'prototype/npc_policy/train.py','prototype/policy_learning/round2/gpu/optimizer.py')}
        dump(path,manifest)
    # A measured deployment decision; training was actually DirectML GPU.
    import torch_directml
    sample=valid['x'][:64].reshape(-1,len(FEATURES))
    path=root/(results[0]['id']+'.manifest.json')
    cpu=Scorer(path);gpu=Scorer(path,torch_directml.device(0));bench=[]
    for size in (2,5,500):
        x=np.resize(sample,(size,len(FEATURES))).astype(np.float32)
        a,b=cpu.score(x),gpu.score(x)
        if not np.allclose(a,b,atol=1e-4,rtol=1e-4):raise ValueError('G1 CPU/GPU parity')
        times={}
        for name,backend in (('cpu',cpu),('directml_gpu',gpu)):
            backend.score(x);values=[]
            for _ in range(15):
                start=time.perf_counter();backend.score(x);values.append((time.perf_counter()-start)*1000)
            times[name]=float(np.median(values))
        bench.append(dict(candidate_rows=size,max_error=float(np.max(np.abs(a-b))),median_ms=times))
    dump(root/'g1-registration.json',dict(status='PASS',dataset_manifest_sha256=dataset_sha,
        source_bindings=bindings(),trainer_sha256=sha(__file__),training_count=len(results),
        training_device=torch_directml.device_name(0).rstrip('\x00'),cpu_gpu_benchmarks=bench,
        validation_deployment='cpu',reason='serial small candidate groups; both devices measured; GPU used for all training',
        old_default_replaced=False))
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--dataset',required=True);p.add_argument('--output',required=True);p.add_argument('--config',required=True)
    a=p.parse_args();run(a.dataset,a.output,json.loads(Path(a.config).read_text(encoding='utf-8')))
