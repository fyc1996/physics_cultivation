"""Registered GPU fine-tuning of v5.1, preserving v5 and 511 rehearsal."""

import argparse
import gzip
import json
from pathlib import Path
import time
import warnings

import numpy as np
import torch

from .course_v51 import load,batch
from .dataset_v5 import dump
from .model_v51 import PARENT,inherit,bindings,sha
from .model_v5 import Scorer as Parent
from .policy_v51 import WIDTH,FEATURE_SHA,SCHEMA
from .model import policy_loss
from .train import cpu_state
from prototype.policy_learning.round2.gpu.optimizer import TensorAdamW


def metrics(model,data,ids):
    hits=top=0;kl=0.
    with torch.no_grad():
        for start in range(0,len(ids),128):
            x,p,mask,a=batch(data,ids[start:start+128]);scores=model(torch.from_numpy(x)).numpy()
            scores=np.where(mask,scores,-1e4);scores-=scores.max(-1,keepdims=True)
            predicted=np.exp(scores);predicted/=predicted.sum(-1,keepdims=True)
            selected=scores.argmax(-1);hits+=a[np.arange(len(p)),selected].sum();top+=(selected==p.argmax(-1)).sum()
            kl+=float((p*(np.log(np.clip(p,1e-9,None))-np.log(np.clip(predicted,1e-9,None)))).sum())
    return dict(acceptable_hit=float(hits/len(ids)),teacher_top1=float(top/len(ids)),kl=kl/len(ids),rows=len(ids))


def run(dataset,output):
    import torch_directml
    output=Path(output);output.mkdir(parents=True,exist_ok=False);torch.set_num_threads(1)
    training,course=load(dataset,'train');validation,_=load(dataset,'validation');sources=bindings()
    course_sha=sha(Path(dataset)/'manifest.json');old_train=course['splits']['train']['inherited'];old_val=course['splits']['validation']['inherited']
    parent=Parent(PARENT);baseline_hits=[]
    for start in range(0,old_val,128):
        x,p,mask,a=batch(validation,np.arange(start,min(old_val,start+128)))
        scores=parent.score(x[:,:,:206].reshape(-1,206)).reshape(mask.shape)
        selected=np.where(mask,scores,-1e4).argmax(-1);baseline_hits.extend(a[np.arange(len(x)),selected])
    baseline=float(np.mean(baseline_hits));experiments=[];device=torch_directml.device(0)
    with gzip.open(Path(dataset)/'validation.jsonl.gz','rt',encoding='utf-8') as stream:
        final_ids=np.asarray([i for i,s in enumerate(stream) if json.loads(s)['stage']=='final'],np.int64)
    for hidden in ((128,64),(192,96)):
        model,parent_meta=inherit(hidden);probe=batch(validation,np.arange(16))[0];probe[:,:,206:]=0
        with torch.no_grad():torch.testing.assert_close(model(torch.from_numpy(probe)),parent.model(torch.from_numpy(probe[:,:,:206])),atol=1e-6,rtol=1e-5)
        model.to(device);optimizer=TensorAdamW(model.parameters(),lr=.0007,weight_decay=.0001)
        rng=np.random.default_rng(1074);started=time.perf_counter();history=[]
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter('always')
            for update in range(4000):
                ids=np.concatenate((rng.integers(0,old_train,51),rng.integers(old_train,len(training['offsets'])-1,77)))
                x,p,mask,_=batch(training,ids);tx,tp,tm=(torch.from_numpy(v).to(device) for v in (x,p,mask))
                optimizer.zero_grad(set_to_none=True);loss=policy_loss(model(tx),tp,tm);loss.backward();optimizer.step()
                if (update+1)%500==0:
                    value=float(loss.detach().cpu());history.append(dict(update=update+1,loss=value))
                    print(f'{hidden}: {update+1}/4000, loss={value:.5f}',flush=True)
        fallback=[str(w.message) for w in captured if 'fall' in str(w.message).lower() or 'not currently supported' in str(w.message).lower()]
        if fallback:raise RuntimeError('GPU fallback detected: '+';'.join(fallback))
        pd=sorted({str(p.device) for p in model.parameters()});gd=sorted({str(p.grad.device) for p in model.parameters() if p.grad is not None})
        od=sorted({str(v.device) for state in optimizer.state.values() for v in state.values() if isinstance(v,torch.Tensor)})
        if pd!=[str(device)] or gd!=pd or od!=pd:raise RuntimeError('training device mismatch')
        with torch.no_grad():gpu=model(torch.from_numpy(probe).to(device)).cpu().numpy()
        model.cpu().eval()
        with torch.no_grad():cpu=model(torch.from_numpy(probe)).numpy()
        if not np.allclose(cpu,gpu,atol=2e-4,rtol=2e-4):raise RuntimeError('GPU/CPU prediction mismatch')
        old_metrics=metrics(model,validation,np.arange(old_val));new_metrics=metrics(model,validation,np.arange(old_val,len(validation['offsets'])-1))
        final_metrics=metrics(model,validation,final_ids)
        name='x'.join(map(str,hidden))+'-seed612';weights=output/(name+'.pt')
        torch.save(dict(schema='mind-checkpoint/0.5.1',state_dict=cpu_state(model),feature_sha256=FEATURE_SHA,dataset_sha256=course_sha),weights)
        meta=dict(schema='mind-checkpoint/0.5.1',feature_schema=SCHEMA,feature_sha256=FEATURE_SHA,width=WIDTH,hidden=list(hidden),
            checkpoint=weights.name,checkpoint_sha256=sha(weights),dataset_sha256=course_sha,sources=sources,**parent_meta,
            initialization_seed=612,minibatch_seed=1074,updates=4000,batch=128,learning_rate=.0007,rehearsal_batch=51,
            device=str(device),device_name=torch_directml.device_name(0).rstrip('\x00'),parameter_devices=pd,gradient_devices=gd,
            optimizer_devices=od,baseline_hit=baseline,old_metrics=old_metrics,new_metrics=new_metrics,final_metrics=final_metrics,
            parameters=sum(p.numel() for p in model.parameters()),history=history,wall_seconds=time.perf_counter()-started,
            inference_parity_error=float(np.abs(cpu-gpu).max()),offline_gate_pass=bool(new_metrics['acceptable_hit']>=.9 and old_metrics['acceptable_hit']>=baseline-.03))
        manifest=output/(name+'.manifest.json');dump(manifest,meta);experiments.append(dict(manifest=str(manifest),**meta))
    if bindings()!=sources or sha(Path(dataset)/'manifest.json')!=course_sha:raise ValueError('training inputs changed')
    admitted=[r for r in experiments if r['offline_gate_pass']]
    selected=max(admitted,key=lambda r:(r['new_metrics']['acceptable_hit'],-r['parameters'])) if admitted else None
    result=dict(schema='mind-training/0.5.1',status='PASS' if selected else 'OFFLINE_GATE_FAILED',dataset=str(dataset),
                dataset_sha256=course_sha,experiments=experiments,selected_manifest=selected['manifest'] if selected else None,
                selection='development new hit subject to old <=3pp loss; fewer parameters on ties',blind_used_for_selection=False,default_replaced=False)
    dump(output/'registration.json',result);print(json.dumps(dict(status=result['status'],selected=result['selected_manifest'])),flush=True)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dataset',required=True);parser.add_argument('--output',required=True)
    run(**vars(parser.parse_args()))
