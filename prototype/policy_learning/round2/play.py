"""Run real CPU/GPU-trained ONNX policies through PL2's same frozen executor."""
import argparse
import json
import numpy as np
from experiment import ROOT,Environment,initialize,candidates,encode,make_scenario
from cases import diagnostic_cases
from learning import NativeScorer,dump


def run(model,case,seed):
    s=make_scenario(seed) if case=='random' else next(s for name,s,_ in diagnostic_cases() if name==case)
    path=ROOT/('gpu/selected.onnx' if model=='gpu' else 'artifacts/selected.onnx')
    trace=[]
    with NativeScorer(path) as net,Environment() as e:
        v,h=initialize(e,s)
        for turn in range(3):
            cs=candidates(v);scores=net.score(np.asarray(encode(v,cs),dtype='float32'));idx=int(scores.argmax())
            after=e.step(cs[idx]);out=e.finish()
            record=dict(seed=s['seed'],version=v['version'],source=f'{model}_trained_native_ONNX',turn=turn,
                        view=v,candidates=cs,scores=scores.tolist(),selected=idx,observed_after=after,outcome=out,execution_debug=e.debug())
            trace.append(record)
            print(json.dumps(dict(turn=turn,chosen=cs[idx],outcome=out),ensure_ascii=False),flush=True)
            if turn==2 or after['feedback']=='no_delivery':break
            v=e.request(2+turn,8+turn*2,40+turn*20)
    dump(ROOT/f'artifacts/play_{model}_{case}.json',dict(initialization=s,prior_experiences=h,trace=trace))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',choices=['cpu','gpu'],default='cpu');p.add_argument('--case',default='safe_income');p.add_argument('--seed',type=int,default=33000000)
    a=p.parse_args();run(a.model,a.case,a.seed)
