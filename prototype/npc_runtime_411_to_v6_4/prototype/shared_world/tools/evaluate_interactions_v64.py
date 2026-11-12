"""Replay matched autonomous cases against v6.3 and v6.4 checkpoints."""
import argparse
import json
from pathlib import Path

import torch
from prototype.npc_policy.mind_v5 import digest

from .. import cultivation_runtime_v63 as previous, cultivation_runtime_v64 as current
from . import evaluate_interactions_v63 as shared


def locate_arm(case_path, label, expected):
    """Reuse a completed arm and preserve partial outputs after interruption."""
    attempt = 1
    while True:
        suffix = '' if attempt == 1 else f'.attempt-{attempt}'
        destination = case_path / f'{label}{suffix}'
        if not destination.exists():
            return destination, None
        report = destination / 'report.json'
        if report.is_file():
            saved = json.loads(report.read_text(encoding='utf-8'))
            if any(saved.get(key) != value for key, value in expected.items()):
                raise ValueError(f'cannot reuse arm with different inputs: {destination}')
            if saved.get('full_horizon') and saved.get('continuation', {}).get('equal'):
                return destination, saved
        attempt += 1


def prepare_commission(world, phase):
    buyer, seller = shared.B, shared.A
    commands = shared.Commands(world, 'diagnostic.commission')
    commands.submit(seller, 'inform', to=buyer, topic='inventory')
    refs = {}
    if phase != 'known-stock':
        lot = next(row for row in world.observe(seller)['inventory'] if row['quantity'] >= 4)
        key = commands.submit(buyer, 'commission_offer', to=seller, item=lot['item'],
                              quantity=4, unit_price=2, seconds=900)
        refs['commission'] = key
        if phase in ('partial', 'expired-partial'):
            commands.submit(seller, 'commission_reply', order=key, version=1, decision='accept')
            commands.submit(seller, 'commission_deliver', order=key, version=1, lot=lot['id'], quantity=2)
            if phase == 'expired-partial':
                world.advance(900)
    return dict(references=refs, commands=commands.rows, world_sha256=digest(world.state),
                first_at=world.state['now'], event_start=len(world.state['events']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--weights', type=Path, required=True)
    parser.add_argument('--commitment-weights', type=Path,
                        help='compare the inherited estate runtime against the commitment checkpoint')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seconds', type=int, default=900)
    parser.add_argument('--count', type=int, default=4)
    parser.add_argument('--seed', type=int)
    parser.add_argument('--trained-only', action='store_true',
                        help='run the candidate when a matching baseline already exists')
    parser.add_argument('--resume', action='store_true',
                        help='reuse complete matched arms and preserve incomplete attempt directories')
    parser.add_argument('--compress-trace', action='store_true',
                        help='write gzip JSONL; enabled automatically for six-hour runs')
    parser.add_argument('--case', action='append', choices=shared.CASES)
    parser.add_argument('--preverified', action='store_true')
    parser.add_argument('--commission', choices=('known-stock', 'open-offer', 'partial', 'expired-partial'))
    parser.add_argument('--social', choices=('known-friend', 'relationship-offer', 'study-slot', 'competing-slot'))
    args = parser.parse_args()
    if args.seconds < 2 or not 4 <= args.count <= 500 or (args.seed is not None and args.seed < 0):
        parser.error('invalid simulated duration, count or seed')
    if args.commitment_weights and args.seed is None:
        parser.error('provide an independent seed for the commitment comparison')
    if args.preverified and args.case != ['evidence-loan']:
        parser.error('--preverified requires --case evidence-loan')
    if args.commission and (args.case or args.preverified):
        parser.error('--commission is an independent comparison')
    if args.social and (args.case or args.preverified or args.commission):
        parser.error('--social is an independent comparison')
    args.decisions = 10000
    args.idle_review_seconds = 900
    args.compress_trace |= args.seconds >= 21600
    torch.set_num_threads(1)
    arms = [('v63', previous, (shared.MODEL,), {}),
            ('v64-initial', current, (shared.MODEL,), {}),
            ('v64-trained', current, (shared.MODEL, args.weights), {})]
    if args.commission or args.social:
        arms = arms[1:]
    world_type = current.SocialWorld
    if args.commitment_weights:
        from .. import cultivation_runtime_v64_commitments as candidate, cultivation_runtime_v64_estate as estate
        from .train_commitments_v64 import PARENTS

        inherited = dict(PARENTS)
        model = inherited.pop('model')
        inherited.pop('weights')
        args_tuple = (model, args.weights)
        arms = [('v64-estate', estate, args_tuple, inherited),
                ('v64-commitments', candidate, args_tuple,
                 dict(inherited, commitment_weights=args.commitment_weights))]
        world_type = candidate.SocialWorld
    if args.trained_only:
        arms = arms[-1:]
    args.output.mkdir(parents=True, exist_ok=args.resume)
    reports = {}
    diagnostic = args.commission or args.social
    for name in ([diagnostic] if diagnostic else args.case or shared.CASES):
        if args.commission:
            seed, variant = 197143, 'herb_valley'
        elif args.social:
            seed, variant = 197251, 'market'
        else:
            seed, variant = shared.CASES[name]
        seed = seed if args.seed is None else args.seed
        world = shared.v62.fixture(world_type, args.count, seed, variant)
        if args.social:
            commands = shared.Commands(world, 'diagnostic.social')
            if name == 'relationship-offer':
                commands.submit(shared.B, 'relationship_invite', to=shared.A, kind='friendship', seconds=900)
            elif name == 'known-friend':
                invitation = commands.submit(shared.A, 'relationship_support', to=shared.B, seconds=900)
                commands.submit(shared.B, 'relationship_reply', request=invitation, version=1, decision='accept')
            elif name == 'competing-slot':
                from prototype.shared_world.cultivation_world_v57 import SCROLL
                commands.move(shared.B, 'guild')
                commands.submit(shared.B, 'facility_reserve', facility=SCROLL, seconds=900)
            setup = dict(references={}, commands=commands.rows, world_sha256=digest(world.state),
                         first_at=world.state['now'], event_start=len(world.state['events']))
        else:
            setup = prepare_commission(world, name) if args.commission else shared.prepare(world, name)
        if args.preverified:
            refs = setup['references']
            commands = shared.Commands(world, 'diagnostic.preverified')
            check = commands.submit(shared.B, 'social_verify', claim=refs['claim']['id'],
                                    proof=refs['disclosure']['id'])
            setup.update(world_sha256=digest(world.state), event_start=len(world.state['events']),
                         preverified=check, commands=[*setup['commands'], *commands.rows])
        case_path = args.output / name
        case_path.mkdir(exist_ok=args.resume)
        prehistory = case_path / 'prehistory.json'
        if prehistory.exists():
            if digest(json.loads(prehistory.read_text(encoding='utf-8'))) != digest(setup):
                raise ValueError(f'existing case differs from current setup: {case_path}')
        else:
            shared.v62.write_json(prehistory, setup)
        reports[name] = {}
        for label, module, checkpoints, params in arms:
            scorer = module.load(*checkpoints, **params)
            expected = dict(source=scorer.source, model=scorer.identity, driver=module.binding(),
                            initial_world_sha256=setup['world_sha256'], first_at=setup['first_at'],
                            horizon=args.seconds)
            path, saved = locate_arm(case_path, label, expected)
            print(name, label, 'reused' if saved is not None else path.name, flush=True)
            reports[name][label] = saved if saved is not None else shared.run_arm(
                module, scorer, world, setup, path, args)
            del scorer
    report_path = args.output / 'report.json'
    if args.resume and report_path.exists():
        previous_reports = json.loads(report_path.read_text(encoding='utf-8'))
        merged = {name: dict(arms) for name, arms in previous_reports.items()}
        for name, arms in reports.items():
            merged.setdefault(name, {}).update(arms)
        if digest(merged) != digest(previous_reports):
            pending = report_path.with_suffix('.pending')
            shared.v62.write_json(pending, merged)
            pending.replace(report_path)
    else:
        shared.v62.write_json(report_path, reports)
    return 0 if all(r['full_horizon'] and r['continuation'].get('equal')
                    for arms in reports.values() for r in arms.values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
