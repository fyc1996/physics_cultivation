"""Post-selection outcome diagnostics and explicit neural negotiation controls."""

import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
import torch

from prototype.npc_policy.course_v53 import load
from prototype.npc_policy.dataset_v5 import dump
from prototype.npc_policy.model_v53 import Scorer,sha
from prototype.npc_policy.outcomes_v53 import NAMES
from ..mind_initial_v52 import world
from ..mind_runtime_v53 import MindRuntime


def run(model,dataset,output):
    torch.set_num_threads(1);scorer=Scorer(model);data,_=load(dataset,'validation')
    if sha(Path(dataset)/'manifest.json')!=scorer.metadata['dataset_sha256']:raise ValueError('forecast dataset identity')
    indices=np.flatnonzero(data['observed'].any(-1));x=data['x'][indices];y=data['y'][indices];mask=data['observed'][indices]
    predictions=[]
    with torch.no_grad():
        for start in range(0,len(x),256):predictions.append(scorer.model.parts(torch.from_numpy(x[start:start+256]))[1].numpy())
    pred=np.concatenate(predictions);metrics={}
    for i,name in enumerate(NAMES):
        known=mask[:,i];nonzero=known&(np.abs(y[:,i])>.01);error=(pred[:,i]-y[:,i])**2
        metrics[name]=dict(observed=int(known.sum()),nonzero=int(nonzero.sum()),mse=float(error[known].mean()),
            zero_predictor_mse=float((y[known,i]**2).mean()),nonzero_mse=float(error[nonzero].mean()) if nonzero.any() else None,
            nonzero_zero_predictor_mse=float((y[nonzero,i]**2).mean()) if nonzero.any() else None)
    root=Path(output);root.mkdir(parents=True,exist_ok=False);negotiations=[]
    for price in (4,12,20):
        for quantity in (1,4):
            for days in (1,7):
                runtime=MindRuntime(world(85030,'surplus'),scorer)
                stocks={a:sum(r['quantity'] for r in runtime.world.observe(a)['inventory'] if r['item']=='res.medium_g1') for a in runtime.minds}
                seller=max(stocks,key=stocks.get);buyer=min(stocks,key=stocks.get)
                request=runtime.world.command('control.request',buyer,'buy_request',to=seller,item='res.medium_g1',quantity=quantity,price=price,ttl=days*86400)
                if not request['accepted']:raise ValueError('controlled request invalid')
                initial=runtime.checkpoint();event=len(runtime.world.state['events']);row=runtime._decide(seller)
                result=dict(price=price,quantity=quantity,ttl_days=days,action=row['action'],objective=row['objective'],receipt=row.get('receipt'),
                    traded=sum(e['kind']=='Traded' for e in runtime.world.state['events'][event:]))
                negotiations.append(result);dump(root/f'{price}-{quantity}-{days}.json',dict(initial=initial,row=row,final=runtime.checkpoint()))
    report=dict(schema='mind-neural-controlled/0.5.3',model_manifest_sha256=scorer.identity,dataset_sha256=scorer.metadata['dataset_sha256'],
        selected_before_controls=True,not_used_for_selection=True,outcome_validation=metrics,
        outcomes_are_personal_on_policy_windows_not_causal_effects=True,negotiations=negotiations,
        action_counts=dict(Counter(r['action']['verb'] for r in negotiations)),controlled_fixtures_not_natural=True)
    dump(root/'report.json',report);print(json.dumps(report),flush=True);return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('model','dataset','output'):parser.add_argument('--'+key,required=True)
    run(**vars(parser.parse_args()))
