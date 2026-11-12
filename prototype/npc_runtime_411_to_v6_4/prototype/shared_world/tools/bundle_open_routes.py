"""Bundle only measured natural route runs for the offline 2D observer."""

import argparse
import json
from pathlib import Path

from .bundle_open_replanning import read_jsonl
from .bundle_open_work import frames
from .measure_open_routes import CASES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    runs = {}
    for seed in CASES:
        path = args.root / str(seed)
        if not (path / 'summary.json').is_file():
            continue
        summary = json.loads((path / 'summary.json').read_text(encoding='utf-8'))
        rows = read_jsonl(path / 'trace.jsonl')
        if len(rows) != summary['counts']['decisions']:
            raise ValueError(f'incomplete route trace: {seed}')
        replay = frames(rows, summary['tail'])
        for original, item in zip(rows, replay):
            observation = original.get('context', {}).get('observation', {})
            if 'routes' in observation:
                item['context']['observation']['routes'] = observation['routes']
        runs[f'route-{seed}'] = dict(summary=summary, rows=replay)
    args.output.write_text('const OBS_ROUTE_RUNS = ' + json.dumps(runs, ensure_ascii=True, separators=(',', ':')) + ';\n',
                           encoding='utf-8')
    print(f'Bundled {len(runs)} natural route runs')


if __name__ == '__main__':
    main()
