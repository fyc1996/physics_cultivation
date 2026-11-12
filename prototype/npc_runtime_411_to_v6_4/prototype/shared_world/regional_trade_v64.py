"""Local price discovery and native settlement of tracked field batches."""
from copy import deepcopy

from .g1_execution import need
from .social_v54 import _hash
from .regional_market_v64 import ITEM, regional_lots
from .tools.regional_supply_diagnostic import SOURCE


class RegionalTradeWorldMixin:
    def _regional_batches(self):
        events = self.state['events']
        tail = events[-1] if events else None
        state, previous, lots = getattr(self, '_regional_batch_cache', (None, 0, {}))
        if state is not self.state or previous is not tail:
            lots = {e['lot'] for e in events if e['kind'] == 'SocietyProduced'
                    and e['item'] == ITEM and e['lot'] in self.state['lots']}
            self._regional_batch_cache = (self.state, tail, lots)
        return lots

    def _at_market(self, actor):
        society = self.state['social_v55']
        job = society['jobs'].get(actor, {})
        return society['locations'].get(actor) == 'valley' and job.get('verb') != 'travel'

    def _apply(self, actor, verb, terms):
        if verb == 'sell':
            lot = terms.get('lot')
            if isinstance(lot, str) and lot in self._regional_batches():
                need(self._at_market(actor), 'regional_market_not_present')
                need(not any(o['lot'] == lot and o['status'] == 'open' for o in self.state['offers'].values()),
                     'regional_batch_already_listed')
        elif verb == 'accept':
            reference = terms.get('offer')
            offer = self.state['offers'].get(reference) if isinstance(reference, str) else None
            if offer and offer['lot'] in self._regional_batches():
                need(self._at_market(actor) and self._at_market(offer['maker']), 'regional_market_not_present')
        return super()._apply(actor, verb, terms)

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            local = self._at_market(actor)
            lots = self._regional_batches()
            view['regional_trade_v64'] = dict(
                market=local, harvests=regional_lots(view),
                offers=[o['id'] for o in view['offers'] if o['lot'] in lots and o['status'] == 'open'
                        and (o['maker'] == actor or local and self._at_market(o['maker']))])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view


def options(view):
    layer = view.get('regional_trade_v64')
    if not layer or not view['self']['alive'] or view.get('active_work') or view['life_v60']['busy']:
        return []
    actor = view['actor']
    here = view['society']['location']
    own_stock = sum(r['quantity'] for r in view['inventory'] if r['item'] == ITEM)
    harvests = layer['harvests']
    orders = [row for row in view['offers'] if row['id'] in layer['offers']]
    rows = []

    def add(verb, role, target, refs=(), **terms):
        action = dict(verb=verb, terms=terms)
        rows.append(dict(key=_hash(action), action=action, target=target, market_role=role, route=verb,
                         domain='trade', objective='resources.materials' if role == 'buy' else 'resources.money',
                         evidence_refs=list(refs)))

    if here == 'fields':
        field = next((s for s in view['society']['sources'] if s['id'] == SOURCE), None)
        if field and field['stock'] and not harvests:
            add('gather', 'harvest', SOURCE, [SOURCE], source=SOURCE, quantity=min(4, field['stock']))
        add('travel', 'return', 'valley', place='valley')
    if layer['market']:
        posted = {o['lot'] for o in orders if o['maker'] == actor}
        for harvest in harvests:
            if harvest['id'] not in posted:
                for price in (1, 3, 6):
                    add('sell', 'sell', 'valley', [harvest['id']], lot=harvest['id'],
                        quantity=min(4, harvest['quantity']), price=price)
        for order in orders:
            if (order['maker'] != actor and order['price'] <= view['self']['money']
                    and own_stock < 4):
                add('accept', 'buy', order['maker'], [order['id']], offer=order['id'])
        if not harvests and own_stock == 0:
            route = next((r for r in view['local_v61']['route_access'] if r['destination'] == 'fields'), None)
            if route is not None and not route['allowed']:
                add('local_pass', 'permit', 'fields', [route['charter']], charter=route['charter'])
            else:
                add('travel', 'outbound', 'fields', place='fields')
    return rows
