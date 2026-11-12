"""Run independent snapshot probes or a bounded, resumable natural world."""

import argparse
import json
from pathlib import Path

from ..open_autonomy import LocalPlanner, OpenRuntime
from ..open_checkpoint import restore, snapshot
from ..open_cycle import workload
from ..open_sandbox import sandbox
from ..open_work import WORK_EVENTS
from .measure_open_replanning import EFFECTS, metrics, progress


WINDOW, LIMIT = 1800, 18
SEEDS = (8171, 13127, 14929)


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def probes(planner, output):
    world = sandbox(2087, 'mixed')
    runtime = OpenRuntime(world, planner, player='actor.3', continuity=True, instrument=True)
    if not world.command('probe-world-setup', 'actor.0', 'cultivate', seconds=900)['accepted']:
        raise ValueError('probe work unavailable')
    world.advance(1)
    checkpoint = snapshot(runtime)
    write(output / 'initial.json', checkpoint)
    results = {}
    for case in ('control', 'routine', 'relevant', 'hidden'):
        branch = restore(checkpoint, planner, instrument=True)
        if case in ('routine', 'relevant'):
            message = {'routine': 'The sky is clear. There is no need to reply.',
                       'relevant': 'I can share some of my supplies after you finish. Is there anything you need?'}[case]
            if not branch.submit_player('say', to='actor.0', text=message)['accepted']:
                raise ValueError('probe message unavailable')
        if case == 'hidden':
            lot = next(entry for entry in branch.world.state['lots'].values() if entry['owner'] == 'actor.3')
            lot['effective'] = not lot['effective']
        row = branch._decide('actor.0')
        if row['status'] == 'planner_error':
            raise ValueError(row['reason'])
        results[case] = row
    control = results['control']
    report = {case: dict(same_input=row['context'] == control['context'], same_action=row['action'] == control['action'],
                         work_preserved=row['work_before'] == row['work_after'], verb=row['action']['verb'])
              for case, row in results.items()}
    write(output / 'decisions.json', results)
    write(output / 'summary.json', report)
    return report


def natural(seed, planner, output):
    world = sandbox(seed, 'mixed')
    runtime = OpenRuntime(world, planner, continuity=True, instrument=True)
    start, initial = world.state['now'], progress(world)
    cursor, rows, resume_at = len(world.state['events']), [], None
    with (output / 'trace.jsonl').open('x', encoding='utf-8') as stream:
        for target in (WINDOW//2, WINDOW):
            world = runtime.world
            for row in runtime.iter_run(LIMIT - len(rows), start + target - world.state['now']):
                events = world.state['events']
                row['world_events'] = [event for event in events[cursor:] if event['kind'] in EFFECTS | WORK_EVENTS]
                cursor = len(events)
                rows.append(row)
                print(json.dumps(row, ensure_ascii=False), file=stream, flush=True)
                if row.get('reason', '').startswith('local model response failed:'):
                    raise ValueError(row['reason'])
            if target != WINDOW:
                write(output / 'checkpoint.json', snapshot(runtime))
                resume_at = world.state['now'] - start
                if len(rows) == LIMIT:
                    break
                runtime = restore(json.loads((output / 'checkpoint.json').read_text(encoding='utf-8')), planner,
                                  instrument=True)
    world = runtime.world
    elapsed = world.state['now'] - start
    final = progress(world)
    report = dict(seed=seed, target_seconds=WINDOW, elapsed=elapsed, checkpoint_at=resume_at,
                  stop='time_window' if elapsed == WINDOW else 'decision_cap', counts=metrics(rows),
                  outcomes={key: final[key] - initial[key] for key in final}, cost=workload(rows),
                  responses=sum(event['kind'] == 'OpenResponse' for event in world.state['events']),
                  physical_results=[event for event in world.state['events'] if event['kind'] in WORK_EVENTS
                                    and event['kind'].endswith('Ended') and event['kind'] != 'ReadLabelEnded'])
    write(output / 'final.json', snapshot(runtime))
    write(output / 'summary.json', report)
    return report


def extend(previous, planner, output):
    summary = json.loads((previous / 'summary.json').read_text(encoding='utf-8'))
    runtime = restore(json.loads((previous / 'final.json').read_text(encoding='utf-8')), planner, instrument=True)
    world = runtime.world
    resumed = summary['elapsed']
    origin, target, limit = world.state['now'] - resumed, 10800, 12
    initial = progress(world)
    cursor, rows = len(world.state['events']), []
    with (output / 'trace.jsonl').open('x', encoding='utf-8') as stream:
        for row in runtime.iter_run(limit, origin + target - world.state['now']):
            events = world.state['events']
            row['world_events'] = [event for event in events[cursor:] if event['kind'] in EFFECTS | WORK_EVENTS]
            cursor = len(events)
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), file=stream, flush=True)
            if row.get('reason', '').startswith('local model response failed:'):
                raise ValueError(row['reason'])
    elapsed = world.state['now'] - origin
    final = progress(world)
    report = dict(seed=summary['seed'], checkpoint_at=resumed, elapsed=elapsed, target_seconds=target,
                  stop='time_window' if elapsed == target else 'decision_cap', counts=metrics(rows),
                  outcomes={key: final[key] - initial[key] for key in final}, cost=workload(rows),
                  physical_results=[event for event in world.state['events'] if event['at'] > origin + resumed
                                    and event['kind'] in WORK_EVENTS and event['kind'].endswith('Ended')
                                    and event['kind'] != 'ReadLabelEnded'])
    write(output / 'final.json', snapshot(runtime))
    write(output / 'summary.json', report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--endpoint', required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--seed', type=int, choices=SEEDS)
    mode.add_argument('--from-run', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    planner = LocalPlanner(args.endpoint, timeout=120, seed=937)
    result = (extend(args.from_run, planner, args.output) if args.from_run is not None else
              probes(planner, args.output) if args.seed is None else natural(args.seed, planner, args.output))
    print(json.dumps(result))


if __name__ == '__main__':
    main()
