"""Independent seed processes; population timing starts only after they exit."""
import argparse,json,os,subprocess,sys
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model',required=True);p.add_argument('--output',required=True)
    p.add_argument('--days',type=int,default=180);p.add_argument('--turns',type=int,default=6000)
    p.add_argument('--wall-seconds',type=float,default=120);p.add_argument('--compare',action='store_true');p.add_argument('--probes',action='store_true')
    args=p.parse_args();root=Path(args.output);root.mkdir(parents=True,exist_ok=False)
    from prototype.npc_policy.course_v54 import write_json
    from prototype.npc_policy.model_v52 import sha
    from prototype.shared_world.tools.event_runtime_v54 import binding
    workers=min(6,max(1,(os.cpu_count() or 2)//2));results=[];reports=[]
    def run(seed):
        target=root/str(seed);command=[sys.executable,'-B','-m','prototype.shared_world.tools.evaluate_mind_v54',
            '--model',args.model,'--output',str(target),'--seeds',str(seed),'--days',str(args.days),
            '--turns',str(args.turns),'--wall-seconds',str(args.wall_seconds)]
        if args.compare:command.append('--compare')
        if args.probes:command.append('--probes')
        with (root/f'{seed}.log').open('w',encoding='utf-8') as log:
            result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode:raise RuntimeError(f'seed {seed} failed; see its log')
        return seed,json.loads((target/'report.json').read_text(encoding='utf-8'))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for future in as_completed([pool.submit(run,seed) for seed in range(93000,93006)]):
            seed,report=future.result();reports.append(report)
            for row in report['results']:row['trace_root']=str(root/str(seed));results.append(row)
            write_json(root/'progress.json',dict(completed_seeds=len(reports),workers=workers,results=results))
            print(json.dumps(dict(completed_seed=seed,completed=len(reports))),flush=True)
    reference=reports[0]
    if any(r['model']!=reference['model'] or r['sources']!=reference['sources'] or r['execution_driver']!=binding() for r in reports):
        raise ValueError('parallel seed sources differ')
    output=dict(reference,results=sorted(results,key=lambda r:(r['seed'],r['mode'])),resumed_completed=None,
        parallel_workers=workers,wall_budget_per_world=args.wall_seconds,
        timing_scope='parallel independent seed groups, one CPU torch thread each; not an isolated performance benchmark',
        child_report_sha256={str(root/str(seed)/'report.json'):sha(root/str(seed)/'report.json') for seed in range(93000,93006)})
    write_json(root/'report.json',output)


if __name__=='__main__':main()
