"""Controlled multi-day comparison over native transport and sale commands."""
from copy import deepcopy
import json

from .cultivation_runtime_v64_expansion import SocialWorld
from .social_v54 import DAY
from .tools.regional_supply_diagnostic import BUYER, CARRIER, SOURCE, STEWARD, _fixture


ITEM = 'res.rice'


def regional_lots(view):
    """Distinguish local harvests from unrelated opening supplies."""
    produced = {e['lot'] for e in view['society']['events']
                if e['kind'] == 'SocietyProduced' and e['actor'] == view['actor'] and e['item'] == ITEM}
    return [lot for lot in view['inventory'] if lot['id'] in produced and lot['quantity'] > 0]


def advance_market_day(world, *, asking_price=1, ceiling=1, quantity=4):
    """Execute fixed comparison policies for one day; return actual receipts."""
    now, cursor = world.state['now'], world.state['sequence']
    source = world.state['social_v55']['sources'][SOURCE]
    before = deepcopy(source)
    decisions = []

    def send(actor, verb, **terms):
        receipt = world.command(f'regional-market.{now}.{len(decisions)}', actor, verb, **terms)
        decisions.append(dict(actor=actor, verb=verb, terms=terms, receipt=receipt))
        return receipt

    carrier = world.observe(CARRIER)
    offers = [o for o in carrier['offers'] if o['maker'] == CARRIER and o['status'] == 'open'
              and o['item'] == ITEM]
    sold = 0
    if not offers:
        rice = next((lot for lot in regional_lots(carrier) if lot['quantity'] >= quantity), None)
        can_travel = True
        if not rice:
            route = next((r for r in carrier['local_v61']['route_access'] if r['destination'] == 'fields'), None)
            if route and not route['allowed']:
                can_travel = send(CARRIER, 'local_pass', charter=route['charter'])['accepted']
            if can_travel and send(CARRIER, 'travel', place='fields')['accepted']:
                world.advance(300)
                if send(CARRIER, 'gather', source=SOURCE, quantity=quantity)['accepted']:
                    world.advance(300)
                    rice = next(lot for lot in regional_lots(world.observe(CARRIER))
                                if lot['quantity'] >= quantity)
                if send(CARRIER, 'travel', place='valley')['accepted']:
                    world.advance(300)
        if rice and world.observe(CARRIER)['society']['location'] == 'valley':
            listing = send(CARRIER, 'sell', lot=rice['id'], quantity=quantity, price=asking_price)
            if listing['accepted']:
                offers = [dict(id=listing['reference'], price=asking_price, quantity=quantity)]
    if offers:
        offer = offers[0]
        buyer_view = world.observe(BUYER)
        if offer['price'] <= min(ceiling, buyer_view['self']['money']):
            if send(BUYER, 'accept', offer=offer['id'])['accepted']:
                sold = offer['quantity']
    world.advance(now+DAY-world.state['now'])
    world.validate()
    return dict(start=now, sold=sold, source_before=before,
                source_after=deepcopy(world.state['social_v55']['sources'][SOURCE]),
                decisions=decisions, events=deepcopy(world.state['events'][cursor:]))


def compare(seed=61):
    initial = _fixture(seed, SocialWorld)
    snapshot = initial.dump()
    branches = {}
    for arm in ('open', 'chartered'):
        world = SocialWorld(json.loads(snapshot), initial.native)
        if arm == 'chartered':
            receipt = world.command('regional-market.charter', STEWARD, 'local_charter',
                                    destination='fields', seconds=7*DAY)
            if not receipt['accepted']:
                raise ValueError(receipt['reason'])
        cash = {a: world.observe(a)['self']['money'] for a in (BUYER, CARRIER)}
        days = [advance_market_day(world) for _ in range(8)]
        carrier, buyer, guild = (world.observe(a) for a in (CARRIER, BUYER, STEWARD))
        branches[arm] = dict(days=days, allocated_grams=guild['local_v61']['supply']['allocated_grams'],
            carrier_rice=sum(r['quantity'] for r in regional_lots(carrier)),
            buyer_rice=sum(r['quantity'] for r in buyer['inventory'] if r['item'] == ITEM),
            carrier_money_delta=carrier['self']['money']-cash[CARRIER],
            buyer_money_delta=buyer['self']['money']-cash[BUYER])
    return dict(seed=seed, mode='controlled_native_market', branches=branches)


if __name__ == '__main__':
    print(json.dumps(compare(), ensure_ascii=True, indent=2))
