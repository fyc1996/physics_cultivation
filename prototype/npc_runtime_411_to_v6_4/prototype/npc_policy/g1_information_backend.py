"""Strict independent78-feature checkpoint, sharing only scoring architecture."""
import json
from pathlib import Path
import time
import warnings
import numpy as np
import torch
from .model import CandidateScorer
from .g1_information_policy import FEATURES,FEATURE_SHA,SCHEMA


class Scorer:
    def __init__(self,path,device='cpu'):
        from .g1_information_dataset import sha,bindings
        self.metadata=json.loads(Path(path).read_text(encoding='utf-8'));m=self.metadata
        if m.get('schema')!='g1-information-checkpoint/0.1' or m.get('feature_schema')!=SCHEMA or m.get('feature_sha256')!=FEATURE_SHA:
            raise ValueError('information checkpoint schema/features')
        if m['sources']!=bindings():raise ValueError('information checkpoint sources')
        file=Path(path).parent/m['checkpoint']
        if sha(file)!=m['checkpoint_sha256']:raise ValueError('information checkpoint digest')
        checkpoint=torch.load(file,map_location='cpu',weights_only=True)
        if (checkpoint['width']!=len(FEATURES) or checkpoint['feature_schema']!=SCHEMA or checkpoint['feature_sha256']!=FEATURE_SHA or
            checkpoint['dataset_manifest_sha256']!=m['dataset_manifest_sha256']):raise ValueError('information checkpoint payload')
        self.model=CandidateScorer(checkpoint['width'],checkpoint['hidden']).eval();self.model.load_state_dict(checkpoint['state_dict'])
        self.model.to(device);self.device=device;self.calls=0;self.seconds=0.

    def score(self,features):
        x=np.asarray(features,np.float32)
        if x.ndim!=2 or x.shape[1]!=len(FEATURES) or not np.isfinite(x).all():raise ValueError('information score features')
        start=time.perf_counter()
        with warnings.catch_warnings(record=True) as seen,torch.no_grad():
            warnings.simplefilter('always');result=self.model(torch.from_numpy(x).to(self.device)).cpu().numpy()
        if any('fall' in str(w.message).lower() or 'not currently supported' in str(w.message).lower() for w in seen):
            raise RuntimeError('information inference fallback')
        if not np.isfinite(result).all():raise ValueError('information nonfinite score')
        self.calls+=1;self.seconds+=time.perf_counter()-start;return result
