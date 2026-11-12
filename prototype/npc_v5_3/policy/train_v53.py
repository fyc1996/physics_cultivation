"""GPU inheritance, listwise policy learning and masked future-outcome regression."""

import argparse
import json
from pathlib import Path
import time
import warnings

import numpy as np
import torch

from .course_v53 import load,batch
from .dataset_v5 import dump
from .model_v53 import inherit,bindings,sha,PARENT
from .model_v52 import Scorer as Parent
from .policy_v53 import WIDTH,FEATURE_SHA
from .outcomes_v53 import NAMES
from .model import policy_loss
from .train import cpu_state
from prototype.policy_learning.round2.gpu.optimizer import TensorAdamW


def metrics(model,data,ids):
    hits=top=0;errors=np.zeros(len(NAMES));zero=np.zeros(len(NAMES));counts=np.zeros(len(NAMES))
    with torch.no_grad():
        for start in range(0,len(ids),128):
            x,p,mask,a,y,observed=batch(data,ids[start:start+128]);tensor=torch.from_numpy(x)
            raw,pred=model.parts(tensor);scores=(raw+model.adjustment(tensor,pred)).numpy();pred=pred.numpy()
            scores=np.where(mask,scores,-1e4);selected=scores.argmax(-1);hits+=a[np.arange(len(x)),selected].sum();top+=(selected==p.argmax(-1)).sum()
            errors+=(((pred-y)**2)*observed).sum((0,1));zero+=((y**2)*observed).sum((0,1));counts+=observed.sum((0,1))
    mean=np.divide(errors,counts,out=np.zeros(len(NAMES)),where=counts>0);baseline=np.divide(zero,counts,out=np.zeros(len(NAMES)),where=counts>0)
    return dict(acceptable_hit=float(hits/len(ids)),teacher_top1=float(top/len(ids)),rows=len(ids),
        outcome_mse=dict(zip(NAMES,map(float,mean))),outcome_zero_mse=dict(zip(NAMES,map(float,baseline))),
        observed=dict(zip(NAMES,map(int,counts))),outcome_mean_mse=float(mean.mean()))


