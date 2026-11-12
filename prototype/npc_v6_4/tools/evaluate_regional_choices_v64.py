"""Compare autonomous travel and supply after one real route rule changes."""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path

import torch

from prototype.shared_world.cultivation_runtime_v64_expansion import MindRuntime, SocialWorld, load
from prototype.shared_world.local_world_v61 import NOTICE
from prototype.shared_world.tools.collect_organization_aid_v64 import submit
from prototype.shared_world.tools.evaluate_long500_v64 import MODELS
from prototype.shared_world.tools.regional_supply_diagnostic import _fixture, STEWARD, SOURCE


ROOTS = (208340, 208341, 208342, 208343)
HORIZON = 1200


def simulate(world, scorer):
    start, event_start = world.state['now'], world.state['sequence']
    runtime = MindRuntime(world, scorer)
    choices, receipts = Counter(), Counter()
    travel = []
    while world.state['now'] < start+HORIZON:
        before = world.state['now']
        for row in runtime.iter_run(125, start+HORIZON-before):
            action = row['action']
            choices[action['verb']] += 1
            receipt = row.get('receipt')
            if receipt:
                receipts[receipt['reason'] if not receipt['accepted'] else 'accepted'] += 1
            if action['verb'] in ('travel', 'local_pass', 'gather', 'buy', 'sell', 'accept'):
                travel.append(dict(actor=row['actor'], elapsed=row['at']-start,
                                   action=action, receipt=receipt))
        if world.state['now'] == before and not runtime.last_run['decisions']:
            raise RuntimeError('regional world stopped before the observation horizon')
    world.validate()
    events = world.state['events'][event_start:]
    return dict(elapsed=world.state['now']-start, choices=dict(choices), receipts=dict(receipts),
                events=dict(Counter(e['kind'] for e in events)), actions=travel,
                notices=[dict(actor=e['actor'], elapsed=e['at']-start) for e in events if e['kind'] == NOTICE],
                source_left=world.state['social_v55']['sources'][SOURCE]['stock'])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', required=True, type=Path)
    for name, path in MODELS.items():
        cli.add_argument('--'+name.replace('_', '-'), default=path, type=Path)
    args = cli.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    model = {name: getattr(args, name) for name in MODELS}
    scorer = load(model.pop('model'), **model)
    args.output.mkdir(parents=True, exist_ok=False)
    progress = dict(model=scorer.identity, horizon=HORIZON, roots=list(ROOTS), cases=[])
    for seed in ROOTS:
        world = _fixture(seed, SocialWorld)
        case = dict(seed=seed, initial_stock=world.state['social_v55']['sources'][SOURCE]['stock'])
        for mode in ('open', 'restricted'):
            branch = SocialWorld(deepcopy(world.state), world.native)
            if mode == 'restricted':
                submit(branch, STEWARD, 'local_charter', destination='fields', seconds=3600)
            result = simulate(branch, scorer)
            (args.output / f'{mode}-{seed}.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
            case[mode] = {key: result[key] for key in ('elapsed', 'choices', 'receipts', 'events', 'source_left')}
        progress['cases'].append(case)
        (args.output / 'report.json').write_text(json.dumps(progress, indent=2), encoding='utf-8')
        print(seed, {key: case[key]['source_left'] for key in ('open', 'restricted')}, flush=True)


if __name__ == '__main__':
    main()
