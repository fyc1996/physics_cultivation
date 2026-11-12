"""Train and compare native cash custody decisions at fixed observation horizons."""
import argparse
from copy import deepcopy
import gc
from hashlib import sha256
import json
from pathlib import Path

import torch

from prototype.npc_policy.policy_v64_cash import CashRanker, facts, features, role
from prototype.shared_world.cultivation_runtime_v64_cash import MindRuntime, SocialWorld, binding, load
from prototype.shared_world.observer.play_v64_aid import prepare_aid_demo
from prototype.shared_world.organization_cash_v64 import EVENT, options
from prototype.shared_world.tools.collect_organization_aid_v64 import submit
from prototype.shared_world.tools.evaluate_long500_v64 import MODELS


STEWARD, DONOR, CLAIMANT = 'actor.0', 'actor.1', 'actor.2'
ROOTS = dict(train=range(208400, 208410), development=range(208410, 208414), heldout=range(208414, 208420))


def fixture(seed, demand):
    world = SocialWorld.fixture(count=4, seed=seed, plants=0)
    prepare_aid_demo(world)
    if demand:
        submit(world, CLAIMANT, 'org_aid_request', amount=12, seconds=1800)
    return world


def value(kind, nums):
    _, affiliation, reciprocity, autonomy, cash, amount, demand, served, reserved, busy = nums
    if kind == 'org_cash_deposit':
        return .57*affiliation + .52*reciprocity + .84*cash + .1*amount - .65 - 1.08*reserved
    if kind == 'org_cash_offer':
        return 1.25*demand + .33*reciprocity + .15*amount - .84 - 1.5*served - .15*busy
    if kind == 'accept':
        return .73*amount + .46*reciprocity - .52*autonomy - .6*cash - .25
    return .74*autonomy + .58*cash - .87


def collect(world, actor, verb, seed):
    view = world.observe(actor)
    generator = torch.Generator().manual_seed(seed)
    personas = [dict(values=dict(zip(('affiliation', 'reciprocity', 'autonomy'), group)))
                for group in torch.randint(5, 96, (8, 3), generator=generator).tolist()]
    samples = []
    for option in options(view):
        action = option['action']
        if action['verb'] != verb:
            continue
        branch = SocialWorld(deepcopy(world.state), world.native)
        receipt = submit(branch, actor, verb, **action['terms'])
        branch.validate()
        rows = [dict(x=features(view, persona, option), y=value(role(action), facts(view, persona, option)))
                for persona in personas]
        samples.append(dict(action=action, receipt=receipt, samples=rows))
    return samples


def capture(seed):
    world = fixture(seed, seed % 2 == 0)
    rows = collect(world, DONOR, 'org_cash_deposit', seed)
    submit(world, DONOR, 'org_cash_deposit', amount=12)
    rows.extend(collect(world, DONOR, 'org_cash_deposit', seed))
    rows.extend(collect(world, STEWARD, 'org_cash_offer', seed))
    proposal = submit(world, STEWARD, 'org_cash_offer', to=CLAIMANT, amount=10, seconds=1200)['reference']
    rows.extend(collect(world, CLAIMANT, 'social_respond', seed))
    submit(world, CLAIMANT, 'social_respond', proposal=proposal, version=1,
           decision='accept' if seed % 2 else 'decline')
    rows.extend(collect(world, STEWARD, 'org_cash_offer', seed))
    return dict(seed=seed, branches=rows)


def evaluate(seed, scorer):
    world = fixture(seed, demand=True)
    submit(world, DONOR, 'org_cash_deposit', amount=12)
    runtime = MindRuntime(world, scorer)
    start, cursor = world.state['now'], world.state['sequence']
    trace = [{k: row[k] for k in ('actor', 'at', 'action', 'receipt') if k in row}
             for row in runtime.iter_run(75, 360)]
    world.validate()
    events = [row for row in world.state['events'][cursor:] if row['kind'] == EVENT]
    grants = world.observe(CLAIMANT)['organization_cash_v64']['grants']
    return dict(seed=seed, elapsed=world.state['now']-start, trace=trace, cash_events=events, grants=grants)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name, path in MODELS.items():
        parser.add_argument('--'+name.replace('_', '-'), default=path, type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--heldout-start', type=int, default=ROOTS['heldout'].start)
    parser.add_argument('--evaluate-only', action='store_true')
    args = parser.parse_args()
    roots = dict(ROOTS, heldout=range(args.heldout_start, args.heldout_start+len(ROOTS['heldout'])))
    if set(roots['heldout']) & (set(roots['train']) | set(roots['development'])):
        parser.error('heldout roots overlap training or development')
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    parent_args = {name: getattr(args, name) for name in MODELS}
    manifest = parent_args.pop('model')
    prior = load(manifest, **parent_args)
    if not args.evaluate_only:
        args.output.mkdir(parents=True, exist_ok=False)
    data, hashes = {}, {}
    for split, seeds in roots.items():
        path = args.output / f'{split}.json'
        if args.evaluate_only:
            payload = path.read_bytes()
            collected = json.loads(payload)
            if [record['seed'] for record in collected] != list(seeds):
                raise ValueError(f'{split} world roots do not match the retained data')
        else:
            collected = [capture(seed) for seed in seeds]
            payload = json.dumps(collected).encode()
            path.write_bytes(payload)
        hashes[split] = sha256(payload).hexdigest()
        rows = [r for c in collected for b in c['branches'] for r in b['samples']]
        data[split] = tuple(torch.tensor([row[key] for row in rows], dtype=torch.float32) for key in ('x', 'y'))
    model = CashRanker()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.07)
    losses = {}

    def loss(split):
        x, y = data[split]
        return (model(x)-y).square().mean()

    if args.evaluate_only:
        for step in (48, 144):
            path = args.output / str(step) / 'manifest.json'
            if json.loads(path.read_text(encoding='utf-8'))['dataset_sha256'] != hashes:
                raise ValueError('retained weight data digests do not match')
            model = load(manifest, cash_weights=path, **parent_args).cash_model.cpu()
            losses[step] = float(loss('development').detach())
    else:
        for step in range(1, 145):
            optimizer.zero_grad()
            loss('train').backward()
            optimizer.step()
            if step in (48, 144):
                folder = args.output / str(step)
                folder.mkdir()
                artifact = folder / 'weights.pt'
                torch.save(model.state_dict(), artifact)
                meta = dict(identity=dict(parent=prior.identity, driver=binding()['sha256'],
                                          weights=sha256(artifact.read_bytes()).hexdigest()),
                            dataset_sha256=hashes, steps=step, preference_source='designed_utility')
                (folder / 'manifest.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
                losses[step] = float(loss('development').detach())
    selected = min(losses, key=losses.get)
    new = load(manifest, cash_weights=args.output / str(selected) / 'manifest.json', **parent_args)
    report = dict(model=new.identity, selected=selected, development=losses, roots={k: list(v) for k, v in roots.items()},
                  runs=[])
    for seed in roots['heldout']:
        for arm, scorer in (('baseline', prior), ('trained', new)):
            path = args.output / f'{arm}-{seed}.json'
            if args.evaluate_only and path.is_file():
                evidence = json.loads(path.read_text(encoding='utf-8'))
            else:
                evidence = evaluate(seed, scorer)
                path.write_text(json.dumps(evidence), encoding='utf-8')
            brief = dict(seed=seed, arm=arm, elapsed=evidence['elapsed'], grants=[r['status'] for r in evidence['grants']])
            report['runs'].append(brief)
            (args.output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
            print(brief, flush=True)
            gc.collect()


if __name__ == '__main__':
    main()
