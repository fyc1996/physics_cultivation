"""Buyer intent and seller consent over the existing atomic lot settlement."""

from .g1_execution import integer, need


BUY_EVENTS = {'OpenBuyRequest', 'OpenBuyResponse'}


class BuyRequests:
    def _settle_trade(self, settlement_key, seller, buyer, lot, quantity, price):
        key = super()._apply(seller, 'sell', dict(lot=lot, quantity=quantity, price=price))
        self.state['offers'][key]['direct_proposal'] = settlement_key
        super()._apply(buyer, 'accept', dict(offer=key))
        return key

    def _apply(self, actor, verb, terms):
        if verb not in ('buy_request', 'buy_respond'):
            return super()._apply(actor, verb, terms)
        people, now = self.state['actors'], self.state['now']
        need(actor in people and people[actor]['alive'], 'actor_unavailable')
        requests = self.state.setdefault('open_buy_requests', {})
        if verb == 'buy_request':
            to, item = terms.get('to'), terms.get('item')
            need(set(terms) == {'to', 'item', 'quantity', 'price', 'ttl'} and isinstance(to, str)
                 and to != actor and to in people and people[to]['alive'] and item in self.rules.items
                 and integer(terms.get('quantity'), 1, 1000000) and integer(terms.get('price'), 0, 10000)
                 and integer(terms.get('ttl'), 1, 7 * 86400), 'buy_terms')
            need(not any(row['status'] == 'open' and row['expires'] > now and row['buyer'] == actor
                         and all(row[key] == terms[key] for key in ('to', 'item', 'quantity', 'price'))
                         for row in requests.values()), 'duplicate_open_buy_request')
            key = f'open-buy.{len(requests) + 1}'
            requests[key] = dict(id=key, buyer=actor, to=to, item=item, quantity=terms['quantity'],
                                 price=terms['price'], expires=now + terms['ttl'], status='open',
                                 settlement=None, proposal=None)
            self._event('OpenBuyRequest', actor, to, request=key)
            return key
        key, decision = terms.get('request'), terms.get('decision')
        need(isinstance(key, str) and decision in ('accept', 'decline', 'counter'), 'buy_reply_terms')
        row = requests.get(key)
        need(row is not None and row['to'] == actor and row['status'] == 'open' and row['expires'] > now,
             'buy_request_unavailable')
        buyer = row['buyer']
        need(people[buyer]['alive'], 'counterparty_unavailable')
        required = {'request', 'decision'}
        if decision == 'decline':
            need(set(terms) == required, 'buy_reply_terms')
            row['status'] = 'declined'
        else:
            required.add('lot')
            allowed = required | ({'quantity', 'price'} if decision == 'counter' else set())
            need(required <= set(terms) <= allowed and isinstance(terms['lot'], str), 'buy_reply_terms')
            price, quantity = terms.get('price', row['price']), terms.get('quantity', row['quantity'])
            need(integer(price, 0, 10000) and integer(quantity, 1, 1000000), 'buy_reply_terms')
            lot = self.state['lots'].get(terms['lot'])
            need(lot and lot['owner'] == actor and lot['item'] == row['item'] and lot['quantity'] >= quantity,
                 'buy_lot_unavailable')
            if decision == 'counter':
                need((quantity, price) != (row['quantity'], row['price']), 'counter_terms')
                offer = self._propose(actor, buyer, actor, lot['id'], quantity, price, row['expires'])
                row.update(status='countered', proposal=offer)
            else:
                settlement = self._settle_trade(key, actor, buyer, lot['id'], quantity, price)
                row.update(status='accepted', settlement=settlement)
        self._event('OpenBuyResponse', actor, buyer, request=key, decision=decision, proposal=row['proposal'])
        return row['proposal'] or key

    def buy_view(self, actor, now):
        return [dict(row, status='expired' if row['status'] == 'open' and row['expires'] <= now else row['status'])
                for row in self.state.get('open_buy_requests', {}).values() if actor in (row['buyer'], row['to'])]

    def validate_buy_requests(self):
        requests, people, offers = (self.state.get('open_buy_requests', {}), self.state['actors'], self.state['offers'])
        if not isinstance(requests, dict):
            raise ValueError('invalid buy request store')
        for index in range(1, len(requests) + 1):
            key = f'open-buy.{index}'
            row = requests.get(key)
            if (row is None or row['id'] != key or row['buyer'] == row['to'] or row['buyer'] not in people
                    or row['to'] not in people or row['item'] not in self.rules.items
                    or not integer(row['quantity'], 1, 1000000) or not integer(row['price'], 0, 10000)
                    or not integer(row['expires']) or row['status'] not in {'open', 'declined', 'countered', 'accepted'}):
                raise ValueError('invalid buy request')
            settlement = offers.get(row['settlement'])
            if row['status'] == 'accepted':
                if (not settlement or settlement['direct_proposal'] != key or settlement['status'] != 'done'
                        or (settlement['maker'], settlement['taker']) != (row['to'], row['buyer'])
                        or any(settlement[field] != row[field] for field in ('item', 'quantity', 'price'))):
                    raise ValueError('invalid buy settlement')
            elif row['settlement'] is not None:
                raise ValueError('unaccepted buy has a settlement')
            proposal = self.state['open_proposals'].get(row['proposal'])
            if row['status'] == 'countered':
                if (not proposal or (proposal['author'], proposal['seller'], proposal['to']) !=
                        (row['to'], row['to'], row['buyer']) or proposal['item'] != row['item']
                        or proposal['expires'] != row['expires'] or (proposal['quantity'], proposal['price']) ==
                        (row['quantity'], row['price'])):
                    raise ValueError('invalid buy counterproposal')
            elif row['proposal'] is not None:
                raise ValueError('unrevised buy has a proposal')
