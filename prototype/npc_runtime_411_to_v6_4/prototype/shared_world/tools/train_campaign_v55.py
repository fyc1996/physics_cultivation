"""Explicit fresh-process GPU campaign; importing never trains or samples."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

ROOT=Path(__file__).resolve().parents[3]


def run(dataset,output,*,updates=300):
    from prototype.npc_policy.model_v55 import Scorer,sha,bindings
    dataset=Path(dataset).resolve();output=Path(output).resolve()
    output.mkdir(parents=True,exist_ok=True)
    sources=bindings();results=[]
    for width in (64,96):
        for seed in (618,619):
            target=output/f'width{width}-seed{seed}'
            manifest=target/'model.manifest.json';started=perf_counter()
            if not manifest.exists():
                with (output/f'width{width}-seed{seed}.log').open('w',encoding='utf-8') as log:
                    subprocess.run([sys.executable,'-u','-B','-m','prototype.npc_policy.train_v55',
                        '--dataset-path',str(dataset),'--output-dir',str(target),'--width',str(width),
                        '--seed',str(seed),'--updates',str(updates),'--device','directml'],
                        cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
            scorer=Scorer(manifest);meta=scorer.metadata
            if meta['hidden_width']!=width or meta['seed']!=seed or meta['updates']!=updates or bindings()!=sources:
                raise ValueError('campaign sources/configuration changed')
            if not str(meta['device']).startswith('privateuseone'):
                raise ValueError('campaign did not train on DirectML')
            results.append(dict(width=width,seed=seed,manifest=str(manifest),identity=sha(manifest),
                wall_seconds=perf_counter()-started,device=meta['device'],device_name=meta['device_name'],
                updates=meta['updates'],loss_first=meta['history'][0]['loss'],loss_last=meta['history'][-1]['loss']))
            result=dict(schema='mind-v55-gpu-campaign/1',dataset=str(dataset),dataset_sha256=sha(dataset),
                sources=sources,producer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),runs=results)
            (output/'campaign.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps(results[-1],ensure_ascii=False),flush=True)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset',required=True);parser.add_argument('--output',required=True)
    parser.add_argument('--updates',type=int,default=300)
    run(**vars(parser.parse_args()))
