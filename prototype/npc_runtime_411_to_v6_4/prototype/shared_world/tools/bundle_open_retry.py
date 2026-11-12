"""Build observer pairs from real retry traces and exact shared checkpoints."""

import argparse
import json
from pathlib import Path

from .bundle_open_replanning import read_jsonl
from .bundle_open_work import frames
from .measure_open_retry import NEW, OLD


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    pairs = {}
    for seed in OLD + NEW:
        path = args.root / str(seed)
        if not (path / 'summary.json').is_file():
            continue
        report = json.loads((path / 'summary.json').read_text(encoding='utf-8'))
        common = report['common']
        pair = dict(seed=seed, cohort='unseen' if seed in NEW else 'development', study='retry')
        for arm, location in (('baseline', 'baseline'), ('guard', 'plan')):
            value = report['arms'][arm]
            rows = read_jsonl(path / arm / 'trace.jsonl')
            if len(rows) != value['counts']['decisions']:
                raise ValueError(f'incomplete trace: {seed}/{arm}')
            summary = {key: val for key, val in value.items() if key not in ('tail', 'checkpoints')}
            summary.update(common_at=common, common=value['checkpoints'].get(str(common)))
            projected = frames(rows, value['tail'])
            for item, row in zip(projected, rows):
                facts = row.get('context', {}).get('observation', {}).get('retry_rules')
                if facts is not None:
                    item['context']['observation']['retry_rules'] = facts
                if 'model_ms' in row:
                    item['model_ms'] = row['model_ms']
            pair[location] = dict(summary=summary, rows=projected)
        pairs[f'retry-{seed}'] = pair
    args.output.write_text('const OBS_RETRY_RUNS = ' + json.dumps(pairs, separators=(',', ':')) + ';\n',
                           encoding='utf-8')
    print(f'Bundled {len(pairs)} real retry pairs')


if __name__ == '__main__':
    main()
