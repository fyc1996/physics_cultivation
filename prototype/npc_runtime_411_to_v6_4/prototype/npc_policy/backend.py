"""Native ONNX policy adapter; real calls/rows and personal bindings are logged."""
import ctypes as C
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from .contracts import PolicyManifest, DecisionResult, validate_batch, validate_result
from .encoding import encode_requests, project_request, SPEC
from .dataset import sha

ROOT=Path(__file__).resolve().parents[2]


class NativePolicyBackend:
    name='policy_network'

    def __init__(self,metadata_path):
        self.metadata_path=Path(metadata_path).resolve()
        self.metadata=json.loads(self.metadata_path.read_text(encoding='utf-8'))
        self.manifest=PolicyManifest.from_dict(self.metadata['policy_manifest'])
        self.manifest.require_deployable()
        from .feature_registry import spec_for,FEEDBACK_SCHEMA
        self.feature_spec=spec_for(self.manifest.feature_schema)
        self.requires_feedback=self.manifest.feature_schema==FEEDBACK_SCHEMA
        self.feedback_provider=None
        if self.requires_feedback:
            from .feedback import CONTEXT_SCHEMA
            if self.metadata.get('feedback_context_schema')!=CONTEXT_SCHEMA:raise ValueError('feedback context contract missing')
        if self.metadata['feature_sha256']!=self.feature_spec['sha256']:raise ValueError('feature layout digest mismatch')
        self.model_path=self.metadata_path.parent/self.metadata['model_file']
        if sha(self.model_path)!=self.manifest.model_sha256:raise ValueError('model digest mismatch')
        runtime=ROOT/'prototype/policy_learning/.venv/Lib/site-packages/onnxruntime/capi/onnxruntime.dll'
        self.dll=C.CDLL(str(ROOT/'prototype/npc_policy/build/policy_ort.dll'))
        self.dll.policy_open.argtypes=[C.c_wchar_p]*3;self.dll.policy_open.restype=C.c_void_p
        self.dll.policy_error.restype=C.c_char_p
        self.dll.policy_score.argtypes=[C.c_void_p,C.POINTER(C.c_float),C.c_int,C.c_int,C.POINTER(C.c_float)]
        self.dll.policy_close.argtypes=[C.c_void_p]
        self.handle=self.dll.policy_open(str(self.model_path),str(self.metadata_path),str(runtime))
        if not self.handle:raise RuntimeError(self.dll.policy_error().decode())
        self.calls=[];self.enabled=True;self.world_ref='unspecified'
        self.configure_selection()

    def configure_selection(self,mode='argmax-v1',seed=0):
        from .selection import validate_settings
        validate_settings(mode,seed)
        self.selection_mode=mode;self.policy_seed=seed

    def score(self,features):
        if not self.enabled or not self.handle:raise RuntimeError('network is disabled/closed')
        x=np.asarray(features,dtype=np.float32,order='C')
        if x.ndim!=2 or x.shape[1]!=self.manifest.feature_count:raise ValueError('feature width')
        out=np.empty(x.shape[0],np.float32)
        ok=self.dll.policy_score(self.handle,x.ctypes.data_as(C.POINTER(C.c_float)),len(x),x.shape[1],out.ctypes.data_as(C.POINTER(C.c_float)))
        if not ok:raise RuntimeError(self.dll.policy_error().decode())
        return out

    def set_feedback_provider(self,provider):self.feedback_provider=provider

    def encode(self,requests,contexts=None):
        from .feature_registry import encode
        return encode(requests,self.manifest,contexts)

    def choose_batch(self,requests,contexts=None):
        started=time.perf_counter()
        encoded=self.encode(requests,contexts)
        encoded_at=time.perf_counter();scores=self.score(encoded.features);inferred_at=time.perf_counter()
        call_id=f'{self.world_ref}/native-batch-{len(self.calls)+getattr(self,"call_offset",0)}'
        record={'call_id':call_id,'actual_backend':'cpp_onnxruntime_cpu','model_sha256':self.manifest.model_sha256,
                'feature_sha256':self.feature_spec['sha256'],'input_sha256':hashlib.sha256(encoded.features.tobytes()).hexdigest(),
                'bindings':[list(b[:3]) for b in encoded.bindings],'offsets':encoded.offsets.tolist(),
                'scores':scores.tolist(),'encoding_ms':(encoded_at-started)*1000,
                'inference_ms':(inferred_at-encoded_at)*1000}
        if self.requires_feedback:
            from .feature_registry import context_digest
            record['feedback_bindings']=[context_digest(c) for c in contexts]
        from .selection import select
        results=[];record['selections']=[]
        for i,req in enumerate(requests):
            lo,hi=encoded.offsets[i:i+2]
            choice,proof=select(scores[lo:hi],req.actor_id,req.k_version,req.at,
                                mode=self.selection_mode,seed=self.policy_seed)
            record['selections'].append(proof)
            result=DecisionResult(req.request_id,req.actor_id,req.k_version,choice,'policy_network','NETWORK_NEW',
                self.manifest.model_id,(time.perf_counter()-started)*1000,call_id=call_id,
                model_sha256=self.manifest.model_sha256,feature_schema=self.manifest.feature_schema)
            validate_result(req,result,self.manifest);results.append(result)
        record['decoding_ms']=(time.perf_counter()-inferred_at)*1000
        self.calls.append(record)
        return results

    def choose_many(self,people_and_options):
        requests=[project_request(p['K'],p['preferences'],
                    f"{self.world_ref}:{p['id']}:{p['K']['version']}",options,p.get('goal'),p.get('plan'))
                  for p,options in people_and_options]
        if self.requires_feedback and self.feedback_provider is None:raise ValueError('personal feedback provider required')
        contexts=[self.feedback_provider(req) for req in requests] if self.requires_feedback else None
        results=self.choose_batch(requests,contexts)
        return [{**r.to_dict(),'request':req.to_dict(),'response':{'choice':r.choice},'selection':proof}
                for r,req,proof in zip(results,requests,self.calls[-1]['selections'])]

    def choose(self,view,options,preferences,goal):
        return self.choose_many([({'id':view['actor'],'K':view,'preferences':preferences,'goal':goal,'plan':None},options)])[0]

    def close(self):
        if getattr(self,'handle',None):self.dll.policy_close(self.handle);self.handle=None

    def __enter__(self):return self
    def __exit__(self,*args):self.close()
