"""Self-induced shared trajectories with independent rule/historical opponents."""
import argparse
import json
import hashlib
from pathlib import Path

from .backend import NativePolicyBackend
from .teacher import HeuristicBackend,annotate,CURRENT_RUBRIC
from .contracts import DecisionRequest,PolicyManifest
from .dataset import collect_episode,pack_episodes,dump


class MixtureBackend:
    name='policy_mixture'
    def __init__(self,current,historical,seed):
        self.seed=seed
        self.current=NativePolicyBackend(current)
        self.historical=NativePolicyBackend(historical)
        self.rule=HeuristicBackend(seed=seed,explore=True)
        self.metadata={'mixture':'probability half current, quarter historical, quarter independent rule',
                       'assignment':'seeded hash independent of holdings/profile; no fixed i%4 roles','assignment_seed':seed,
                       'current':self.current.metadata,'historical':self.historical.metadata}

    @property
    def world_ref(self):return self.current.world_ref
    @world_ref.setter
    def world_ref(self,value):
        self.current.world_ref=value+'/current'
        self.historical.world_ref=value+'/historical'
        self.rule.world_ref=value+'/rule'

    @property
    def calls(self):return self.current.calls+self.historical.calls

    @property
    def model_manifest_paths(self):return [str(self.current.metadata_path),str(self.historical.metadata_path)]

    @property
    def requires_feedback(self):return self.current.requires_feedback or self.historical.requires_feedback

    def set_feedback_provider(self,provider):
        self.current.set_feedback_provider(provider);self.historical.set_feedback_provider(provider)

    def role_for(self,actor):
        code=int.from_bytes(hashlib.sha256(f'{self.seed}:{actor}:policy-source-v2'.encode()).digest()[:8],'little')%4
        return code if code<2 else 2

    def choose_many(self,people_and_options):
        result=[None]*len(people_and_options)
        for backend,role in ((self.rule,0),(self.historical,1),(self.current,2)):
            ids=[i for i,(p,c) in enumerate(people_and_options) if
                 self.role_for(p['id'])==role]
            if ids:
                choices=backend.choose_many([people_and_options[i] for i in ids])
                for i,choice in zip(ids,choices):result[i]=choice
        return result

    def close(self):self.current.close();self.historical.close()


def aggregate_failures(run_refs,annotation_version,base_dataset,output,current,historical,iteration):
    if annotation_version!=CURRENT_RUBRIC:raise ValueError('current rubric version required')
    base_dataset=Path(base_dataset);output=Path(output)
    if output.exists() and any(output.iterdir()):raise ValueError('aggregate output exists')
    output.mkdir(parents=True,exist_ok=True)
    base=json.loads((base_dataset/'manifest.json').read_text(encoding='utf-8'))
    episodes=[json.loads(Path(p).read_text(encoding='utf-8')) for p in base['episodes']]
    new=[]
    for index,(population,seed,root) in enumerate(((32,101,'sp1-train-0001'),(128,104,'sp1-train-0004'),(500,105,'sp1-train-0005'))):
        mix=MixtureBackend(current,historical,seed+iteration*100)
        try:
            episode=collect_episode({'population':population,'seed':seed,'group':root,'split':'train',
                'scarcity':(1,4,8)[index],'preference_shift':(0,-40,20)[index],'message_delay':(0,2,0)[index],
                'rounds':24,'output':str(output/'episodes'/f'{root}-iteration{iteration}')},mix)
        finally:mix.close()
        if episode['status']!='complete' or episode['correctness_errors']:raise ValueError('self rollout failed')
        new.append(episode)
        print(json.dumps({'event':'self_rollout','iteration':iteration,'group':root,
                          'decisions':episode['decisions'],'network_actors':episode['network_coverage']}),flush=True)
    for run in run_refs:
        extra=json.loads(Path(run).read_text(encoding='utf-8'))
        if extra['split']!='train':raise ValueError('do not aggregate validation/blind outcomes into training')
        new.append(extra)
    manifest=PolicyManifest.from_dict(base['policy_manifest'])
    result=pack_episodes(episodes+new,output,manifest,relabel=True,maximum_effective_decisions=32000)
    result['lineage']={'base_dataset':str(base_dataset),'iteration':iteration,'current_model':str(current),
                       'historical_model':str(historical),'new_worlds':[e['path'] for e in new],
                       'new_label_rubric':annotation_version,'blind_test_opened':False}
    dump(output/'manifest.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--base-dataset',required=True);p.add_argument('--output',required=True)
    p.add_argument('--current',required=True);p.add_argument('--historical',required=True);p.add_argument('--iteration',type=int,required=True)
    a=p.parse_args();aggregate_failures([],CURRENT_RUBRIC,a.base_dataset,a.output,a.current,a.historical,a.iteration)
