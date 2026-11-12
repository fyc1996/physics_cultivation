"""Train the organization-aid value head on native outcomes and stated preferences."""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

import torch

from prototype.npc_policy.policy_v64_aid import AidRanker, features, role
from prototype.shared_world.cultivation_runtime_v64_aid import MindRuntime, SocialWorld, binding, load
from prototype.shared_world.observer.play_v64_aid import prepare_aid_demo
from prototype.shared_world.organization_aid_v64 import options
from prototype.shared_world.tools.collect_organization_aid_v64 import APPLICANT, STEWARD, submit


SPLITS = dict(train=range(206500, 206524), development=range(206524, 206532),
              heldout=range(206532, 206540))
DONOR = 'actor.1'


def pay(world, payer, recipient, amount):
    gift = submit(world, payer, 'social_propose', to=recipient, kind='gift',
                  terms={'amount': amount}, ttl=600)['reference']
    submit(world, recipient, 'social_respond', proposal=gift, version=1, decision='accept')
    return gift


def fixture(seed):
    world = SocialWorld.fixture(count=4, seed=seed, plants=0)
    prepare_aid_demo(world, donation=(8, 16, 24, 32)[seed % 4])
    # Real economic history varies need without assigning a new goal.
    surplus = (0, 0, 8, 32)[(seed // 4) % 4]
    if surplus:
        pay(world, DONOR, APPLICANT, surplus)
    return world


def sample(world, actor, scorer, *, scope, traits=None):
    runtime = MindRuntime(world, scorer)
    context = runtime.context(actor)
    mind = runtime.minds[actor]
    mind.observe(context)
    state = deepcopy(mind.state)
    if traits:
        state['values'].update(traits)
    view = context['observation']
    return [dict(inputs=features(view, state, row), action=row['action'],
                 **outcome(world, actor, row, state)) for row in options(view)
            if role(row['action']) in scope]


def outcome(world, actor, row, state):
    branch = SocialWorld(deepcopy(world.state), world.native)
    action, peer = row['action'], row['target']
    kind = role(action)
    before = branch.observe(actor)
    old_cash = branch.state['actors'][actor]['money']
    old_peer = branch.state['actors'][peer]['money']
    receipt = submit(branch, actor, action['verb'], **action['terms'])
    response = None
    if kind == 'org_aid_offer':
        response = submit(branch, peer, 'social_respond', proposal=receipt['reference'],
                          version=1, decision='accept')
    after = branch.observe(actor)
    cash = branch.state['actors'][actor]['money'] - old_cash
    peer_cash = branch.state['actors'][peer]['money'] - old_peer
    need = max(0, 24 - old_cash)
    value = state['values']
    public_affiliation = (value['affiliation'] + value['reciprocity']) / 200
    if kind == 'org_aid_request':
        amount = action['terms']['amount']
        target = (.75 * need - .43 * abs(amount - need)) / 18 - .12
    elif kind == 'org_aid_offer':
        available = before['organization_aid_v64']['budget']['available']
        cost = -cash / max(1, available)
        target = (public_affiliation - .32) * 1.8 + min(peer_cash, 20) / 39 - cost * .43
    elif kind == 'org_aid_decline':
        target = (.36 - public_affiliation) * 1.7
    elif kind == 'org_aid_fund':
        gained = (after['organization_aid_v64']['budget']['funded']
                  - before['organization_aid_v64']['budget']['funded'])
        target = public_affiliation + min(gained, 30) / 60 - .45
    elif kind == 'accept':
        target = (.55 * min(cash, need) + .18 * min(cash, 25)) / 13 - value['autonomy'] / 250
    else:
        target = value['autonomy'] / 100 - .68 - need / 35
    return dict(value=target, issuer_receipt=receipt, controlled_peer_receipt=response,
                cash_delta=cash, peer_cash_delta=peer_cash, preference_source='designed_utility')


def capture(seed, scorer):
    world = fixture(seed)
    rows = []
    traits = ({'affiliation': 18, 'reciprocity': 20}, {'affiliation': 85, 'reciprocity': 90})
    rows.append(sample(world, APPLICANT, scorer, scope={'org_aid_request'}))
    donation = pay(world, DONOR, STEWARD, 4)
    for values in traits:
        rows.append(sample(world, STEWARD, scorer, scope={'org_aid_fund'}, traits=values))
    submit(world, STEWARD, 'org_aid_fund', proposal=donation)
    request = submit(world, APPLICANT, 'org_aid_request', amount=(12, 24, 18)[seed % 3],
                     seconds=3600)['reference']
    for values in traits:
        rows.append(sample(world, STEWARD, scorer, scope={'org_aid_offer', 'org_aid_decline'}, traits=values))
    offered = submit(world, STEWARD, 'org_aid_offer', request=request,
                     amount=min(world.observe(STEWARD)['organization_aid_v64']['budget']['available'], 12))
    for autonomy in (20, 90):
        rows.append(sample(world, APPLICANT, scorer, scope={'accept', 'decline'}, traits={'autonomy': autonomy}))
    if not offered['accepted'] or not all(rows):
        raise ValueError('missing aid training comparison')
    return dict(seed=seed, comparisons=rows)


def tensors(samples):
    groups = [g for root in samples for g in root['comparisons']]
    xs = torch.tensor([r['inputs'] for group in groups for r in group], dtype=torch.float32)
    ys = torch.tensor([r['value'] for group in groups for r in group], dtype=torch.float32)
    ranges, start = [], 0
    for group in groups:
        ranges.append(range(start, start + len(group)))
        start += len(group)
    pairs = [(i, j) for group in ranges for i, j in combinations(group, 2) if abs(ys[i]-ys[j]) > .03]
    return xs, ys, ranges, torch.tensor(pairs).T


def metrics(model, data):
    x, target, groups, _ = data
    with torch.inference_mode():
        scores = model(x)
    pick = lambda vector, group: max([-1, *group], key=lambda i: 0. if i == -1 else float(vector[i]))
    matched = sum(pick(scores, g) == pick(target, g) for g in groups)
    return dict(mse=float((scores - target).square().mean()), best_option=matched, comparisons=len(groups))


def observe_open(seed, scorer, seconds):
    world = fixture(seed)
    runtime = MindRuntime(world, scorer)
    before = world.state['now']
    trace = []
    for row in runtime.iter_run(100, seconds):
        trace.append({key: row[key] for key in ('actor', 'at', 'action', 'receipt', 'status', 'domain',
                                                'world_events', 'mind_decision') if key in row})
    world.validate()
    requests = world.observe(APPLICANT)['organization_aid_v64']['requests']
    return dict(seed=seed, simulated_seconds=world.state['now']-before, decisions=len(trace),
                statuses=dict(Counter(r['status'] for r in requests)), trace=trace)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest', type=Path, required=True)
    p.add_argument('--weights', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--open-seconds', type=int, default=600)
    args = p.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.manual_seed(206500)
    scorer = load(args.manifest, args.weights)
    args.output.mkdir(parents=True, exist_ok=False)
    data, hashes = {}, {}
    for split, seeds in SPLITS.items():
        samples = [capture(seed, scorer) for seed in seeds]
        payload = ''.join(json.dumps(row) + '\n' for row in samples).encode()
        (args.output / f'{split}.jsonl').write_bytes(payload)
        hashes[split] = sha256(payload).hexdigest()
        data[split] = tensors(samples)
        print(f'{split}: {len(seeds)} world roots, {len(data[split][1])} executed branches', flush=True)
    model = AidRanker()
    initial = metrics(model, data['development'])
    opt = torch.optim.AdamW(model.parameters(), lr=.024)
    x, target, _, (i, j) = data['train']
    checkpoints = {}
    for step in range(1, 145):
        opt.zero_grad()
        scores = model(x)
        ordering = torch.nn.functional.softplus(-(scores[i]-scores[j]) * (target[i]-target[j]).sign())
        loss = (scores - target).square().mean() + .10 * ordering.mean()
        loss.backward()
        opt.step()
        if step in (48, 144):
            folder = args.output / str(step)
            folder.mkdir()
            artifact = folder / 'weights.pt'
            torch.save(model.state_dict(), artifact)
            manifest = dict(identity=dict(parent=scorer.identity, driver=binding()['sha256'],
                                          weights=sha256(artifact.read_bytes()).hexdigest()),
                            dataset_sha256=hashes, steps=step, trainer_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
            path = folder / 'manifest.json'
            path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
            checkpoints[step] = dict(manifest=str(path), development=metrics(model, data['development']))
    chosen = min(checkpoints, key=lambda step: checkpoints[step]['development']['mse'])
    trained = load(args.manifest, args.weights, aid_weights=checkpoints[chosen]['manifest'])
    report = dict(checkpoints=checkpoints, selected=chosen, initial_development=initial,
                  heldout=metrics(trained.aid_model, data['heldout']), preference_source='designed_utility',
                  roots={k: list(v) for k, v in SPLITS.items()}, autonomous={})
    def write_report():
        (args.output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    write_report()
    for mode, agent in (('inherited', scorer), ('trained', trained)):
        report['autonomous'][mode] = []
        for seed in SPLITS['heldout']:
            episode = observe_open(seed, agent, args.open_seconds)
            (args.output / f'{mode}-{seed}.json').write_text(json.dumps(episode), encoding='utf-8')
            result = {k: v for k, v in episode.items() if k != 'trace'}
            report['autonomous'][mode].append(result)
            write_report()
            print(mode, result, flush=True)


if __name__ == '__main__':
    main()
