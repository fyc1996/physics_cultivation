"""Observe two unscripted worlds, distinguishing availability from actual results."""

import argparse
import json
from collections import Counter
from pathlib import Path

from ..open_autonomy import LocalPlanner, OpenRuntime
from ..open_checkpoint import snapshot
from ..open_sandbox import sandbox
from ..open_social import SOCIAL_EVENTS
from ..open_work import WORK_EVENTS
from .measure_open_replanning import EFFECTS


CASES = {20341: 'ready', 20719: 'scarce'}
WINDOW_DAYS, LIMIT = 130, 18
EVENTS = SOCIAL_EVENTS | WORK_EVENTS | EFFECTS


def classify(row):
    route = row.get('context', {}).get('observation', {}).get('routes')
    if route is None:
        return 'unknown'
    verb = row.get('action', {}).get('verb')
    if row['status'] == 'planner_error':
        return 'invalid_model_output'
    if verb in ('start_with_lots', 'buy_request', 'buy_respond', 'respond'):
        return 'chosen_and_accepted' if row.get('receipt', {}).get('accepted') else 'chosen_not_executed'
    if route['blockers']:
        return 'personal_breakthrough_blocked'
    return 'personal_breakthrough_listed_not_chosen'


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def run(seed, planner, output):
    world = sandbox(seed, CASES[seed])
    runtime = OpenRuntime(world, planner, continuity=True, routes=True, retry_guard=True, instrument=True)
    start = world.state['now']
    cursor = len(world.state['events'])
    write(output / 'initial.json', snapshot(runtime))
    counts, choices, blockers, row_count = Counter(), Counter(), Counter(), 0
    with (output / 'trace.jsonl').open('x', encoding='utf-8') as stream:
        for row in runtime.iter_run(LIMIT, WINDOW_DAYS * world.rules.day):
            events = world.state['events']
            row['world_events'] = [event for event in events[cursor:] if event['kind'] in EVENTS]
            cursor = len(events)
            row['route_observation'] = classify(row)
            counts[row['route_observation']] += 1
            choices[row.get('action', {}).get('verb') or 'no_action'] += 1
            blockers.update(row.get('context', {}).get('observation', {}).get('routes', {}).get('blockers', []))
            row_count += 1
            print(json.dumps(row, ensure_ascii=False), file=stream, flush=True)
            if row.get('reason', '').startswith('local model response failed:'):
                raise RuntimeError(row['reason'])
    elapsed = world.state['now'] - start
    result = dict(seed=seed, profile=CASES[seed], elapsed=elapsed, target_seconds=WINDOW_DAYS * world.rules.day,
                  stop='time_window' if elapsed == WINDOW_DAYS * world.rules.day else 'decision_cap',
                  counts={'decisions': row_count}, choices=dict(choices), route_observations=dict(counts),
                  blockers=dict(blockers), events=dict(Counter(event['kind'] for event in world.state['events'])),
                  attempts=dict(Counter(attempt['outcome'] or attempt['phase'] for attempt in world.state['attempts'].values())),
                  buy_requests=dict(Counter(row['status'] if row['status'] != 'open' or row['expires'] > world.state['now']
                                            else 'expired' for row in world.state['open_buy_requests'].values())),
                  tail=[event for event in world.state['events'][cursor:] if event['kind'] in EVENTS])
    write(output / 'final.json', snapshot(runtime))
    write(output / 'summary.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--endpoint', required=True)
    parser.add_argument('--seed', choices=CASES, type=int, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    print(json.dumps(run(args.seed, LocalPlanner(args.endpoint, timeout=120, seed=937), args.output)), flush=True)


if __name__ == '__main__':
    main()
