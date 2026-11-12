"""Paired no-player headless measurements of personal input presentation."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from ..open_autonomy import LocalPlanner, OpenRuntime
from ..open_sandbox import sandbox
from .audit_open_situation import audit
from .measure_open_replanning import EFFECTS, metrics, progress


COHORTS = {'development': ((1349, 'mature'), (2087, 'mixed')),
           'unseen': ((7039, 'mature'), (8171, 'mixed'))}
WINDOW, LIMIT = 86400, 12
EVENTS = EFFECTS | {'PreparationEnded'}


def run(seed, profile, planner, situational, path):
    world = sandbox(seed, profile)
    runtime = OpenRuntime(world, planner, situational=situational)
    start, initial = world.state['now'], progress(world)
    rows, cursor = [], len(world.state['events'])
    with path.open('x', encoding='utf-8') as stream:
        for row in runtime.iter_run(LIMIT, WINDOW):
            events = world.state['events']
            row['world_events'] = [event for event in events[cursor:] if event['kind'] in EVENTS]
            cursor = len(events)
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), file=stream, flush=True)
            if row.get('reason', '').startswith('local model response failed:'):
                raise RuntimeError(row['reason'])
    elapsed = world.state['now'] - start
    final = progress(world)
    statuses = Counter(row['status'] for row in world.state['open_proposals'].values())
    events = Counter(event['kind'] for event in world.state['events'])
    return dict(seed=seed, profile=profile, elapsed=elapsed, stop='time_window' if elapsed >= WINDOW else 'decision_cap',
                counts=metrics(rows), outcomes={key: final[key] - initial[key] for key in final},
                proposals=dict(statuses), events=dict(events), options=audit(rows)['counts'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--endpoint', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    directory = Path(__file__).resolve().parents[1]
    signatures = {name: sha256((directory / name).read_bytes()).hexdigest()
                  for name in ('open_autonomy.py', 'open_situation.py', 'open_sandbox.py', 'open_social.py')}
    (args.output / 'settings.json').write_text(json.dumps(dict(window=WINDOW, limit=LIMIT, cohorts=COHORTS,
                                                              signatures=signatures), indent=2), encoding='utf-8')
    planner = LocalPlanner(args.endpoint, timeout=60)
    with (args.output / 'summary.jsonl').open('x', encoding='utf-8') as stream:
        for cohort, fixtures in COHORTS.items():
            for seed, profile in fixtures:
                for arm in ('baseline', 'situation'):
                    print(f'{cohort}/{seed}/{profile}/{arm}', flush=True)
                    row = run(seed, profile, planner, arm == 'situation', args.output / f'{seed}-{arm}.jsonl')
                    print(json.dumps(dict(row, cohort=cohort, arm=arm)), file=stream, flush=True)
                    print(json.dumps(row), flush=True)


if __name__ == '__main__':
    main()
