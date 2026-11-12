"""Measure autonomous work continuity with sampled, shared simulation cutoffs."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from ..open_autonomy import LocalPlanner, OpenRuntime
from ..open_sandbox import sandbox
from ..open_social import SOCIAL_EVENTS
from ..open_work import WORK_EVENTS
from .measure_open_replanning import EFFECTS, metrics, progress


COHORTS = {'development': (2087, 8171), 'unseen': (9239, 10531)}
CUTOFFS = (1, 60, 120, 300, 900, 1800)
LIMIT = 10


def results(world, initial):
    final = progress(world)
    return {key: final[key] - initial[key] for key in final}


def run(seed, planner, continuity, path):
    world = sandbox(seed, 'mixed')
    runtime = OpenRuntime(world, planner, continuity=continuity)
    start, initial = world.state['now'], progress(world)
    rows, checkpoints, cursor = [], {}, len(world.state['events'])
    with path.open('x', encoding='utf-8') as stream:
        for cutoff in CUTOFFS:
            seconds = start + cutoff - world.state['now']
            if seconds > 0 and len(rows) < LIMIT:
                for row in runtime.iter_run(LIMIT - len(rows), seconds):
                    events = world.state['events']
                    row['world_events'] = [event for event in events[cursor:] if event['kind'] in EFFECTS | WORK_EVENTS]
                    cursor = len(events)
                    rows.append(row)
                    print(json.dumps(row, ensure_ascii=False), file=stream, flush=True)
                    if row.get('reason', '').startswith('local model response failed:'):
                        raise RuntimeError(row['reason'])
            if world.state['now'] == start + cutoff:
                prefix = [row for row in rows if row['at'] < start + cutoff]
                events = world.state['events']
                checkpoints[cutoff] = dict(outcomes=results(world, initial), counts=metrics(prefix),
                                           responses=sum(event['kind'] == 'OpenResponse' for event in events),
                                           ended=sum(event['kind'] in WORK_EVENTS and event['kind'].endswith('Ended')
                                                     and event.get('outcome') == 'completed' for event in events))
            if len(rows) == LIMIT:
                break
    elapsed = world.state['now'] - start
    all_events = world.state['events']
    busy = [row for row in rows if row.get('work_before') or row.get('context', {}).get('observation', {}).get('ongoing')]
    receipts = Counter(row.get('receipt', {}).get('reason') for row in rows if row.get('receipt', {}).get('accepted') is False)
    busy_inputs = []
    event_index = 0
    pending = {}
    for row in rows:
        actor, at = row['actor'], row['at']
        while event_index < len(all_events) and all_events[event_index]['at'] <= at:
            event = all_events[event_index]
            event_index += 1
            if event['kind'] in SOCIAL_EVENTS:
                pending.setdefault(event['other'], []).append(event)
        known = row.get('context', {}).get('observation', {}).get('social', {}).get('events', [])
        received = {event['sequence'] for event in pending.pop(actor, [])} & {event['sequence'] for event in known}
        if row in busy and received:
            busy_inputs.append(dict(actor=actor, at=at, verb=(row.get('action') or {}).get('verb'), events=sorted(received)))
    tail = [event for event in all_events[cursor:] if event['kind'] in EFFECTS | WORK_EVENTS]
    return dict(seed=seed, elapsed=elapsed, stop='time_window' if elapsed >= CUTOFFS[-1] else 'decision_cap',
                counts=metrics(rows), outcomes=results(world, initial), checkpoints=checkpoints,
                busy_inputs=busy_inputs, rejections=dict(receipts), tail=tail,
                proposals=dict(Counter(entry['status'] for entry in world.state['open_proposals'].values())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--endpoint', required=True)
    parser.add_argument('--seed', type=int, required=True, choices=sum(COHORTS.values(), ()))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    cohort = next(name for name, seeds in COHORTS.items() if args.seed in seeds)
    directory = Path(__file__).resolve().parents[1]
    signatures = {name: sha256((directory / name).read_bytes()).hexdigest()
                  for name in ('open_autonomy.py', 'open_sandbox.py', 'open_work.py', 'open_social.py')}
    (args.output / 'settings.json').write_text(json.dumps(dict(cohort=cohort, cutoff=CUTOFFS, limit=LIMIT,
                                                              signatures=signatures)), encoding='utf-8')
    planner = LocalPlanner(args.endpoint, timeout=120, seed=937)
    with (args.output / 'summary.jsonl').open('x', encoding='utf-8') as stream:
        for arm in ('baseline', 'continuity'):
            print(f'{cohort}/{args.seed}/{arm}', flush=True)
            row = run(args.seed, planner, arm == 'continuity', args.output / f'{arm}.jsonl')
            print(json.dumps(dict(row, cohort=cohort, arm=arm)), file=stream, flush=True)
            print(json.dumps({key: row[key] for key in ('elapsed', 'stop', 'outcomes', 'busy_inputs')}), flush=True)


if __name__ == '__main__':
    main()
