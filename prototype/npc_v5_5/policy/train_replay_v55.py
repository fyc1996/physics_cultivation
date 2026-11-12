"""Source-bound v55 neural warm start with independent masked replay losses.

Importing never collects or trains. Eight supervised fresh rows and 24 replay
rows are sampled with replacement per update; exposures are not new evidence.
"""
import argparse
import hashlib
import json
from pathlib import Path
import warnings

import numpy as np
import torch

from . import course_v55 as course, model_v55 as arch, train_v55 as base
from prototype.policy_learning.round2.gpu.optimizer import TensorAdamW
from prototype.shared_world.mind_runtime_v55 import binding as runtime_binding

RECIPE='masked-neural-replay/2'
NEURAL='SAMPLED_NEURAL_INDIVIDUAL_MIND_V55'


def supervision(data):
    chosen=data['offsets'][:-1]+data['selected']
    observed=(data['return_mask'] | data['goal_return_mask'] |
              data['probability_mask'][chosen].any(-1) | data['continuous_mask'][chosen].any(-1))
    pool=np.flatnonzero(observed)
    if not len(pool):raise ValueError('replay requires observed supervision in each pool')
    masks=data['probability_mask'][chosen];values=data['probability'][chosen]
    return pool,dict(groups=len(data['selected']),supervised_groups=len(pool),
                     mature_returns=int(data['return_mask'].sum()),
                     goal_returns_observed=int(data['goal_return_mask'].sum()),
                     observed_failures=int((masks[:,1] & (values[:,1]==1)).sum()),
                     observed_completions=int((masks[:,0] & (values[:,0]==1)).sum()),
                     probability_observed=masks.sum(0).tolist(),
                     continuous_observed=data['continuous_mask'][chosen].sum(0).tolist())


def sample_ids(new_pool,replay_pool,new_rng,replay_rng):
    if not len(new_pool) or not len(replay_pool):raise ValueError('empty supervised replay pool')
    return new_rng.choice(new_pool,size=8,replace=True),replay_rng.choice(replay_pool,size=24,replace=True)


def mixed_loss(model,new,replay,new_ids,replay_ids,device):
    fresh,fresh_stats=base.batch_loss(model,new,new_ids,device)
    old,old_stats=base.batch_loss(model,replay,replay_ids,device)
    return .25*fresh+.75*old,dict(new_loss=fresh.detach(),replay_loss=old.detach(),
        **{'new_'+k:v for k,v in fresh_stats.items()},**{'replay_'+k:v for k,v in old_stats.items()})


def check_parity(on_device,on_cpu):
    for a,b in zip(on_device[:-1],on_cpu[:-1]):
        np.testing.assert_allclose(a,b,atol=3e-4,rtol=3e-4)
    scales=np.asarray(arch.CONTINUOUS_SCALES)
    # Seconds, currency and progress have different units. Check the continuous
    # head in its actual training units, while preserving raw-unit diagnostics.
    np.testing.assert_allclose(on_device[-1]/scales,on_cpu[-1]/scales,atol=1e-6,rtol=3e-4)
    return dict(other_heads_max_error=max(float(np.max(abs(a-b)))
        for a,b in zip(on_device[:-1],on_cpu[:-1])),
        continuous_raw_max_error=float(np.max(abs(on_device[-1]-on_cpu[-1]))),
        continuous_normalized_max_error=float(np.max(abs((on_device[-1]-on_cpu[-1])/scales))),
        continuous_normalized_atol=1e-6,relative_tolerance=3e-4)


def validate_train_split(path,meta,freeze):
    splits=freeze.get('splits',{});course.check_splits(splits)
    worlds=meta.get('provenance',{}).get('worlds')
    if (Path(path).name!='train.npz' or not worlds or len(set(worlds))!=len(worlds)
            or set(worlds)!=set(splits['train'])):
        raise ValueError('replay requires the declared train split; dev/blind splits are excluded')


def validate_neural_trace(trajectory,behavior,seed):
    actual=trajectory.get('behavior',{})
    expected=course.digest(dict(source=NEURAL,manifest_sha256=behavior.get('manifest_sha256'),seed=seed,version=1))
    if (behavior.get('source')!=NEURAL or behavior.get('version')!=1 or actual.get('source')!=NEURAL
            or actual.get('provenance')!=behavior or actual.get('identity')!=expected):
        raise ValueError('fresh trajectory requires matching actual neural behavior provenance')


def verify_artifacts(bundle):
    for name,digest in bundle['artifacts'].items():
        if arch.sha(name)!=digest:raise ValueError('replay bound artifact changed: '+name)


