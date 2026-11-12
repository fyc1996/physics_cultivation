"""Predeclared development-world selection on actual physical progress."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
from prototype.npc_policy.dataset_v5 import dump
from prototype.npc_policy.goals_v53 import measure,stock
from prototype.npc_policy.model_v53 import Scorer
from ..mind_runtime_v53 import MindRuntime


def physical(runtime):
    return {a:deepcopy(runtime.context(a)['observation']) for a in runtime.minds}


def progress(before,after,events):
    keys=('learning.theory','learning.practice','growth.advance')
    metrics={k:sum(max(0,measure(k,after[a])-measure(k,before[a])) for a in before)/len(before) for k in keys}
    metrics['control']=sum(max(0,(after[a]['self']['control']-before[a]['self']['control'])/100) for a in before)/len(before)
    metrics['money']=sum(min(1,max(0,(after[a]['self']['money']-before[a]['self']['money'])/10)) for a in before)/len(before)
    metrics['trade']=min(1,sum(e['kind']=='Traded' for e in events)/len(before))
    # Fixed dimensionless weights, registered before candidate fitting.
    metrics['score']=sum(metrics[k] for k in keys)+.25*metrics['control']+.25*metrics['money']+.25*metrics['trade']
    return metrics


def compare(manifests,root,dataset):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    initials=json.loads((Path(dataset)/'validation-initial.json').read_text(encoding='utf-8'));results=[]
    for manifest in manifests:
        scorer=Scorer(manifest);worlds=[]
        for seed,saved in initials.items():
            runtime=MindRuntime.restore(saved,None);runtime.scorer=scorer;runtime.planner=scorer
            before=physical(runtime);cursor=len(runtime.world.state['events']);actions=Counter();start=runtime.world.state['now']
            for row in runtime.iter_run(256,180*86400):actions[row['action']['verb']]+=1
            m=progress(before,physical(runtime),runtime.world.state['events'][cursor:])
            worlds.append(dict(seed=int(seed),elapsed=runtime.world.state['now']-start,actions=dict(actions),**m))
        results.append(dict(manifest=str(manifest),worlds=worlds))
    for index,(seed,saved) in enumerate(initials.items()):
        common=min(r['worlds'][index]['elapsed'] for r in results)
        for result in results:
            full=result['worlds'][index]
            if full['elapsed']==common:matched=full
            else:
                scorer=Scorer(result['manifest']);r=MindRuntime.restore(saved,None);r.scorer=scorer;r.planner=scorer
                before=physical(r);cursor=len(r.world.state['events'])
                for _ in r.iter_run(256,common):pass
                if r.world.state['now']-saved['runtime']['world']['now']!=common:raise ValueError('development common cutoff not reached')
                matched=progress(before,physical(r),r.world.state['events'][cursor:])
            result['worlds'][index]=dict(full=full,common_seconds=common,matched=matched)
    for result in results:
        result['score']=sum(w['matched']['score'] for w in result['worlds'])/len(initials)
        dump(root/(Path(result['manifest']).stem+'.json'),result)
        print('development '+json.dumps(result),flush=True)
    return results
