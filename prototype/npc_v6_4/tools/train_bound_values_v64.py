"""Train personal tradeoffs over measured alternatives with consequences frozen."""

import argparse
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path

import torch
from torch.nn.functional import binary_cross_entropy_with_logits

from prototype.npc_policy import bound_policy_v64 as policy
from prototype.npc_policy.mind_v5 import digest
from .. import cultivation_runtime_v64_bound as driver
from .. import outposts_v64 as posts
from ..evacuation_v64 import WATER
from . import train_commitments_v64 as teaching
from .collect_experience_v59 import Commands
from .train_interaction_outcomes_v64 import A, B, scenes


PROFILES = {
    'teaching': (dict(wealth=90, cultivation=10), dict(wealth=10, cultivation=90)),
    'water': (dict(reciprocity=90, survival=10), dict(reciprocity=10, survival=90)),
}


def teaching_pair(seed):
    base, setup = teaching.fixture(seed)
    world = driver.SocialWorld(base.state, base.native)
    Commands(world, 'paired.teaching').move(A, 'fields')
    first = dict(verb='travel', terms=dict(place='valley'))
    second = dict(verb='gather', terms=dict(source='rice_fields', quantity=4))
    direct = teaching.consequence(world, A, setup, first)
    gather = teaching.consequence(world, A, setup, second, gather=True)
    if not (direct['completed'] and gather['completed'] and gather['rice'] == 4
            and direct['paid'] == gather['paid'] and gather['seconds'] > direct['seconds']):
        raise ValueError('teaching alternatives must both settle and differ in rice and time')
    return world, A, [first, second], [direct, gather]


def water_pair(seed):
    for phase, world, actor, candidates, _ in scenes(seed):
        if phase == 'outpost-offer':
            break
    rows = candidates(world.observe(actor))
    offer = next(row['action'] for row in rows if row['action']['verb'] == posts.OFFER)
    decline = next(row['action'] for row in rows if row['action']['verb'] == posts.CLOSE_REQUEST)
    request = next(r for r in world.observe(actor)['outposts_v64']['requests']
                   if r['id'] == offer['terms']['request'])
    guest = request['guest']
    facts = []
    for action in (offer, decline):
        branch = driver.SocialWorld(deepcopy(world.state), world.native)
        commands = Commands(branch, 'paired.water')
        cut = branch.state['sequence']
        ref = commands.submit(actor, action['verb'], **action['terms'])
        if action == offer:
            commands.submit(guest, 'social_respond', proposal=ref, version=1, decision='accept')
        amount = sum(event['quantity'] for event in branch.state['events'][cut:]
                     if event['kind'] == 'SocialTransfer' and event['item'] == WATER
                     and (event['actor'], event['other']) == (actor, guest))
        facts.append(dict(water_spent=amount, guest_water_received=amount,
                          events=branch.state['events'][cut:], controlled_collection=action == offer))
    if [row['water_spent'] for row in facts] != [1, 0]:
        raise ValueError('water alternatives must differ by a real handover')
    return world, actor, [offer, decline], facts


def preference(domain, profile, facts):
    if domain == 'teaching':
        rice = facts[1]['rice'] - facts[0]['rice']
        delay = facts[1]['seconds'] - facts[0]['seconds']
        return profile['cultivation'] * delay / 300 - profile['wealth'] * rice / 4
    return (profile['reciprocity'] * facts[0]['guest_water_received']
            - profile['survival'] * facts[0]['water_spent'])


def collect(scorer, seeds):
    result = []
    for seed in seeds:
        for domain, prepare in (('teaching', teaching_pair), ('water', water_pair)):
            world, actor, actions, facts = prepare(seed)
            runtime = driver.MindRuntime(world, scorer)
            snapshot = digest(world.state)
            for profile in PROFILES[domain]:
                mind = runtime.minds[actor]
                mind.state['values'].update(profile)
                context = runtime.context(actor)
                mind.observe(context)
                rows, _ = driver.options(context, mind, new_interactions=True)
                paired = [next(row for row in rows if row['action'] == action) for action in actions]
                with torch.inference_mode():
                    encoded = policy.features(context, mind, runtime.brains[actor], scorer, paired,
                                              mind.state['personal_goals']).cpu().tolist()
                target = preference(domain, profile, facts)
                result.append(dict(seed=seed, domain=domain, actor=actor, snapshot=snapshot,
                                   actions=actions, observed=facts, profile=profile, inputs=encoded,
                                   preferred=int(target < 0), preference_source='designed_utility_over_native_results'))
        print(f'paired seed {seed}: {len(result)} rows', flush=True)
    return result


def tensors(rows):
    return torch.tensor([r['inputs'] for r in rows]), torch.tensor([r['preferred'] == 0 for r in rows]).float()


def logits(head, batch):
    x, labels = batch
    scores = head(x)[..., 2]
    return scores[:, 0] - scores[:, 1], labels


def run(args):
    torch.set_num_threads(1)
    torch.manual_seed(6420)
    scorer = driver.load(args.model, args.parent_weights, bound_weights=args.outcome_weights)
    args.output.mkdir(parents=True, exist_ok=False)
    split = dict(train=[61, 62, 63, 64], development=[71, 72], heldout=[81, 82])
    data = {}
    for name, seeds in split.items():
        rows = collect(scorer, seeds)
        with gzip.open(args.output / f'{name}.jsonl.gz', 'wt', encoding='utf-8') as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False) + '\n')
        data[name] = tensors(rows)

    head = scorer.bound_head
    head.requires_grad_(False)
    head.value.requires_grad_(True)
    with torch.no_grad():
        frozen = head(data['heldout'][0])[..., :2].clone()
    optimizer = torch.optim.AdamW(head.value.parameters(), lr=.015)
    best = float('inf')
    for update in range(1, 145):
        scores, labels = logits(head, data['train'])
        loss = binary_cross_entropy_with_logits(scores, labels)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        with torch.no_grad():
            loss = binary_cross_entropy_with_logits(*logits(head, data['development'])).item()
        if loss < best:
            best, selected = loss, update
            saved = deepcopy(head.state_dict())

    weights = args.output / 'weights.pt'
    torch.save(saved, weights)
    metadata = json.loads(args.outcome_weights.read_text(encoding='utf-8'))
    metadata.update(weights=sha256(weights.read_bytes()).hexdigest(),
                    outcome_weights=metadata['weights'], value_trained=True, value_split=split,
                    value_updates=144, value_selected_update=selected,
                    value_data={name: sha256((args.output/f'{name}.jsonl.gz').read_bytes()).hexdigest()
                                for name in split})
    path = args.output/'manifest.json'
    path.write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    restored = policy.load(path, parent=scorer.bound_parent, driver=driver.binding()['sha256'])
    with torch.no_grad():
        torch.testing.assert_close(restored(data['heldout'][0])[..., :2], frozen, atol=0, rtol=0)
        scores, labels = logits(restored, data['heldout'])
        correct = ((scores > 0) == labels.bool()).tolist()
        by_domain = {domain: sum(correct[i] for i in range(len(correct)) if (i//2)%2 == k)
                     for k, domain in enumerate(('teaching', 'water'))}
    report = dict(preference_correct=sum(correct), preference_total=len(correct), by_domain=by_domain,
                  development_loss=best, frozen_consequences_exact=True, selected_update=selected)
    (args.output/'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('model', 'parent-weights', 'outcome-weights', 'output'):
        parser.add_argument(f'--{flag}', type=Path, required=True)
    run(parser.parse_args())
