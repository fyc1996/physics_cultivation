"""Exact native reexecution of immutable trajectories with corrected labels.

All original choices, receipts and final states must agree. With an archived
prior encoder, verify the original features and separately project new inputs
from exactly the same personal observations. Original behavior probabilities
remain recorded; this never relabels a replay as new autonomous initiative.
"""
import argparse
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import numpy as np


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('input','output','frozen-sources'):p.add_argument('--'+k,required=True)
    p.add_argument('--prior-encoder')
    args=p.parse_args()
    import torch
    torch.set_num_threads(1)
    from prototype.npc_policy import course_v54 as c
    from prototype.npc_policy import policy_v54 as policy
    from prototype.npc_policy.mind_v5 import digest
    from prototype.npc_policy.model_v52 import sha
    from prototype.shared_world.mind_runtime_v54 import MindRuntime
    source=Path(args.input);root=Path(args.output);meta=json.loads((source/'manifest.json').read_text(encoding='utf-8'))
    sources=c.assert_frozen(args.frozen_sources)
    for name,expected in meta['files'].items():
        if Path(name).name!=name or sha(source/name)!=expected:raise ValueError('upstream course bytes changed')
    projection=None;prior_x=None
    if args.prior_encoder:
        if sha(args.prior_encoder)!=meta['sources']['prototype/npc_policy/policy_v54.py']:
            raise ValueError('archived prior encoder source differs')
        spec=importlib.util.spec_from_file_location('prototype.npc_policy._prior_v54_encoder',args.prior_encoder)
        prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)
        if prior.FEATURE_SHA!=meta['feature_sha256']:raise ValueError('prior feature schema differs')
        original_encode=policy.encode
        def projected_encode(context,mind,rows):
            nonlocal prior_x
            prior_x=prior.encode(context,mind,rows)
            return original_encode(context,mind,rows)
        policy.encode=projected_encode
        projection=dict(prior_encoder=args.prior_encoder,prior_encoder_sha256=sha(args.prior_encoder),
            prior_feature_sha256=prior.FEATURE_SHA,feature_sha256=policy.FEATURE_SHA,
            actual_choices_unchanged=True,behavior_probabilities='original exploration, not projected-policy sampling')
    root.mkdir(parents=True,exist_ok=False);proof=[];summaries={}
    for split,summary in meta['splits'].items():
        groups=[];infos=[]
        for info in summary['trajectories']:
            old=c.read_gzip(source/info['file']);prefix=old['groups'];tail=old.get('tail',[])
            class Recorded:
                source=old['behavior']['source'];identity=old['behavior']['identity'];cursor=0
                def score(self,x):
                    verified=prior_x if projection else x
                    if self.cursor<len(prefix):
                        g=prefix[self.cursor];np.testing.assert_array_equal(verified,np.asarray(g['x'],np.float32))
                        self.probabilities=np.asarray(g['probabilities']);self.logits=np.asarray(g['logits'])
                    else:
                        g=tail[self.cursor-len(prefix)]
                        if hashlib.sha256(np.asarray(verified,np.float32).tobytes()).hexdigest()!=g['encoded_sha256']:
                            raise ValueError('relabel continuation features differ')
                    self.cursor+=1;return np.asarray(g['scores'],np.float32)
            scorer=Recorded();runtime=MindRuntime.restore(old['initial'],scorer)
            new=c.rollout(runtime,turns=old['turns'],seconds=old['seconds'],horizon=old['horizon'],
                          preparation=old['preparation'],tail_turns=old.get('tail_turns',0))
            if len(new['groups'])!=len(prefix) or len(new['tail'])!=len(tail):raise ValueError('relabel decision extent')
            for a,b in zip(prefix,new['groups']):
                if digest(a['execution'])!=digest(b['execution']):raise ValueError('relabel execution changed')
            if ([r['execution_sha256'] for r in tail]!=[r['execution_sha256'] for r in new['tail']]
                or digest(old['final'])!=digest(new['final'])):raise ValueError('relabel world changed')
            if scorer.cursor!=len(prefix)+len(tail):raise ValueError('relabel omitted choices')
            c.save_trajectory(root/info['file'],new)
            start=len(groups);groups.extend({k:g[k] for k in ('x','selected','outcome','observed')} for g in new['groups'])
            infos.append(dict(info,start=start,stop=len(groups),replay=dict(decisions=len(prefix),final_sha256=digest(new['final']))))
            proof.append(dict(file=info['file'],upstream_sha256=sha(source/info['file']),decisions=len(prefix),
                              continuation_decisions=len(tail),final_sha256=digest(new['final'])))
            print(json.dumps(dict(split=split,file=info['file'],decisions=len(prefix))),flush=True)
            del old,new,runtime,scorer
        np.savez_compressed(root/(split+'.npz'),**c.pack(groups))
        summaries[split]=dict(summary,trajectories=infos,groups=len(groups))
    receipt=dict(schema='mind-course-relabel/1',upstream_manifest=str(source/'manifest.json'),upstream_sha256=sha(source/'manifest.json'),
                 generation_sources=meta['sources'],label_sources=sources,replays=proof,tool_sha256=sha(__file__),feature_projection=projection)
    c.write_json(root/'relabel.json',receipt)
    output=dict(meta,sources=sources,feature_sha256=policy.FEATURE_SHA,splits=summaries,upstream_generation=receipt,
                files={p.name:sha(p) for p in root.iterdir() if p.is_file()})
    c.assert_frozen(args.frozen_sources);c.write_json(root/'manifest.json',output)
    c.load(root,'train');c.load(root,'dev')
    print('EXACT_REPLAY_AND_CORRECTED_LABELS_VERIFIED',flush=True)


if __name__=='__main__':main()
