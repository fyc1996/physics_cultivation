"""Replay every new curriculum trajectory and verify exact inherited tensors."""

import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path

import numpy as np

from prototype.npc_policy.dataset_v5 import load, dump, PARENT_DATA
from ..mind_runtime import MindRuntime


def run(dataset, output):
    root = Path(dataset)
    report = dict(schema='mind-course-audit/0.5', splits={})
    for split in ('train', 'validation'):
        data, manifest = load(root, split)
        count = manifest['splits'][split]['inherited']
        with np.load(PARENT_DATA / f'{split}.npz', allow_pickle=False) as parent:
            assert np.array_equal(data['x'][:count, :, :148], parent['x'])
            assert np.count_nonzero(data['x'][:count, :, 148:]) == 0
            for key in ('mask', 'p', 'acceptable'):
                assert np.array_equal(data[key][:count], parent[key])
        initial = json.loads((root / f'{split}-initial.json').read_text(encoding='utf-8'))
        expected = defaultdict(list)
        with gzip.open(root / f'{split}-executions.jsonl.gz', 'rt', encoding='utf-8') as stream:
            for line in stream:
                entry = json.loads(line)
                entry['row'].pop('model_ms', None)
                expected[str(entry['seed'])].append(entry['row'])
        decisions = 0
        for seed, saved in initial.items():
            runtime = MindRuntime.restore(saved, None)
            rows = runtime.run(len(expected[seed]), 130 * 86400)
            for row in rows:
                row.pop('model_ms', None)
            if rows != expected[seed]:
                raise ValueError(f'course replay diverged: {split}/{seed}')
            decisions += len(rows)
        report['splits'][split] = dict(replayed_worlds=len(initial), replayed_decisions=decisions,
                                      inherited_exact_rows=count)
        print(f'{split}: {len(initial)} worlds and {decisions} decisions replayed exactly', flush=True)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    dump(output, report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    run(args.dataset, args.output)
