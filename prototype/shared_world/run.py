"""Headless shared-world entry; player input is absent by construction."""
import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

from decisions import RuleBackend
from inference import LocalModelBackend
from metrics import Sampler
from native import NativeWorld
from simulation import Simulation
from validation import evaluate


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--mode', choices=('rule', 'model'), default='rule')
    p.add_argument('--count', type=int, default=500)
    p.add_argument('--seed', type=int, default=7)
    p.add_argument('--scarcity', type=int, default=1)
    p.add_argument('--rounds', type=int, default=24)
    p.add_argument('--workers', type=int, default=4)
    p.add_argument('--preference-shift', type=int, default=0)
    p.add_argument('--message-delay', type=int, default=0)
    p.add_argument('--endpoint', default='http://127.0.0.1:8187')
    p.add_argument('--model-pid', type=int)
    p.add_argument('--model-startup-seconds', type=float, default=0)
    p.add_argument('--cache-ram-mib', type=int, default=0)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    source_root = Path(__file__).resolve().parent
    hashes = {str(path.relative_to(source_root)): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in list(source_root.glob('*.py')) + list(source_root.glob('*.json')) + list(source_root.glob('*.ps1')) + list(source_root.glob('cpp/*')) + [source_root / 'build/shared_world.dll'] if path.is_file()}
    sampler = Sampler(args.model_pid)
    sampler.start()
    world = NativeWorld(args.count, args.seed, args.scarcity)
    try:
        backend = RuleBackend() if args.mode == 'rule' else LocalModelBackend(args.endpoint)
        sim = Simulation(world, backend, seed=args.seed, workers=args.workers,
                         preference_shift=args.preference_shift, message_delay=args.message_delay)
        initial = world.state()
        print(json.dumps({'event': 'start', 'mode': args.mode, 'population': args.count, 'seed': args.seed}), flush=True)
        for phase, rounds, forced in [('cold', 1, False), ('steady', args.rounds, False), ('reevaluation', 1, True)]:
            begin = time.perf_counter()
            sim.run(rounds, phase=phase, force_review=forced)
            print(json.dumps({'event': phase, 'seconds': time.perf_counter() - begin, **sim.report()}), flush=True)
        report = evaluate(sim)
        save_begin = time.perf_counter()
        snapshot = sim.dumps()
        (args.output / 'world.save.json').write_text(snapshot, encoding='utf-8')
        report['save_ms'] = (time.perf_counter() - save_begin) * 1000
        report['save_bytes'] = len(snapshot.encode('utf-8'))
        report['wall_seconds'] = time.perf_counter() - started
        report['simulated_hours'] = (world.state()['now'] - initial['now']) / 3600
        report['simulated_hours_per_wall_second'] = report['simulated_hours'] / report['wall_seconds']
        report['configuration'] = {**vars(args), 'output': str(args.output), 'platform': platform.platform()}
        report['source_hashes_at_start'] = hashes
        manifest = source_root / 'build/profile_manifest.json'
        report['profile_manifest'] = json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else None
        def write(name, value):
            (args.output / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
        write('report.json', report)
        write('memory.json', sampler.stop())
        write('initial.debug.json', initial)
        write('final.debug.json', world.state())
        for name, rows in [('decisions.jsonl', sim.decision_log), ('execution.jsonl', sim.traces)]:
            with (args.output / name).open('w', encoding='utf-8') as out:
                for row in rows:
                    out.write(json.dumps(row, ensure_ascii=False) + '\n')
        write('people.json', sim.people)
        print(json.dumps({'event': 'finished', 'output': str(args.output), 'wall_seconds': report['wall_seconds'],
                          'correctness_errors': report['correctness_errors'], 'model_coverage': report['model_coverage']}), flush=True)
        if report['correctness_errors'] or not report['information_counterfactual_pass']:
            raise SystemExit(2)
    finally:
        if not sampler.stop_event.is_set():
            sampler.stop()
        world.close()


if __name__ == '__main__':
    main()
