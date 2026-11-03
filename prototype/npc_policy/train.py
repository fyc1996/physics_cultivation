"""GPU-first reproducible capacity/seed runs. Blind worlds are never loaded."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys
import time
import warnings

import numpy as np
import torch

sys.dont_write_bytecode=True
from prototype.policy_learning.round2.gpu.optimizer import TensorAdamW
from .model import CandidateScorer, policy_loss
from .dataset import dump, sha, source_hashes


def cpu_state(model):
    return {k:v.detach().cpu().clone() for k,v in model.state_dict().items()}


def load_data(path):
    with np.load(path) as f:
        data={k:f[k] for k in ('x','p','mask','acceptable')}
    if not data['mask'].any(-1).all() or not np.isfinite(data['x']).all():
        raise ValueError('invalid numerical dataset')
    if not np.allclose(data['p'].sum(-1),1,atol=1e-5):raise ValueError('invalid label probabilities')
    if np.any(data['p'][~data['mask']]!=0):raise ValueError('padding labels')
    return data


def batch(data,ids,device):
    return tuple(torch.from_numpy(data[k][ids]).to(device) for k in ('x','p','mask'))


def metrics(model,data,device,batch_size=128):
    kl=0.; hit=0; agreement=0; n=len(data['x'])
    with torch.no_grad():
        for start in range(0,n,batch_size):
            ids=np.arange(start,min(n,start+batch_size))
            x=torch.from_numpy(data['x'][ids]).to(device)
            scores=model(x).detach().cpu().numpy()
            mask=data['mask'][ids]; target=data['p'][ids]
            scores=np.where(mask,scores,-1e4);scores-=scores.max(-1,keepdims=True)
            probs=np.exp(scores);probs/=probs.sum(-1,keepdims=True)
            kl+=float((target*(np.log(np.clip(target,1e-9,None))-np.log(np.clip(probs,1e-9,None)))).sum())
            picked=scores.argmax(-1)
            hit+=int(data['acceptable'][ids,picked].sum())
            agreement+=int((picked==target.argmax(-1)).sum())
    return {'kl':kl/n,'acceptable_hit':hit/n,'teacher_top1':agreement/n,'decisions':n}


def gpu_probe(data,width,device,output):
    torch.manual_seed(29)
    cpu=CandidateScorer(width,[128,64]);gpu=copy.deepcopy(cpu).to(device)
    copt=TensorAdamW(cpu.parameters(),lr=.002);gopt=TensorAdamW(gpu.parameters(),lr=.002)
    ids=np.arange(min(16,len(data['x'])))
    cb=batch(data,ids,'cpu');gb=batch(data,ids,device)
    with torch.no_grad():
        # Same weights must agree before optimization. Adam can amplify tiny
        # near-zero gradient rounding over40 updates; evaluate that drift in
        # policy probabilities as well as whole-parameter norm, not only the
        # largest element close to zero.
        torch.testing.assert_close(cpu(cb[0]),gpu(gb[0]).cpu(),atol=1e-5,rtol=1e-4)
    first=None
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter('always')
        for step in range(40):
            for model,opt,inputs in ((cpu,copt,cb),(gpu,gopt,gb)):
                opt.zero_grad(set_to_none=True)
                loss=policy_loss(model(inputs[0]),inputs[1],inputs[2]);loss.backward();opt.step()
            if step==0:first=float(policy_loss(gpu(gb[0]),gb[1],gb[2]).detach().cpu())
        last=float(policy_loss(gpu(gb[0]),gb[1],gb[2]).detach().cpu())
        errors=[float((a-b.detach().cpu()).abs().max()) for a,b in zip(cpu.parameters(),gpu.parameters())]
        delta=torch.cat([(a.detach()-b.detach().cpu()).flatten() for a,b in zip(cpu.parameters(),gpu.parameters())])
        reference=torch.cat([a.detach().flatten() for a in cpu.parameters()])
        relative_l2=float(delta.norm()/reference.norm().clamp_min(1e-8))
        from .model import masked_probabilities
        with torch.no_grad():
            cs=cpu(cb[0]);gs=gpu(gb[0]).cpu()
            probability_error=float((masked_probabilities(cs,cb[2])-masked_probabilities(gs,cb[2])).abs().max())
            loss_error=abs(float(policy_loss(cs,cb[1],cb[2]))-last)
    messages=list(dict.fromkeys(str(w.message) for w in seen))
    fallback=[m for m in messages if 'fall' in m.lower() or 'not currently supported' in m.lower()]
    result={'actual_device':str(device),'steps':40,'initial_loss_after_one_step':first,'final_loss':last,
            'max_parameter_difference':max(errors),'warnings':messages,'fallback_warnings':fallback,
            'relative_parameter_l2':relative_l2,'max_policy_probability_difference':probability_error,
            'final_loss_difference':loss_error,
            'numerical_limits':{'parameter_max_abs':.001,'relative_parameter_l2':.001,
                                'policy_probability_max_abs':.0002,'loss_abs':.0001},
            'parameter_devices':sorted({str(p.device) for p in gpu.parameters()}),
            'gradient_devices':sorted({str(p.grad.device) for p in gpu.parameters() if p.grad is not None}),
            'optimizer_tensor_devices':sorted({str(v.device) for state in gopt.state.values() for v in state.values() if isinstance(v,torch.Tensor)}),
            'pass':not fallback and last<first and max(errors)<.001 and relative_l2<.001
                   and probability_error<.0002 and loss_error<.0001
                   and all(torch.isfinite(p).all().cpu() for p in gpu.parameters())}
    result['pass']=bool(result['pass']);dump(output,result)
    if not result['pass']:raise RuntimeError('GPU probe failed; no silent CPU fallback')
    return result


def train_experiments(dataset,output,config):
    import torch_directml
    output=Path(output)
    if output.exists() and any(output.iterdir()):raise ValueError('training output exists')
    output.mkdir(parents=True,exist_ok=True)
    dataset=Path(dataset)
    manifest=json.loads((dataset/'manifest.json').read_text(encoding='utf-8'))
    for split in ('train','validation'):
        if sha(dataset/f'{split}.npz')!=manifest['coverage'][split]['file_sha256']:
            raise ValueError('dataset hash mismatch')
    data=load_data(dataset/'train.npz');valid=load_data(dataset/'validation.npz')
    width=data['x'].shape[-1]
    if width!=manifest['policy_manifest']['feature_count']:raise ValueError('feature width')
    torch.set_num_threads(2)
    device=torch_directml.device(0)
    name=torch_directml.device_name(0).rstrip('\x00')
    if config.get('device_preference')!='gpu':raise ValueError('GPU preference required')
    run={'schema':'npc-policy-training-run/0.1','dataset':str(dataset),'dataset_manifest_sha256':sha(dataset/'manifest.json'),
         'actual_device':str(device),'device_name':name,'device_preference':'gpu','fallback':False,
         'torch_version':torch.__version__,'precision':'float32','optimizer':'TensorAdamW verified reuse',
         'configuration':config,'source_sha256':source_hashes(),'blind_test_opened':False}
    run['optimizer_source_sha256']=sha(Path(__file__).resolve().parents[1]/'policy_learning/round2/gpu/optimizer.py')
    dump(output/'run.json',run)
    probe=gpu_probe(data,width,device,output/'gpu_probe.json')
    print(json.dumps({'event':'gpu_probe','device':name,'pass':probe['pass']}),flush=True)
    experiments=[]
    for hidden in config['architectures']:
        for seed in config['initialization_seeds']:
            torch.manual_seed(seed);model=CandidateScorer(width,hidden).to(device)
            opt=TensorAdamW(model.parameters(),lr=config['learning_rate'],weight_decay=config['weight_decay'])
            rng=np.random.default_rng(config['minibatch_seed'])
            tag='x'.join(map(str,hidden))+f'-seed{seed}'
            log=[];best=None;best_weights=None
            started=time.perf_counter();transfer=0.;compute=0.;validation_seconds=0.
            with warnings.catch_warnings(record=True) as seen:
                warnings.simplefilter('always')
                for step in range(1,config['updates']+1):
                    ids=rng.integers(0,len(data['x']),size=config['batch_size'])
                    t=time.perf_counter();inputs=batch(data,ids,device)
                    # Explicit boundary synchronization makes transfer/compute timing honest.
                    inputs[0][0,0,0].detach().cpu();transfer+=time.perf_counter()-t
                    t=time.perf_counter();opt.zero_grad(set_to_none=True)
                    loss=policy_loss(model(inputs[0]),inputs[1],inputs[2]);loss.backward();opt.step()
                    loss_value=float(loss.detach().cpu());compute+=time.perf_counter()-t
                    if not math_isfinite(loss_value):raise ValueError('nonfinite training loss')
                    if step==1 or step%config['validate_every']==0 or step==config['updates']:
                        t=time.perf_counter();m=metrics(model,valid,device);validation_seconds+=time.perf_counter()-t
                        log.append({'step':step,'loss':loss_value,**m})
                        if best is None or m['kl']<best['kl']:
                            best={**m,'step':step};best_weights=cpu_state(model)
            messages=list(dict.fromkeys(str(w.message) for w in seen))
            fallback=[s for s in messages if 'fall' in s.lower() or 'not currently supported' in s.lower()]
            if fallback:raise RuntimeError('GPU fallback in formal training: '+str(fallback))
            checkpoint=output/(tag+'.pt')
            torch.save({'width':width,'hidden':hidden,'state_dict':best_weights,'seed':seed,
                        'feature_schema':manifest['policy_manifest']['feature_schema'],
                        'feature_sha256':manifest['feature_spec']['sha256'],
                        'dataset_manifest_sha256':run['dataset_manifest_sha256']},checkpoint)
            result={'id':tag,'hidden':hidden,'initialization_seed':seed,'checkpoint':str(checkpoint),
                    'checkpoint_sha256':sha(checkpoint),'parameters':sum(p.numel() for p in model.parameters()),
                    'best_validation':best,'wall_seconds':time.perf_counter()-started,
                    'transfer_sync_seconds':transfer,'compute_sync_seconds':compute,
                    'validation_seconds':validation_seconds,'updates':config['updates'],
                    'sample_exposures':config['updates']*config['batch_size'],
                    'mean_exposures_per_decision':config['updates']*config['batch_size']/len(data['x']),
                    'actual_device':str(device),'warnings':messages,'fallback':False}
            dump(output/(tag+'.log.json'),log);experiments.append(result)
            dump(output/'experiments.json',experiments)
            print(json.dumps({'event':'trained',**result}),flush=True)
            del model,opt,best_weights
    shortlist=[]
    for hidden in config['architectures']:
        choices=[e for e in experiments if e['hidden']==hidden]
        shortlist.append(min(choices,key=lambda e:e['best_validation']['kl']))
    dump(output/'shortlist.json',{'status':'validation_metric_shortlist_pending_continuous_behavior',
                                 'candidates':shortlist,'blind_test_opened':False})
    return experiments


def math_isfinite(value):
    import math
    return math.isfinite(value)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--dataset',required=True);p.add_argument('--output',required=True)
    p.add_argument('--config',required=True)
    a=p.parse_args()
    if Path(a.output).exists() and any(Path(a.output).iterdir()):raise ValueError('training output exists')
    from metrics import Sampler
    sampler=Sampler();sampler.start()
    try:
        train_experiments(a.dataset,a.output,json.loads(Path(a.config).read_text(encoding='utf-8')))
    finally:
        dump(Path(a.output)/'memory.json',sampler.stop())
