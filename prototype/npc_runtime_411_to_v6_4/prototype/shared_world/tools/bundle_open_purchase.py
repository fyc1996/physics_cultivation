"""Publish natural runs and continuations without the observer-only stock checks."""

import argparse
import json
from collections import Counter
from pathlib import Path

from .bundle_open_replanning import read_jsonl
from .bundle_open_work import frames
from .measure_open_purchase import ARCHIVED, FRESH
from .measure_open_routes import EVENTS


def segment(path, world, start_sequence, expected):
    rows = read_jsonl(path / 'trace.jsonl')
    if len(rows) != expected:
        raise ValueError(f'incomplete replay: {path}')
    latest = max((event['sequence'] for row in rows for event in row['world_events']), default=start_sequence)
    tail = [event for event in world['events'] if event['sequence'] > latest and event['kind'] in EVENTS]
    replay = frames(rows, tail)
    for original, frame in zip(rows, replay):
        route = original.get('context', {}).get('observation', {}).get('routes')
        if route is not None:
            frame['context']['observation']['routes'] = route
    return replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('previous', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    runs = {}
    for seed in FRESH + ARCHIVED:
        folder = args.root / str(seed)
        if seed in ARCHIVED and not (folder / 'summary.json').is_file():
            folder = args.root / f'{seed}-wide'
        if not (folder / 'summary.json').is_file():
            continue
        result = json.loads((folder / 'summary.json').read_text(encoding='utf-8'))
        final = json.loads((folder / 'final.json').read_text(encoding='utf-8'))['world']
        offset, earlier = 0, []
        result['counts'] = dict(decisions=result['decisions'])
        if seed in ARCHIVED:
            source = args.previous / str(seed)
            before = json.loads((source / 'summary.json').read_text(encoding='utf-8'))
            old_world = json.loads((source / 'final.json').read_text(encoding='utf-8'))['world']
            earlier = segment(source, old_world, 0, before['counts']['decisions'])
            offset = old_world['sequence']
            result['counts']['decisions'] += before['counts']['decisions']
            result['events'] = dict(Counter(result['events']) + Counter(before['events']))
        result['purchase_kind'] = 'continuation' if seed in ARCHIVED else 'new'
        rows = earlier + segment(folder, final, offset, result['decisions'])
        runs[f'purchase-{seed}'] = dict(summary=result, rows=rows)
    args.output.write_text('const OBS_PURCHASE_RUNS = ' + json.dumps(runs, separators=(',', ':')) + ';\n',
                           encoding='utf-8')
    print(f'Bundled {len(runs)} natural purchase replays')


if __name__ == '__main__':
    main()
