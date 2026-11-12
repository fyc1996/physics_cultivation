"""Strict v5.1 artifacts and exact-prefix weight inheritance from trained v5."""

import json
from pathlib import Path

import numpy as np
import torch

from .model import CandidateScorer
from .model_v5 import sha, SOURCE_FILES as OLD_FILES
from .policy_v51 import WIDTH,FEATURE_SHA,SCHEMA

PARENT=Path('prototype/npc_policy/checkpoints/mind-v5-20261120/128x64-seed611.manifest.json')
SOURCE_FILES=OLD_FILES+('prototype/npc_policy/mind_v51.py','prototype/npc_policy/policy_v51.py',
    'prototype/npc_policy/model_v51.py','prototype/npc_policy/course_v51.py','prototype/npc_policy/train_v51.py',
    'prototype/shared_world/mind_runtime_v51.py')


def bindings():return {path:sha(path) for path in SOURCE_FILES}


def inherit(hidden,seed=612):
    from .model_v5 import Scorer as Parent
    parent=Parent(PARENT)
    torch.manual_seed(seed);model=CandidateScorer(WIDTH,list(hidden))
    current=model.state_dict()
    for key,value in parent.model.state_dict().items():
        target=current[key]
        if target.ndim==2:
            if any(a<b for a,b in zip(target.shape,value.shape)):raise ValueError('truncated inheritance')
            target[:value.shape[0],:]=0
            target[:value.shape[0],:value.shape[1]]=value
        else:target[:len(value)]=value
    model.load_state_dict(current)
    return model,dict(parent_manifest=str(PARENT),parent_manifest_sha256=sha(PARENT),
                      parent_checkpoint_sha256=parent.metadata['checkpoint_sha256'])


class Scorer:
    source='NEURAL_INDIVIDUAL_MIND_V51'
    def __init__(self,manifest,device='cpu'):
        path=Path(manifest);meta=json.loads(path.read_text(encoding='utf-8'))
        if (meta.get('schema')!='mind-checkpoint/0.5.1' or meta.get('feature_schema')!=SCHEMA
                or meta.get('feature_sha256')!=FEATURE_SHA or meta.get('width')!=WIDTH):
            raise ValueError('mind51 feature protocol')
        if meta['sources']!=bindings() or sha(meta['parent_manifest'])!=meta['parent_manifest_sha256']:
            raise ValueError('mind51 source identity')
        weights=path.parent/meta['checkpoint']
        if sha(weights)!=meta['checkpoint_sha256']:raise ValueError('mind51 weight identity')
        payload=torch.load(weights,map_location='cpu',weights_only=True)
        if payload['feature_sha256']!=FEATURE_SHA or payload['dataset_sha256']!=meta['dataset_sha256']:
            raise ValueError('mind51 payload identity')
        self.model=CandidateScorer(WIDTH,meta['hidden']).eval()
        self.model.load_state_dict(payload['state_dict']);self.model.to(device)
        self.metadata=meta;self.identity=sha(path);self.device=device
    def score(self,values):
        values=np.asarray(values,np.float32)
        if values.ndim!=2 or values.shape[1]!=WIDTH or not np.isfinite(values).all():raise ValueError('mind51 inputs')
        with torch.no_grad():result=self.model(torch.from_numpy(values).to(self.device)).cpu().numpy()
        if result.shape!=(len(values),) or not np.isfinite(result).all():raise ValueError('mind51 predictions')
        return result
