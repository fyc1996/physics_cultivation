"""World-grouped, K-only engineering supervision and inherited 511 rehearsal."""

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

import numpy as np

from . import unified_dataset_v4 as parent_course
from .mind_v5 import Mind, message
from .model_v5 import bindings, sha
from .policy_v5 import WIDTH, FEATURE_SHA, encode, teacher, MAX_OPTIONS
from prototype.shared_world.mind_runtime import MindRuntime
from prototype.shared_world.open_sandbox import sandbox
from prototype.shared_world.g1_execution import MEDIUM
from prototype.shared_world.open_routes import allocations


SEEDS = dict(train=tuple(range(72000, 72024)), validation=tuple(range(73000, 73008)))
PARENT_DATA = Path('prototype/npc_policy/datasets/unified-access-v1')


def dump(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding='utf-8')


def fixture(seed):
    world = sandbox(seed, ('scarce', 'mature', 'mixed', 'ready')[seed % 4])
    if seed % 4 == 1:
        for actor in ('actor.0', 'actor.1'):
            lots = {row['id']: row['quantity'] for row in world.observe(actor)['inventory'] if row['item'] == MEDIUM}
            inputs = next(allocations(lots, world.rules.gate['material_quantity']))
            world.command('course.mature.' + actor, actor, 'start_with_lots', inputs=inputs)
        world.advance(125 * 86400)
    mode = seed % 6
    if mode in (1, 5):
        world.command('course.ask', 'actor.0', 'say', to='actor.1', text=message('ask', 'stock' if mode == 1 else 'learning'))
    if mode in (2, 4):
        world.command('course.claim', 'actor.1', 'say', to='actor.0', text=message('inform', 'stock', value=4))
        world.command('course.order', 'actor.0', 'buy_request', to='actor.1', item=MEDIUM,
                      quantity=1, price=4 if mode == 2 else 20, ttl=7 * 86400)
    if mode == 3:
        lot = world.observe('actor.0')['inventory'][0]['id']
        world.command('course.work', 'actor.0', 'read_label', lot=lot)
    return world


def build(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    sources = bindings()
    summaries = {}
    for split, seeds in SEEDS.items():
        inherited, parent_rows = parent_course.checked(PARENT_DATA, split)
        vectors, probabilities, acceptables, metadata = [], [], [], []
        initial, trajectories = {}, []
        for seed in seeds:
            runtime = MindRuntime(fixture(seed), None)
            initial[str(seed)] = runtime.checkpoint()
            seen = set()

            def collect(context, mind, options):
                marker = (context['actor'], mind.state['decisions'], options[0]['stage'])
                if marker in seen:
                    return
                seen.add(marker)
                for augmentation in range(3):
                    instance = Mind.load(mind.dump())
                    if augmentation:
                        group = 'traits' if augmentation == 1 else 'values'
                        instance.state[group] = {key: 100 - value for key, value in instance.state[group].items()}
                    features = encode(context, instance, options)
                    scores = teacher(features)
                    probability = np.exp((scores - scores.max()) / .5)
                    probability /= probability.sum()
                    vectors.append(features)
                    probabilities.append(probability)
                    acceptables.append(scores >= scores.max() - .4)
                    metadata.append(dict(group=f'world:{seed}', seed=seed, stage=options[0]['stage'],
                                         augmentation=augmentation, actor=context['actor'],
                                         personal_revision=instance.state['revision'],
                                         source='K_ONLY_ENGINEERING_TEACHER', options=[dict(
                                             goal=option['goal'], route=option['route'], target=option['target'],
                                             action=option.get('action')) for option in options]))

            runtime.collect = collect
            rows = runtime.run(16, 130 * 86400)
            trajectories.extend(dict(seed=seed, row=row) for row in rows)
            print(f'{split}: world {seed}, {len(rows)} actual teacher decisions', flush=True)
        count = len(inherited['x']) + len(vectors)
        data = dict(x=np.zeros((count, MAX_OPTIONS, WIDTH), np.float32),
                    p=np.zeros((count, MAX_OPTIONS), np.float32), mask=np.zeros((count, MAX_OPTIONS), bool),
                    acceptable=np.zeros((count, MAX_OPTIONS), bool))
        old_count = len(inherited['x'])
        data['x'][:old_count, :, :148] = inherited['x']
        for key in ('p', 'mask', 'acceptable'):
            data[key][:old_count] = inherited[key]
        for offset, (features, probability, acceptable) in enumerate(zip(vectors, probabilities, acceptables), old_count):
            size = len(features)
            if not 1 <= size <= MAX_OPTIONS:
                raise ValueError('course option bound')
            data['x'][offset, :size] = features
            data['p'][offset, :size] = probability
            data['acceptable'][offset, :size] = acceptable
            data['mask'][offset, :size] = True
        np.savez_compressed(root / f'{split}.npz', **data)
        old_metadata = [dict(group=row['physical_world_group'], stage='inherited511', source='parent_course') for row in parent_rows]
        for name, rows in ((f'{split}.jsonl.gz', old_metadata + metadata), (f'{split}-executions.jsonl.gz', trajectories)):
            with gzip.open(root / name, 'wt', encoding='utf-8') as stream:
                for row in rows:
                    stream.write(json.dumps(row, separators=(',', ':')) + '\n')
        dump(root / f'{split}-initial.json', initial)
        summaries[split] = dict(rows=count, inherited=old_count, new=len(vectors),
                                new_worlds=list(seeds), stages=dict(Counter(row['stage'] for row in metadata)),
                                groups=sorted({row['group'] for row in old_metadata + metadata}))
    if set(summaries['train']['groups']) & set(summaries['validation']['groups']):
        raise ValueError('physical world split leakage')
    if bindings() != sources:
        raise ValueError('sources changed while building course')
    files = {path.name: sha(path) for path in root.iterdir() if path.is_file()}
    manifest = dict(schema='mind-course/0.5', width=WIDTH, feature_sha256=FEATURE_SHA,
                    parent_manifest_sha256=sha(PARENT_DATA / 'manifest.json'), sources=sources,
                    files=files, splits=summaries,
                    labels='K-only engineering multi-solution supervision; not human expert gold',
                    augmentations_are_not_independent_worlds=True)
    dump(root / 'manifest.json', manifest)
    return manifest


def load(root, split):
    root = Path(root)
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    if manifest['feature_sha256'] != FEATURE_SHA or manifest['sources'] != bindings():
        raise ValueError('course source mismatch')
    for name, expected in manifest['files'].items():
        if sha(root / name) != expected:
            raise ValueError('course file checksum')
    if set(manifest['splits']['train']['groups']) & set(manifest['splits']['validation']['groups']):
        raise ValueError('course world overlap')
    with np.load(root / f'{split}.npz', allow_pickle=False) as archive:
        data = {key: archive[key] for key in ('x', 'p', 'mask', 'acceptable')}
    if (data['x'].shape[2] != WIDTH or not np.isfinite(data['x']).all()
            or not data['mask'].any(-1).all() or not np.allclose(data['p'].sum(-1), 1, atol=1e-5)
            or np.any(data['p'][~data['mask']] != 0)):
        raise ValueError('invalid course arrays')
    return data, manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.output), ensure_ascii=False))
