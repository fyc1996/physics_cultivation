"""Finish one authorized iteration, persist each actual stage, never promote defaults."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--registrations',nargs='+',required=True)
    p.add_argument('--output',required=True);p.add_argument('--resume-evaluation');args=p.parse_args();root=Path(args.output);root.mkdir(parents=True,exist_ok=True)
    from prototype.npc_policy.course_v54 import write_json
    from prototype.npc_policy.model_v52 import sha
    from prototype.npc_policy.model_v54 import Scorer
    status=dict(pid=os.getpid(),state='waiting_for_training',registrations=args.registrations,stages=[])
    def checkpoint():write_json(root/'workflow.json',status)
    checkpoint();previous=None
    while not all(Path(path).exists() for path in args.registrations):
        counts=[]
        for path in args.registrations:
            progress=Path(path).parent/'progress.json'
            counts.append(len(json.loads(progress.read_text(encoding='utf-8'))['experiments']) if progress.exists() else 0)
        if counts!=previous:print(json.dumps(dict(training_completed=counts)),flush=True);previous=counts
        time.sleep(10)
    registrations=[json.loads(Path(path).read_text(encoding='utf-8')) for path in args.registrations]
    experiments=[e for r in registrations for e in r['experiments']]
    admitted=[e for e in experiments if e['catastrophic_forgetting_gate_pass'] and not e['proof']]
    diagnostic_only=not admitted
    candidates=admitted or [e for e in experiments if not e['proof']]
    if not candidates:raise RuntimeError('No final training experiments')
    # Rejected weights can still be measured. They are never relabelled as
    # admitted or silently promoted merely to let downstream evidence run.
    selected=max(candidates,key=lambda e:(e['development']['utility_mean'],-e['parameters']))
    model=Scorer(selected['manifest']);manifest=selected['manifest']
    combined=dict(schema='mind-training/0.5.4',status='RETENTION_GATE_FAILED' if diagnostic_only else 'COMPLETE',
        experiments=experiments,selected_manifest=None if diagnostic_only else manifest,
        diagnostic_manifest=manifest if diagnostic_only else None,diagnostic_only=diagnostic_only,
        dataset=registrations[0]['dataset'],dataset_sha256=registrations[0]['dataset_sha256'],
        frozen_sources_sha256=registrations[0]['frozen_sources_sha256'],
        upstream_registration_sha256={path:sha(path) for path in args.registrations},
        blind_used_for_selection=False,default_replaced=False,
        selection='predeclared contextual parent top1 loss at most 3 percentage points from the measured inherited baseline, then development realized utility, then smaller parameter count')
    if any(r['dataset_sha256']!=combined['dataset_sha256'] or r['frozen_sources_sha256']!=combined['frozen_sources_sha256']
           for r in registrations):raise ValueError('training source/data groups differ')
    write_json(root/'registration.json',combined);status.update(state='evaluating',model=model.identity,manifest=manifest,diagnostic_only=diagnostic_only);checkpoint()
    print(json.dumps(dict(candidate_manifest=manifest,model=model.identity,diagnostic_only=diagnostic_only)),flush=True)
    stages=[('calibration','prototype.shared_world.tools.calibrate_mind_v54',['--dataset',combined['dataset']]),
            ('evaluation','prototype.shared_world.tools.parallel_evaluate_mind_v54',['--days','180','--turns','6000','--compare','--probes']),
            ('controlled','prototype.shared_world.tools.probe_mind_v54',[]),
            ('population','prototype.shared_world.tools.population_mind_v54',['--count','500','--days','8','--turns','100000'])]
    for name,module,extra in stages:
        if name=='evaluation' and args.resume_evaluation:extra=extra+['--resume-from',args.resume_evaluation]
        report=root/name/'report.json'
        if report.exists():
            if json.loads(report.read_text(encoding='utf-8'))['model']!=model.identity:raise ValueError('prior stage model differs')
            continue
        command=[sys.executable,'-B','-m',module,'--model',manifest,'--output',str(root/name),*extra]
        status.update(state=name,command=command);checkpoint();print('START '+name,flush=True)
        with (root/(name+'.log')).open('w',encoding='utf-8') as log:
            proc=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            status['child_pid']=proc.pid;checkpoint();result=proc.wait()
        status['stages'].append(dict(name=name,exit_code=result));checkpoint()
        if result:raise RuntimeError(name+' failed; see '+str(root/(name+'.log')))
        print('FINISHED '+name,flush=True)
    status['state']='simulation_stages_complete';checkpoint()


if __name__=='__main__':main()
