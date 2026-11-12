"""Strict G1 checkpoint adapter; no fallback and no World access."""
import json
from pathlib import Path
import time
import warnings

import numpy as np
import torch
from .g1_contract import FEATURES,FEATURE_SHA,SCHEMA
from .model import CandidateScorer


class Scorer:
    def __init__(self,manifest,device='cpu'):
        from .g1_dataset import sha,bindings
        self.path=Path(manifest);self.metadata=json.loads(self.path.read_text(encoding='utf-8'))
        m=self.metadata
        if m.get('schema')!='g1-checkpoint/0.1' or m.get('feature_schema')!=SCHEMA or m.get('feature_sha256')!=FEATURE_SHA:
            raise ValueError('G1 model manifest/schema/features')
        if m['sources']!=bindings():raise ValueError('G1 model source bindings')
        path=self.path.parent/m['checkpoint']
        if sha(path)!=m['checkpoint_sha256']:raise ValueError('G1 checkpoint digest')
        checkpoint=torch.load(path,map_location='cpu',weights_only=True)
        if checkpoint['width']!=len(FEATURES) or checkpoint['feature_sha256']!=FEATURE_SHA or checkpoint['feature_schema']!=SCHEMA:
            raise ValueError('G1 checkpoint encoding binding')
        if checkpoint['dataset_manifest_sha256']!=m['dataset_manifest_sha256']:raise ValueError('G1 checkpoint dataset binding')
        self.device=device;self.model=CandidateScorer(checkpoint['width'],checkpoint['hidden']).eval()
        self.model.load_state_dict(checkpoint['state_dict']);self.model.to(device)
        self.calls=0;self.seconds=0.

    def score(self,features):
        x=np.asarray(features,dtype=np.float32)
        if x.ndim!=2 or x.shape[1]!=len(FEATURES) or not np.isfinite(x).all():raise ValueError('G1 inference features')
        started=time.perf_counter()
        with warnings.catch_warnings(record=True) as seen,torch.no_grad():
            warnings.simplefilter('always');scores=self.model(torch.from_numpy(x).to(self.device)).cpu().numpy()
        if any('fall' in str(w.message).lower() or 'not currently supported' in str(w.message).lower() for w in seen):
            raise RuntimeError('G1 inference fallback warning')
        if not np.isfinite(scores).all():raise ValueError('G1 nonfinite score')
        self.calls+=1;self.seconds+=time.perf_counter()-started
        return scores
