"""Audit complete-menu decisions and unprompted partner follow-up."""

import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path

import torch

from .. import cultivation_runtime_v64_bound as baseline, cultivation_runtime_v64_joint as joint
from . import train_bound_values_v64 as tradeoffs


def first(engine, actor):
    row = engine._decide(actor)
    return dict(action=row['action'], receipt=row.get('receipt'))


def resume_pair(module, scorer, base, actor, actions, profile, turns):
    engine = module.MindRuntime(module.SocialWorld(deepcopy(base.state), base.native), scorer)
    engine.minds[actor].state['values'].update(profile)
    saved = engine.checkpoint()
    left = module.MindRuntime.restore(saved, scorer)
    right = module.MindRuntime.restore(saved, scorer)
    left_decision = first(left, actor)
    if left_decision != first(right, actor):
        raise ValueError('reloading changed the first decision')
    forks = []
    for action in actions:
        fork = module.MindRuntime.restore(saved, scorer)
        start, before = fork.world.state['now'], fork.world.state['sequence']
        receipt = fork._submit(fork.world.observe(actor), action)
        replies = []
        for row in fork.iter_run(turns, 1200):
            if row.get('action'):
                replies.append(dict(actor=row['actor'], at=row['at'], action=row['action'],
                                    receipt=row.get('receipt')))
        events = fork.world.state['events'][before:]
        forks.append(dict(start_action=action, receipt=receipt, continuations=replies,
                          elapsed=fork.world.state['now']-start,
                          events=dict(Counter(event['kind'] for event in events)),
                          responded=[e for e in events if e['kind'] in ('SocialResponded', 'SocietyResponded')]))
    return dict(first=left_decision, followup=forks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('model', 'parent-weights', 'bound-weights', 'joint-weights', 'output'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    parser.add_argument('--turns', type=int, default=8)
    parser.add_argument('--seeds', type=int, nargs='+', default=[131])
    args = parser.parse_args()
    if args.turns < 1:
        parser.error('turns must be positive')
    torch.set_num_threads(1)
    scorers = {
        'baseline': (baseline, baseline.load(args.model, args.parent_weights, bound_weights=args.bound_weights)),
        'joint': (joint, joint.load(args.model, args.parent_weights, bound_weights=args.bound_weights,
                                  joint_weights=args.joint_weights)),
    }
    trials = []
    for seed in args.seeds:
        for domain, setup in (('teaching', tradeoffs.teaching_pair), ('water', tradeoffs.water_pair)):
            world, actor, actions, facts = setup(seed)
            for variant, (module, scorer) in scorers.items():
                profiles = []
                for profile in tradeoffs.PROFILES[domain]:
                    trial = resume_pair(module, scorer, world, actor, actions, profile, args.turns)
                    preferred = actions[int(tradeoffs.preference(domain, profile, facts) < 0)]
                    profiles.append(dict(profile=profile, preferred=preferred, **trial))
                trials.append(dict(seed=seed, domain=domain, variant=variant, profiles=profiles,
                                   change=profiles[0]['first']['action'] != profiles[1]['first']['action']))
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(trials, stream, ensure_ascii=False, indent=2)
    for trial in trials:
        print(trial['seed'], trial['domain'], trial['variant'], trial['change'],
              [p['first']['action']['verb'] for p in trial['profiles']], flush=True)


if __name__ == '__main__':
    main()
