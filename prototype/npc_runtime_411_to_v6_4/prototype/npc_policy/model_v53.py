"""Inherited policy with masked personal-outcome forecasts used in new ranking."""

import json
from pathlib import Path

import numpy as np
import torch
from torch import nn

from .model import CandidateScorer
from .model_v52 import SOURCE_FILES as OLD_FILES,sha
from .policy_v53 import WIDTH,FEATURES,FEATURE_SHA,SCHEMA
from .outcomes_v53 import NAMES

PARENT=Path('prototype/npc_policy/checkpoints/mind-v52-20261120/256x128-seed613.manifest.json')
SOURCE_FILES=OLD_FILES+tuple('prototype/npc_policy/'+name+'_v53.py' for name in ('goals','outcomes','mind','policy','model','course','train'))+('prototype/shared_world/mind_runtime_v53.py','prototype/shared_world/mind_initial_v53.py','prototype/shared_world/tools/develop_mind_v53.py')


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
        from .model_v52 import Model as ParentModel
        legacy=ParentModel.adjustment(x[...,:263],pred[...,:8])
        field=lambda name:x[...,FEATURES.index(name)]
        # Future state progress is distinct from immediate consequences.
        goal=pred[...,10].clamp(-1,1)
        practice=pred[...,11].clamp(0,1)*field('objective_learning.practice')
        control=pred[...,12].clamp(0,1)*field('control_action')
        value=2*(.3+field('interest_learning'))*(goal+practice)+field('value_cultivation')*control
        return legacy+field('v53_present')*.7*value

    def forward(self,x):
        score,pred=self.parts(x);return score+self.adjustment(x,pred)


def inherit(hidden,seed=614):
    from .model_v52 import Scorer as Parent
    parent=Parent(PARENT);torch.manual_seed(seed);model=Model(hidden);state=model.state_dict()
    for key,value in parent.model.state_dict().items():
        target=state[key]
        if any(a<b for a,b in zip(target.shape,value.shape)):raise ValueError('mind53 truncation')
        if target.ndim==2:
            target[:value.shape[0],:]=0;target[:value.shape[0],:value.shape[1]]=value
        else:
            target[:len(value)]=value
    model.load_state_dict(state)
    return model,dict(parent_manifest=str(PARENT),parent_manifest_sha256=sha(PARENT),parent_checkpoint_sha256=parent.metadata['checkpoint_sha256'])



class Scorer:
    source='NEURAL_INDIVIDUAL_MIND_V53'
    def __init__(self,manifest,device='cpu'):
        path=Path(manifest);meta=json.loads(path.read_text(encoding='utf-8'))
        if meta.get('schema')!='mind-checkpoint/0.5.3' or meta.get('feature_sha256')!=FEATURE_SHA or meta.get('width')!=WIDTH:
            raise ValueError('mind53 feature protocol')
        if meta['sources']!=bindings() or sha(meta['parent_manifest'])!=meta['parent_manifest_sha256']:raise ValueError('mind53 sources')
        weights=path.parent/meta['checkpoint']
        if sha(weights)!=meta['checkpoint_sha256']:raise ValueError('mind53 weights')
        payload=torch.load(weights,map_location='cpu',weights_only=True)
        if payload['dataset_sha256']!=meta['dataset_sha256'] or payload['feature_sha256']!=FEATURE_SHA:raise ValueError('mind53 payload')
        self.model=Model(meta['hidden']).eval();self.model.load_state_dict(payload['state_dict']);self.model.to(device)
        self.metadata=meta;self.identity=sha(path);self.device=device

    def evaluate(self,values):
        x=np.asarray(values,np.float32)
        if x.ndim!=2 or x.shape[1]!=WIDTH or not np.isfinite(x).all():raise ValueError('mind53 inputs')
        with torch.no_grad():
            tensor=torch.from_numpy(x).to(self.device);raw,pred=self.model.parts(tensor)
            score=(raw+self.model.adjustment(tensor,pred)).cpu().numpy();pred=pred.cpu().numpy()
        if not np.isfinite(score).all() or not np.isfinite(pred).all():raise ValueError('mind53 predictions')
        future=pred[:,10].copy()
        pred[:,:2]=np.clip(pred[:,:2],-2,2);pred[:,2:]=np.clip(pred[:,2:],0,2);pred[:,[3,4,6,7,8,9,11,12]]=np.clip(pred[:,[3,4,6,7,8,9,11,12]],0,1)
        pred[:,10]=np.clip(future,-1,1)
        return score,pred

    def score(self,values):return self.evaluate(values)[0]
