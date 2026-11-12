"""Private, versioned proposals over the shared world's atomic settlement."""

from copy import deepcopy

from .g1_execution import integer, need
from .open_buy import BUY_EVENTS, BuyRequests
from .personal_projection import World


SOCIAL_VERBS = {'say', 'propose', 'respond'}
SOCIAL_EVENTS = {'OpenMessage', 'OpenProposal', 'OpenResponse'} | BUY_EVENTS


class OpenWorld(BuyRequests, World):
    @classmethod
    def fixture(cls, *args, **kwargs):
        world = World.fixture(*args, **kwargs)
        world.state['open_proposals'] = {}
        world.state['open_buy_requests'] = {}
        return cls(world.state, world.native)

    def _propose(self, actor, other, seller, lot, quantity, price, expires, parent=None):
        proposals = self.state['open_proposals']
        key = f'open-proposal.{len(proposals) + 1}'
        proposals[key] = dict(id=key, author=actor, to=other, seller=seller, lot=lot,
                              item=self.state['lots'][lot]['item'], quantity=quantity, price=price, expires=expires,
                              status='open', parent=parent, settlement=None)
        self._event('OpenProposal', actor, other, proposal=key)
        return key

    def _apply(self, actor, verb, terms):
        if verb not in SOCIAL_VERBS:
            return super()._apply(actor, verb, terms)
        actors = self.state['actors']
        need(actor in actors and actors[actor]['alive'], 'actor_unavailable')
        now = self.state['now']
        if verb in ('say', 'propose'):
            other = terms.get('to')
            need(isinstance(other, str) and other in actors and other != actor
                 and actors[other]['alive'], 'counterparty_unavailable')
            if verb == 'say':
                text = terms.get('text')
                need(set(terms) == {'to', 'text'} and isinstance(text, str)
                     and 0 < len(text.strip()) <= 480, 'message_terms')
                self._event('OpenMessage', actor, other, text=text.strip())
                return f'event.{self.state["sequence"]}'
            lot_key = terms.get('lot')
            need(set(terms) == {'to', 'lot', 'quantity', 'price', 'ttl'}
                 and isinstance(lot_key, str) and integer(terms.get('quantity'), 1, 1000000)
                 and integer(terms.get('price'), 0, 10000)
                 and integer(terms.get('ttl'), 1, 7 * 86400), 'proposal_terms')
            lot = self.state['lots'].get(lot_key)
            need(lot is not None and lot['owner'] == actor and lot['quantity'] >= terms['quantity'],
                 'seller_stock_changed')
            need(not any(row['status'] == 'open' and row['expires'] > now
                         and (row['author'], row['to'], row['lot'], row['quantity'], row['price']) ==
                         (actor, other, lot_key, terms['quantity'], terms['price'])
                         for row in self.state['open_proposals'].values()), 'duplicate_open_proposal')
            return self._propose(actor, other, actor, lot_key, terms['quantity'],
                                 terms['price'], now + terms['ttl'])

        key, decision = terms.get('proposal'), terms.get('decision')
        need(isinstance(key, str) and decision in ('accept', 'decline', 'counter'), 'response_terms')
        proposal = self.state['open_proposals'].get(key)
        need(proposal is not None and proposal['to'] == actor and proposal['status'] == 'open'
             and now < proposal['expires'], 'proposal_unavailable')
        other = proposal['author']
        need(actors[other]['alive'], 'counterparty_unavailable')
        if decision == 'counter':
            price = terms.get('price', proposal['price'])
            quantity = terms.get('quantity', proposal['quantity'])
            need(set(terms) <= {'proposal', 'decision', 'price', 'quantity'}
                 and integer(quantity, 1, 1000000) and integer(price, 0, 10000)
                 and (price, quantity) != (proposal['price'], proposal['quantity']), 'counter_terms')
            proposal['status'] = 'superseded'
            return self._propose(actor, other, proposal['seller'], proposal['lot'],
                                 quantity, price, proposal['expires'], parent=key)

        need(set(terms) == {'proposal', 'decision'}, 'response_terms')
        if decision == 'accept':
            seller = proposal['seller']
            buyer = other if seller == actor else actor
            settlement = self._settle_trade(key, seller, buyer, proposal['lot'], proposal['quantity'], proposal['price'])
            proposal.update(status='accepted', settlement=settlement)
        else:
            proposal['status'] = 'declined'
        self._event('OpenResponse', actor, other, proposal=key, decision=decision)
        return key

    def _payload(self, event, public_copies):
        if event['kind'] == 'SalePosted' and 'direct_proposal' in self.state['offers'][event['offer']]:
            return None, None
        return super()._payload(event, public_copies)

    def observe(self, actor):
        view = super().observe(actor)
        view['offers'] = [offer for offer in view['offers'] if 'direct_proposal' not in offer]
        events = [event for event in view['events'] if event['kind'] in SOCIAL_EVENTS]
        proposals = []
        for row in self.state['open_proposals'].values():
            if actor in (row['author'], row['to']):
                status = 'expired' if row['status'] == 'open' and row['expires'] <= view['at'] else row['status']
                proposals.append(dict(row, status=status))
        view['social'] = dict(contacts=sorted(person for person in self.state['actors'] if person != actor),
                              events=events, proposals=proposals, buy_requests=self.buy_view(actor, view['at']))
        self.state['actors'][actor]['K'] = deepcopy(view)
        return view

    def validate(self):
        super().validate()
        actors, offers = self.state['actors'], self.state['offers']
        proposals = self.state.get('open_proposals')
        if not isinstance(proposals, dict):
            raise ValueError('open proposal store missing')
        children = set()
        for index in range(1, len(proposals) + 1):
            key = f'open-proposal.{index}'
            row = proposals.get(key)
            if row is None or row['id'] != key or row['author'] not in actors or row['to'] not in actors \
                    or row['author'] == row['to'] or row['seller'] not in (row['author'], row['to']) \
                    or row['lot'] not in self.state['lots'] or not integer(row['expires']) \
                    or row['item'] != self.state['lots'][row['lot']]['item'] \
                    or not integer(row['quantity'], 1, 1000000) or not integer(row['price'], 0, 10000) \
                    or row['status'] not in ('open', 'superseded', 'accepted', 'declined'):
                raise ValueError('open proposal fields')
            if row['parent'] is not None:
                parent = proposals.get(row['parent'])
                if not parent or row['parent'] in children or parent['status'] != 'superseded' \
                        or int(parent['id'].split('.')[-1]) >= index \
                        or (row['author'], row['to']) != (parent['to'], parent['author']) \
                        or any(row[field] != parent[field] for field in ('seller', 'lot', 'expires')) \
                        or (row['price'], row['quantity']) == (parent['price'], parent['quantity']):
                    raise ValueError('open proposal revision')
                children.add(row['parent'])
            elif row['author'] != row['seller']:
                raise ValueError('open proposal seller consent')
            if row['status'] == 'accepted':
                offer = offers.get(row['settlement'])
                if not offer or offer.get('direct_proposal') != key or offer['status'] != 'done' \
                        or offer['maker'] != row['seller'] \
                        or {offer['maker'], offer['taker']} != {row['author'], row['to']} \
                        or any(offer[field] != row[field] for field in ('lot', 'price', 'quantity')):
                    raise ValueError('open proposal settlement')
            elif row['settlement'] is not None:
                raise ValueError('open proposal unsettled')
        if children != {key for key, row in proposals.items() if row['status'] == 'superseded'}:
            raise ValueError('open proposal supersession')
        self.validate_buy_requests()
