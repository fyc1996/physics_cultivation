"""Record a fresh bounded local run to a new, immediately readable JSONL file."""

import argparse
import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from ..open_autonomy import LocalPlanner, OpenRuntime, OpenWorld
from ..open_plan import OUTCOMES, PRIVATE_SOCIAL
from ..open_work import WORK_EVENTS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--endpoint', required=True)
    parser.add_argument('--seed', type=int, default=None)
    parser.add_argument('--count', type=int, choices=range(4, 9), default=4)
    parser.add_argument('--turns', type=int, choices=range(1, 1001), metavar='1..1000', default=48)
    parser.add_argument('--seconds', type=int, default=86400)
    parser.add_argument('--redistribute', action='store_true')
    parser.add_argument('--planning', action='store_true', help='enable experimental personal plans')
    parser.add_argument('--legacy-work', action='store_true')
    parser.add_argument('--retry-guard', action='store_true')
    parser.add_argument('--routes', action='store_true')
    args = parser.parse_args()
    seed = args.seed if args.seed is not None else uuid4().int % (2**31)
    planner = LocalPlanner(args.endpoint)
    world = OpenWorld.fixture(count=args.count, seed=seed, rooms=2, practice_source=True,
                              notice_delay=300, redistribute=args.redistribute)
    root = Path(__file__).resolve().parents[3]
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    path = root / 'logs' / f'open-watch-{stamp}-{seed}-{uuid4().hex[:6]}.jsonl'
    path.parent.mkdir(exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        print(f'Follow this file in the observer: {path}', flush=True)
        cursor = len(world.state['events'])
        for row in OpenRuntime(world, planner, planning=args.planning,
                               continuity=not args.legacy_work, retry_guard=args.retry_guard,
                               routes=args.routes).iter_run(args.turns, args.seconds):
            events = world.state['events']
            row['world_events'] = [event for event in events[cursor:] if event['kind'] in OUTCOMES | PRIVATE_SOCIAL | WORK_EVENTS]
            cursor = len(events)
            print(json.dumps(row, ensure_ascii=False), file=stream, flush=True)
            if row['status'] == 'planner_error' and row['reason'].startswith('local model response failed:'):
                print(row['reason'], flush=True)
                return 1
    print('Finished; the same file can now be replayed.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
