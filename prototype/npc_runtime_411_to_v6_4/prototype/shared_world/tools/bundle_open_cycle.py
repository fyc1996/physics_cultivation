"""Build offline natural playbacks from measured decisions plus actual terminal events."""

import argparse
import json
from pathlib import Path

from ..open_work import WORK_EVENTS
from .bundle_open_replanning import read_jsonl
from .bundle_open_work import frames
from .measure_open_cycle import SEEDS
from .measure_open_replanning import EFFECTS


def measured(path, seed):
    summary = json.loads((path / 'summary.json').read_text(encoding='utf-8'))
    rows = read_jsonl(path / 'trace.jsonl')
    if summary['seed'] != seed or summary['counts']['decisions'] != len(rows):
        raise ValueError(f'natural trace is incomplete: {seed}')
    world = json.loads((path / 'final.json').read_text(encoding='utf-8'))['world']
    latest = max((event['sequence'] for row in rows for event in row['world_events']), default=0)
    return summary, rows, world, latest


def project(rows, world, after):
    tail = [event for event in world['events'] if event['kind'] in EFFECTS | WORK_EVENTS and event['sequence'] > after]
    projected = frames(rows, tail)
    for frame, row in zip(projected, rows):
        frame['model_ms'] = row['model_ms']
    return projected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    runs = {}
    for seed in SEEDS:
        path = args.root / str(seed)
        if not (path / 'summary.json').is_file():
            continue
        summary, rows, world, latest = measured(path, seed)
        projected = project(rows, world, latest)
        runs[f'cycle-{seed}'] = dict(summary=summary, rows=projected)
        extended = args.root / f'extended-{seed}'
        if (extended / 'summary.json').is_file():
            late, decisions, final, last = measured(extended, seed)
            late['extended'] = True
            runs[f'cycle-extended-{seed}'] = dict(summary=late, rows=projected + project(decisions, final,
                                                                                      max(last, world['sequence'])))
    args.output.write_text('const OBS_CYCLE_RUNS = ' + json.dumps(runs, separators=(',', ':')) + ';\n', encoding='utf-8')
    print(f'Bundled {len(runs)} observed natural worlds')


if __name__ == '__main__':
    main()
