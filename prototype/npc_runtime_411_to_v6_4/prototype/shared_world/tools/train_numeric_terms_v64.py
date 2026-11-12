"""Train generated numeric terms against measured, legal native branches."""

import argparse
from copy import deepcopy
from collections import Counter
import gzip
from hashlib import sha256
import json
from math import expm1, log1p
from pathlib import Path

import torch
from torch.nn import functional as F

from prototype.npc_policy import numeric_terms_v64 as model
from .. import cultivation_runtime_v64_numeric as driver
from .collect_experience_v59 import Commands
from .collect_field_stewardship_v64 import fixture as field_fixture
from .train_interaction_outcomes_v64 import A, B, scenes


def extra_scenes(seed):
    base = field_fixture(seed, divided=True)
    yield driver.SocialWorld(base.state, base.native), A, {'field_propose'}
    world = driver.SocialWorld.fixture(count=4, seed=seed)
    commands = Commands(world, 'numeric.commission')
    lot = next(r for r in world.observe(A)['inventory'] if r['quantity'] >= 4)
    order = commands.submit(B, 'commission_offer', to=A, item=lot['item'], quantity=4, unit_price=1, seconds=1800)
    commands.submit(A, 'commission_reply', order=order, version=1, decision='accept')
    yield world, A, {'commission_deliver'}


def propose_target(source, autonomy):
    """The curriculum prefers shorter commitments at higher autonomy."""
    action = deepcopy(source.row['action'])
    values = []
    for name, low, high in source.bounds:
        fraction = (.78 if autonomy < 50 else .23) if name != 'delay' else (.28 if autonomy < 50 else .68)
        value = (round(expm1(log1p(low) + fraction*(log1p(high)-log1p(low))))
                 if name in model.TIME_FIELDS else low + round(fraction*(high-low)))
        action['terms'][name] = value
        values.append(value)
    if tuple(values) == source.forbidden:
        name, low, high = source.bounds[-1]
        action['terms'][name] = low if values[-1] != low else high
    return action


def execute(world, actor, action):
    fork = driver.SocialWorld(deepcopy(world.state), world.native)
    return fork.command('numeric.validation', actor, action['verb'], **action['terms'])


def collect(scorer, seeds):
    data = []
    for seed in seeds:
        primary = ((world, actor, verbs) for _, world, actor, _, verbs in scenes(seed)
                   if verbs & model.REGISTRY.keys())
        for group in (primary, extra_scenes(seed)):
            for world, actor, verbs in group:
                for autonomy in (20, 80):
                    engine = driver.MindRuntime(world, scorer)
                    mind = engine.minds[actor]
                    mind.state['values']['autonomy'] = autonomy
                    context = engine.context(actor)
                    mind.observe(context)
                    rows, _ = driver.options(context, mind)
                    view = context['observation']
                    eligible = model.sources(view, mind, [r for r in rows if r['action']['verb'] in verbs])
                    if not eligible:
                        raise ValueError(f'no numeric source for {seed} {sorted(verbs)}')
                    source = eligible[seed % len(eligible)]
                    observed = propose_target(source, autonomy)
                    receipt = execute(world, actor, observed)
                    if not receipt['accepted']:
                        raise ValueError(f'native world refused training action {observed}: {receipt["reason"]}')
                    goals = mind.state['personal_goals']
                    with torch.no_grad():
                        latent = driver.encoded_context(view, mind, engine.brains[actor], scorer, goals).detach().clone()
                    fixed = [r['action'] for r in rows]
                    data.append((latent, source, observed, fixed, world.dump(), world.native,
                                 dict(seed=seed, actor=actor, at=view['at'], autonomy=autonomy,
                                      preference_source='controlled_duration_and_quantity_curriculum',
                                      bounds=source.bounds, receipt=receipt)))
        print(f'collected seed {seed}: {len(data)} numeric selections', flush=True)
    return data


@torch.no_grad()
def nll(decoder, rows):
    return sum(float(decoder.loss(context, source, action)) for context, source, action, *_ in rows)/len(rows)


@torch.no_grad()
def replay(decoder, rows):
    records = []
    for context, source, action, fixed, snapshot, native, info in rows:
        prediction = decoder.proposal(context, source)
        generated = prediction['action'] if prediction else None
        world = driver.SocialWorld(json.loads(snapshot), native)
        receipt = execute(world, info['actor'], generated) if generated else None
        records.append(dict(info, label=action, generated=generated, novel=generated not in fixed,
                            generated_receipt=receipt))
    return records


