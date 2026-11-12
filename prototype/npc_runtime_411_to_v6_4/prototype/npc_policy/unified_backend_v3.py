"""One scorer for all admitted goals; no hidden rule or legacy-net fallback."""
import copy,json,time,warnings
from pathlib import Path
import numpy as np
import torch
from .model import CandidateScorer
from . import unified_policy_v3 as policy
from .unified_dataset_v3 import bindings,sha


class Scorer:
    def __init__(self,path,device='cpu'):
        path=Path(path);m=json.loads(path.read_text(encoding='utf-8'));self.metadata=m
        if m.get('schema')!='unified-checkpoint/0.3' or m.get('feature_schema')!=policy.SCHEMA or m.get('feature_sha256')!=policy.FEATURE_SHA:raise ValueError('unified checkpoint protocol')
        if m['sources']!=bindings() or any(sha(n)!=h for n,h in m['inference_sources'].items()):raise ValueError('unified checkpoint sources')
        file=path.parent/m['checkpoint']
        if sha(file)!=m['checkpoint_sha256']:raise ValueError('unified checkpoint hash')
        payload=torch.load(file,map_location='cpu',weights_only=True)
        if (payload['width']!=len(policy.FEATURES) or payload['feature_schema']!=policy.SCHEMA or payload['feature_sha256']!=policy.FEATURE_SHA or payload['dataset_manifest_sha256']!=m['dataset_manifest_sha256']):raise ValueError('unified checkpoint payload')
        self.model=CandidateScorer(payload['width'],payload['hidden']).eval();self.model.load_state_dict(payload['state_dict']);self.model.to(device)
        self.device=device;self.calls=0;self.seconds=0.

    def score(self,x):
        x=np.asarray(x,np.float32)
        if x.ndim!=2 or x.shape[1]!=len(policy.FEATURES) or not np.isfinite(x).all():raise ValueError('unified score shape/nonfinite')
        started=time.perf_counter()
        with warnings.catch_warnings(record=True) as seen,torch.no_grad():
            warnings.simplefilter('always');scores=self.model(torch.from_numpy(x).to(self.device)).cpu().numpy()
        if any('fall' in str(w.message).lower() or 'not currently supported' in str(w.message).lower() for w in seen):raise RuntimeError('unified inference fallback')
        if scores.shape!=(len(x),) or not np.isfinite(scores).all():raise ValueError('unified score result')
        self.calls+=1;self.seconds+=time.perf_counter()-started;return scores


def choose(view,pref,plans,backend=None):
    c=policy.options(view,pref,plans)
    if len(c)==1:
        index=0;source='PROGRAM_INACTIVE_OR_SINGLE';x=scores=[]
    elif backend is None:
        scores,_=policy.targets(view,pref,plans,c);index=int(np.argmax(scores));source='RULE_UNIFIED_RUBRIC_V3';x=[]
    else:
        x=policy.encode(view,pref,plans,c);scores=np.asarray(backend.score(x),np.float32)
        if scores.shape!=(len(c),) or not np.isfinite(scores).all():raise ValueError('unified invalid model result; no fallback')
        index=int(np.argmax(scores));source='UNIFIED_NEURAL_POLICY_V3'
    chosen=policy.select(view,pref,plans,c,c[index]['id'])
    return chosen,dict(source=source,feature_schema=policy.SCHEMA,selected_id=chosen['id'],selected=index,domain=chosen['domain'],
        candidate_ids=[q['id'] for q in c],features=x.tolist() if isinstance(x,np.ndarray) else x,
        scores=scores.tolist() if isinstance(scores,np.ndarray) else scores,model_fallback=False)
