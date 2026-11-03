"""K-only supply course; all produces/trades/attempts executed in one World."""
from pathlib import Path
import random
import sys

from prototype.shared_world.g1_supply import World
from prototype.shared_world.g1_execution import MEDIUM, FOCUS, GUARD
from . import validate_preparation as runner


def labelled(view, item, *, freshness_percent=0):
    now = view['at']
    shelf = view['supply']['label_shelf_days'][item]
    return [x for x in view['inventory'] if x['item'] == item and x['quantity'] > 0 and
            (shelf is None or (x['label_made_at'] is not None and
             now-x['label_made_at'] <= shelf*86400*(100-freshness_percent)//100))]


def quantity(view, item, **kw):
    return sum(x['quantity'] for x in labelled(view, item, **kw))


def sell_own(view, item, price, minimum_born=None):
    open_lots = {o['lot'] for o in view['offers'] if o['maker'] == view['actor'] and o['status'] == 'open'}
    for lot in labelled(view, item):
        if lot['id'] not in open_lots and (minimum_born is None or lot['label_made_at'] > minimum_born):
            return 'sell', dict(lot=lot['id'], quantity=lot['quantity'], price=price*lot['quantity'])
    return None


def choose(view, pref, plan, day):
    now, me, supply = view['at'], view['self'], view['supply']
    role = supply['role']
    plan['goal'] = {'grower': 'care_harvest_and_sell_real_herbs', 'maker': 'produce_and_sell_qualified_G1_medium',
                    'consumer': 'prepare_G1_and_respond_to_actual_feedback'}[role]
    later = now+day
    if not me['alive']:
        return None, now+1000*day, 'dead'
    job = supply['ongoing'] or view['preparation']['ongoing']
    if job:
        return None, job['due'], 'doing_'+job['verb']
    if view['preparation']['recovery_active']:
        return None, now+7*day, 'recovering'
    if view['attempt']:
        return None, view['attempt']['due'] or later, view['attempt']['phase']
    if view['backlash_present']:
        return ('recover', {}), now+1, 'recover_before_retry'
    if role == 'grower':
        post = sell_own(view, 'res.dew_herb', 1)
        if post:
            # 100g at price1 is a prototype quote, not100 currency.
            post[1]['price'] = 1
            return post, now+1, 'offer_actual_harvest'
        live = [p for p in supply['plants'] if p['alive']]
        seed_plant = max((p['id'] for p in supply['plants']), default=None)
        if quantity(view, 'res.dew_herb', freshness_percent=40) < 100:
            ready = [p for p in live if p['herb_ready'] and p['id'] != seed_plant]
            if ready:
                return ('harvest', dict(plant=ready[0]['id'], product='herb')), now+1, 'harvest_real_mature_plant'
        if any(p['id'] == seed_plant and p['seed_ready'] for p in live):
            return ('harvest', dict(plant=seed_plant, product='seed')), now+1, 'collect_real_seed_generation'
        if live:
            return ('tend', dict(days=1 if any(p['herb_ready'] for p in live) else 30)), now+1, 'allocate_actual_care'
        if not plan.get('sown') and quantity(view, 'res.herb_seed') and quantity(view, 'res.compost') >= 20:
            plan['sown'] = True
            return ('sow', {}), now+1, 'replant_from_owned_seed'
        return None, now+30*day, 'no_live_crop_or_sowing_inputs'
    if role == 'maker':
        post = sell_own(view, MEDIUM, 2, minimum_born=plan['t0'])
        if post:
            return post, now+1, 'offer_real_new_product'
        if me['mana'] < 9:
            return ('breathe', dict(seconds=100*3600)), now+1, 'restore_process_mana'
        if supply['furnace_busy']:
            return None, later, 'known_furnace_busy'
        herbs = quantity(view, 'res.dew_herb', freshness_percent=50)
        if herbs >= 50:
            if quantity(view, 'res.binder') < 50:
                if quantity(view, 'res.clean_water') < 1:
                    return ('draw_water', dict(quantity=20)), now+1, 'obtain_actual_industrial_water'
                if quantity(view, 'res.rice') >= 100 and quantity(view, 'res.charcoal') >= 34:
                    return ('make', dict(recipe='proc.binder', heat='stove')), now+1, 'make_real_binder'
            elif quantity(view, 'res.charcoal') >= 667 and quantity(view, 'res.ash') >= 10:
                return ('make', dict(recipe='proc.medium1', heat='controlled')), now+1, 'make_actual_G1_medium'
        offers = [o for o in view['offers'] if o['status'] == 'open' and o['maker'] != me['id'] and
                  o['item'] == 'res.dew_herb' and o['price'] <= me['money'] and
                  now-o['label_made_at'] < 7*day]
        if offers:
            return ('accept', dict(offer=min(offers, key=lambda o: o['price'])['id'])), now+1, 'buy_harvest_from_real_person'
        return None, later, 'no_known_fresh_herb_offer'
    if me['stage'] == 'realm.foundation.early':
        return None, now+1000*day, 'stable_foundation'
    if me['progress'] < 10000:
        return ('cultivate', dict(seconds=360*day)), now+1, 'reaccumulate_after_loss'
    if me['mana'] < (me['mana_capacity']*4+4)//5:
        return ('breathe', dict(seconds=100*3600)), now+1, 'restore_attempt_mana'
    if quantity(view, MEDIUM) < 4:
        offers = [o for o in view['offers'] if o['status'] == 'open' and o['maker'] != me['id'] and
                  o['item'] == MEDIUM and o['quantity'] > 0 and o['price'] <= me['money'] and
                  o['label_made_at'] is not None and now-o['label_made_at'] < 180*day]
        if offers:
            target = min(offers, key=lambda o: (o['price'], -o['label_made_at']))
            return ('accept', dict(offer=target['id'])), now+1, 'purchase_labelled_new_medium'
        return None, later, 'no_known_qualified_supply'
    if view['rooms']['occupied'] >= view['rooms']['capacity']:
        return None, later, 'wait_for_shared_room'
    desired = FOCUS if pref['preparation'] >= 66 else GUARD if pref['preparation'] >= 33 else None
    aid = labelled(view, desired) if desired else []
    return ('start', dict(assistance=aid[0]['id']) if aid else {}), now+1, 'attempt_with_owned_actual_medium'


def make_world(count):
    seed = 51000+count
    rng = random.Random(seed+100)
    ids = [f'actor.{i}' for i in range(count)]
    rng.shuffle(ids)
    w = World.fixture(count, seed, max(2, min(210, count//2)), f'supplied-world-{count}-{seed}',
                      plants=min(32, count//2), grower=ids[0], maker=ids[1])
    prefs_rng = random.Random(seed+200)
    person_rng = random.Random(seed+300)
    prefs = {}
    for actor, p in w.state['actors'].items():
        prefs[actor] = dict(preparation=prefs_rng.randrange(101))
        p['control'] = person_rng.choice((40, 60, 80))
    w.validate()
    return w, prefs


def configured_choose(view, pref, plan, day):
    plan.setdefault('t0', view['at'] if plan['status'] == 'unstarted' else view['at'])
    return choose(view, pref, plan, day)


def configure(target=None):
    target = runner if target is None else target
    target.World = World
    target.make_world = make_world
    target.choose = configured_choose
    target.WORLD_DAYS = 400
    target.CUT_DAY = 200
    target.CONTROLLER_SOURCE = 'RULE_SUPPLY_BASELINE'
    for path in ('g1_supply.py', 'supply_rules.py', 'tools/validate_supply.py'):
        full = 'prototype/shared_world/'+path
        if full not in target.FILES:
            target.FILES.append(full)


if __name__ == '__main__':
    configure()
    if '--profile' not in sys.argv:
        sys.argv.extend(['--profile', 'supply'])
    runner.ROOT = Path('prototype/npc_policy/runs/d3-g1-supply-v1')
    runner.main()
