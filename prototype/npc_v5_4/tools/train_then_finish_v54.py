"""One-shot continuation of the explicitly authorized v5.4 development task."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('dataset','frozen-sources','checkpoints','output'):p.add_argument('--'+key,required=True)
    args=p.parse_args();root=Path(args.output);root.mkdir(parents=True,exist_ok=True)
    status=dict(pid=os.getpid(),state='waiting_for_dataset',dataset=args.dataset)
    def save():
        (root/'pipeline.json').write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding='utf-8')
    save();last=-1
    while not (Path(args.dataset)/'manifest.json').exists():
        count=len(list(Path(args.dataset).glob('*.json.gz')))
        if count!=last:print(json.dumps(dict(course_trajectories_written=count)),flush=True);last=count
        time.sleep(10)
    env=dict(os.environ,PYTHONUTF8='1',PYTHONIOENCODING='utf-8')
    checkpoint=Path(args.checkpoints);registration=checkpoint/'registration.json'
    if not registration.exists():
        command=[sys.executable,'-B','-c','import torch;torch.set_num_threads(1);from prototype.npc_policy.train_v54 import main;main()',
            '--dataset',args.dataset,'--output',str(checkpoint),'--frozen-sources',args.frozen_sources,
            '--pretrain-updates','300','--rounds','6','--worlds-per-round','2','--rollout-turns','96','--dev-turns','64']
        status.update(state='training',command=command);save();print('START FINAL SIX MODEL TRAINING',flush=True)
        with (root/'training.log').open('w',encoding='utf-8') as log:
            proc=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT,env=env,
                                  creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            status['child_pid']=proc.pid;save();code=proc.wait()
        status['training_exit_code']=code;save()
        if code:raise RuntimeError('training failed; see training.log')
    status.update(state='evaluating');save()
    command=[sys.executable,'-B','-m','prototype.shared_world.tools.finish_mind_v54',
             '--registrations',str(registration),'--output',str(root)]
    proc=subprocess.Popen(command,env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    status['child_pid']=proc.pid;save();code=proc.wait();status.update(state='complete' if not code else 'evaluation_failed',exit_code=code);save()
    if code:raise RuntimeError('evaluation failed; inspect workflow and stage logs')


if __name__=='__main__':main()