def summarize(records):
    per_verb = {}
    for row in records:
        verb = row['label']['verb']
        summary = per_verb.setdefault(verb, Counter())
        summary['cases'] += 1
        summary['accepted'] += int(bool(row['generated_receipt'] and row['generated_receipt']['accepted']))
        summary['novel'] += int(row['generated'] is not None and row['novel'])
    return per_verb


def forecast(decoder, sample):
    context, source, action = sample[:3]
    state = decoder.initial(context, source)
    predicted, observed = [], []
    for key, low, high in source.bounds:
        value = action['terms'][key]
        if low != high:
            mean, _ = decoder.distribution(state, key, low, high)
            predicted.append(mean)
            observed.append(decoder.normalize(key, value, low, high))
        state = decoder.next_state(state, key, value, low, high)
    return torch.stack(predicted), context.new_tensor(observed)


def paired_loss(decoder, pairs):
    losses = []
    for left, right in pairs:
        x, a = forecast(decoder, left)
        y, b = forecast(decoder, right)
        losses.append((F.mse_loss(x, a) + F.mse_loss(y, b))/2 + F.mse_loss(y-x, b-a))
    return torch.stack(losses).mean()


def direction(records):
    correct, total = 0, 0
    for left, right in zip(records[::2], records[1::2], strict=True):
        keys = [key for key, low, high in left['bounds'] if low != high]
        target = [right['label']['terms'][key]-left['label']['terms'][key] for key in keys]
        if not any(target):
            continue
        total += 1
        if left['generated'] and right['generated']:
            predicted = [right['generated']['terms'][key]-left['generated']['terms'][key] for key in keys]
            correct += int(all(a*b > 0 if b else a == 0 for a, b in zip(predicted, target)))
    return dict(correct=correct, total=total)


def run(args):
    torch.set_num_threads(1)
    torch.manual_seed(6482)
    scorer = driver.load(args.model, args.parent_weights, bound_weights=args.bound_weights,
                         joint_weights=args.joint_weights)
    roots = dict(train=[171, 172, 173, 174], dev=[181, 182],
                 heldout=[195, 196] if args.paired else [191, 192])
    args.output.mkdir(parents=True, exist_ok=False)
    data = {name: collect(scorer, seeds) for name, seeds in roots.items()}
    for split, samples in data.items():
        with gzip.open(args.output/f'{split}.jsonl.gz', 'wt', encoding='utf-8') as stream:
            for context, source, target, _, _, _, info in samples:
                stream.write(json.dumps(dict(info, label=target, features=source.features,
                                             context=context.tolist(), binding=source.row['action']))+'\n')
    decoder = scorer.numeric_decoder
    initial = nll(decoder, data['heldout'])
    opt = torch.optim.AdamW(decoder.parameters(), lr=.003)
    pairs = {k: list(zip(v[::2], v[1::2], strict=True)) for k, v in data.items()}
    best, parameters = float('inf'), None
    for update in range(1, 145):
        opt.zero_grad()
        sample = [pairs['train'][i] for i in torch.randint(len(pairs['train']), (6,)).tolist()]
        examples = [row for pair in sample for row in pair]
        loss = torch.stack([decoder.loss(context, source, target) for context, source, target, *_ in examples]).mean()
        if args.paired:
            loss = loss + 12.*paired_loss(decoder, sample)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(decoder.parameters(), 2.)
        opt.step()
        dev = nll(decoder, data['dev'])
        if args.paired:
            with torch.no_grad():
                dev += 12.*float(paired_loss(decoder, pairs['dev']))
        if dev < best:
            best, chosen, parameters = dev, update, deepcopy(decoder.state_dict())
    weights = args.output/'weights.pt'
    torch.save(parameters, weights)
    path = args.output/'manifest.json'
    identity = dict(parent=scorer.numeric_parent, driver=driver.binding()['sha256'],
                    weights=sha256(weights.read_bytes()).hexdigest())
    path.write_text(json.dumps(dict(schema=driver.SCHEMA, identity=identity, roots=roots,
                                    selected_update=chosen, paired=args.paired), indent=2), encoding='utf-8')
    restored = driver.load(args.model, args.parent_weights, bound_weights=args.bound_weights,
                           joint_weights=args.joint_weights, numeric_weights=path)
    records = replay(restored.numeric_decoder, data['heldout'])
    report = dict(initial_nll=initial, heldout_nll=nll(restored.numeric_decoder, data['heldout']),
                  dev_nll=best, selected_update=chosen, rows={k:len(v) for k,v in data.items()},
                  native=summarize(records), preference_direction=direction(records), heldout=records)
    (args.output/'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k != 'heldout'}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('model', 'parent-weights', 'bound-weights', 'joint-weights', 'output'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    parser.add_argument('--paired', action='store_true', help='supervise same-world numeric preference changes')
    run(parser.parse_args())
