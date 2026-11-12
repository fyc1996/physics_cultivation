"""Publish complete paired measurements as offline observer data."""

import argparse
import json
from pathlib import Path

from ..open_situation import situation
from .bundle_open_replanning import read_jsonl, trim


def bundle(root):
    pairs = {}
    summaries = {(row['seed'], row['arm']): row for row in read_jsonl(root / 'summary.jsonl')}
    settings = json.loads((root / 'settings.json').read_text(encoding='utf-8'))
    for cohort, fixtures in settings['cohorts'].items():
        for seed, profile in fixtures:
            pair = dict(seed=seed, profile=profile, cohort=cohort)
            for arm, slot in (('baseline', 'baseline'), ('situation', 'plan')):
                summary = summaries.get((seed, arm))
                if not summary:
                    break
                rows = read_jsonl(root / f'{seed}-{arm}.jsonl')
                if len(rows) != summary['counts']['decisions'] or not rows or summary['cohort'] != cohort or summary['profile'] != profile:
                    raise ValueError(f'{seed}/{arm}: metadata does not match')
                trimmed = []
                for row in rows:
                    output = trim(row)
                    if arm == 'situation':
                        output['context']['situation'] = row['context']['situation']
                    else:
                        output['option_audit'] = situation(row['context'])
                    trimmed.append(output)
                pair[slot] = dict(summary=summary, rows=trimmed)
            if 'plan' in pair:
                pairs[f'situation-{seed}'] = pair
    return pairs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    data = bundle(args.root)
    args.output.write_text('const OBS_SITUATIONS = ' + json.dumps(data, separators=(',', ':')) + ';\n', encoding='utf-8')
    print(f'Bundled {len(data)} completed pairs')


if __name__ == '__main__':
    main()
