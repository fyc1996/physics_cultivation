"""Inherited policy with masked personal-outcome forecasts used in new ranking."""

import json
from pathlib import Path

import numpy as np
import torch
from torch import nn

from .model import CandidateScorer
from .model_v51 import SOURCE_FILES as OLD_FILES,sha
from .policy_v52 import WIDTH,FEATURES,FEATURE_SHA,SCHEMA
from .outcomes_v52 import NAMES

PARENT=Path('prototype/npc_policy/checkpoints/mind-v51-20261120/192x96-seed612.manifest.json')
SOURCE_FILES=OLD_FILES+('prototype/npc_policy/mind_v52.py','prototype/npc_policy/policy_v52.py',
    'prototype/npc_policy/outcomes_v52.py','prototype/npc_policy/model_v52.py','prototype/npc_policy/course_v52.py',
    'prototype/npc_policy/train_v52.py','prototype/shared_world/mind_runtime_v52.py','prototype/shared_world/mind_initial_v52.py')


def bindings():return {p:sha(p) for p in SOURCE_FILES}


class Model(nn.Module):
    def __init__(self,hidden):
        super().__init__();self.policy=CandidateScorer(WIDTH,list(hidden));self.outcome=nn.Linear(hidden[-1],len(NAMES))
        nn.init.zeros_(self.outcome.weight);nn.init.zeros_(self.outcome.bias)

    def parts(self,x):
        hidden=x
        for i in range(len(self.policy.net)-1):hidden=self.policy.net[i](hidden)
        return self.policy.net[-1](hidden).squeeze(-1),self.outcome(hidden)

    @staticmethod
    def adjustment(x,pred):
        field=lambda name:x[...,FEATURES.index(name)]
        cash=pred[...,0].clamp(-2,2);stock=pred[...,1].clamp(-2,2)
        value=2*(.2+field('value_wealth'))*cash+1.5*field('objective_resources.materials')*stock
        value+=1.2*field('interest_learning')*pred[...,2].clamp(0,2)+field('value_cultivation')*pred[...,3].clamp(0,1)
        value+=.3*(field('trait_sociability')+field('value_integrity'))*pred[...,4].clamp(0,1)
        value+=1.5*pred[...,6].clamp(0,1)-(.2+field('trait_caution'))*pred[...,7].clamp(0,1)
        value-=.2*(1-field('trait_patience'))*pred[...,5].clamp(0,2)
        return .5*field('present')*value

    def forward(self,x):
        score,pred=self.parts(x);return score+self.adjustment(x,pred)


def inherit(hidden,seed=613):
    from .model_v51 import Scorer as Parent
    parent=Parent(PARENT);torch.manual_seed(seed);model=Model(hidden);state=model.policy.state_dict()
    for key,value in parent.model.state_dict().items():
        target=state[key]
        if target.ndim==2:
            if any(a<b for a,b in zip(target.shape,value.shape)):raise ValueError('mind52 truncation')
            target[:value.shape[0],:]=0;target[:value.shape[0],:value.shape[1]]=value
        else:target[:len(value)]=value
    model.policy.load_state_dict(state)
    return model,dict(parent_manifest=str(PARENT),parent_manifest_sha256=sha(PARENT),parent_checkpoint_sha256=parent.metadata['checkpoint_sha256'])


class Scorer:
    source='NEURAL_INDIVIDUAL_MIND_V52'
    def __init__(self,manifest,device='cpu'):
        path=Path(manifest);meta=json.loads(path.read_text(encoding='utf-8'))
        if meta.get('schema')!='mind-checkpoint/0.5.2' or meta.get('feature_sha256')!=FEATURE_SHA or meta.get('width')!=WIDTH:
            raise ValueError('mind52 feature protocol')
        if meta['sources']!=bindings() or sha(meta['parent_manifest'])!=meta['parent_manifest_sha256']:raise ValueError('mind52 sources')
        weights=path.parent/meta['checkpoint']
        if sha(weights)!=meta['checkpoint_sha256']:raise ValueError('mind52 weights')
        payload=torch.load(weights,map_location='cpu',weights_only=True)
        if payload['dataset_sha256']!=meta['dataset_sha256'] or payload['feature_sha256']!=FEATURE_SHA:raise ValueError('mind52 payload')
        self.model=Model(meta['hidden']).eval();self.model.load_state_dict(payload['state_dict']);self.model.to(device)
        self.metadata=meta;self.identity=sha(path);self.device=device

    def evaluate(self,values):
        x=np.asarray(values,np.float32)
        if x.ndim!=2 or x.shape[1]!=WIDTH or not np.isfinite(x).all():raise ValueError('mind52 inputs')
        with torch.no_grad():
            tensor=torch.from_numpy(x).to(self.device);raw,pred=self.model.parts(tensor)
            score=(raw+self.model.adjustment(tensor,pred)).cpu().numpy();pred=pred.cpu().numpy()
        if not np.isfinite(score).all() or not np.isfinite(pred).all():raise ValueError('mind52 predictions')
        pred[:,:2]=np.clip(pred[:,:2],-2,2);pred[:,2:]=np.clip(pred[:,2:],0,2);pred[:,[3,4,6,7]]=np.clip(pred[:,[3,4,6,7]],0,1)
        return score,pred

    def score(self,values):return self.evaluate(values)[0]
