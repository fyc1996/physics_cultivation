"""Actual DirectML inference prototype sharing the audited personal adapter.

This is a PyTorch/DirectML GPU backend, not a native ORT DirectML claim. The
native CPU runtime remains loaded for baseline compatibility and audit replay.
"""
import json
from pathlib import Path
import time
import warnings

import numpy as np
import torch
import torch_directml

from .backend import NativePolicyBackend
from .model import CandidateScorer
from .dataset import sha,dump,read_rows
from .contracts import DecisionRequest
from .encoding import encode_requests


class GpuPolicyBackend(NativePolicyBackend):
    def __init__(self,metadata_path):
        started=time.perf_counter();super().__init__(metadata_path)
        self.device=torch_directml.device(0)
        run_path=Path(self.metadata['training_run_manifest'])
        checkpoint_path=run_path.parent/(self.manifest.model_id+'.pt')
        if sha(checkpoint_path)!=self.metadata['checkpoint_sha256']:raise ValueError('GPU checkpoint digest')
        checkpoint=torch.load(checkpoint_path,map_location='cpu',weights_only=True)
        self.cpu_model=CandidateScorer(checkpoint['width'],checkpoint['hidden']).eval()
        self.cpu_model.load_state_dict(checkpoint['state_dict'])
        self.gpu_model=CandidateScorer(checkpoint['width'],checkpoint['hidden']).eval()
        self.gpu_model.load_state_dict(checkpoint['state_dict']);self.gpu_model.to(self.device)
        self.device_name=torch_directml.device_name(0).rstrip('\x00')
        self.load_ms=(time.perf_counter()-started)*1000

    def score(self,features):
        if not self.enabled or not self.handle:raise RuntimeError('GPU policy disabled')
        x=np.asarray(features,dtype=np.float32,order='C')
        if x.ndim!=2 or x.shape[1]!=self.manifest.feature_count or not np.isfinite(x).all():
            raise ValueError('invalid GPU features')
        with warnings.catch_warnings(record=True) as seen,torch.no_grad():
            warnings.simplefilter('always')
            scores=self.gpu_model(torch.from_numpy(x).to(self.device)).cpu().numpy()
        unsupported=[str(w.message) for w in seen if 'fall' in str(w.message).lower() or
                     'not currently supported' in str(w.message).lower()]
        if unsupported:raise RuntimeError('GPU inference fallback: '+str(unsupported))
        if not np.isfinite(scores).all():raise ValueError('nonfinite GPU scores')
        return scores

    def choose_batch(self,requests,contexts=None):
        result=super().choose_batch(requests,contexts)
        self.calls[-1]['actual_backend']='torch_directml_gpu'
        self.calls[-1]['device_name']=self.device_name
        return result


def encode_benchmark_inputs(backend,requests,contexts):
    return backend.encode(requests,contexts if backend.requires_feedback else None)


def benchmark(model,trajectory,output,repeats=20):
    torch.set_num_threads(2)
    requests=[];contexts=[]
    for row in read_rows(trajectory):
        if row['phase']=='cold_start':
            requests.append(DecisionRequest.from_dict(row['request']));contexts.append(row.get('feedback_context'))
        if len(requests)>=500:break
    if len(requests)<500:raise ValueError('need actual 500-person cold input')
    with GpuPolicyBackend(model) as backend:
        result={'gpu_device':backend.device_name,'gpu_load_ms':backend.load_ms,'repeats':repeats,
                'same_weights':backend.metadata['checkpoint_sha256'],'model_sha256':backend.manifest.model_sha256,
                'cpu_native':'C++ ORT single intra/inter thread','gpu':'PyTorch DirectML, not native ORT GPU',
                'rendering_included':False,'batches':[]}
        for n in (1,16,64,500):
            t=time.perf_counter();encoded=encode_benchmark_inputs(backend,requests[:n],contexts[:n])
            encode_ms=(time.perf_counter()-t)*1000
            x=encoded.features
            native=NativePolicyBackend.score(backend,x)
            actual=backend.score(x)
            if not np.allclose(native,actual,atol=1e-4,rtol=1e-4):raise ValueError('GPU/native score parity')
            np_cpu=torch.from_numpy(x)
            times={'cpp_ort_cpu':[],'torch_cpu':[],'torch_directml_gpu_transfer_output_included':[]}
            for iteration in range(repeats+5):
                for name,operation in (
                    ('cpp_ort_cpu',lambda:NativePolicyBackend.score(backend,x)),
                    ('torch_cpu',lambda:backend.cpu_model(np_cpu).detach().numpy()),
                    ('torch_directml_gpu_transfer_output_included',lambda:backend.score(x))):
                    started=time.perf_counter()
                    with torch.no_grad():operation()
                    elapsed=(time.perf_counter()-started)*1000
                    if iteration>=5:times[name].append(elapsed)
            from .evaluate import quantiles
            result['batches'].append({'people':n,'candidate_rows':len(x),'encoding_ms_single':encode_ms,
                                      'max_score_error':float(np.abs(native-actual).max()),
                                      **{k:quantiles(v) for k,v in times.items()}})
    dump(output,result)
    return result


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--model',required=True);p.add_argument('--trajectory',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();print(json.dumps(benchmark(a.model,a.trajectory,a.output),ensure_ascii=False))
