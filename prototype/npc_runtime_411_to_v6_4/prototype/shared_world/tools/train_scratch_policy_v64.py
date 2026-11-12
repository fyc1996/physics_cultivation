"""Train a standalone NPC policy from a reproducible random initialization."""

import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path

import torch

from .. import cultivation_runtime_v64_scratch as runtime
from .train_joint_policy_v64 import (autonomous, batch_loss, evaluate, factual, open_trial,
                                   save_corpus, sha, value_pairs, write)


def collect(scorer, seeds):
    rows = []
    for seed in seeds:
        rows.extend(factual(scorer, seed, retain=True))
        rows.extend(value_pairs(scorer, seed))
        print(f'collected {seed}: {len(rows)} controlled decisions', flush=True)
    return rows


def fit(model, optimizer, data, updates, rng, gradients, *, agents=()):
    preferences = [sample for sample in data if 'preference_source' in sample[1][0]]
    outcomes = [sample for sample in data if 'preference_source' not in sample[1][0]]
    for _ in range(updates):
        batch = [group[int(torch.randint(len(group), (), generator=rng))]
                 for group in (preferences, preferences, outcomes, outcomes, agents) if group]
        losses = [sum(batch_loss(model, sample).values()) for sample in batch]
        optimizer.zero_grad()
        torch.stack(losses).mean().backward()
        for name, weight in model.named_parameters():
            if weight.grad is not None and weight.grad.abs().max().item() > 0:
                group = '.'.join(name.split('.')[:2]) if name.startswith('backbone.') else name.split('.')[0]
                gradients[group] += 1
        torch.nn.utils.clip_grad_norm_(model.parameters(), 2.)
        optimizer.step()


def save(output, name, model, seed, **fields):
    path = output/name
    path.mkdir()
    checkpoint = path/'weights.pt'
    torch.save(model.state_dict(), checkpoint)
    manifest = path/'manifest.json'
    write(manifest, dict(schema=runtime.SCHEMA,
          identity=dict(initialization='random', seed=seed, driver=runtime.binding()['sha256'],
                        weights=sha(checkpoint)), **fields))
    return manifest


def run(args):
    torch.set_num_threads(1)
    split = dict(training=args.train_seeds, development=args.dev_seeds, heldout=args.heldout_seeds)
    all_seeds = sum(split.values(), []) + args.rollout_seeds + args.open_seeds
    if len(set(all_seeds)) != len(all_seeds):
        raise ValueError('world splits must use disjoint seeds')
    args.output.mkdir(parents=True, exist_ok=False)
    scorer = runtime.load(seed=args.seed)
    model = scorer.joint_model
    initial = deepcopy(model.state_dict())
    rng = torch.Generator().manual_seed(args.seed+1)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.002)
    training = collect(scorer, args.train_seeds)
    development = collect(scorer, args.dev_seeds)
    heldout = collect(scorer, args.heldout_seeds)
    for name, data in dict(training=training, development=development, heldout=heldout).items():
        save_corpus(args.output/f'{name}.jsonl.gz', data)
    initial_dev = evaluate(model, development)
    gradients = Counter()
    fit(model, optimizer, training, args.updates, rng, gradients)
    if not all(gradients[key] for key in ('backbone.entity', 'backbone.recurrent', 'backbone.goal',
                                          'factor_keys', 'bound', 'continuation')):
        raise ValueError('missing joint-training gradient')
    cold = save(args.output, 'cold', model, args.seed, updates=args.updates, source_weights=None)
    cold_dev = evaluate(model, development)
    print(f'cold-stage checkpoint saved after {args.updates} optimizer updates', flush=True)
    running = runtime.load(seed=args.seed, checkpoint=cold)
    agents = [sample for seed in args.rollout_seeds for sample in
              autonomous(running, seed, args.turns, execution=runtime, imitation=False)]
    save_corpus(args.output/'autonomous.jsonl.gz', agents)
    fit(model, optimizer, training, args.correction, rng, gradients, agents=agents)
    corrected = save(args.output, 'corrected', model, args.seed, updates=args.updates+args.correction,
                     source_weights=None, intermediate=sha(cold))
    corrected_dev = evaluate(model, development)
    choices = [(sum(cold_dev.values()), cold), (sum(corrected_dev.values()), corrected)]
    _, selected = min(choices)
    trained = runtime.load(seed=args.seed, checkpoint=selected)
    if torch.equal(initial['backbone.recurrent.weight_hh'], trained.joint_model.state_dict()['backbone.recurrent.weight_hh']):
        raise ValueError('training did not change the recurrent encoder')
    result = dict(initialization='random', loaded_prior_checkpoint=False, split=split,
                  rollout_seeds=args.rollout_seeds, open_seeds=args.open_seeds,
                  controlled={name: len(data) for name, data in
                              dict(training=training, development=development, heldout=heldout).items()},
                  autonomous_steps=sum(len(seq) for seq, _ in agents), gradients=dict(gradients),
                  initial_development=initial_dev, cold_development=cold_dev, corrected_development=corrected_dev,
                  selected=selected.parent.name, heldout=evaluate(trained.joint_model, heldout),
                  open_world=dict(random=open_trial(runtime.load(seed=args.seed), args.open_seeds, args.turns,
                                                    execution=runtime),
                                  trained=open_trial(trained, args.open_seeds, args.turns, execution=runtime)))
    write(args.output/'report.json', result)
    print(f'reloaded and tested {selected.parent.name}; report saved', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--seed', type=int, default=6470)
    parser.add_argument('--train-seeds', type=int, nargs='+', default=[301, 302, 303, 304])
    parser.add_argument('--dev-seeds', type=int, nargs='+', default=[311, 312])
    parser.add_argument('--heldout-seeds', type=int, nargs='+', default=[321, 322])
    parser.add_argument('--rollout-seeds', type=int, nargs='+', default=[331, 332])
    parser.add_argument('--open-seeds', type=int, nargs='+', default=[341, 342])
    parser.add_argument('--updates', type=int, default=144)
    parser.add_argument('--correction', type=int, default=48)
    parser.add_argument('--turns', type=int, default=24)
    args = parser.parse_args()
    if min(args.updates, args.correction, args.turns) < 1:
        parser.error('updates, correction and turns must be positive')
    run(args)
