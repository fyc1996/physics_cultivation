"""Audit opportunities from recorded personal snapshots, without assuming unseen feasibility."""

import argparse
import json
from collections import Counter
from pathlib import Path

from ..open_situation import situation
from .bundle_open_replanning import read_jsonl


def audit(rows):
    counts = Counter()
    examples = {}
    for step, row in enumerate(rows, 1):
        frame = situation(row['context'])
        available = set(frame['available_verbs'])
        action = row.get('action') or {}
        verb = action.get('verb')
        receipt = row.get('receipt') or {}
        for candidate in ('respond', 'self_study', 'accept_reading', 'use_access', 'cultivate'):
            key = f'{candidate}_' + ('selected' if candidate == verb else 'visible_not_selected' if candidate in available else 'not_offered')
            counts[key] += 1
            examples.setdefault(key, dict(step=step, actor=row['actor'], at=row['at'], chosen=verb,
                                         incoming=frame['incoming'] if candidate == 'respond' else []))
        for entry in frame['incoming']:
            if not entry['known_acceptance_blockers']:
                counts['proposal_acceptance_not_ruled_out_by_own_facts'] += 1
        if receipt.get('accepted') is False:
            counts['world_blocked_' + receipt['reason']] += 1
        if row['status'] == 'deferred':
            counts['deferred'] += 1
    return dict(decisions=len(rows), counts=dict(counts), examples=examples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('old_pilot', type=Path)
    parser.add_argument('report', type=Path)
    args = parser.parse_args()
    runs = {f'{path.parent.name}/{path.stem}': audit(read_jsonl(path))
            for path in sorted(args.old_pilot.glob('pilot-*/*.jsonl')) if path.name != 'summary.jsonl'}
    if not runs:
        parser.error('no archived decisions found')
    totals = Counter()
    for run in runs.values():
        totals.update(run['counts'])
    with args.report.open('x', encoding='utf-8') as report:
        json.dump(dict(runs=runs, totals=totals), report, indent=2)
    print(json.dumps(totals))


if __name__ == '__main__':
    main()
