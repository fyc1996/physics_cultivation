"""Train voluntary game truce choices and observe independent party responses."""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path

if __name__ == '__main__':
    for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
        os.environ[variable] = '1'

import torch

from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.policy_v64_dispute import DisputeRanker, facts, features, role
from prototype.shared_world.cultivation_runtime_v64_dispute import MindRuntime, SocialWorld, binding, load
from prototype.shared_world.dispute_truce_v64 import EVENT, options
from .collect_organization_aid_v64 import submit
from .train_regional_market_v64 import PARENTS


A, B = 'actor.0', 'actor.1'
ROOTS = dict(train=range(208600, 208608), development=range(208608, 208612),
             heldout=range(208612, 208618))


def fixture(seed, tension):
    world = SocialWorld.fixture(count=4, seed=seed, plants=0)
    for actor in (A, B):
        if world.observe(actor)['society']['location'] != 'guild':
            submit(world, actor, 'travel', place='guild')
    world.advance(300)
    loan = submit(world, B, 'social_propose', to=A, kind='loan', ttl=600,
                  terms=dict(amount=7, duration=1800))['reference']
    submit(world, A, 'social_respond', proposal=loan, version=1, decision='accept')
    debt = world.observe(A)['interactions']['obligations'][0]['id']
    if tension:
        submit(world, B, 'life_invite_contest', to=A)
    return world, debt


def merit(choice, inputs):
    _, tension, prior_rejection, caution, assertiveness, resentment, integrity, autonomy, reciprocity = inputs
    if choice == 'dispute_offer_truce':
        return .72*tension + .65*caution + .35*integrity - .35*assertiveness -.73 - 1.25*prior_rejection
    if choice == 'accept':
        return .85*caution + .61*integrity + .25*reciprocity - .48*resentment - .39*autonomy - .43
    if choice == 'decline':
        return .44*resentment + .6*autonomy + .23*assertiveness - .59*caution - .4
    return .29*autonomy + .31*resentment - .66*integrity - .72


def branches(world, actor, wanted, seed):
    view = world.observe(actor)
    generator = torch.Generator().manual_seed(seed)
    people = [dict(traits=dict(zip(('caution', 'assertiveness', 'resentment'), values[:3])),
                   values=dict(zip(('integrity', 'autonomy', 'reciprocity'), values[3:])))
              for values in torch.randint(5, 96, (8, 6), generator=generator).tolist()]
    evidence = []
    for row in options(view):
        action = row['action']
        if action['verb'] not in wanted:
            continue
        branch = SocialWorld(deepcopy(world.state), world.native)
        receipt = submit(branch, actor, action['verb'], **action['terms'])
        branch.validate()
        evidence.append(dict(action=action, receipt=receipt, samples=[
            dict(x=features(view, person, row), y=merit(role(action), facts(view, person, row)))
            for person in people]))
    return evidence


def capture(seed):
    world, debt = fixture(seed, seed % 2 == 0)
    data = branches(world, A, {'dispute_offer_truce'}, seed)
    proposal = submit(world, A, 'dispute_offer_truce', obligation=debt, seconds=1200)['reference']
    data.extend(branches(world, B, {'dispute_reply_truce'}, seed))
    accepted = seed % 2 == 0
    submit(world, B, 'dispute_reply_truce', truce=proposal, decision='accept' if accepted else 'decline')
    data.extend(branches(world, A, {'dispute_end_truce'} if accepted else {'dispute_offer_truce'}, seed))
    return dict(seed=seed, branches=data)


def evaluate(seed, scorer):
    world, _ = fixture(seed, True)
    runtime = MindRuntime(world, scorer)
    start, cut = world.state['now'], world.state['sequence']
    rows = [{k: row[k] for k in ('actor', 'at', 'action', 'receipt') if k in row}
            for row in runtime.iter_run(70, 360)]
    world.validate()
    events = [e for e in world.state['events'][cut:] if e['kind'] == EVENT]
    status = world.observe(A)['dispute_truce_v64']['truces']
    return dict(seed=seed, seconds=world.state['now']-start, rows=rows, events=events,
                statuses=dict(Counter(r['status'] for r in status)))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', required=True, type=Path)
    cli.add_argument('--market-weights', type=Path)
    for key, default in PARENTS.items():
        cli.add_argument('--'+key.replace('_', '-'), type=Path, default=default)
    args = cli.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    parents = {key: getattr(args, key) for key in PARENTS}
    manifest = parents.pop('model')
    parents['market_weights'] = args.market_weights
    scorer = load(manifest, **parents)
    parent_identity = scorer.identity
    del scorer
    args.output.mkdir(parents=True)
    data, hashes = {}, {}
    for split, roots in ROOTS.items():
        observed = [capture(seed) for seed in roots]
        blob = json.dumps(observed).encode()
        (args.output / f'{split}.json').write_bytes(blob)
        hashes[split] = sha256(blob).hexdigest()
        rows = [r for case in observed for branch in case['branches'] for r in branch['samples']]
        data[split] = tuple(torch.tensor([r[key] for r in rows], dtype=torch.float32) for key in ('x', 'y'))
    model = DisputeRanker()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.068)
    milestones = {}

    def loss(which):
        x,y = data[which]
        return (model(x)-y).square().mean()

    for step in range(1,145):
        optimizer.zero_grad()
        loss('train').backward()
        optimizer.step()
        if step in (48, 144):
            folder = args.output / str(step)
            folder.mkdir()
            weights = folder / 'weights.pt'
            torch.save(model.state_dict(), weights)
            identity = dict(parent=parent_identity, driver=binding()['sha256'],
                            weights=sha256(weights.read_bytes()).hexdigest())
            (folder / 'manifest.json').write_text(json.dumps(dict(identity=identity,
                dataset_sha256=hashes, steps=step, preference_source='designed_utility'), indent=2), encoding='utf-8')
            milestones[step] = float(loss('development').detach())
    selected = min(milestones, key=milestones.get)
    path = args.output / str(selected) / 'manifest.json'
    report = dict(model=digest(json.loads(path.read_text(encoding='utf-8'))['identity']),
                  selected=selected, development=milestones, runs=[])
    for arm in ('baseline','trained'):
        scorer = load(manifest, dispute_weights=path if arm == 'trained' else None, **parents)
        for seed in ROOTS['heldout']:
            result = evaluate(seed, scorer)
            (args.output / f'{arm}-{seed}.json').write_text(json.dumps(result), encoding='utf-8')
            brief = dict(arm=arm, seed=seed, seconds=result['seconds'], statuses=result['statuses'])
            report['runs'].append(brief)
            (args.output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
            print(brief, flush=True)
        del scorer


if __name__ == '__main__':
    main()
