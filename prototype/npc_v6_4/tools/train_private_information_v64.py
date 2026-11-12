"""Fit private information choices on real deliveries, then compare unseen worlds."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import torch

from prototype.npc_policy.private_information_choice_v64 import InformationRanker, facts, features, role
from prototype.shared_world.cultivation_runtime_v64_expansion import MindRuntime, SocialWorld, binding, load
from prototype.shared_world.private_information_v64 import EVENT, evidence_groups, options
from prototype.shared_world.tools.collect_organization_aid_v64 import submit


A, B, C, D = (f'actor.{i}' for i in range(4))
ROOTS = dict(train=range(208200, 208212), development=range(208212, 208218),
             heldout=range(208218, 208227))
SETUPS = ('snapshot', 'contradiction', 'confidential')


def fixture(seed):
    world = SocialWorld.fixture(count=4, seed=seed, plants=0)
    invited = submit(world, B, 'relationship_invite', to=C, seconds=1200, kind='friendship')['reference']
    submit(world, C, 'relationship_reply', request=invited, version=1, decision='accept')
    mode = SETUPS[seed % len(SETUPS)]
    if mode == 'confidential':
        item = submit(world, A, 'inform', to=D, topic='money')['reference']
        submit(world, D, 'social_relay', to=B, evidence=item, confidential=True)
    else:
        if mode == 'contradiction':
            submit(world, A, 'claim', to=B, topic='money', value=99)
        submit(world, A, 'inform', to=B, topic='money')
    return world, mode


def utility(kind, values):
    _, fact, subject, friend, dealings, age, integrity, reciprocity, caution, sociability = values
    if kind == 'expose':
        return 1.03*integrity + .64*subject + .35*friend - .23*caution - .88
    if kind.startswith('report'):
        anonymous = kind.endswith('anonymous')
        return (.92*friend + .56*integrity - .43*age - .95 +
                (.29*caution - .12 if anonymous else .14*reciprocity-.10*caution))
    return (1.05*fact + .83*friend + .18*dealings + .31*reciprocity + .1*sociability
            - .46*age - 1.84 + (.36*caution-.19 if kind == 'anonymous' else .1*integrity-.08*caution))


def collect(seed):
    original, mode = fixture(seed)
    view = original.observe(B)
    generator = torch.Generator().manual_seed(seed)
    personas = [dict(values={'integrity': i, 'reciprocity': r}, traits={'caution': c, 'sociability': s})
                for i, r, c, s in torch.randint(5, 96, (10, 4), generator=generator).tolist()]
    candidates = options(view)
    records = []
    for action in candidates:
        branch = SocialWorld(deepcopy(original.state), original.native)
        cmd = action['action']
        receipt = submit(branch, B, cmd['verb'], **cmd['terms'])
        branch.validate()
        recipient = branch.observe(action['target'])
        evidence = evidence_groups(recipient)
        records.append(dict(action=cmd, receipt=receipt, observed_sources=evidence,
            samples=[dict(inputs=features(view, persona, action),
                          value=utility(role(cmd), facts(view, persona, action))) for persona in personas]))
    return dict(seed=seed, initial=mode, branches=records)


def tensors(roots):
    rows = [example for world in roots for branch in world['branches'] for example in branch['samples']]
    return tuple(torch.tensor([row[key] for row in rows], dtype=torch.float32) for key in ('inputs', 'value'))


def observe(seed, scorer):
    world, mode = fixture(seed)
    runtime = MindRuntime(world, scorer)
    at, through = world.state['now'], world.state['sequence']
    trace = [{k: row[k] for k in ('actor', 'at', 'action', 'receipt', 'world_events') if k in row}
             for row in runtime.iter_run(45, 180)]
    events = [e for e in world.state['events'][through:] if e['kind'] == EVENT]
    world.validate()
    return dict(seed=seed, mode=mode, seconds=world.state['now']-at, events=events, trace=trace)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ('manifest', 'weights', 'aid-weights', 'membership-weights', 'shelter-weights', 'output'):
        cli.add_argument('--'+key, type=Path, required=True)
    args = cli.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    parents = dict(aid_weights=args.aid_weights, membership_weights=args.membership_weights,
                   shelter_weights=args.shelter_weights)
    old = load(args.manifest, args.weights, **parents)
    args.output.mkdir(parents=True, exist_ok=False)
    data, hashes = {}, {}
    for split, seeds in ROOTS.items():
        examples = [collect(seed) for seed in seeds]
        payload = json.dumps(examples).encode()
        (args.output / f'{split}.json').write_bytes(payload)
        data[split], hashes[split] = tensors(examples), sha256(payload).hexdigest()
    model = InformationRanker()
    opt = torch.optim.AdamW(model.parameters(), lr=.066)

    def merit(split):
        x, y = data[split]
        return (model(x)-y).square().mean()

    selected, losses = None, {}
    for step in range(1, 145):
        opt.zero_grad()
        merit('train').backward()
        opt.step()
        if step in (48, 144):
            destination = args.output / str(step)
            destination.mkdir()
            artifact = destination / 'weights.pt'
            torch.save(model.state_dict(), artifact)
            meta = dict(identity=dict(parent=old.identity, driver=binding()['sha256'],
                                      weights=sha256(artifact.read_bytes()).hexdigest()),
                        dataset_sha256=hashes, steps=step, preference_source='designed_utility')
            (destination / 'manifest.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
            losses[step] = float(merit('development').detach())
    selected = min(losses, key=losses.get)
    new = load(args.manifest, args.weights, information_weights=args.output / str(selected) / 'manifest.json',
               **parents)
    report = dict(model=new.identity, selected=selected, development=losses, labels='designed_utility',
                  roots={k: list(v) for k, v in ROOTS.items()}, runs=[])
    for seed in ROOTS['heldout']:
        for name, scorer in (('parent', old), ('trained', new)):
            episode = observe(seed, scorer)
            (args.output / f'{name}-{seed}.json').write_text(json.dumps(episode), encoding='utf-8')
            brief = {k: episode[k] for k in ('seed', 'mode', 'seconds')}
            brief.update(arm=name, deliveries=[e['operation'] for e in episode['events']])
            report['runs'].append(brief)
            (args.output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
            print(brief, flush=True)


if __name__ == '__main__':
    main()