def run(dataset,output):
    import torch_directml
    root=Path(output);root.mkdir(parents=True,exist_ok=False);torch.set_num_threads(1)
    train,course=load(dataset,'train');val,_=load(dataset,'validation');sources=bindings();data_sha=sha(Path(dataset)/'manifest.json')
    inherited=course['splits']['train']['inherited'];old_val=course['splits']['validation']['inherited'];n=len(train['offsets'])-1
    parent=Parent(PARENT);base=[]
    for start in range(0,old_val,128):
        x,p,mask,a,_,_=batch(val,np.arange(start,min(old_val,start+128)))
        scores=parent.score(x[:,:,:263].reshape(-1,263)).reshape(mask.shape)
        selected=np.where(mask,scores,-1e4).argmax(-1);base.extend(a[np.arange(len(x)),selected])
    baseline=float(np.mean(base));rich=[]
    for i in range(inherited,n):
        a,b=train['offsets'][i:i+2]
        if np.any(train['observed'][a:b]& (np.abs(train['y'][a:b])>.01)):rich.append(i)
    if not rich:raise ValueError('no actual observed outcomes')
    rich=np.asarray(rich,np.int64);rich_set=set(map(int,rich));device=torch_directml.device(0);experiments=[]
    for hidden in ((256,128),(320,160)):
        model,parent_meta=inherit(hidden);probe=batch(val,np.arange(16))[0];probe[:,:,263:]=0
        with torch.no_grad():torch.testing.assert_close(model(torch.from_numpy(probe)),parent.model(torch.from_numpy(probe[:,:,:263])),atol=2e-6,rtol=1e-5)
        model.to(device);optimizer=TensorAdamW(model.parameters(),lr=.0007,weight_decay=.0001);rng=np.random.default_rng(1076)
        started=time.perf_counter();history=[]
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter('always')
            for update in range(4000):
                ids=np.concatenate((rng.integers(0,inherited,51),rng.integers(inherited,n,45),rng.choice(rich,32)))
                x,p,valid,a,y,observed=batch(train,ids)
                importance=np.asarray([0. if i<inherited else (77/(n-inherited))/(45/(n-inherited)+(32/len(rich) if int(i) in rich_set else 0)) for i in ids],np.float32)
                tx,tp,tm,ty,to,tw=(torch.from_numpy(v).to(device) for v in (x,p,valid,y,observed.astype(np.float32),importance))
                optimizer.zero_grad(set_to_none=True);raw,pred=model.parts(tx)
                rank=policy_loss(raw+model.adjustment(tx,pred),tp,tm);weighted=to*tw[:,None,None]
                error=(((pred-ty)**2)*weighted).sum((0,1))/weighted.sum((0,1)).clamp_min(1)
                forecast=error.mean();loss=rank+.4*forecast;loss.backward();optimizer.step()
                if (update+1)%500==0:
                    record=dict(update=update+1,rank_loss=float(rank.detach().cpu()),outcome_loss=float(forecast.detach().cpu()))
                    history.append(record);print(f'{hidden}: '+json.dumps(record),flush=True)
        fallback=[str(w.message) for w in captured if 'fall' in str(w.message).lower() or 'not currently supported' in str(w.message).lower()]
        if fallback:raise RuntimeError('GPU fallback: '+';'.join(fallback))
        pd=sorted({str(p.device) for p in model.parameters()});gd=sorted({str(p.grad.device) for p in model.parameters() if p.grad is not None})
        od=sorted({str(v.device) for state in optimizer.state.values() for v in state.values() if isinstance(v,torch.Tensor)})
        if pd!=[str(device)] or gd!=pd or od!=pd:raise RuntimeError('GPU tensor residency')
        with torch.no_grad():gpu=model(torch.from_numpy(probe).to(device)).cpu().numpy()
        model.cpu().eval()
        with torch.no_grad():cpu=model(torch.from_numpy(probe)).numpy()
        if not np.allclose(gpu,cpu,atol=3e-4,rtol=3e-4):raise RuntimeError('prediction parity')
        old=metrics(model,val,np.arange(old_val));new=metrics(model,val,np.arange(old_val,len(val['offsets'])-1))
        name='x'.join(map(str,hidden))+'-seed614';weights=root/(name+'.pt')
        torch.save(dict(schema='mind-checkpoint/0.5.3',state_dict=cpu_state(model),feature_sha256=FEATURE_SHA,dataset_sha256=data_sha),weights)
        meta=dict(schema='mind-checkpoint/0.5.3',feature_sha256=FEATURE_SHA,width=WIDTH,hidden=list(hidden),checkpoint=weights.name,
            checkpoint_sha256=sha(weights),dataset_sha256=data_sha,sources=sources,**parent_meta,initialization_seed=614,minibatch_seed=1076,
            updates=4000,batch=128,learning_rate=.0007,rehearsal_batch=51,outcome_rich_batch=32,outcome_importance_corrected=True,
            device=str(device),device_name=torch_directml.device_name(0).rstrip('\x00'),parameter_devices=pd,gradient_devices=gd,optimizer_devices=od,
            baseline_hit=baseline,old_metrics=old,new_metrics=new,history=history,parameters=sum(p.numel() for p in model.parameters()),
            wall_seconds=time.perf_counter()-started,inference_parity_error=float(np.abs(gpu-cpu).max()),
            offline_gate_pass=bool(new['acceptable_hit']>=.9 and old['acceptable_hit']>=baseline-.03))
        manifest=root/(name+'.manifest.json');dump(manifest,meta);experiments.append(dict(manifest=str(manifest),**meta))
    if bindings()!=sources:raise ValueError('sources changed during training')
    admitted=[r for r in experiments if r['offline_gate_pass']]
    from prototype.shared_world.tools.develop_mind_v53 import compare
    behavior=compare([r['manifest'] for r in admitted],root/'development',dataset) if admitted else []
    for r,b in zip(admitted,behavior):r['development_behavior']=b
    selected=max(admitted,key=lambda r:(r['development_behavior']['score'],-r['parameters'])) if admitted else None
    result=dict(schema='mind-training/0.5.3',status='PASS' if selected else 'OFFLINE_GATE_FAILED',dataset=str(dataset),dataset_sha256=data_sha,
        experiments=experiments,development_behavior=behavior,selected_manifest=selected['manifest'] if selected else None,blind_used_for_selection=False,default_replaced=False)
    dump(root/'registration.json',result);print(json.dumps(dict(status=result['status'],selected=result['selected_manifest'])),flush=True)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dataset',required=True);parser.add_argument('--output',required=True)
    run(**vars(parser.parse_args()))
