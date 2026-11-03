"""Controlled capacity/data experiments. Test set is read only after validation selection."""
import argparse
import ctypes as ct
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import time

import numpy as np
import torch
from torch import nn

from experiment import ROOT,BASE,VERSION,DIM,FIELDS,FAMILIES,Environment,make_scenario,initialize,candidates,encode,teacher,library
DATA=ROOT/'data';ART=ROOT/'artifacts'
ARCHS={'small':[96,48],'medium':[256,128],'large':[512,512]}


def dump(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')


def split_seeds(train=32768,validation=1024,test=2048):
    return {name:list(range(base,base+n)) for name,base,n in [('train',11000000,train),('validation',22000000,validation),('test',33000000,test)]}


def rows(split):
    with gzip.open(DATA/f'{split}.jsonl.gz','rt',encoding='utf-8') as f:
        for line in f:yield json.loads(line)


def generate():
    DATA.mkdir(exist_ok=True);splits=split_seeds()
    dump(DATA/'splits.json',dict(version=VERSION,group='whole world seed including scripted prior experiences',seeds=splits))
    coverage={}
    for name,seeds in splits.items():
        x=np.zeros((len(seeds),7,DIM),dtype='float32');p=np.zeros((len(seeds),7),dtype='float32')
        u=np.full((len(seeds),7),-1e4,dtype='float32');mask=np.zeros((len(seeds),7),dtype=bool)
        cov={'worlds':len(seeds),'families':{},'teacher_kinds':{},'prior_experiences':0,'actual_payment_failure_worlds':0,'late_history_worlds':0}
        (DATA/'execution_debug').mkdir(exist_ok=True)
        with Environment() as e,gzip.open(DATA/f'{name}.jsonl.gz','wt',encoding='utf-8') as f, \
             gzip.open(DATA/'execution_debug'/f'{name}.jsonl.gz','wt',encoding='utf-8') as debug:
            for i,seed in enumerate(seeds):
                s=make_scenario(seed);v,h=initialize(e,s);cs=candidates(v);utility,soft=teacher(v,cs)
                chosen=random.Random(seed+701).choices(range(len(cs)),weights=soft)[0]
                after=e.step(cs[chosen]);outcome=e.finish()
                row=dict(version=VERSION,seed=seed,trajectory_id=f'{name}-{seed}',family=s['family'],view=v,candidates=cs,
                         teacher_utilities=utility,soft_labels=soft,annotation_source='rule_teacher_v2, automatic not human-approved',
                         selected=chosen,observed_after=after,outcome=outcome,result_ref=f'execution_debug/{name}.jsonl.gz#{seed}')
                f.write(json.dumps(row,separators=(',',':'))+'\n')
                debug.write(json.dumps(dict(seed=seed,scenario=s,prior_experiences=h,result=e.debug()),separators=(',',':'))+'\n')
                n=len(cs);x[i,:n]=encode(v,cs);p[i,:n]=soft;u[i,:n]=utility;mask[i,:n]=True
                cov['families'][s['family']]=cov['families'].get(s['family'],0)+1
                kind=cs[int(np.argmax(utility))]['kind'];cov['teacher_kinds'][kind]=cov['teacher_kinds'].get(kind,0)+1
                cov['prior_experiences']+=len(h)
                cov['late_history_worlds']+=int(v['knowledge']['observed_late_count']['value']>0)
                cov['actual_payment_failure_worlds']+=int(e.observe()['knowledge']['observed_payment_failure']['value']>0)
                if (i+1)%8192==0:print('generated',name,i+1,flush=True)
        np.savez_compressed(DATA/f'{name}.npz',x=x,p=p,u=u,mask=mask)
        cov['input_sha256']=hashlib.sha256(x.tobytes()).hexdigest();coverage[name]=cov
        print(name,cov,flush=True)
    dump(DATA/'coverage.json',coverage)
    dump(ART/'encoding.json',dict(version=VERSION,dim=DIM,fields=FIELDS,per_field=['value/scale clip[-4,4]','unknown','known','estimated','conflicted','not_applicable','stale'],entities='excluded',prefix='3-way candidate kind'))


class Scorer(nn.Module):
    def __init__(self,hidden):
        super().__init__();dims=[DIM,*hidden,1];layers=[]
        for i,(a,b) in enumerate(zip(dims[:-1],dims[1:])):
            layers.append(nn.Linear(a,b))
            if i<len(dims)-2:layers.append(nn.Tanh())
        self.net=nn.Sequential(*layers)
    def forward(self,x):return self.net(x).squeeze(-1)


def export_model(model,path):
    torch.onnx.export(model.eval(),torch.zeros(7,DIM),str(path),input_names=['features'],output_names=['scores'],
                      dynamic_axes={'features':{0:'candidate_rows'},'scores':{0:'candidate_rows'}},opset_version=17,dynamo=False)


class NativeScorer:
    def __init__(self,path):
        self.dll=library();self.dll.pl_model_load.argtypes=[ct.c_wchar_p,ct.c_wchar_p];self.dll.pl_model_load.restype=ct.c_void_p
        self.dll.pl_model_destroy.argtypes=[ct.c_void_p];ptr=ct.POINTER(ct.c_float)
        self.dll.pl_score.argtypes=[ct.c_void_p,ptr,ct.c_longlong,ct.c_longlong,ptr]
        ort=Path(importlib.util.find_spec('onnxruntime').origin).parent/'capi/onnxruntime.dll'
        self.handle=self.dll.pl_model_load(str(Path(path).resolve()),str(ort))
        if not self.handle:raise RuntimeError('native model load failed')
    def __enter__(self):return self
    def __exit__(self,*args):self.dll.pl_model_destroy(self.handle);self.handle=None
    def score(self,x):
        x=np.ascontiguousarray(x,dtype='float32')
        if x.ndim!=2 or x.shape[1]!=DIM:raise ValueError('wrong encoding version')
        out=np.empty(len(x),dtype='float32');ptr=ct.POINTER(ct.c_float)
        if not self.dll.pl_score(self.handle,x.ctypes.data_as(ptr),*x.shape,out.ctypes.data_as(ptr)):raise RuntimeError('native score failed')
        return out


def load_arrays(split):
    with np.load(DATA/f'{split}.npz') as f:return [torch.from_numpy(f[k]) for k in ('x','p','u','mask')]


@torch.no_grad()
def metrics(model,data):
    x,p,u,mask=data;all_scores=[]
    for chunk in x.split(1024):all_scores.append(model(chunk))
    scores=torch.cat(all_scores).masked_fill(~mask,-1e4);logp=scores.log_softmax(-1)
    kl=(p*(p.clamp(min=1e-12).log()-logp)).sum(-1)
    idx=scores.argmax(-1);regret=u.max(-1).values-u.gather(1,idx[:,None]).squeeze(1)
    return dict(kl=float(kl.mean()),top1=float((idx==u.argmax(-1)).float().mean()),reasonable_025=float((regret<=.25).float().mean()),regret=float(regret.mean()))


def train_one(name,size,seed,data,val,updates):
    torch.manual_seed(seed);model=Scorer(ARCHS[name]);opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.0001)
    best,best_state,best_step=float('inf'),None,0;log=[];t0=time.perf_counter()
    order=torch.randperm(size);cursor=0
    for step in range(1,updates+1):
        if cursor+128>size:order=torch.randperm(size);cursor=0
        ids=order[cursor:cursor+128];cursor+=128
        x,p,_,mask=[a[ids] for a in data]
        perm=torch.randperm(x.shape[1]);scores=model(x[:,perm]).masked_fill(~mask[:,perm],-1e4)
        loss=-(p[:,perm]*scores.log_softmax(-1)).sum(-1).mean()
        opt.zero_grad(set_to_none=True);loss.backward();opt.step()
        if step%100==0:
            model.eval();m=metrics(model,val);model.train()
            log.append(dict(step=step,train_cross_entropy=float(loss.detach()),validation=m))
            if m['kl']<best:
                best=m['kl'];best_step=step;best_state={k:v.detach().clone() for k,v in model.state_dict().items()}
    model.load_state_dict(best_state);model.eval();m=metrics(model,val)
    result=dict(architecture=name,hidden=ARCHS[name],parameters=sum(p.numel() for p in model.parameters()),worlds=size,
                seed=seed,updates=updates,batch=128,best_step=best_step,training_seconds=time.perf_counter()-t0,
                sample_exposures=updates*128,validation=m,log=log)
    path=ART/'runs'/f'{name}-{size}-{seed}.pt';path.parent.mkdir(parents=True,exist_ok=True)
    torch.save(dict(version=VERSION,hidden=ARCHS[name],state_dict=best_state,seed=seed,worlds=size,best_step=best_step),path)
    dump(path.with_suffix('.json'),result)
    print('trained',name,size,seed,m,'seconds',round(result['training_seconds'],2),flush=True)
    return result


