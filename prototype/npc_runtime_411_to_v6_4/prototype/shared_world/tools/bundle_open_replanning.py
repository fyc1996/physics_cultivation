"""Bundle matched, completed measurements for the offline observer."""

import argparse
import json
from pathlib import Path


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def trim(row):
    context = row.get('context', {})
    observation = context.get('observation', {})
    social = observation.get('social', {})
    kept = {key: row[key] for key in ('at', 'actor', 'source', 'status', 'goal', 'action', 'receipt',
                                     'reason', 'feedback', 'pursuit', 'world_events') if key in row}
    kept['context'] = {key: context[key] for key in ('direct_inputs', 'decision_facts', 'pursuit') if key in context}
    kept['context']['observation'] = dict(inventory=observation.get('inventory', []),
                                          social={key: social[key] for key in ('contacts', 'proposals') if key in social})
    return kept


def bundle(root):
    pairs = {}
    arms = ('baseline', 'plan')
    for cohort in ('development', 'unseen'):
        paths = {arm: root / f'pilot-{arm}-{cohort}' for arm in arms}
        settings = [{key: value for key, value in json.loads((paths[arm] / 'settings.json').read_text()).items()
                     if key != 'arm'} for arm in arms]
        if settings[0] != settings[1]:
            raise ValueError(f'{cohort}: arm settings do not match')
        summaries = {arm: {row['seed']: row for row in read_jsonl(paths[arm] / 'summary.jsonl')} for arm in arms}
        for seed in settings[0]['seeds']:
            pair = dict(seed=seed, cohort=cohort)
            for arm in arms:
                summary = summaries[arm][seed]
                rows = read_jsonl(paths[arm] / f'{seed}.jsonl')
                if not rows or len(rows) != summary['counts']['decisions']:
                    raise ValueError(f'{cohort}/{arm}/{seed}: incomplete measurement')
                pair[arm] = dict(summary=summary, rows=[trim(row) for row in rows])
            pairs[seed] = pair
    return pairs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    pairs = bundle(args.root)
    args.output.write_text('const OBS_COMPARISONS = ' + json.dumps(pairs, separators=(',', ':')) + ';\n',
                           encoding='utf-8')
    print(f'Bundled {len(pairs)} matched seed pairs')


if __name__ == '__main__':
    main()
