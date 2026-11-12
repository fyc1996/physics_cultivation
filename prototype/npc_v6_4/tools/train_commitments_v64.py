"""Train a lesson continuation value on matched native outcomes."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
from types import SimpleNamespace

if __name__ == '__main__':
    for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
        os.environ[variable] = '1'

import torch

from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.policy_v64_commitments import CommitmentRanker, alternatives, features
from prototype.shared_world import cultivation_runtime_v64_commitments as runtime
from prototype.shared_world.social_v55 import SOURCES
from .collect_experience_v59 import Commands
from .evaluate_interactions_v63 import A, B, prepare, teaching_outcomes, v62
from .train_estate_commitments_v64 import PARENTS as ESTATE_PARENTS, RUNS


ROOTS = dict(train=range(209000, 209008), development=range(209008, 209012),
             heldout=range(209012, 209018))
PARENTS = dict(ESTATE_PARENTS, estate_weights=RUNS / 'v64-estate-20261202/144/manifest.json')


def fixture(seed, *, ready=False):
    case = 'accepted-market' if seed % 2 == 0 else 'accepted-workshops'
    world = v62.fixture(runtime.SocialWorld, 4, seed, case.removeprefix('accepted-'))
    setup = prepare(world, case)
    if ready:
        commands = Commands(world, 'continuation.anchor')
        commands.move(A, 'valley')
        commands.submit(A, 'society_work', agreement=setup['references']['agreement'])
    return world, setup


def consequence(world, actor, case, action, *, gather=False):
    branch = runtime.SocialWorld(deepcopy(world.state), world.native)
    key = case['references']['agreement']
    start, cut = branch.state['now'], branch.state['sequence']
    commands = Commands(branch, 'continuation.measure')
    if gather:
        commands.submit(actor, 'gather', source='rice_fields', quantity=4)
        branch.advance(300)
    elif action is None:
        branch.advance(900)
    else:
        first = commands.attempt(actor, action['verb'], **action['terms'])
        if not first['accepted']:
            return dict(completed=False, receipt=first, seconds=None, paid=0, events=[])
        if action['verb'] == 'travel':
            branch.advance(300)
    for person in (A, B):
        commands.move(person, 'valley')
        agreement = branch.state['social_v55']['agreements'][key]
        if person not in agreement['ready'] and agreement['status'] != 'working':
            commands.submit(person, 'society_work', agreement=key)
    branch.advance(case['references']['terms']['seconds'])
    branch.validate()
    focus = teaching_outcomes(branch.state, branch.state['events'][cut:], case['references'])['agreements'][key]
    return dict(completed=focus['final']['status'] == 'completed', seconds=focus['final']['ended']-start,
                paid=sum(event['money'] for event in focus['payments']),
                rice=sum(event['quantity'] for event in branch.state['events'][cut:]
                         if event['kind'] == 'SocietyProduced' and event['actor'] == actor
                         and event['item'] == SOURCES['rice_fields']['item']),
                events=[*focus['payments'], *focus['skill_events'], *focus['milestones']])


def collect(seed, scorer, *, tradeoffs=False):
    samples = []
    for ready in (False, True):
        world, refs = fixture(seed, ready=ready)
        driver = runtime.MindRuntime(world, scorer)
        for actor in (A, B):
            view, mind = world.observe(actor), driver.minds[actor]
            for alternative in alternatives(view, mind):
                action = alternative[0]['action']
                actual = consequence(world, actor, refs, action)
                deferred = consequence(world, actor, refs, None)
                value = (deferred['seconds']-actual['seconds'])/900 if actual['completed'] else -1.
                if (tradeoffs and actual['completed'] and view['society']['location'] == 'fields'
                        and any(source['id'] == 'rice_fields' and source['stock'] >= 4
                                for source in view['society']['sources'])):
                    harvested = consequence(world, actor, refs, None, gather=True)
                    for wealth, cultivation in ((90, 10), (65, 35), (35, 65), (10, 90)):
                        person = SimpleNamespace(state=dict(mind.state, values=dict(
                            mind.state['values'], wealth=wealth, cultivation=cultivation)))
                        time_value = (harvested['seconds']-actual['seconds'])/900
                        stock_value = (1.2*wealth-.6*cultivation+20)/100 * harvested['rice']/4
                        samples.append(dict(seed=seed, actor=actor, ready=ready, action=action,
                            inputs=features(view, person, alternative), value=time_value-stock_value,
                            preference_source='designed_utility_over_native_results', act=actual, defer=harvested))
                else:
                    samples.append(dict(seed=seed, actor=actor, ready=ready, action=action,
                                        inputs=features(view, mind, alternative), value=value,
                                        act=actual, defer=deferred))
    return samples


def evaluate(seed, scorer):
    world, setup = fixture(seed)
    driver = runtime.MindRuntime(world, scorer)
    start, cut = world.state['now'], world.state['sequence']
    key = setup['references']['agreement']
    decisions = 0
    for row in driver.iter_run(320, 4800):
        decisions += 1
        if world.state['social_v55']['agreements'][key]['status'] == 'completed':
            break
    world.validate()
    focus = teaching_outcomes(world.state, world.state['events'][cut:], setup['references'])['agreements'][key]
    return dict(seed=seed, decisions=decisions, seconds=world.state['now']-start, status=focus['final']['status'],
                paid=sum(row['money'] for row in focus['payments']), learned=bool(focus['skill_events']),
                milestones=focus['milestones'])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', type=Path, required=True)
    cli.add_argument('--tradeoff-data', action='store_true', help='include measured harvest versus attendance')
    args = cli.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    parents = dict(PARENTS)
    manifest = parents.pop('model')
    scorer = runtime.load(manifest, **parents)
    args.output.mkdir(parents=True)
    datasets, hashes = {}, {}
    roots = {name: [seed + 100 if args.tradeoff_data else seed for seed in seeds]
             for name, seeds in ROOTS.items()}
    for split in ('train', 'development'):
        rows = [sample for seed in roots[split] for sample in collect(seed, scorer, tradeoffs=args.tradeoff_data)]
        if args.tradeoff_data and not any(row['value'] < 0 for row in rows):
            raise ValueError(f'{split} lacks a real opportunity-cost example')
        payload = json.dumps(rows, ensure_ascii=True).encode()
        (args.output / f'{split}.json').write_bytes(payload)
        hashes[split] = sha256(payload).hexdigest()
        datasets[split] = (torch.tensor([row['inputs'] for row in rows]),
                           torch.tensor([row['value'] for row in rows]))
    model = CommitmentRanker()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.04)
    milestones = {}

    def loss(split):
        inputs, targets = datasets[split]
        return (model(inputs)-targets).square().mean()

    for step in range(1, 145):
        optimizer.zero_grad()
        loss('train').backward()
        optimizer.step()
        if step in (48, 144):
            folder = args.output / str(step)
            folder.mkdir()
            path = folder / 'weights.pt'
            torch.save(model.state_dict(), path)
            identity = dict(parent=scorer.identity, driver=runtime.binding()['sha256'],
                            weights=sha256(path.read_bytes()).hexdigest())
            (folder / 'manifest.json').write_text(json.dumps(dict(identity=identity, dataset_sha256=hashes,
                    roots=roots, steps=step), indent=2), encoding='utf-8')
            milestones[step] = float(loss('development').detach())
    selected = min(milestones, key=milestones.get)
    del scorer
    report = dict(selected=selected, development=milestones, runs=[])
    for arm in ('parent', 'trained'):
        path = args.output / str(selected) / 'manifest.json' if arm == 'trained' else None
        scorer = runtime.load(manifest, commitment_weights=path, **parents)
        for seed in roots['heldout']:
            row = dict(arm=arm, **evaluate(seed, scorer))
            report['runs'].append(row)
            (args.output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
            print({key: value for key, value in row.items() if key != 'milestones'}, flush=True)
        del scorer


if __name__ == '__main__':
    main()