def train(updates=2400):
    ART.mkdir(exist_ok=True);torch.set_num_threads(4);torch.use_deterministic_algorithms(True)
    data,val=load_arrays('train'),load_arrays('validation');results=[]
    for size in (2048,8192,32768):
        for name in ARCHS:results.append(train_one(name,size,20261030,data,val,updates))
    # Primary selection fixed before independent repeat seeds or test access.
    selected=min(results,key=lambda r:r['validation']['kl'])
    repeats=[]
    for seed in (20261031,20261032):
        repeats.append(train_one(selected['architecture'],selected['worlds'],seed,data,val,updates))
    selection=dict(protocol='equal2400 AdamW updates per capacity/data cell; validation KL; repeats do not reselect',
                   results=results,selected={k:v for k,v in selected.items() if k!='log'},repeats=repeats,
                   input_sha256=hashlib.sha256(data[0].numpy().tobytes()).hexdigest(),torch=torch.__version__,threads=4)
    dump(ART/'experiments.json',selection)
    selected_path=ART/'runs'/f"{selected['architecture']}-{selected['worlds']}-{selected['seed']}.pt"
    checkpoint=torch.load(selected_path,weights_only=True);model=Scorer(checkpoint['hidden']).eval();model.load_state_dict(checkpoint['state_dict'])
    torch.save(checkpoint,ART/'selected.pt');export_model(model,ART/'selected.onnx')
    # First test access only after all selection and repeat training.
    test=load_arrays('test');m=metrics(model,test)
    with NativeScorer(ART/'selected.onnx') as native:
        error=0.;same=0;count=0
        for row in rows('test'):
            x=np.asarray(encode(row['view'],row['candidates']),dtype='float32')
            with torch.no_grad():a=model(torch.from_numpy(x)).numpy()
            b=native.score(x);error=max(error,float(np.abs(a-b).max()));same+=int(a.argmax()==b.argmax());count+=1
    dump(ART/'metrics.json',dict(test=m,export=dict(max_abs_error=error,actions_identical=same,worlds=count),
                               test_role='held-out same-generator worlds, not unseen world rules'))
    print('test',m,'native',error,same,count,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['generate','train']);p.add_argument('--updates',type=int,default=2400)
    a=p.parse_args();generate() if a.command=='generate' else train(a.updates)