def bind_dataset(path,*,neural=False):
    path=arch.resolve(path).resolve();data,meta,identity=base.load_dataset(path)
    freeze_path=path.parent/'source-freeze.json'
    freeze=json.loads(freeze_path.read_text(encoding='utf-8'))
    validate_train_split(path,meta,freeze)
    behavior=meta['provenance'].get('behavior',{})
    if behavior!=freeze.get('behavior'):raise ValueError('replay freeze/metadata behavior mismatch')
    artifacts={str(path):identity['dataset_sha256'],str(path.with_suffix('.json')):identity['dataset_metadata_sha256'],
               str(freeze_path):meta['provenance']['source_freeze_sha256']}
    if neural:
        if behavior.get('source')!=NEURAL or behavior.get('version')!=1:
            raise ValueError('fresh dataset requires actual neural behavior provenance')
        manifest=arch.resolve(behavior['manifest']).resolve();scorer=arch.Scorer(manifest)
        if (scorer.identity!=behavior.get('manifest_sha256') or
                scorer.metadata['checkpoint_sha256']!=behavior.get('checkpoint_sha256')):
            raise ValueError('fresh neural behavior artifact identity mismatch')
        artifacts[str(manifest)]=scorer.identity
        artifacts[str(manifest.parent/scorer.metadata['checkpoint'])]=scorer.metadata['checkpoint_sha256']
    cursor=0;trajectories={};driver=runtime_binding()
    for name,digest in meta['provenance']['trajectories'].items():
        file=Path(name);file=(file if file.is_absolute() else path.parent/file).resolve()
        if arch.sha(file)!=digest:raise ValueError('replay actual trajectory changed')
        trace=course.read_gzip(file);start,end=trace['array_extent'];seed=trace['preparation']['seed']
        if (start!=cursor or end-start!=len(trace['groups']) or seed not in meta['provenance']['worlds']
                or not trace.get('replay',{}).get('exact') or not trace['replay'].get('checkpoint_restore')
                or any(trace[stage].get('execution_driver')!=driver for stage in ('initial','final'))):
            raise ValueError('replay actual train trajectory extent/runtime/split mismatch')
        if trace.get('behavior',{}).get('provenance')!=behavior:
            raise ValueError('replay trajectory behavior differs from metadata')
        if neural:validate_neural_trace(trace,behavior,seed)
        trajectories[str(file)]=digest;artifacts[str(file)]=digest;cursor=end
    if cursor!=len(data['selected']):raise ValueError('replay actual trajectory group coverage mismatch')
    pool,statistics=supervision(data)
    bundle=dict(path=str(path),data=data,meta=meta,identity=identity,pool=pool,statistics=statistics,
                artifacts=artifacts,trajectory_artifacts=trajectories)
    verify_artifacts(bundle)
    return bundle


def distinct_data(new,replay):
    if (Path(new['path']).resolve()==Path(replay['path']).resolve()
            or Path(new['path']).resolve().parent==Path(replay['path']).resolve().parent
            or new['identity']['dataset_sha256']==replay['identity']['dataset_sha256']):
        raise ValueError('fresh and replay must be distinct datasets, not the same split or copied NPZ')
    left,right=new['trajectory_artifacts'],replay['trajectory_artifacts']
    if set(left)&set(right) or set(left.values())&set(right.values()):
        raise ValueError('fresh/replay actual trajectories overlap')


def load_pair(dataset_path,replay_dataset):
    if arch.resolve(dataset_path).resolve()==arch.resolve(replay_dataset).resolve():
        raise ValueError('fresh and replay must be distinct datasets')
    new=bind_dataset(dataset_path,neural=True);old=bind_dataset(replay_dataset)
    distinct_data(new,old)
    return new,old


