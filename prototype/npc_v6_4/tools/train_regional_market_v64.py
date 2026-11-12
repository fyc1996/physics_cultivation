"""Train regional transport, listing and buyer choices from native branches."""
import argparse
from collections import Counter
from copy import deepcopy
import gc
from hashlib import sha256
import json
import os
from pathlib import Path

if __name__ == '__main__':
    for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
        os.environ[variable] = '1'

import torch

from prototype.npc_policy.policy_v64_regional_market import MarketRanker, facts, features
from prototype.shared_world.cultivation_runtime_v64_market import MindRuntime, SocialWorld, binding, load
from prototype.shared_world.regional_trade_v64 import options
from .collect_organization_aid_v64 import submit
from .evaluate_long500_v64 import MODELS
from .regional_supply_diagnostic import _fixture, STEWARD, SOURCE


SELLER, BUYER = 'actor.4', 'actor.2'
ROOTS = dict(train=range(208500, 208508), development=range(208508, 208512),
             heldout=range(208512, 208516))
PARENTS = {**MODELS, 'cash_weights': Path(
    'prototype/npc_policy/runs/v64-organization-cash-corrected-20261201/144/manifest.json')}


def fixture(seed, restricted):
    world = _fixture(seed, SocialWorld)
    charter = None
    if restricted:
        charter = submit(world, STEWARD, 'local_charter', destination='fields', seconds=3600)['reference']
    return world, charter


def utility(role, inputs):
    _, cash, inventory, harvest, price, skilled, wealth, cultivation, caution, empty = inputs
    if role in ('outbound', 'permit'):
        return .65*wealth + .35*(1-cash) - .78*cultivation - .23 - (.09 if role == 'permit' else 0)
    if role == 'harvest':
        return .23 + .72*wealth - .45*inventory
    if role == 'return':
        return .79*harvest + .45*empty + .13*cultivation - .21
    if role == 'sell':
        return .33 + .73*wealth + .12*price*(1-caution) - .49*price*caution - .22*cash
    return .40 + .34*skilled + .77*cultivation - 1.02*price - .50*wealth - .20*caution - .72*inventory


def local_examples(world, actor, wanted, seed):
    view = world.observe(actor)
    generator = torch.Generator().manual_seed(seed)
    people = [dict(values={'wealth': w, 'cultivation': g}, traits={'caution': c})
              for w, g, c in torch.randint(5, 96, (8, 3), generator=generator).tolist()]
    cases = []
    for row in options(view):
        name, action = row['market_role'], row['action']
        if name not in wanted:
            continue
        branch = SocialWorld(deepcopy(world.state), world.native)
        receipt = submit(branch, actor, action['verb'], **action['terms'])
        branch.validate()
        cases.append(dict(action=action, receipt=receipt,
                          samples=[dict(x=features(view, mind, row),
                                        y=utility(name, facts(view, mind, row))) for mind in people]))
    return cases


def prepare(seed):
    world, charter = fixture(seed, seed % 2 == 0)
    examples = local_examples(world, SELLER, {'outbound', 'permit'}, seed)
    if charter:
        submit(world, SELLER, 'local_pass', charter=charter)
    submit(world, SELLER, 'travel', place='fields')
    world.advance(300)
    examples.extend(local_examples(world, SELLER, {'harvest', 'return'}, seed))
    submit(world, SELLER, 'gather', source=SOURCE, quantity=4)
    world.advance(300)
    examples.extend(local_examples(world, SELLER, {'return'}, seed))
    submit(world, SELLER, 'travel', place='valley')
    world.advance(300)
    market = world.observe(SELLER)['regional_trade_v64']
    examples.extend(local_examples(world, SELLER, {'sell'}, seed))
    submit(world, SELLER, 'sell', lot=market['harvests'][0]['id'], quantity=4, price=(1, 3, 6)[seed % 3])
    examples.extend(local_examples(world, BUYER, {'buy'}, seed))
    return dict(seed=seed, branches=examples)


