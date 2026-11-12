"""Explicit neural capability controls; these are not natural-world playthroughs."""

import argparse
import gzip
import json
from pathlib import Path

import torch

from prototype.npc_policy.dataset_v5 import dump
from prototype.npc_policy.model_v51 import Scorer
from prototype.npc_policy.mind_v5 import message
from ..mind_runtime_v51 import MindRuntime
from ..open_sandbox import sandbox
from ..open_work import current_work


def run(model,output):
    root=Path(output);root.mkdir(parents=True,exist_ok=False);torch.set_num_threads(1);scorer=Scorer(model);rows=[]
    runtime=MindRuntime(sandbox(81012,'scarce'),scorer)
    buyer=next(a for a in runtime.minds if not runtime.context(a)['observation']['routes']['medium_lots'])
    seller=next(a for a in runtime.minds if runtime.context(a)['observation']['routes']['medium_lots'])
    lot=next(iter(runtime.context(seller)['observation']['routes']['medium_lots']))
    request=runtime.world.command('controlled.request',buyer,'buy_request',to=seller,item='res.medium_g1',quantity=4,price=4,ttl=86400)
    runtime.world.command('controlled.counter',seller,'buy_respond',request=request['reference'],decision='counter',lot=lot,price=8)
    dump(root/'counter-initial.json',runtime.checkpoint());row=runtime._decide(buyer);rows.append(row)
    counter=dict(seed=81012,buyer=buyer,action=row['action'],receipt=row.get('receipt'),
                 traded=sum(e['kind']=='Traded' for e in runtime.world.state['events']))
    dump(root/'counter-final.json',runtime.checkpoint())
    runtime=MindRuntime(sandbox(81014,'ready'),scorer);actor='actor.0'
    lot=runtime.world.observe(actor)['inventory'][0]['id'];runtime.world.command('controlled.work',actor,'read_label',lot=lot)
    before=current_work(runtime.world.observe(actor))
    runtime.world.command('controlled.question','actor.1','say',to=actor,text=message('ask','stock'))
    dump(root/'busy-initial.json',runtime.checkpoint());row=runtime._decide(actor);rows.append(row);after=current_work(runtime.world.observe(actor))
    runtime.world.advance(before['due']-runtime.world.state['now'])
    ends=[e for e in runtime.world.state['events'] if e.get('work')==before['id']]
    busy=dict(seed=81014,action=row['action'],receipt=row.get('receipt'),work_before=before,work_after=after,
              preserved=before==after,job_finished=current_work(runtime.world.observe(actor)) is None,work_events=ends)
    dump(root/'busy-final.json',runtime.checkpoint())
    report=dict(schema='mind-neural-controlled/0.5.1',model_manifest_sha256=scorer.identity,
                controlled_fixtures_not_natural=True,counterproposal=counter,busy_message=busy)
    dump(root/'report.json',report)
    with gzip.open(root/'trace.jsonl.gz','wt',encoding='utf-8') as stream:
        for row in rows:stream.write(json.dumps(row)+'\n')
    print(json.dumps(report),flush=True)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--model',required=True);parser.add_argument('--output',required=True)
    run(**vars(parser.parse_args()))
