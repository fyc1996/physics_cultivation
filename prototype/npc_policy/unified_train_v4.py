"""Admitted148 course -> actual DirectML GPU weights and independent regression."""
import argparse,json,time
from pathlib import Path
import numpy as np
import torch,torch_directml
from . import unified_dataset_v4 as course,unified_policy_v4 as policy
from .unified_backend_v4 import Scorer,TRAINING_FILES,check_training_sources
from .unified_backend_v3 import Scorer as Original
from .train import train_experiments,metrics
from prototype.shared_world import metrics as sampler

CONFIG=Path('prototype/npc_policy/configs/unified_access_gpu_v1.json')
ORIGINAL=Path('prototype/npc_policy/checkpoints/unified-budget-v1/64x32-seed411.manifest.json')
def training_bindings():return {p:course.sha(p) for p in TRAINING_FILES}
def check_training_bindings(pins):
    if set(pins)!=set(TRAINING_FILES) or any(course.sha(p)!=h for p,h in pins.items()):raise ValueError('training sources changed after capture')

def evaluate(scorer,data,rows,width):
    hit=[]
    for start in range(0,len(rows),128):
        batch=data['x'][start:start+128,:,:width];scores=scorer.score(batch.reshape(-1,width)).reshape(len(batch),24);mask=data['mask'][start:start+128]
        selected=np.where(mask,scores,-1e20).argmax(-1);hit.extend(data['acceptable'][np.arange(start,min(start+128,len(rows))),selected].tolist())
    stages={};busy=[];old=[];groups={k:[] for k in ('budget_trap','consent_choices','unknown_copy_learning')}
    for i,row in enumerate(rows):
        stage=course.parent.parent.parent.stage(row['view']);stages.setdefault(stage,[]).append(hit[i])
        if row['origin']['kind']=='parent_v3':old.append(hit[i])
        if any(policy.access.facts(row['view'],q)['occupancy']=='KNOWN_BUSY' for q in row['candidates']):busy.append(hit[i])
        candidates=row['candidates'];learning=any(q['action'] and q['action'][0] in policy.access.READ_VERBS for q in candidates)
        known=any(policy.access.facts(row['view'],q)['occupancy']=='KNOWN_BUSY' for q in candidates)
        trap=any((lambda f:f['short_fee_trap'] and f['can_wait_for_full_segment'])(policy.previous.budget.facts(row['view'],q)) for q in candidates)
        consent=any(q['action'] and q['action'][0] in ('grant_access','post_reading') for q in candidates)
        for key,include in [('budget_trap',trap),('consent_choices',consent),('unknown_copy_learning',learning and not known)]:
            if include:groups[key].append((hit[i],row['physical_world_group']))
    return dict(acceptable_hit=float(np.mean(hit)),known_busy_acceptable_hit=float(np.mean(busy)) if busy else None,
        parent_acceptable_hit=float(np.mean(old)) if old else None,stages={k:dict(acceptable_hit=float(np.mean(v)),rows=len(v)) for k,v in stages.items()},rows=len(rows),
        subgroups={k:dict(acceptable_hit=float(np.mean([x for x,g in v])) if v else None,rows=len(v),physical_worlds=len({g for x,g in v})) for k,v in groups.items()})

