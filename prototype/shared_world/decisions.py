"""Policy candidates consume personal K, never the native world."""
import copy

RECIPE = (1000, 100, 1)
RESOURCE_IDS = ('res.charcoal', 'res.binder', 'res.clean_water', 'res.ink')


def candidates(view, preferences):
    me = view['self']
    actor, bag, cash = me['id'], me['inventory'], me['money']
    options = []

    def add(strategy, goal, steps, scores, terms=None):
        # Scores explain the rule comparator only; the model is not asked to copy it.
        options.append({'id': len(options), 'strategy': strategy, 'goal': goal,
                        'steps': steps, 'scores': scores, 'terms': terms,
                        'budget': {'cash': min(cash, 12), 'seconds': 172800}})

    def step(verb, **kw):
        return {'verb': verb, **kw}

    if not me['alive']:
        return []
    if me['busy']:
        add('continue_plan', 'preserve_current_work', [step('continue')], {'growth': 6, 'wealth': 6, 'learning': 6})
        add('interrupt_plan', 'release_time_and_accept_loss', [step('cancel')], {'autonomy': 4})
        return options
    mine = [o for o in view['offers'] if o['maker'] == actor and o['status'] == 'open']
    others = [copy.deepcopy(o) for o in view['offers'] if o['maker'] != actor and o['status'] == 'open'
              and o['expires'] > view['at'] and not o['declined_by_me']]
    # Stable, per-person rotation prevents a universal low-ID trading partner.
    others.sort(key=lambda o: ((o['id'] * 17 + actor * 31) % 997, o['id']))
    for o in others:
        o['known_experience'] = copy.deepcopy((view.get('experiences') or {}).get(str(o['maker'])))
    if me['progress'] < 10000 and view['seats']['occupied'] < view['seats']['capacity']:
        add('cultivate', 'advance_cultivation', [step('cultivate')], {'growth': 10})
    have = all(bag[i] >= RECIPE[i] for i in range(3))
    if have and me['knows_ink'] and not view['workstation_busy']:
        add('make_and_sell', 'earn_from_crafting',
            [step('process'), step('sell', item=3, quantity=200, price=6)], {'wealth': 12, 'learning': 1})
    if have and cash >= 3 and not any(o['kind'] == 'commission' for o in mine):
        add('commission', 'obtain_crafted_ink', [step('commission', price=3)], {'learning': 12, 'wealth': 2})
    if me['knows_ink'] and not any(o['kind'] == 'teach' for o in mine):
        add('offer_teaching', 'earn_by_teaching', [step('teach', price=2)], {'wealth': 7, 'learning': 7})
    if me['knows_ink'] and not have:
        missing = [step('gather', item=i, quantity=RECIPE[i] - bag[i])
                   for i in range(3) if bag[i] < RECIPE[i]]
        if all(view['stock'][s['item']] >= s['quantity'] for s in missing):
            add('gather_and_make', 'prepare_crafting_inputs',
                missing + [step('process'), step('sell', item=3, quantity=200, price=6)],
                {'wealth': 9, 'learning': 1})
    for i, amount in enumerate(RECIPE):
        if bag[i] >= amount and not any(o['kind'] == 'sell' and o['item'] == i for o in mine):
            add('sell_material', 'earn_from_owned_material',
                [step('sell', item=i, quantity=amount, price=(2, 2, 1)[i])], {'wealth': 5})
    if bag[3] >= 200 and not any(o['kind'] == 'sell' and o['item'] == 3 for o in mine):
        add('sell_ink', 'earn_from_owned_ink', [step('sell', item=3, quantity=200, price=5)], {'wealth': 9})
    offered = {'buy': 0, 'commission': 0, 'teach': 0, 'decline': 0}
    for o in others:
        if o['kind'] == 'sell' and o['price'] <= min(cash, 12):
            # Ink is a finite preparation target; this does not invent a consumptive use.
            wanted = (o['item'] < 3 and bag[o['item']] < RECIPE[o['item']]) or (o['item'] == 3 and bag[3] < 200)
            if wanted and offered['buy'] < 3:
                add('buy_material' if o['item'] < 3 else 'buy_ink', 'obtain_known_offer',
                    [step('accept', target=o['id'])], {'wealth': 7 if o['item'] < 3 else 1, 'learning': 5}, o)
                offered['buy'] += 1
        if o['kind'] == 'commission' and me['knows_ink'] and not view['workstation_busy'] and offered['commission'] < 2:
            add('accept_commission', 'earn_by_cooperation', [step('accept', target=o['id'])], {'wealth': 15}, o)
            offered['commission'] += 1
        if o['kind'] == 'teach' and not me['knows_ink'] and o['price'] <= min(cash, 12) and offered['teach'] < 2:
            add('seek_teaching', 'learn_ink_recipe', [step('accept', target=o['id'])], {'learning': 15, 'wealth': 1}, o)
            offered['teach'] += 1
        if o['kind'] in ('commission', 'teach') and offered['decline'] < 1:
            add('decline', 'avoid_unwanted_commitment', [step('decline', target=o['id'])], {'autonomy': 3}, o)
            offered['decline'] += 1
    add('wait', 'review_later', [step('wait', quantity=3 * 3600)], {'patience': 1})
    return options


class RuleBackend:
    name = 'rule'

    def choose(self, view, options, preferences, goal):
        def score(c):
            return sum(preferences.get(k, 0) * v for k, v in c['scores'].items())
        picked = max(options, key=lambda c: (score(c), -c['id']))
        return {'choice': picked['id'], 'source': 'RULE_BASELINE', 'elapsed_ms': 0,
                'error': None, 'request': None, 'response': None}
