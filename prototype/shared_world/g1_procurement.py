"""Atomic acceptance of existing quotes; no generated goods or priority rights."""
import copy
import json

from .g1_supply import World as SupplyWorld
from .g1_execution import need

SCHEMA = 'g1-procurement-execution/0.1'


class World(SupplyWorld):
    @classmethod
    def fixture(cls, *args, **kwargs):
        base = SupplyWorld.fixture(*args, **kwargs)
        base.state['procurement_execution'] = SCHEMA
        return cls(base.state, base.native)

    def command(self, cid, actor, verb, **terms):
        receipt = super().command(cid, actor, verb, **terms)
        receipt['command_id'] = cid
        self.state['receipts'][cid]['receipt'] = copy.deepcopy(receipt)
        return receipt

    def restore(self, text):
        candidate = type(self)(json.loads(text), self.native)
        self.state = candidate.state

    def _apply(self, actor, verb, terms):
        if verb != 'accept_set':
            return super()._apply(actor, verb, terms)
        ids = terms.get('offers')
        need(set(terms)=={'offers'} and isinstance(ids,list) and 1<=len(ids)<=16 and
             all(isinstance(key,str) for key in ids) and len(set(ids))==len(ids), 'basket_terms')
        first_sequence = self.state['sequence']
        # The inherited command transaction restores ALL earlier transfers,
        # events and money if any later acceptance is rejected.
        for key in ids:
            super()._apply(actor,'accept',dict(offer=key))
        key = 'basket.'+str(first_sequence+1)
        self._event('BasketAccepted',actor,basket=key,offers=copy.deepcopy(ids),
                    price=sum(self.state['offers'][oid]['price'] for oid in ids),
                    trade_sequences=list(range(first_sequence+1,self.state['sequence']+1)))
        return key

    def validate(self):
        super().validate()
        if self.state.get('procurement_execution') != SCHEMA:
            raise ValueError('procurement execution schema')
        events = self.state['events']
        for e in events:
            if e['kind'] != 'BasketAccepted': continue
            ids, seq = e['offers'], e['trade_sequences']
            if (not 1<=len(ids)<=16 or len(set(ids))!=len(ids) or
                seq!=list(range(e['sequence']-len(ids),e['sequence']))):
                raise ValueError('basket trade linkage')
            trades = [events[n-1] for n in seq]
            if any(t['kind']!='Traded' or t['actor']!=e['actor'] or
                   t['offer']!=oid or t['at']!=e['at'] for t,oid in zip(trades,ids)):
                raise ValueError('basket actual trades')
            if sum(t['money'] for t in trades)!=e['price']:
                raise ValueError('basket total price')
