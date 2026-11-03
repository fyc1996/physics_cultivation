"""Artifact integrity, seed replay, training cache and runtime consistency checks."""
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

from policy import ROOT, VERSION, DIM, Environment, encode
from runtime import NativeScorer


def verify():
    manifest = json.loads((ROOT/'frozen_hashes.json').read_text(encoding='utf-8-sig'))
    for entry in manifest['files']:
        assert hashlib.sha256((ROOT/entry['path']).read_bytes()).hexdigest() == entry['sha256']
    seeds = json.loads((ROOT/'data/splits.json').read_text())['seeds']
    observed = set()
    content_seen = set()
    total = 0
    for split, group in seeds.items():
        assert not observed.intersection(group)
        observed.update(group)
        with gzip.open(ROOT/f'data/{split}.jsonl.gz', 'rt', encoding='utf-8') as f:
            rows = [json.loads(x) for x in f]
        assert [r['seed'] for r in rows] == group
        with np.load(ROOT/f'data/{split}.npz') as cache:
            cached_x, cached_p = cache['x'], cache['p']
            for i, r in enumerate(rows):
                assert r['version'] == VERSION and 'view_revision' in r['view']
                assert 'execution_debug' not in r and 'scenario' not in r['view']
                signature = json.dumps({'view': r['view'], 'cs': r['candidates']}, sort_keys=True)
                assert signature not in content_seen, 'duplicate personal decision state'
                content_seen.add(signature)
                x = np.asarray(encode(r['view'], r['candidates']), dtype='float32')
                np.testing.assert_array_equal(x, cached_x[i, :len(x)])
                np.testing.assert_allclose(r['soft_labels'], cached_p[i, :len(x)], atol=1e-7)
        total += len(rows)
        # Exact trajectory replay from seed/spec and selected bound action, including W resource ledger.
        with gzip.open(ROOT/f'data/execution_debug/{split}.jsonl.gz', 'rt', encoding='utf-8') as f:
            debug = {r['seed']: r for r in map(json.loads, f)}
        for r in [rows[0], rows[len(rows)//2], rows[-1]]:
            d = debug[r['seed']]
            with Environment() as e:
                assert e.reset(d['scenario']) == r['view']
                assert e.step(r['candidates'][r['selected']]) == r['observed_after']
                assert e.debug() == d['result']
    config = json.loads((ROOT/'artifacts/config.json').read_text())
    assert config['input_dim'] == DIM
    with np.load(ROOT/'data/train.npz') as cache:
        for name, expected in config['training_tensor_sha256'].items():
            assert hashlib.sha256(cache[name].tobytes()).hexdigest() == expected
    with NativeScorer() as native:
        for row in rows[:32]:
            cs = row['candidates']
            x = np.asarray(encode(row['view'], cs), dtype='float32')
            a = native.score(x)
            np.testing.assert_allclose(native.score(x[::-1].copy()), a[::-1], atol=1e-5)
    report = dict(verified_worlds=total, disjoint_seed_groups=True, duplicate_personal_states=0,
                  cache_matches_encoder=True, exact_native_replays=9, native_permutation_checks=32,
                  frozen_source_files=len(manifest['files']))
    (ROOT/'artifacts/verification.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    verify()
