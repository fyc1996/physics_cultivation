"""Audit actual organization decisions under paired private preferences and reload."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

import torch

from prototype.shared_world.cultivation_runtime_v64_aid import MindRuntime, SocialWorld, load
from prototype.shared_world.tools.collect_organization_aid_v64 import APPLICANT, STEWARD, submit
from prototype.shared_world.tools.train_organization_aid_v64 import fixture


ROOTS = tuple(range(206540, 206548))


def decisions(world, scorer, actor, preferences):
    runtime = MindRuntime(SocialWorld(deepcopy(world.state), world.native), scorer)
    runtime.minds[actor].state['values'].update(preferences)
    decision = runtime._decide(actor)
    comparison = next((s for s in decision['mind_decision']['trace']
                       if s['stage'] == 'organization_alternatives'), {})
    return dict(action=decision['action'], receipt=decision.get('receipt'),
                alternatives=comparison.get('options', []))


def pair(seed, scorer):
    world = fixture(seed)
    submit(world, APPLICANT, 'org_aid_request', amount=24, seconds=3600)
    return dict(seed=seed,
                low=decisions(world, scorer, STEWARD, {'affiliation': 18, 'reciprocity': 20}),
                high=decisions(world, scorer, STEWARD, {'affiliation': 85, 'reciprocity': 90}))


def advance_until_offer(runtime):
    stream = runtime.iter_run(50, 600)
    try:
        for row in stream:
            if row['action']['verb'] == 'org_aid_offer' and row.get('receipt', {}).get('accepted'):
                return True
    finally:
        stream.close()
    return False


def resume(seed, scorer):
    live = MindRuntime(fixture(seed), scorer)
    if not advance_until_offer(live):
        return dict(seed=seed, reached_offer=False)
    snapshot = live.checkpoint()
    restored = MindRuntime.restore(json.loads(json.dumps(snapshot)), scorer)
    checkpoint_equal = restored.checkpoint() == snapshot
    left = list(live.iter_run(60, 300))
    right = list(restored.iter_run(60, 300))
    keys = ('actor', 'at', 'action', 'receipt')
    rows = lambda trace: [[row.get(k) for k in keys] for row in trace]
    live.world.validate()
    restored.world.validate()
    status = live.world.observe(APPLICANT)['organization_aid_v64']['requests']
    restored.world.observe(APPLICANT)
    return dict(seed=seed, reached_offer=True, checkpoint_equal=checkpoint_equal,
                decisions_equal=rows(left) == rows(right),
                final_equal=live.checkpoint() == restored.checkpoint(), status=status, decisions=len(left))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--weights', type=Path, required=True)
    parser.add_argument('--aid-weights', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    scorer = load(args.manifest, args.weights, aid_weights=args.aid_weights)
    pairs = [pair(seed, scorer) for seed in ROOTS]
    result = dict(model=scorer.identity, paired=pairs,
                  participation_changes=sum(p['low']['action'] != p['high']['action'] for p in pairs),
                  decline_to_offer=sum((p['low']['action']['verb'], p['high']['action']['verb'])
                                       == ('org_aid_decline', 'org_aid_offer') for p in pairs),
                  resumed=resume(206532, scorer))
    with args.output.open('x', encoding='utf-8') as handle:
        json.dump(result, handle, indent=2)
    print(json.dumps({k: v for k, v in result.items() if k != 'paired'}, indent=2), flush=True)


if __name__ == '__main__':
    main()
