"""Outcome-head error on actual selected, observed development-course outcomes."""
import argparse
import json
from pathlib import Path
import numpy as np


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('model','dataset','output'):p.add_argument('--'+key,required=True)
    args=p.parse_args()
    from prototype.npc_policy.model_v54 import Scorer,OUTCOMES
    from prototype.npc_policy.model_v52 import sha
    from prototype.npc_policy.course_v54 import write_json
    model=Scorer(args.model);root=Path(args.dataset);meta=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    if sha(root/'manifest.json')!=model.metadata['dataset_sha256'] or sha(root/'dev.npz')!=meta['files']['dev.npz']:
        raise ValueError('calibration dataset binding')
    with np.load(root/'dev.npz',allow_pickle=False) as archive:data={k:archive[k] for k in archive.files}
    selected=data['offsets'][:-1]+data['selected'];x=data['x'][selected]
    predictions=[]
    for start in range(0,len(x),128):predictions.append(model.evaluate(x[start:start+128])[1]['outcomes'])
    predicted=np.concatenate(predictions)
    controlled=np.ones(len(x),bool)
    for t in meta['splits']['dev']['trajectories']:controlled[t['start']:t['stop']]=t['controlled']
    groups={}
    for name,group in (('all',np.ones(len(x),bool)),('natural',~controlled),('controlled',controlled)):
        heads={}
        for i,key in enumerate(OUTCOMES):
            mask=data['observed'][:,i]&group;y=data['y'][mask,i];pred=predicted[mask,i];error=pred-y
            heads[key]=dict(observed=len(y),positive=int((y>0).sum()),
                mae=float(np.abs(error).mean()) if len(y) else None,rmse=float(np.sqrt((error**2).mean())) if len(y) else None,
                zero_predictor_mae=float(np.abs(y).mean()) if len(y) else None,
                positive_mae=float(np.abs(error[y>0]).mean()) if np.any(y>0) else None,
                prediction_min=float(pred.min()) if len(y) else None,prediction_max=float(pred.max()) if len(y) else None)
        groups[name]=heads
    output=Path(args.output);output.mkdir(parents=True,exist_ok=False)
    write_json(output/'report.json',dict(schema='mind-calibration/0.5.4',model=model.identity,dataset=str(root),groups=groups,
        scope='actual executed development-course choices; not the final neural policy distribution; masked/censored labels excluded',
        units=dict(cash='40 currency',materials='4 medium',theory='160 hours',practice='480 hours',control='100 control',
                   fulfillment='event indicator',failure='event indicator',elapsed_days='days'),raw_predictions_not_clipped=True))


if __name__=='__main__':main()