def train(dataset_path,replay_dataset,initial_manifest,output_dir,*,updates=100,device='directml',seed=None):
    if type(updates) is not int or updates<1:raise ValueError('positive update count required')
    root=arch.resolve(output_dir).resolve()
    if root.exists():raise FileExistsError(root)
    source_path=Path(__file__);source_bytes=source_path.read_bytes()
    sources=arch.bindings()
    if len(sources)!=110:raise ValueError('replay requires the frozen 110 source/native bindings')
    new,old=load_pair(dataset_path,replay_dataset)
    initial_path=arch.resolve(initial_manifest).resolve()
    initial_meta=json.loads(initial_path.read_text(encoding='utf-8'))
    seed=initial_meta['seed'] if seed is None else seed
    model,initial_identity=base.initialize_model(initial_meta['hidden_width'],seed,initial_path)
    selected_device,device_name=base.select_device(device);torch.set_num_threads(1)
    model.to(selected_device).train()
    initial={k:p.detach().cpu().clone() for k,p in model.named_parameters() if p.requires_grad}
    optimizer=TensorAdamW([p for p in model.parameters() if p.requires_grad],lr=.0005,weight_decay=.0001)
    new_rng,old_rng=[np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(2)]
    history=[];exposure_new=set();exposure_old=set()
    with warnings.catch_warnings():
        warnings.filterwarnings('error',message='.*[Ff]all.*')
        warnings.filterwarnings('error',message='.*not currently supported.*')
        for update in range(updates):
            new_ids,old_ids=sample_ids(new['pool'],old['pool'],new_rng,old_rng)
            exposure_new.update(map(int,new_ids));exposure_old.update(map(int,old_ids))
            optimizer.zero_grad(set_to_none=True)
            value,stats=mixed_loss(model,new['data'],old['data'],new_ids,old_ids,selected_device)
            if not torch.isfinite(value).item():raise RuntimeError('nonfinite replay loss')
            value.backward()
            if any(p.grad is not None and not torch.isfinite(p.grad).all().item() for p in model.parameters()):
                raise RuntimeError('nonfinite replay gradient')
            optimizer.step();residency=base.residency(model,optimizer,selected_device)
            history.append(dict(update=update+1,loss=float(value.detach().cpu()),
                                **{k:float(v.cpu()) for k,v in stats.items()}))
            if (update+1)%25==0:print(json.dumps(history[-1]),flush=True)
    changes={k:float((p.detach().cpu()-initial[k]).abs().max()) for k,p in model.named_parameters() if k in initial}
    if not all(np.isfinite(v) for v in changes.values()) or max(changes.values())<=0:
        raise RuntimeError('replay produced no finite parameter update')
    # Probe both pools, action/goal scores and all outcome heads on device vs CPU.
    x=np.concatenate((new['data']['x'][:32],old['data']['x'][:32]))
    gx=np.concatenate((new['data']['goal_x'][:32],old['data']['goal_x'][:32]))
    def predictions(device):
        with torch.no_grad():
            score,info=model.parts(base._tensor(x,device))
            return [v.cpu().numpy() for v in (score,model.score_goals(base._tensor(gx,device)),
                    info['value'],info['goal_value'],info['probability_logits'],info['continuous'])]
    on_device=predictions(selected_device);model.cpu().eval();on_cpu=predictions('cpu')
    parity=check_parity(on_device,on_cpu)
    parent,_=arch.selected_parent()
    if any(not torch.equal(v,parent.state_dict()[k]) for k,v in model.parent.state_dict().items()):
        raise ValueError('replay frozen parent changed')
    verify_artifacts(new);verify_artifacts(old)
    if arch.bindings()!=sources or source_path.read_bytes()!=source_bytes:
        raise ValueError('replay source/runtime binding changed')
    for key in ('manifest','checkpoint'):
        if arch.sha(initial_identity['initial_'+key])!=initial_identity['initial_'+key+'_sha256']:
            raise ValueError('replay initial artifact changed')
    root.mkdir(parents=True,exist_ok=False);(root/'training-recipe.py').write_bytes(source_bytes)
    metadata=dict(**new['identity'],**initial_identity,dataset_path=new['path'],provenance=new['meta']['provenance'],
        dataset_artifacts=new['artifacts'],fresh_statistics=new['statistics'],
        replay_data=dict(dataset_path=old['path'],**old['identity'],provenance=old['meta']['provenance'],
                         artifacts=old['artifacts'],statistics=old['statistics']),
        seed=seed,updates=updates,device=str(selected_device),device_name=device_name,**residency,
        training_mode='offline masked actual neural choices with independent original-data replay loss',
        training_recipe=dict(schema=RECIPE,file='training-recipe.py',sha256=hashlib.sha256(source_bytes).hexdigest()),
        sampling=dict(fresh_rows=8,replay_rows=24,replacement=True,fresh_loss_weight=.25,replay_loss_weight=.75,
                      fresh_exposures=updates*8,replay_exposures=updates*24,
                      fresh_unique_groups=len(exposure_new),replay_unique_groups=len(exposure_old)),
        history=history,parameter_max_changes=changes,
        inference_parity_error=max(float(np.max(abs(a-b))) for a,b in zip(on_device,on_cpu)),
        inference_parity=parity,
        accepted=False,default_replaced=False)
    manifest=base.write_checkpoint(model,root,metadata)
    restored=arch.Scorer(manifest)
    np.testing.assert_allclose(restored.score(x),on_cpu[0],atol=1e-6,rtol=1e-6)
    np.testing.assert_allclose(restored.score_goals(gx),on_cpu[1],atol=1e-6,rtol=1e-6)
    print(json.dumps(dict(manifest=str(manifest),fresh_statistics=new['statistics'],
                          replay_statistics=old['statistics'],accepted=False)),flush=True)
    return manifest


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset-path',required=True)
    parser.add_argument('--replay-dataset',required=True)
    parser.add_argument('--initial-manifest',required=True)
    parser.add_argument('--output-dir',required=True)
    parser.add_argument('--updates',type=int,default=100)
    parser.add_argument('--device',default='directml')
    parser.add_argument('--seed',type=int,default=None)
    return train(**vars(parser.parse_args(argv)))


if __name__=='__main__':main()