def run(dataset,output):
    root=Path(output);data_root=Path(dataset)
    if root.exists():raise ValueError('preserve existing access training output')
    training_sources=training_bindings();cfg=json.loads(course.bound_bytes(CONFIG,training_sources[CONFIG.as_posix()]))
    course.checked(dataset,'train');valid,rows=course.checked(dataset,'validation');manifest_sha=course.sha(data_root/'manifest.json')
    original=Original(ORIGINAL);baseline=evaluate(original,valid,rows,144)
    check_training_bindings(training_sources);root.mkdir(parents=True)
    monitor=sampler.Sampler();monitor.start()
    try:experiments=train_experiments(dataset,output,cfg)
    finally:
        memory=monitor.stop()
        if root.exists():course.dump(root/'training-memory.json',memory)
    if course.sha(data_root/'manifest.json')!=manifest_sha:raise ValueError('access course changed while training')
    check_training_bindings(training_sources)
    course.checked(dataset,'validation');inference={p:course.sha(p) for p in ('prototype/npc_policy/unified_backend_v4.py','prototype/npc_policy/model.py')};results=[]
    for row in experiments:
        manifest=root/(row['id']+'.manifest.json')
        course.dump(manifest,dict(schema='unified-checkpoint/0.4',feature_schema=policy.SCHEMA,feature_sha256=policy.FEATURE_SHA,feature_count=148,
            sources=course.bindings(),inference_sources=inference,checkpoint=Path(row['checkpoint']).name,checkpoint_sha256=row['checkpoint_sha256'],
            dataset_manifest_sha256=manifest_sha,initialization_seed=row['initialization_seed'],actual_training_device=row['actual_device'],
            training_sources=training_sources,
            default_replaced=False,bounded_course_only=True))
        scorer=Scorer(manifest);measured=evaluate(scorer,valid,rows,148)
        # Parent-specific stage comparison does not mix in new fixture stages.
        ids=[i for i,r in enumerate(rows) if r['origin']['kind']=='parent_v3'];parent_rows=[rows[i] for i in ids];parent_data={k:v[ids] for k,v in valid.items()}
        old_stage=evaluate(Original(ORIGINAL),parent_data,parent_rows,144);new_stage=evaluate(scorer,parent_data,parent_rows,148)
        regressions={s:new_stage['stages'][s]['acceptable_hit']-old_stage['stages'][s]['acceptable_hit'] for s in old_stage['stages']}
        subgroup_deltas={k:new_stage['subgroups'][k]['acceptable_hit']-old_stage['subgroups'][k]['acceptable_hit'] for k in old_stage['subgroups'] if old_stage['subgroups'][k]['rows']}
        passed=measured['acceptable_hit']>=.95 and measured['known_busy_acceptable_hit'] is not None and measured['known_busy_acceptable_hit']>=.95 and all(x>=-.03-1e-8 for x in [*regressions.values(),*subgroup_deltas.values()])
        results.append(dict(id=row['id'],manifest=str(manifest),manifest_sha256=course.sha(manifest),checkpoint_sha256=row['checkpoint_sha256'],parameters=row['parameters'],metrics=measured,
            parent_stage_deltas=regressions,parent_subgroups_old=old_stage['subgroups'],parent_subgroups_new=new_stage['subgroups'],parent_subgroup_deltas=subgroup_deltas,
            offline_gate_pass=passed,actual_device=row['actual_device'],wall_seconds=row['wall_seconds']))
    selected=results[0];cpu=Scorer(selected['manifest']);gpu=Scorer(selected['manifest'],torch_directml.device(0));parity=[]
    for count in (2,24,500):
        x=np.resize(valid['x'][:4],(count,148)).astype(np.float32);a,b=cpu.score(x),gpu.score(x)
        if not np.allclose(a,b,atol=1e-4,rtol=1e-4):raise ValueError('access CPU/GPU parity')
        parity.append(dict(candidate_rows=count,max_error=float(np.abs(a-b).max())))
    registration=dict(schema='access-GPU-registration/0.1',status='PASS',formal_GPU_training_count=len(results),actual_device_name=torch_directml.device_name(0).rstrip('\x00'),
        selected_manifest=selected['manifest'],selected_manifest_sha256=selected['manifest_sha256'],selection='first initialization511 predeclared; no world-based selection',
        selected_offline_gate_pass=selected['offline_gate_pass'],experiments=results,old411_validation=baseline,CPU_GPU_parity=parity,benchmark_rows_not_NPC_capacity=True,
        dataset_manifest_sha256=manifest_sha,sources=course.bindings(),training_sources=training_sources,
        old_default_replaced=False,new_autonomous_choices=0,behavior_improvement_not_yet_validated=True)
    check_training_bindings(training_sources);course.dump(root/'access-registration.json',registration);print(json.dumps(registration,ensure_ascii=False),flush=True);return registration

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--dataset',required=True);p.add_argument('--output',required=True);a=p.parse_args();run(a.dataset,a.output)
