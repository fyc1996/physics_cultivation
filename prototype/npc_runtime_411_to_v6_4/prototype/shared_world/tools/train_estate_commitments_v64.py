"""Capture native estate branches, train the inherited preference head, and compare held-out worlds."""

import argparse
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
from prototype.npc_policy.policy_v64_estate import EstateRanker, facts, features, role
from prototype.shared_world.cultivation_runtime_v64_estate import MindRuntime, SocialWorld, binding, load
from prototype.shared_world.estate_commitments_v64 import EVENT, options
from .collect_organization_aid_v64 import submit
from .train_regional_market_v64 import PARENTS as REGIONAL_PARENTS


COUNTERPARTY, PREDECESSOR, HEIR, WITNESS = (f'actor.{i}' for i in range(4))
ROOTS = dict(train=range(208700, 208712), development=range(208712, 208718),
             heldout=range(208718, 208726))
RUNS = Path('prototype/npc_policy/runs')
PARENTS = dict(REGIONAL_PARENTS,
               market_weights=RUNS / 'v64-regional-market-corrected-20261201/144/manifest.json',
               dispute_weights=RUNS / 'v64-dispute-20261201/144/manifest.json')


def fixture(seed, *, amount=None):
    """Use native loan, optional payment, death and transfer before NPC observation."""
    world = SocialWorld.fixture(count=4, seed=seed, plants=0)
    for actor in (COUNTERPARTY, PREDECESSOR):
        if world.observe(actor)['society']['location'] != 'guild':
            submit(world, actor, 'travel', place='guild')
    world.advance(300)
    creditor, debtor = ((COUNTERPARTY, PREDECESSOR) if seed % 2 else (PREDECESSOR, COUNTERPARTY))
    if amount is None:
        amount = min(2 + seed % 6, world.observe(creditor)['self']['money'])
    proposal = submit(world, creditor, 'social_propose', to=debtor, kind='loan', ttl=60,
                      terms=dict(amount=amount, duration=3600))['reference']
    submit(world, debtor, 'social_respond', proposal=proposal, version=1, decision='accept')
    obligation = world.state['social_v54']['proposals'][proposal]['obligation']
    if seed % 4 == 0:
        submit(world, debtor, 'repay', obligation=obligation, amount=amount)
    owner = world.state['actors'][PREDECESSOR]
    owner['birth_at'] = world.state['now'] + 60 - owner['life_limit_s']
    will = submit(world, PREDECESSOR, 'life_set_heir', to=HEIR, lots=['focus.1'])['reference']
    world.advance(60)
    world.validate()
    return world, will


def merit(name, inputs):
    _, busy, amount, liable, caution, patience, resentment, integrity, autonomy, reciprocity = inputs
    if name == 'estate_read_commitments':
        return .13 + .41*caution + .45*patience + .25*integrity - .30*autonomy - .67*busy
    if name == 'acknowledge':
        return .69*integrity + .53*reciprocity - .34*resentment - .30*autonomy - .26*liable*amount - .29*busy - .27
    return .63*autonomy + .33*resentment + .28*liable*amount - .46*integrity - .29*busy - .25


def capture(seed):
    world, will = fixture(seed)
    generator = torch.Generator().manual_seed(seed)
    people = [dict(traits=dict(zip(('caution', 'patience', 'resentment'), scores[:3])),
                   values=dict(zip(('integrity', 'autonomy', 'reciprocity'), scores[3:])))
              for scores in torch.randint(5, 96, (12, 6), generator=generator).tolist()]
    examples = []
    for read in (False, True):
        if read:
            submit(world, HEIR, 'estate_read_commitments', will=will)
        for busy in (False, True):
            origin = SocialWorld(deepcopy(world.state), world.native)
            if busy:
                location = origin.observe(HEIR)['society']['location']
                submit(origin, HEIR, 'travel', place='fields' if location == 'valley' else 'valley')
            view = origin.observe(HEIR)
            for candidate in options(view):
                action = candidate['action']
                branch = SocialWorld(deepcopy(origin.state), origin.native)
                receipt = submit(branch, HEIR, action['verb'], **action['terms'])
                branch.validate()
                examples.append(dict(action=action, receipt=receipt, samples=[
                    dict(x=features(view, person, candidate), y=merit(role(action), facts(view, person, candidate)))
                    for person in people]))
    return dict(seed=seed, branches=examples)


def evaluate(seed, scorer):
    world, _ = fixture(seed)
    start, cut = world.state['now'], world.state['sequence']
    original = deepcopy(world.state['social_v54']['obligations'])
    runtime = MindRuntime(world, scorer)
    choices = [{k: row[k] for k in ('actor', 'at', 'action', 'receipt') if k in row}
               for row in runtime.iter_run(100, 600)]
    world.validate()
    archive = world.observe(HEIR)['estate_commitments_v64']
    witness = world.observe(WITNESS)['estate_commitments_v64']
    events = [e for e in world.state['events'][cut:] if e['kind'] == EVENT]
    unchanged = all(row['creditor'] == original[key]['creditor'] and row['debtor'] == original[key]['debtor']
                    for key, row in world.state['social_v54']['obligations'].items() if key in original)
    return dict(seed=seed, seconds=world.state['now']-start, choices=choices, events=events,
                read=bool(archive['records']), commitments=sum(len(r['commitments']) for r in archive['records']),
                answers=[r['decision'] for r in archive['replies']], witness_events=len(witness['events']),
                original_parties_preserved=unchanged)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', required=True, type=Path)
    for name, path in PARENTS.items():
        cli.add_argument('--'+name.replace('_', '-'), default=path, type=Path)
    args = cli.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    parents = {name: getattr(args, name) for name in PARENTS}
    manifest = parents.pop('model')
    scorer = load(manifest, **parents)
    parent_identity = scorer.identity
    del scorer

    args.output.mkdir(parents=True)
    data, hashes = {}, {}
    for split, roots in ROOTS.items():
        cases = [capture(root) for root in roots]
        raw = json.dumps(cases, ensure_ascii=True).encode()
        (args.output / f'{split}.json').write_bytes(raw)
        hashes[split] = sha256(raw).hexdigest()
        rows = [row for case in cases for branch in case['branches'] for row in branch['samples']]
        data[split] = tuple(torch.tensor([row[k] for row in rows], dtype=torch.float32) for k in ('x', 'y'))
    model = EstateRanker()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.057)
    milestones = {}

    def loss(split):
        inputs, utility = data[split]
        return (model(inputs) - utility).square().mean()

    for step in range(1, 145):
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
            (folder / 'manifest.json').write_text(json.dumps(dict(identity=identity, dataset_sha256=hashes,
                  steps=step, preference_source='designed_utility'), indent=2), encoding='utf-8')
            milestones[step] = float(loss('development').detach())
    selected = min(milestones, key=milestones.get)
    path = args.output / str(selected) / 'manifest.json'
    report = dict(model=digest(json.loads(path.read_text(encoding='utf-8'))['identity']),
                  selected=selected, development=milestones, runs=[])
    for arm in ('baseline', 'trained'):
        scorer = load(manifest, estate_weights=path if arm == 'trained' else None, **parents)
        for seed in ROOTS['heldout']:
            trial = evaluate(seed, scorer)
            (args.output / f'{arm}-{seed}.json').write_text(json.dumps(trial), encoding='utf-8')
            row = dict(arm=arm, **{key: trial[key] for key in (
                'seed', 'seconds', 'read', 'commitments', 'answers', 'witness_events', 'original_parties_preserved')})
            report['runs'].append(row)
            (args.output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
            print(row, flush=True)
        del scorer


if __name__ == '__main__':
    main()
