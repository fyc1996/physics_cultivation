"""Versioned material commissions using the world's atomic lot sale."""
from copy import deepcopy

from .g1_execution import integer, need
from .social_v54 import _hash
from .world_v61 import SocialWorld as Previous


VERBS = frozenset(('commission_offer', 'commission_reply', 'commission_deliver',
                   'commission_claim', 'commission_remedy'))
EVENT = 'MaterialCommissionChanged'
MAX_SECONDS = 7 * 86400


class SocialWorld(Previous):
    def _busy(self, actor):
        # The accepted order is the buyer's standing consent for this batch.
        # Availability still applies to the seller who actually submits it.
        return actor != getattr(self, '_commission_payment_actor', None) and super()._busy(actor)

    def _commissions(self):
        return {e['order']['id']: e['order'] for e in self.state['events'] if e['kind'] == EVENT}

    def _apply(self, actor, verb, terms):
        if verb not in VERBS:
            return super()._apply(actor, verb, terms)
        people, now = self.state['actors'], self.state['now']
        need(actor in people and people[actor]['alive'], 'actor_unavailable')
        orders = self._commissions()
        if verb == 'commission_offer':
            peer = terms.get('to')
            need(set(terms) == {'to', 'item', 'quantity', 'unit_price', 'seconds'}, 'commission_terms')
            self._counterparty(actor, peer)
            need(isinstance(terms['item'], str) and terms['item'] in self.rules.items
                 and integer(terms['quantity'], 1, 1000) and integer(terms['unit_price'], 1, 100)
                 and integer(terms['seconds'], 1, MAX_SECONDS)
                 and terms['quantity'] * terms['unit_price'] <= 10000, 'commission_terms')
            need(not any((o['buyer'], o['seller'], o['item']) == (actor, peer, terms['item'])
                         and (o['status'] == 'disputed' or
                              o['status'] in ('open', 'accepted') and o['due'] > now)
                         for o in orders.values()), 'commission_already_open')
            order = dict(id=f'commission.{self.state["sequence"]+1}', buyer=actor, seller=peer,
                         author=actor, item=terms['item'], quantity=terms['quantity'],
                         unit_price=terms['unit_price'], due=now+terms['seconds'],
                         version=1, delivered=0, paid=0, status='open', batches=[], remedy=None)
        else:
            key = terms.get('order')
            need(isinstance(key, str) and key in orders, 'commission_unavailable')
            order = deepcopy(orders[key])
            need(actor in (order['buyer'], order['seller'])
                 and integer(terms.get('version'), order['version'], order['version']), 'commission_unavailable')
            peer = order['buyer'] if actor == order['seller'] else order['seller']
            if verb == 'commission_reply':
                decision = terms.get('decision')
                need(order['status'] == 'open' and now < order['due'] and actor != order['author']
                     and decision in ('accept', 'decline', 'counter'), 'commission_offer_unavailable')
                if decision == 'counter':
                    need(set(terms) == {'order', 'version', 'decision', 'unit_price'}
                         and integer(terms['unit_price'], 1, 100)
                         and terms['unit_price'] != order['unit_price']
                         and terms['unit_price'] * order['quantity'] <= 10000, 'commission_terms')
                    order.update(author=actor, unit_price=terms['unit_price'], version=order['version']+1)
                else:
                    need(set(terms) == {'order', 'version', 'decision'}, 'commission_terms')
                    order['status'] = 'accepted' if decision == 'accept' else 'declined'
            elif verb == 'commission_deliver':
                need(set(terms) == {'order', 'version', 'lot', 'quantity'}
                     and actor == order['seller'] and order['status'] == 'accepted'
                     and now < order['due'], 'commission_delivery_unavailable')
                quantity, lot_id = terms['quantity'], terms['lot']
                lot = self.state['lots'].get(lot_id) if isinstance(lot_id, str) else None
                need(lot is not None and lot['owner'] == actor and lot['item'] == order['item']
                     and integer(quantity, 1, min(lot['quantity'], order['quantity']-order['delivered'])),
                     'commission_stock_changed')
                price = quantity*order['unit_price']
                reserved = sum(job['price'] for job in self.state['continuation']['jobs'].values()
                               if job['actor'] == peer)
                need(people[peer]['money'] >= price, 'insufficient_money')
                need(people[peer]['money'] - price >= reserved, 'reading_funds_reserved')
                self._commission_payment_actor = peer
                try:
                    sale = self._settle_trade(key, actor, peer, lot_id, quantity, price)
                finally:
                    self._commission_payment_actor = None
                order['batches'].append(dict(sale=sale, quantity=quantity, price=price))
                order['delivered'] += quantity
                order['paid'] += price
                order['version'] += 1
                if order['delivered'] == order['quantity']:
                    order['status'] = 'completed'
            elif verb == 'commission_claim':
                need(set(terms) == {'order', 'version'} and actor == order['buyer']
                     and order['status'] == 'accepted' and now >= order['due'], 'commission_claim_unavailable')
                order.update(status='disputed', version=order['version']+1)
            else:
                self._remedy(actor, terms, order, now)
        self._event(EVENT, actor, peer, order=deepcopy(order), operation=verb, audience=sorted((actor, peer)))
        return order['id']

    def _remedy(self, actor, terms, order, now):
        choice, pending = terms.get('decision'), order['remedy']
        need(order['status'] == 'disputed', 'commission_remedy_unavailable')
        if choice in ('close', 'extend'):
            fields = {'order', 'version', 'decision'}
            if choice == 'extend':
                fields.add('seconds')
            need(set(terms) == fields and pending is None, 'commission_remedy_terms')
            seconds = terms.get('seconds', 0)
            need(choice == 'close' or integer(seconds, 1, MAX_SECONDS), 'commission_remedy_terms')
            order['remedy'] = dict(author=actor, decision=choice, seconds=seconds)
        else:
            need(set(terms) == {'order', 'version', 'decision'} and pending is not None
                 and actor != pending['author'] and choice in ('accept', 'decline'), 'commission_remedy_terms')
            if choice == 'accept':
                if pending['decision'] == 'extend':
                    order.update(status='accepted', due=now+pending['seconds'])
                else:
                    order['status'] = 'settled'
            order['remedy'] = None
        order['version'] += 1

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            rows = [row for row in self._commissions().values() if actor in (row['buyer'], row['seller'])]
            view['commissions'] = deepcopy(rows)
            private_events = [e for e in self.state['events'] if e['kind'] == EVENT and actor in e['audience']]
            view['events'] = sorted([e for e in view['events'] if e['kind'] != EVENT]
                                    + deepcopy(private_events[-12:]), key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        for e in self.state['events']:
            if e['kind'] == EVENT:
                order = e['order']
                if (e['audience'] != sorted((order['buyer'], order['seller']))
                        or sorted((e['actor'], e['other'])) != e['audience']):
                    raise ValueError('commission audience')
        sales = set()
        for row in self._commissions().values():
            batches = row['batches']
            if (sum(b['quantity'] for b in batches) != row['delivered']
                    or sum(b['price'] for b in batches) != row['paid']
                    or not 0 <= row['delivered'] <= row['quantity']):
                raise ValueError('commission totals')
            for batch in batches:
                key = batch['sale']
                sale = self.state['offers'].get(key)
                if (key in sales or not sale or sale['status'] != 'done'
                        or sale.get('direct_proposal') != row['id']
                        or (sale['maker'], sale['taker'], sale['item'], sale['quantity'], sale['price']) !=
                        (row['seller'], row['buyer'], row['item'], batch['quantity'], batch['price'])):
                    raise ValueError('commission settlement')
                sales.add(key)

def options(view):
    """Generate proposals and replies using the actor's delivered information."""
    actor, at = view['actor'], view['at']
    inventory = view['inventory']
    anticipated = set()
    for order in view.get('commissions', ()):
        is_buyer = actor == order['buyer']
        peer = order['seller'] if is_buyer else order['buyer']
        terms = dict(order=order['id'], version=order['version'])
        event_ref = [order['id']]
        if order['status'] == 'open' and order['due'] > at:
            anticipated.add((peer, order['item']))
            if order['author'] != actor:
                for decision in ('accept', 'decline'):
                    yield _row('commission_reply', dict(terms, decision=decision), peer, event_ref,
                               'resources.materials' if is_buyer else 'resources.money')
                price = order['unit_price']
                counter = max(1, price-1) if is_buyer else min(100, price+1)
                if counter != price:
                    yield _row('commission_reply', dict(terms, decision='counter', unit_price=counter),
                               peer, event_ref, 'resources.materials' if is_buyer else 'resources.money')
        elif order['status'] == 'accepted':
            if order['due'] <= at and is_buyer:
                yield _row('commission_claim', terms, peer, event_ref, 'agreement.resolve')
            elif order['due'] > at:
                anticipated.add((peer, order['item']))
                if not is_buyer:
                    for lot in inventory:
                        quantity = min(lot['quantity'], order['quantity']-order['delivered'])
                        if quantity and lot['item'] == order['item']:
                            for batch in sorted({quantity, max(1, quantity//2)}):
                                yield _row('commission_deliver', dict(terms, lot=lot['id'], quantity=batch),
                                           peer, event_ref, 'resources.money')
        elif order['status'] == 'disputed':
            anticipated.add((peer, order['item']))
            remedy = order['remedy']
            if remedy is None:
                for decision, fields in (('close', {}), ('extend', {'seconds': 1800})):
                    yield _row('commission_remedy', dict(terms, decision=decision, **fields),
                               peer, event_ref, 'agreement.resolve')
            elif remedy['author'] != actor:
                for decision in ('accept', 'decline'):
                    yield _row('commission_remedy', dict(terms, decision=decision),
                               peer, event_ref, 'agreement.resolve')
    if view['self']['money'] < 2:
        return
    items = {lot['item'] for lot in inventory if lot['quantity'] > 0}
    latest = {}
    for fact in view.get('interactions', {}).get('evidence', ()):
        if (fact.get('topic') == 'inventory' and fact.get('to') == actor
                and isinstance(fact.get('value'), list) and at-1800 <= fact['at'] <= at
                and fact.get('source') == 'verified_personal_snapshot'):
            latest[fact['subject']] = fact
    for peer, fact in latest.items():
        for lot in fact['value']:
            item = lot['item']
            if item in items or (peer, item) in anticipated or lot['quantity'] < 1:
                continue
            anticipated.add((peer, item))
            quantity = min(2, lot['quantity'])
            yield _row('commission_offer', dict(to=peer, item=item, quantity=quantity, unit_price=1,
                                                seconds=1800), peer, [fact['id']], 'resources.materials')


def _row(verb, terms, peer, refs, objective):
    action = dict(verb=verb, terms=terms)
    return dict(key=_hash(action), action=action, target=peer, route=verb, domain='agreement',
                objective=objective, evidence_refs=refs)


def assessment(view, mind, row):
    if row['action']['verb'] not in VERBS:
        return None
    from prototype.npc_policy.deliberation_v62 import _plan
    blocked = None
    action = row['action']
    if action['verb'] == 'commission_deliver':
        terms = action['terms']
        if view.get('active_work'):
            blocked = 'seller_busy'
        for episode in reversed(mind.state.get('episodes', ())):
            failure = episode.get('action', {})
            if (failure.get('verb') == 'commission_deliver'
                    and failure['terms'].get('order') == terms['order']
                    and failure['terms'].get('version') == terms['version']
                    and 0 <= view['at']-episode['at'] < 900
                    and episode.get('accepted') is False
                    and episode.get('reason') in ('actor_busy', 'insufficient_money', 'reading_funds_reserved')):
                blocked = 'commission_delivery_retry_pending'
                break
    return _plan(row, 'commission', start=view['at'], first_at=view['at'],
                 blocked=blocked, uncertain='counterparty_or_payment_pending', evidence=row['evidence_refs'])
