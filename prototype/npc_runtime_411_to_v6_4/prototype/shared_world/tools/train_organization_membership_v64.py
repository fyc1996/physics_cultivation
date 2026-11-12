"""Fit invitation preferences and measure independent replies in the shared world."""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import torch

from prototype.npc_policy.policy_v64_membership import MembershipRanker, features, role
from prototype.shared_world.cultivation_runtime_v64_aid import MindRuntime, SocialWorld, binding, load
from prototype.shared_world.cultivation_world_v57 import SECT
from prototype.shared_world.observer.play_v64_aid import prepare_aid_demo
from prototype.shared_world.organization_membership_v64 import options
from prototype.shared_world.tools.collect_organization_aid_v64 import submit


STEWARD, OUTSIDER = 'actor.0', 'actor.3'
ROOTS = dict(train=range(207100, 207116), development=range(207116, 207122),
             heldout=range(207122, 207128))


def fixture(seed):
    world = SocialWorld.fixture(count=4, seed=seed, plants=0)
    prepare_aid_demo(world, donation=8 + seed % 16)
    submit(world, OUTSIDER, 'travel', place='guild')
    world.advance(300)
    return world


def preferences(seed, index):
    rng = torch.Generator().manual_seed(seed*100+index)
    draws = torch.randint(10, 91, (5,), generator=rng).tolist()
    return dict(values=dict(zip(('affiliation', 'autonomy', 'reciprocity'), draws[:3])),
                traits=dict(zip(('sociability', 'caution'), draws[3:])))


def desired(action, vector):
    kind = role(action)
    parts = vector[0:9] if kind == 'org_membership_invite' else vector[9:18] if kind == 'accept' else vector[18:]
    _, friend, repeats, busy, affiliation, autonomy, reciprocity, sociability, caution = parts
    if kind == 'org_membership_invite':
        return 1.05*affiliation + .46*sociability + .21*friend - .49 - 2.25*repeats - .2*busy
    if kind == 'accept':
        return 1.12*affiliation + .36*reciprocity - .68*autonomy - .38*caution + .25*friend - .12
    return .70*autonomy + .22*caution - .76*affiliation - .34 - .1*friend


def example(world, actor, candidate, view, state):
    action = candidate['action']
    branch = SocialWorld(deepcopy(world.state), world.native)
    receipt = submit(branch, actor, action['verb'], **action['terms'])
    branch.validate()
    inputs = features(view, state, candidate)
    return dict(inputs=inputs, action=action, receipt=receipt, value=desired(action, inputs),
                member_after=OUTSIDER in branch.state['social_v55']['organizations'][SECT]['members'])


def examples(world, actor, seed):
    view = world.observe(actor)
    rows = options(view)
    return [[example(world, actor, row, view, preferences(seed, i)) for row in rows] for i in range(6)]


def capture(seed):
    world = fixture(seed)
    groups = examples(world, STEWARD, seed)
    invitation = submit(world, STEWARD, 'org_membership_invite', to=OUTSIDER, seconds=3600)['reference']
    groups.extend(examples(world, OUTSIDER, seed))
    submit(world, OUTSIDER, 'org_membership_reply', invitation=invitation, decision='decline')
    groups.extend(examples(world, STEWARD, seed))
    return dict(seed=seed, groups=groups)


def loss(model, cases):
    rows = [row for case in cases for group in case['groups'] for row in group]
    xs = torch.tensor([row['inputs'] for row in rows], dtype=torch.float32)
    ys = torch.tensor([row['value'] for row in rows], dtype=torch.float32)
    return (model(xs) - ys).square().mean()


def evaluate(model, cases):
    groups = [g for case in cases for g in case['groups'] if g]
    matched = 0
    with torch.inference_mode():
        for group in groups:
            scores = model(torch.tensor([r['inputs'] for r in group], dtype=torch.float32)).tolist()
            actual = max(range(len(group) + 1), key=[0., *scores].__getitem__)
            expected = max(range(len(group) + 1), key=[0., *(r['value'] for r in group)].__getitem__)
            matched += actual == expected
        return dict(mse=float(loss(model, cases)), best_option=matched, comparisons=len(groups))


def open_case(seed, scorer):
    world = fixture(seed)
    runtime = MindRuntime(world, scorer)
    start = world.state['now']
    trace = []
    for row in runtime.iter_run(80, 360):
        trace.append({key: row[key] for key in ('actor', 'at', 'action', 'receipt', 'world_events', 'mind_decision')
                      if key in row})
    world.validate()
    layer = world.observe(OUTSIDER)['organization_membership_v64']
    return dict(seed=seed, seconds=world.state['now']-start, decisions=len(trace),
                joined=OUTSIDER in world.state['social_v55']['organizations'][SECT]['members'],
                invitations=dict(Counter(r['status'] for r in layer['invitations'])), trace=trace)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('manifest', 'weights', 'aid-weights', 'output'):
        parser.add_argument('--'+field, type=Path, required=True)
    parser.add_argument('--heldout-start', type=int, default=ROOTS['heldout'].start)
    args = parser.parse_args()
    roots = dict(ROOTS, heldout=range(args.heldout_start, args.heldout_start + len(ROOTS['heldout'])))
    if set(roots['heldout']) & (set(roots['train']) | set(roots['development'])):
        parser.error('heldout roots overlap the training or development set')
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    inherited = load(args.manifest, args.weights, aid_weights=args.aid_weights)
    args.output.mkdir(parents=True, exist_ok=False)
    cases, hashes = {}, {}
    for split, seeds in roots.items():
        cases[split] = [capture(seed) for seed in seeds]
        payload = ''.join(json.dumps(row) + '\n' for row in cases[split]).encode()
        (args.output / f'{split}.jsonl').write_bytes(payload)
        hashes[split] = sha256(payload).hexdigest()
    model = MembershipRanker()
    initial = evaluate(model, cases['development'])
    optimizer = torch.optim.AdamW(model.parameters(), lr=.068)
    checkpoints = {}
    for step in range(1, 145):
        optimizer.zero_grad()
        error = loss(model, cases['train'])
        error.backward()
        optimizer.step()
        if step in (48, 144):
            folder = args.output / str(step)
            folder.mkdir()
            artifact = folder / 'weights.pt'
            torch.save(model.state_dict(), artifact)
            manifest = dict(identity=dict(parent=inherited.identity, driver=binding()['sha256'],
                                          weights=sha256(artifact.read_bytes()).hexdigest()),
                            dataset_sha256=hashes, steps=step, label_source='designed_utility',
                            trainer_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
            path = folder / 'manifest.json'
            path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
            checkpoints[step] = dict(manifest=str(path), development=evaluate(model, cases['development']))
    selected = min(checkpoints, key=lambda step: checkpoints[step]['development']['mse'])
    trained = load(args.manifest, args.weights, aid_weights=args.aid_weights,
                   membership_weights=checkpoints[selected]['manifest'])
    report = dict(identity=trained.identity, selected=selected, checkpoints=checkpoints,
                  roots={k: list(v) for k, v in roots.items()}, initial_development=initial,
                  heldout=evaluate(trained.membership_model, cases['heldout']), autonomous={})
    for name, scorer in (('inherited', inherited), ('trained', trained)):
        results = []
        for seed in roots['heldout']:
            row = open_case(seed, scorer)
            (args.output / f'{name}-{seed}.json').write_text(json.dumps(row), encoding='utf-8')
            brief = {key: value for key, value in row.items() if key != 'trace'}
            results.append(brief)
            print(name, brief, flush=True)
        report['autonomous'][name] = results
        (args.output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