def evaluate(seed, restricted, scorer):
    world, _ = fixture(seed, restricted)
    runtime = MindRuntime(world, scorer)
    start, cursor = world.state['now'], world.state['sequence']
    rows = []
    end = start+1500
    while world.state['now'] < end:
        remaining = end-world.state['now']
        rows.extend({k: row[k] for k in ('actor', 'at', 'action', 'receipt') if k in row}
                    for row in runtime.iter_run(100, remaining))
        if not runtime.last_run['decisions'] and world.state['now'] != end:
            raise RuntimeError('regional scheduler did not progress')
    world.validate()
    events = world.state['events'][cursor:]
    trades = [e for e in events if e['kind'] == 'Traded'
              and e.get('offer') in world.state['offers']
              and world.state['offers'][e['offer']]['lot'] in world._regional_batches()]
    return dict(seed=seed, restricted=restricted, seconds=world.state['now']-start,
                decisions=rows, trades=trades, events=dict(Counter(e['kind'] for e in events)))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', type=Path, required=True)
    cli.add_argument('--evaluate-only', action='store_true')
    cli.add_argument('--heldout-start', type=int, default=ROOTS['heldout'].start)
    for key, path in PARENTS.items():
        cli.add_argument('--'+key.replace('_', '-'), type=Path, default=path)
    args = cli.parse_args()
    roots = dict(ROOTS, heldout=range(args.heldout_start, args.heldout_start+len(ROOTS['heldout'])))
    if set(roots['heldout']) & (set(roots['train']) | set(roots['development'])):
        cli.error('heldout roots overlap training or development')
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    config = {key: getattr(args, key) for key in PARENTS}
    manifest = config.pop('model')
    if args.evaluate_only:
        report = json.loads((args.output / 'report.json').read_text(encoding='utf-8'))
        if report.get('heldout', list(ROOTS['heldout'])) != list(roots['heldout']):
            raise ValueError('retained evaluation has different heldout roots')
        return evaluate_suite(args.output, manifest, config, report)
    scorer = load(manifest, **config)
    parent_identity = scorer.identity
    del scorer
    gc.collect()
    args.output.mkdir(parents=True, exist_ok=False)
    datasets, checksums = {}, {}
    for split, seeds in roots.items():
        worlds = [prepare(seed) for seed in seeds]
        blob = json.dumps(worlds).encode()
        (args.output / f'{split}.json').write_bytes(blob)
        checksums[split] = sha256(blob).hexdigest()
        rows = [row for w in worlds for b in w['branches'] for row in b['samples']]
        datasets[split] = tuple(torch.tensor([row[key] for row in rows], dtype=torch.float32) for key in ('x', 'y'))
    model = MarketRanker()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.067)
    milestones = {}

    def loss(split):
        x, y = datasets[split]
        return (model(x)-y).square().mean()

    for step in range(1, 145):
        optimizer.zero_grad()
        loss('train').backward()
        optimizer.step()
        if step in (48, 144):
            dest = args.output / str(step)
            dest.mkdir()
            artifact = dest / 'weights.pt'
            torch.save(model.state_dict(), artifact)
            contract = dict(parent=parent_identity, driver=binding()['sha256'],
                            weights=sha256(artifact.read_bytes()).hexdigest())
            (dest / 'manifest.json').write_text(json.dumps(dict(identity=contract, dataset_sha256=checksums,
                preference_source='designed_utility', steps=step), indent=2), encoding='utf-8')
            milestones[step] = float(loss('development').detach())
    selected = min(milestones, key=milestones.get)
    from prototype.npc_policy.mind_v5 import digest
    selected_meta = json.loads((args.output / str(selected) / 'manifest.json').read_text(encoding='utf-8'))
    report = dict(model=digest(selected_meta['identity']), selected=selected, development=milestones,
                  heldout=list(roots['heldout']), runs=[])
    (args.output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return evaluate_suite(args.output, manifest, config, report)


def evaluate_suite(folder, manifest, config, report):
    recorded = {(entry['arm'], entry['seed']) for entry in report['runs']}
    weights = folder / str(report['selected']) / 'manifest.json'
    for arm in ('parent', 'trained'):
        ranker = load(manifest, market_weights=weights if arm == 'trained' else None, **config)
        if arm == 'trained' and ranker.identity != report['model']:
            raise ValueError('retained market evaluation has different weights')
        for seed in report.get('heldout', ROOTS['heldout']):
            if (arm, seed) in recorded:
                continue
            result = evaluate(seed, restricted=seed % 2 == 0, scorer=ranker)
            (folder / f'{arm}-{seed}.json').write_text(json.dumps(result), encoding='utf-8')
            brief = dict(seed=seed, arm=arm, seconds=result['seconds'], restricted=result['restricted'],
                         trades=len(result['trades']))
            report['runs'].append(brief)
            (folder / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
            print(brief, flush=True)
            gc.collect()
        del ranker
        gc.collect()


if __name__ == '__main__':
    main()
