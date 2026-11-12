"""Capture actual organization-aid outcomes from independent branches."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import torch

from prototype.shared_world.cultivation_runtime_v64 import load
from prototype.shared_world.cultivation_runtime_v64_aid import MindRuntime, SocialWorld, binding
from prototype.shared_world.observer.play_v64_aid import prepare_aid_demo


STEWARD, APPLICANT = 'actor.0', 'actor.2'
ROOTS = {
    'train': range(206400, 206412),
    'development': range(206412, 206418),
    'heldout': range(206418, 206424),
}


def submit(world, actor, verb, **terms):
    receipt = world.command(f'aid-collection.{len(world.state["receipts"])}', actor, verb, **terms)
    if not receipt['accepted']:
        raise ValueError(receipt['reason'])
    return receipt


def capture(seed, scorer):
    initial = SocialWorld.fixture(count=4, seed=seed, plants=0)
    prepare_aid_demo(initial)
    requested = (4, 8, 12, 16, 20, 24)[seed % 6]
    request = submit(initial, APPLICANT, 'org_aid_request', amount=requested,
                     seconds=1800 + 600 * (seed % 4))['reference']
    snapshot = json.loads(initial.dump())
    starting_money = {actor: initial.state['actors'][actor]['money'] for actor in (APPLICANT, STEWARD)}
    branches = []
    for amount, response in ((0, 'decline'), (requested // 2, 'accept'),
                             (requested, 'decline'), (requested, 'inherit')):
        world = SocialWorld(deepcopy(snapshot), initial.native)
        choice = (dict(verb='org_aid_offer', terms=dict(request=request, amount=amount)) if amount else
                  dict(verb='org_aid_decline', terms=dict(request=request)))
        view = world.observe(STEWARD)
        receipt = submit(world, STEWARD, choice['verb'], **choice['terms'])
        recipient_before = world.observe(APPLICANT)
        replied, decision = None, None
        if amount and response == 'inherit':
            runtime = MindRuntime(world, scorer)
            row = runtime._decide(APPLICANT)
            replied = row.get('receipt')
            decision = row['action']
        elif amount:
            decision = dict(verb='social_respond',
                            terms=dict(proposal=receipt['reference'], version=1, decision=response))
            replied = submit(world, APPLICANT, decision['verb'], **decision['terms'])
        recipient_after = world.observe(APPLICANT)
        world.validate()
        branches.append(dict(
            steward_before=view, steward_action=choice, steward_receipt=receipt,
            applicant_before=recipient_before, applicant_action=decision, applicant_receipt=replied,
            applicant_response_source='inherited_policy' if response == 'inherit' else 'controlled',
            outcome=dict(status=recipient_after['organization_aid_v64']['requests'][0]['status'],
                         money_delta={actor: world.state['actors'][actor]['money'] - before
                                      for actor, before in starting_money.items()},
                         budget_after=world.observe(STEWARD)['organization_aid_v64']['budget'])))
    return dict(seed=seed, compared_initial_sha256=sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest(),
                branches=branches)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--weights', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    scorer = load(args.manifest, args.weights)
    args.output.mkdir(parents=True, exist_ok=False)
    summary = {}
    for split, seeds in ROOTS.items():
        statuses = {}
        payouts = 0
        with (args.output / f'{split}.jsonl').open('w', encoding='utf-8') as handle:
            for seed in seeds:
                paired = capture(seed, scorer)
                for branch in paired['branches']:
                    outcome = branch['outcome']
                    key = (branch['applicant_response_source'], outcome['status'])
                    statuses['/'.join(key)] = statuses.get('/'.join(key), 0) + 1
                    payouts += outcome['money_delta'][APPLICANT]
                handle.write(json.dumps(paired, ensure_ascii=False) + '\n')
        summary[split] = dict(roots=list(seeds), branches=4 * len(seeds),
                              outcomes=statuses, total_applicant_cash_delta=payouts)
    report = dict(parent=scorer.identity, driver=binding(), splits=summary,
                  source='controlled stewardship alternatives and one inherited NPC response per root',
                  rollout_seconds=0)
    (args.output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == '__main__':
    main()
