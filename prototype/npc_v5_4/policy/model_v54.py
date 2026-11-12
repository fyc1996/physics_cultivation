"""Inherited brain plus separate shared-context/action encoders and value heads."""
import json
from pathlib import Path
import numpy as np
import torch
from torch import nn
from .model_v53 import Model as ParentModel,Scorer as ParentScorer
from .model_v52 import sha

PARENT=Path('prototype/npc_policy/checkpoints/mind-v53-20261120-r2/256x128-seed614.manifest.json')
CONTEXT_WIDTH=64
ACTION_WIDTH=64
WIDTH=280+CONTEXT_WIDTH+ACTION_WIDTH
OUTCOMES=('cash','materials','theory','practice','control','fulfillment','failure','elapsed_days')
SOURCE_FILES=tuple('prototype/npc_policy/'+n+'_v54.py' for n in ('mind','policy','model','course','train','social_choices'))+(
    'prototype/shared_world/social_v54.py','prototype/shared_world/mind_runtime_v54.py','prototype/shared_world/mind_performance_v54.py')


def bindings():return {p:sha(p) for p in SOURCE_FILES}


class Model(nn.Module):
    def __init__(self,width=64):
        super().__init__();self.parent=ParentModel((256,128))
        self.context=nn.Sequential(nn.Linear(CONTEXT_WIDTH,width),nn.Tanh())
        self.action=nn.Sequential(nn.Linear(ACTION_WIDTH,width),nn.Tanh())
        self.joint=nn.Sequential(nn.Linear(2*width,width),nn.Tanh())
        self.policy=nn.Linear(width,1);self.value=nn.Linear(width,1);self.outcome=nn.Linear(width,len(OUTCOMES))
        nn.init.zeros_(self.policy.weight);nn.init.zeros_(self.policy.bias)

    def parts(self,x):
        old=x[...,:280];context=x[...,280:344];action=x[...,344:]
        hidden=self.joint(torch.cat((self.context(context),self.action(action)),dim=-1))
        # New social actions have no old-policy meaning. Their legacy prefix is zero.
        base=self.parent(old)*action[...,0]
        return base+self.policy(hidden).squeeze(-1),self.value(hidden).squeeze(-1),self.outcome(hidden)

    def forward(self,x):return self.parts(x)[0]


def inherit(width=64,seed=615):
    parent=ParentScorer(PARENT);torch.manual_seed(seed);model=Model(width)
    model.parent.load_state_dict(parent.model.state_dict())
    return model,dict(parent_manifest=str(PARENT),parent_manifest_sha256=sha(PARENT),
                      parent_checkpoint_sha256=parent.metadata['checkpoint_sha256'])


class Scorer:
    source='NEURAL_INDIVIDUAL_MIND_V54'
    def __init__(self,manifest,device='cpu'):
        from .policy_v54 import FEATURE_SHA
        from .course_v54 import source_bindings
        if device=='cpu':torch.set_num_threads(1)
        path=Path(manifest);meta=json.loads(path.read_text(encoding='utf-8'))
        if meta.get('schema')!='mind-checkpoint/0.5.4' or meta.get('width')!=WIDTH or meta.get('feature_sha256')!=FEATURE_SHA:
            raise ValueError('mind54 protocol')
        if meta['sources']!=bindings() or sha(meta['parent_manifest'])!=meta['parent_manifest_sha256']:raise ValueError('mind54 sources')
        if meta.get('frozen_sources')!=source_bindings():raise ValueError('mind54 transitive sources')
        weights=path.parent/meta['checkpoint']
        if sha(weights)!=meta['checkpoint_sha256']:raise ValueError('mind54 weights')
        self.model=Model(meta['context_hidden']).eval();payload=torch.load(weights,map_location='cpu',weights_only=True)
        if payload['dataset_sha256']!=meta['dataset_sha256'] or payload.get('feature_sha256')!=FEATURE_SHA:
            raise ValueError('mind54 dataset')
        self.model.load_state_dict(payload['state_dict']);self.model.to(device)
        self.metadata=meta;self.identity=sha(path);self.device=device

    def evaluate(self,values):
        x=np.asarray(values,np.float32)
        if x.ndim!=2 or x.shape[1]!=WIDTH or not np.isfinite(x).all():raise ValueError('mind54 inputs')
        with torch.no_grad():score,value,out=self.model.parts(torch.from_numpy(x).to(self.device))
        score=score.cpu().numpy();value=value.cpu().numpy();out=out.cpu().numpy()
        if not all(np.isfinite(a).all() for a in (score,value,out)):raise ValueError('mind54 predictions')
        return score,dict(value=value,outcomes=out)

    def score(self,values):return self.evaluate(values)[0]
