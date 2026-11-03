"""D4 paired-initial-state rule exercise, actual OS recovery, no new weights."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from . import validate_preparation as runner
from . import validate_supply as supply
from prototype.shared_world.g1_procurement import World, SCHEMA
from prototype.shared_world.procurement_policy import choose

SOURCE = 'RULE_PROCUREMENT_BASELINE'


def make_world(count):
    old,prefs = supply.make_world(count)
    old.state['procurement_execution']=SCHEMA
    return World(old.state,old.native),prefs


def configure():
    supply.configure(runner)
    runner.World,runner.make_world,runner.choose=World,make_world,choose
    runner.CONTROLLER_SOURCE=SOURCE
    for tail in ('g1_procurement.py','procurement_policy.py','tools/validate_procurement.py'):
        path='prototype/shared_world/'+tail
        if path not in runner.FILES: runner.FILES.append(path)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',required=True)
    p.add_argument('--count',type=int,choices=(16,32,500))
    p.add_argument('--mode',choices=('full','cut','resumed'))
    p.add_argument('--populations',type=int,nargs='+',choices=(16,32,500),default=[16,32,500])
    args=p.parse_args();configure();root=Path(args.root);runner.ROOT=root
    if args.count:
        if not args.mode: p.error('--mode required for worker')
        runner.worker(args.count,args.mode)
        return
    if (root/'protocol.json').exists(): raise ValueError('preserve original frozen run')
    counts=list(dict.fromkeys(args.populations))
    runner.dump(root/'protocol.json',dict(schema='g1-procurement-curriculum/0.1',
        runtime_sources=runner.sources(),populations=counts,world_days=400,cut_day=200,
        source=SOURCE,actual_G1_network_choices=0,new_gpu_training=0,
        initial_state='same seed/resources/roles/preferences/rooms as D3 v8; extra execution schema only',
        rule_modes='preparation preference>=50 complete_set, otherwise incremental; not neural/gold',
        paired_baseline='prototype/npc_policy/runs/d3-g1-supply-v8',wall_budget_per_process_seconds=1200))
    for file in runner.FILES:
        target=root/'source_snapshot'/file;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(Path(file).read_bytes())
    segments=[];bindings=[]
    for count in counts:
        for mode in ('full','cut','resumed'):
            with (root/f'{count}-{mode}.log').open('w',encoding='utf-8') as log:
                result=subprocess.run([sys.executable,'-X','utf8','-m',__spec__.name,
                    '--root',str(root),'--count',str(count),'--mode',mode],stdout=log,stderr=subprocess.STDOUT,timeout=2700)
            if result.returncode: raise RuntimeError(f'{count}/{mode}: inspect original log')
            segments.append(json.loads((root/str(count)/mode/'verification.json').read_text(encoding='utf-8')))
        full=json.loads((root/str(count)/'full/checkpoint.json').read_text(encoding='utf-8'))
        resumed=json.loads((root/str(count)/'resumed/checkpoint.json').read_text(encoding='utf-8'))
        assert full==resumed,f'{count} recovery differs'
        current=json.loads((root/str(count)/'full/initial.json').read_text(encoding='utf-8'))
        assert current.pop('procurement_execution')==SCHEMA
        baseline=Path('prototype/npc_policy/runs/d3-g1-supply-v8')/str(count)/'full/initial.json'
        assert current==json.loads(baseline.read_text(encoding='utf-8'))
        bindings.append(dict(population=count,baseline_initial_sha256=runner.sha(baseline),
                             only_added_execution_schema=True))
        print('PASS shared world, paired initial state and exact recovery',count,flush=True)
    runner.dump(root/'verification.json',dict(status='PASS',segments=segments,
        actual_OS_processes=3*len(counts),independent_logical_worlds=len(counts),initial_bindings=bindings,
        plans_K_budget_and_remainders_recovered=True,actual_G1_network_choices=0,
        new_gpu_training=0,full_native_state=False,annual_acceptance=False,complete_product_acceptance=False))


if __name__=='__main__': main()
