"""Paired private personality interventions on a real evidence decision."""
import argparse
from copy import deepcopy
from pathlib import Path
import json

import torch

from .evaluate_interactions_v63 import MODEL, Commands, v62, prepare, B
from .. import cultivation_runtime_v64 as runtime


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--weights', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--relationship', action='store_true')
    parser.add_argument('--history', action='store_true')
    args = parser.parse_args()
    if args.history and not args.relationship:
        parser.error('--history requires --relationship')
    torch.set_num_threads(1)
    scorer = runtime.load(MODEL, args.weights)
    comparisons = []
    for seed in range(197440, 197464):
        world = v62.fixture(runtime.SocialWorld, 4, seed, 'market' if args.relationship else 'herb_valley')
        actor = 'actor.0' if args.relationship else B
        if args.relationship and not args.history:
            Commands(world, 'diagnostic.request').submit(B, 'relationship_invite', to=actor,
                                                          kind='friendship', seconds=900)
        elif not args.relationship:
            refs = prepare(world, 'evidence-loan')['references']
            Commands(world, 'diagnostic.verify').submit(B, 'social_verify', claim=refs['claim']['id'],
                                                       proof=refs['disclosure']['id'])
        pair = []
        for condition in ((False, True) if args.history else (10, 90)):
            branch = runtime.MindRuntime(runtime.SocialWorld(deepcopy(world.state), world.native), scorer)
            branch.minds[actor].state['traits']['caution'] = 55 if args.history else condition
            if args.history:
                commands = Commands(branch.world, 'diagnostic.experience')
                if condition:
                    request = commands.submit(actor, 'relationship_support', to=B, seconds=900)
                    commands.submit(B, 'relationship_reply', request=request, version=1, decision='accept')
                commands.submit(B, 'relationship_invite', to=actor, kind='friendship', seconds=900)
                branch = runtime.MindRuntime.restore(branch.checkpoint(), scorer)
            row = branch._decide(actor)
            pair.append(dict(condition=condition, action=row['action'], receipt=row.get('receipt')))
        def semantic(row):
            action = row['action']
            return (action['verb'], {k: v for k, v in action['terms'].items() if k != 'request'})
        comparisons.append(dict(seed=seed, changed=semantic(pair[0]) != semantic(pair[1]), pair=pair))
    report = dict(checkpoint=scorer.identity, cases=comparisons,
                  changed=sum(c['changed'] for c in comparisons))
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    print(report['changed'], len(comparisons), flush=True)


if __name__ == '__main__':
    main()
