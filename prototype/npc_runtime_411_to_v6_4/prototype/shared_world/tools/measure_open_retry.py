"""Same-window paired measurement of personal retry constraints."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from ..open_autonomy import LocalPlanner, OpenRuntime
from ..open_checkpoint import restore, snapshot
from ..open_retry import blocked_attempt
from ..open_sandbox import sandbox
from ..open_work import WORK_EVENTS
from .measure_open_replanning import EFFECTS, metrics, progress


OLD, NEW = (13127, 8171), (16921, 18583)
LIMIT, CUTOFFS = 10, (60, 300, 900, 1800, 2400)


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def score(rows, world, initial, cursor):
    counts = metrics(rows)
    costs = Counter()
    for row in rows:
        action = row.get('action')
        context = row.get('context', {})
        observation = context.get('observation', {})
        facts = context.get('decision_facts', {})
        candidate = {**observation, 'retry_rules': observation.get('retry_rules', {
            'blocked_labels': dict.fromkeys(facts.get('verified_labels', [])),
            'pending_proposals': facts.get('sent_open_proposals', [])})}
        repeated = bool(action and blocked_attempt(candidate, action))
        costs['all_ms'] += row.get('model_ms', 0)
        costs['repeat_ms'] += row.get('model_ms', 0) if repeated else 0
        costs['repeat_requests'] += repeated
        costs['guard_blocked'] += row.get('feedback', {}).get('unlock') is not None
    outcomes = {key: final - initial[key] for key, final in progress(world).items()}
    events = world.state['events'][cursor:]
    return dict(counts=counts, costs={key: round(value, 2) for key, value in costs.items()}, outcomes=outcomes,
                completed_physical=sum(event['kind'] in {'PreparationEnded', 'PracticeEnded', 'ReadingEnded'}
                                       and event.get('outcome') == 'completed' for event in events),
                heard_responses=sum(event['kind'] == 'OpenResponse' for event in events))


def run(checkpoint, planner, guard, output):
    runtime = restore({**checkpoint, 'retry_guard': guard}, planner, instrument=True)
    world = runtime.world
    start, initial = world.state['now'], progress(world)
    prefix_cursor = cursor = len(world.state['events'])
    rows, checks = [], {}
    with (output / 'trace.jsonl').open('x', encoding='utf-8') as stream:
        for cutoff in CUTOFFS:
            for row in runtime.iter_run(LIMIT - len(rows), start + cutoff - world.state['now']):
                events = world.state['events']
                row['world_events'] = [event for event in events[cursor:] if event['kind'] in EFFECTS | WORK_EVENTS]
                cursor = len(events)
                rows.append(row)
                print(json.dumps(row, ensure_ascii=False), file=stream, flush=True)
                if row.get('reason', '').startswith('local model response failed:'):
                    raise ValueError(row['reason'])
            if world.state['now'] == start + cutoff:
                checks[cutoff] = score([row for row in rows if row['at'] < start + cutoff], world, initial, prefix_cursor)
            if len(rows) == LIMIT:
                break
    elapsed = world.state['now'] - start
    result = dict(elapsed=elapsed, stop='time_window' if elapsed == CUTOFFS[-1] else 'decision_cap',
                  checkpoints=checks, **score(rows, world, initial, prefix_cursor),
                  tail=[event for event in world.state['events'][cursor:] if event['kind'] in EFFECTS | WORK_EVENTS])
    write(output / 'summary.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--endpoint', required=True)
    parser.add_argument('--seed', required=True, type=int, choices=OLD + NEW)
    parser.add_argument('--previous', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    planner = LocalPlanner(args.endpoint, timeout=120, seed=937)
    if args.seed in OLD:
        checkpoint = json.loads((args.previous / str(args.seed) / 'final.json').read_text(encoding='utf-8'))
    else:
        checkpoint = snapshot(OpenRuntime(sandbox(args.seed, 'mixed'), planner, continuity=True))
    settings = dict(seed=args.seed, cohort='development' if args.seed in OLD else 'unseen', cutoffs=CUTOFFS,
                    limit=LIMIT, initial_sha256=sha256(json.dumps(checkpoint, sort_keys=True).encode()).hexdigest())
    write(args.output / 'settings.json', settings)
    reports = {}
    for arm in ('baseline', 'guard'):
        output = args.output / arm
        output.mkdir()
        print(f'{args.seed}/{arm}', flush=True)
        reports[arm] = run(checkpoint, planner, arm == 'guard', output)
    common = max(reports['baseline']['checkpoints'].keys() & reports['guard']['checkpoints'].keys(), default=None)
    write(args.output / 'summary.json', dict(settings, common=common, arms=reports))
    print(json.dumps(dict(seed=args.seed, common=common, elapsed={key: value['elapsed'] for key, value in reports.items()})))


if __name__ == '__main__':
    main()
