"""Train shelter comparisons from funded and unfunded shared-world branches."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import torch

from prototype.npc_policy.policy_v64_expansion import ROLES, ShelterRanker, features
from prototype.shared_world.cultivation_runtime_v64_expansion import MindRuntime, SocialWorld, binding, load
from prototype.shared_world.observer.play_v64_aid import prepare_aid_demo
from prototype.shared_world.organization_shelter_v64 import options
from prototype.shared_world.tools.collect_organization_aid_v64 import submit


STEWARD, GUARD, CLIENT = 'actor.0', 'actor.1', 'actor.2'
ROOTS = dict(train=range(207500, 207512), development=range(207512, 207516), heldout=range(207516, 207522))


def fixture(seed, *, stocked, pressure):
    world = SocialWorld.fixture(count=4, seed=seed, plants=0)
    prepare_aid_demo(world)
    if stocked:
        water = next(lot['id'] for lot in world.observe(GUARD)['inventory'] if lot['item'] == 'res.clean_water')
        submit(world, GUARD, 'org_shelter_contribute', lot=water, quantity=2)
    if pressure:
        submit(world, STEWARD, 'life_invite_contest', to=CLIENT)
    return world


def preference(role, facts):
    _, reciprocity, survival, affiliation, autonomy, caution, invite, busy, stock = facts
    if role == 'org_shelter_contribute':
        return .42*reciprocity + .46*affiliation - .85
    if role == 'org_shelter_request':
        return .56*survival + .7*caution + .67*invite - .99
    if role == 'org_shelter_assign':
        return .62*affiliation + .6*reciprocity + .24*stock - .63
    if role == 'accept':
        return .76*reciprocity + .64*affiliation - .57*autonomy - .34 - .4*busy
    if role == 'decline':
        return .52*autonomy - .4*reciprocity - .13
    return -.3


def collect(world, actor, roles, seed):
    view = world.observe(actor)
    rows = []
    for candidate in options(view):
        action = candidate['action']
        role = action['terms'].get('decision', action['verb'])
        if role not in roles:
            continue
        branch = SocialWorld(deepcopy(world.state), world.native)
        receipt = submit(branch, actor, action['verb'], **action['terms'])
        branch.validate()
        rng = torch.Generator().manual_seed(seed)
        for values in torch.randint(10, 91, (8, 5), generator=rng).tolist():
            state = dict(values=dict(zip(('reciprocity', 'survival', 'affiliation', 'autonomy'), values[:4])),
                         traits={'caution': values[4]})
            inputs = features(view, state, candidate)
            start = ROLES.index(role)*9
            rows.append(dict(inputs=inputs, value=preference(role, inputs[start:start+9]),
                             action=action, receipt=receipt,
                             protected=branch.observe(CLIENT)['organization_shelter_v64']['protected']))
    return rows


def capture(seed):
    world = fixture(seed, stocked=True, pressure=seed % 2 == 0)
    rows = collect(world, GUARD, {'org_shelter_contribute'}, seed)
    rows += collect(world, CLIENT, {'org_shelter_request'}, seed)
    request = submit(world, CLIENT, 'org_shelter_request', seconds=1200)['reference']
    rows += collect(world, STEWARD, {'org_shelter_assign'}, seed)
    submit(world, STEWARD, 'org_shelter_assign', request=request, guard=GUARD)
    rows += collect(world, GUARD, {'accept', 'decline'}, seed)
    submit(world, GUARD, 'org_shelter_reply', request=request, decision='accept')
    rows += collect(world, GUARD, {'org_shelter_end'}, seed)
    return rows


def observe(seed, scorer, stocked):
    world = fixture(seed, stocked=stocked, pressure=True)
    run = MindRuntime(world, scorer)
    start = world.state['now']
    rows = []
    for row in run.iter_run(70, 480):
        rows.append({k: row[k] for k in ('actor', 'at', 'action', 'receipt', 'world_events') if k in row})
    world.validate()
    return dict(seed=seed, stocked=stocked, elapsed=world.state['now']-start, decisions=rows,
                shelter=world.observe(CLIENT)['organization_shelter_v64'])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ('manifest', 'weights', 'aid-weights', 'membership-weights', 'output'):
        cli.add_argument('--'+arg, type=Path, required=True)
    args = cli.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    parents = dict(aid_weights=args.aid_weights, membership_weights=args.membership_weights)
    baseline = load(args.manifest, args.weights, **parents)
    args.output.mkdir(parents=True, exist_ok=False)
    data, hashes = {}, {}
    for split, seeds in ROOTS.items():
        cases = {seed: capture(seed) for seed in seeds}
        payload = json.dumps(cases).encode()
        (args.output / f'{split}.json').write_bytes(payload)
        hashes[split] = sha256(payload).hexdigest()
        rows = [row for group in cases.values() for row in group]
        data[split] = tuple(torch.tensor([row[key] for row in rows], dtype=torch.float32)
                            for key in ('inputs', 'value'))
    model = ShelterRanker()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.075)
    checkpoints = {}

    def mse(split):
        x, y = data[split]
        return (model(x)-y).square().mean()

    for step in range(1, 145):
        optimizer.zero_grad()
        mse('train').backward()
        optimizer.step()
        if step not in (48, 144):
            continue
        folder = args.output / str(step)
        folder.mkdir()
        weights = folder / 'weights.pt'
        torch.save(model.state_dict(), weights)
        metadata = dict(identity=dict(parent=baseline.identity, driver=binding()['sha256'],
                                      weights=sha256(weights.read_bytes()).hexdigest()),
                        dataset_sha256=hashes, steps=step, preference_source='designed_utility')
        (folder / 'manifest.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
        checkpoints[step] = float(mse('development').detach())
    chosen = min(checkpoints, key=checkpoints.get)
    trained = load(args.manifest, args.weights, shelter_weights=args.output / str(chosen) / 'manifest.json',
                   **parents)
    report = dict(identity=trained.identity, selected=chosen, development=checkpoints,
                  holding_loss=float(mse('heldout').detach()), roots={k: list(v) for k, v in ROOTS.items()},
                  approach={'branch_utility': 'designed', 'initial_contest': 'controlled'}, runs=[])
    target = args.output / 'report.json'
    target.write_text(json.dumps(report, indent=2), encoding='utf-8')
    for seed in ROOTS['heldout']:
        for mode, scorer, stocked in (('baseline', baseline, True), ('trained', trained, True),
                                      ('unstocked', trained, False)):
            result = observe(seed, scorer, stocked)
            (args.output / f'{mode}-{seed}.json').write_text(json.dumps(result), encoding='utf-8')
            brief = dict(mode=mode, seed=seed, elapsed=result['elapsed'],
                         statuses=[r['status'] for r in result['shelter']['requests']])
            report['runs'].append(brief)
            target.write_text(json.dumps(report, indent=2), encoding='utf-8')
            print(brief, flush=True)


if __name__ == '__main__':
    main()
