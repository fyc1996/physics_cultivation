"""Compare controlled regional supply paths with the existing v61 world rules.

Run with python -B -m prototype.shared_world.tools.regional_supply_diagnostic.
Elapsed seconds start after setup, when the branches share the same save.
Source stock is world truth for auditing. Valley rice counts only the newly
gathered batch in the carrier's possession at the valley, before any sale.
The notice conveys the charter through the existing board channel. The sale
uses scripted, co-located counterparties and the existing trade commands.
"""

import argparse
import hashlib
import json

from prototype.shared_world.cultivation_world_v57 import DUTY_GRAMS, HERB, SECT
from prototype.shared_world.local_world_v61 import EVENTS, NOTICE
from prototype.shared_world.world_v61 import SocialWorld

STEWARD, CARRIER, BUYER, WITNESS = ('actor.0', 'actor.1', 'actor.2', 'actor.3')
SOURCE = 'rice_fields'
QUANTITY = 4
PRICE = 3
LEG_SECONDS = 300


def _submit(world, actor, verb, **terms):
    receipt = world.command(f'd-supply.script.{world.state["sequence"]}', actor, verb, **terms)
    if not receipt['accepted']:
        raise RuntimeError(f'{actor} {verb}: {receipt["reason"]}')
    return receipt['reference']


def _fixture(seed, world_type):
    world = world_type.fixture(count=5, seed=seed, variant='workshops')
    _submit(world, STEWARD, 'travel', place='fields')
    _submit(world, WITNESS, 'travel', place='fields')
    world.advance(LEG_SECONDS)
    _submit(world, STEWARD, 'gather', source='dew.spring_bank', quantity=DUTY_GRAMS)
    world.advance(LEG_SECONDS)
    for place in ('valley', 'guild'):
        _submit(world, STEWARD, 'travel', place=place)
        world.advance(LEG_SECONDS)
    _submit(world, STEWARD, 'organization_join', organization=SECT)
    herb = next(lot for lot in world.observe(STEWARD)['inventory']
                if lot['item'] == HERB and lot['quantity'] >= DUTY_GRAMS)
    _submit(world, STEWARD, 'local_support', lot=herb['id'], quantity=DUTY_GRAMS)
    _submit(world, STEWARD, 'life_claim_office')
    # Start each comparison from the same serialized dictionary ordering.
    return world_type(json.loads(world.dump()), world.native)


def _branch(world, condition):
    start = world.state['now']

    def evidence(event, *fields):
        return dict(elapsed=event['at'] - start, sequence=event['sequence'],
                    **{field: event[field] for field in fields})

    def snapshot(lot_id=None):
        carrier = world.observe(CARRIER)
        location = carrier['society']['location']
        return dict(elapsed=carrier['at'] - start, carrier_location=location,
                    source_stock=world.state['social_v55']['sources'][SOURCE]['stock'],
                    valley_rice=sum(lot['quantity'] for lot in carrier['inventory']
                                    if location == 'valley' and lot['id'] == lot_id))

    charter = charter_sequence = permit = None
    if condition != 'open':
        charter = _submit(world, STEWARD, 'local_charter', destination='fields', seconds=3600)
        charter_sequence = next(event['sequence'] for event in world.state['events']
                                if event['kind'] == EVENTS['local_charter'] and event['result']['id'] == charter)
    if condition == 'permitted':
        permit = world.command('d-supply.permit', CARRIER, 'local_pass', charter=charter)

    timeline = [snapshot()]
    outbound = world.command('d-supply.outbound', CARRIER, 'travel', place='fields')
    world.advance(LEG_SECONDS)
    timeline.append(snapshot())
    gather = world.command('d-supply.harvest', CARRIER, 'gather', source=SOURCE, quantity=QUANTITY)
    world.advance(LEG_SECONDS)
    harvest = return_trip = trade = lot_id = None
    if gather['accepted']:
        production = next(event for event in world.state['events']
                          if event['kind'] == 'SocietyProduced' and event['origin'] == gather['reference'])
        harvest = evidence(production, 'lot', 'origin', 'item', 'quantity')
        lot_id = harvest['lot']
    timeline.append(snapshot(lot_id))

    if outbound['accepted']:
        return_trip = world.command('d-supply.return', CARRIER, 'travel', place='valley')
    world.advance(LEG_SECONDS)
    timeline.append(snapshot(lot_id))
    if timeline[-1]['valley_rice']:
        buyer_before = world.observe(BUYER)
        carrier_before = world.observe(CARRIER)
        if buyer_before['society']['location'] != carrier_before['society']['location']:
            raise RuntimeError('Expected both counterparties at the valley market')
        offer = _submit(world, CARRIER, 'sell', lot=lot_id, quantity=QUANTITY, price=PRICE)
        _submit(world, BUYER, 'accept', offer=offer)
        sale = next(event for event in world.state['events']
                    if event['kind'] == 'Traded' and event['offer'] == offer)
        buyer_after = world.observe(BUYER)
        trade = dict(evidence(sale, 'offer', 'quantity', 'money'),
                     buyer_batch_quantity=sum(lot['quantity'] for lot in buyer_after['inventory']
                                              if lot['id'] == lot_id),
                     buyer_money_delta=buyer_after['self']['money'] - buyer_before['self']['money'],
                     carrier_money_delta=world.observe(CARRIER)['self']['money'] - carrier_before['self']['money'])

    remote = world.observe(WITNESS)['local_v61']
    _submit(world, WITNESS, 'travel', place='valley')
    world.advance(LEG_SECONDS)
    returned = world.observe(WITNESS)['local_v61']
    notice = next((evidence(event, 'result', 'audience') for event in returned['messages']
                   if event['kind'] == NOTICE and any(row['id'] == charter for row in event['result']['records'])),
                  None)
    allocated = world.observe(STEWARD)['local_v61']['supply']['allocated_grams']
    world.validate()
    return dict(charter=charter, charter_sequence=charter_sequence, permit=permit,
                collateral_allocated_grams=allocated, outbound=outbound, gather=gather,
                harvest=harvest, return_trip=return_trip, timeline=timeline, trade=trade,
                remote_charters=[row['id'] for row in remote['charters']],
                returned_charters=[row['id'] for row in returned['charters']], notice=notice)


def compare(seed=61, world_type=SocialWorld):
    """Fork one serialized world into open, chartered and permitted branches."""
    world = _fixture(seed, world_type)
    saved = world.dump()
    branches = {condition: _branch(world_type(json.loads(saved), world.native), condition)
                for condition in ('open', 'restricted', 'permitted')}
    return dict(provenance='controlled_world_commands', seed=seed, world=world_type.__module__,
                initial_snapshot_sha256=hashlib.sha256(saved.encode('utf-8')).hexdigest(),
                branches=branches)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=61)
    parser.add_argument('--expansion', action='store_true')
    args = parser.parse_args()
    world_type = SocialWorld
    if args.expansion:
        from prototype.shared_world.cultivation_runtime_v64_expansion import SocialWorld as ExpansionWorld
        world_type = ExpansionWorld
    print(json.dumps(compare(args.seed, world_type), ensure_ascii=True, indent=2))


if __name__ == '__main__':
    main()
