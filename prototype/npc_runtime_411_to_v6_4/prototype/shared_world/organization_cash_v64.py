"""Organization-owned cash locked in real member wallets."""
from collections import Counter
from copy import deepcopy

from .g1_execution import Rejected, integer, need
from .life_world_v60 import _Life
from .social_v54 import _hash


EVENT = 'OrganizationCash'
TERMS = {
    'org_cash_deposit': {'amount'},
    'org_cash_offer': {'to', 'amount', 'seconds'},
}


class _Cash:
    def __init__(self, world, through):
        self.world = world
        self.life = _Life(world.state)
        self.escrow = Counter()
        self.grants = {}
        self.events = []
        self.commands = set()
        for event in world.state['events'][:through]:
            if event['kind'] == EVENT:
                self.record(event)
            elif event['kind'] in ('SocialResponded', 'SocialExpired', 'SocialWithdrawn'):
                grant = self.grants.get(event['proposal'])
                if grant is not None:
                    need(grant['status'] == 'open', 'cash_grant_transition')
                    decision = event.get('decision')
                    if decision == 'accept':
                        need(self.live(grant, event['at']), 'cash_office_or_member_lapsed')
                        self.escrow[grant['payer']] -= grant['amount']
                        grant['status'] = 'paid'
                    else:
                        grant['status'] = 'declined' if decision == 'decline' else 'ended'
            world._journal_event(self.life, event)

    def member(self, actor):
        return actor in self.life.members and actor not in self.life.dead

    def live(self, grant, at):
        return (self.life.holder() == grant['office_holder'] and self.life.office['id'] == grant['office']
                and self.member(grant['to']) and grant['payer'] not in self.life.dead and at < grant['due'])

    def available(self, payer, at):
        if payer in self.life.dead:
            return 0
        return self.escrow[payer] - sum(r['amount'] for r in self.grants.values()
            if r['payer'] == payer and r['status'] == 'open' and self.live(r, at))

    def payer_for(self, recipient, amount, now):
        return next((actor for actor in sorted(self.escrow) if actor != recipient
                     and self.available(actor, now) >= amount
                     and frozenset((actor, recipient)) not in self.life.ended_contacts), None)

    def record(self, event):
        actor, verb, terms, now, cid, ref = (event[k] for k in
            ('actor', 'verb', 'terms', 'at', 'command_id', 'reference'))
        need(verb in TERMS and set(terms) == TERMS[verb] and cid not in self.commands
             and self.member(actor) and self.life.local(actor) and integer(terms['amount'], 1, 10000),
             'cash_authority')
        amount = terms['amount']
        if verb == 'org_cash_deposit':
            need(ref == f'org-cash.{event["sequence"]}' and event['audience'] == [actor],
                 'cash_deposit_binding')
            self.escrow[actor] += amount
        else:
            recipient, seconds, payer = terms['to'], terms['seconds'], event['payer']
            need(actor == self.life.holder() and self.member(recipient) and recipient != actor
                 and self.payer_for(recipient, amount, now) == payer
                 and integer(seconds, 1, 86400), 'cash_grant_unavailable')
            gift = self.world.state['social_v54']['proposals'][ref]
            gift_terms = dict(to=recipient, kind='gift', ttl=seconds, terms={'amount': amount})
            native = 'v54.native.' + _hash([cid, 'organization-cash', payer, 'social_propose', gift_terms])
            need(ref not in self.grants and gift['roles'] == dict(initiator=payer, recipient=recipient)
                 and gift['kind'] == 'gift' and gift['terms'] == {'amount': amount}
                 and gift['created'] == now and gift['expires'] == now+seconds
                 and gift['command_id'] == native and event['audience'] == sorted({actor, payer, recipient}),
                 'cash_native_gift_binding')
            self.world._command_origin(native, payer, ('social_propose',), gift_terms, ref, now)
            self.grants[ref] = dict(id=ref, office_holder=actor, office=self.life.office['id'],
                                   payer=payer, to=recipient, amount=amount, due=now+seconds, status='open')
        self.world._command_origin(cid, actor, (verb,), terms, ref, now)
        self.events.append(event)
        self.commands.add(cid)

    def view(self, actor, at, through):
        account = None
        if actor == self.life.holder():
            account = dict(total=sum(self.escrow.values()),
                           available=sum(self.available(p, at) for p in self.escrow),
                           frozen=sum(self.escrow[p] for p in self.life.dead))
        grants = [dict(r, status=r['status'] if r['status'] != 'open' or self.live(r, at) else 'lapsed')
                  for r in self.grants.values() if actor in (r['payer'], r['to'], r['office_holder'])]
        events = [{k: v for k, v in e.items() if k != 'command_id'} for e in self.events if actor in e['audience']]
        eligible = {}
        if account is not None and self.life.local(actor):
            for recipient in sorted(self.life.members):
                if recipient == actor or not self.member(recipient):
                    continue
                limit = max((self.available(payer, at) for payer in self.escrow if payer != recipient
                             and frozenset((payer, recipient)) not in self.life.ended_contacts), default=0)
                if limit > 0:
                    eligible[recipient] = limit
        return deepcopy(dict(through=through, account=account, restricted=self.escrow[actor],
                             grants=grants, events=events, eligible=eligible,
                             can_deposit=self.member(actor) and self.life.local(actor)))


class OrganizationCashWorldMixin:
    def _org_cash(self, through=None):
        return _Cash(self, self.state['sequence'] if through is None else through)

    def _cash_check(self, book, *, reason='organization_cash_restricted'):
        jobs = self.state['continuation']['jobs'].values()
        reading = Counter()
        for job in jobs:
            reading[job['actor']] += job['price']
        for actor, amount in book.escrow.items():
            need(0 <= amount <= self.state['actors'][actor]['money'] - reading[actor], reason)

    def _apply(self, actor, verb, terms):
        book = self._org_cash()
        now = self.state['now']
        if verb not in TERMS:
            proposal = terms.get('proposal')
            if verb in ('social_respond', 'withdraw_proposal') and isinstance(proposal, str) and proposal in book.grants:
                grant = book.grants[proposal]
                need(verb == 'social_respond' and terms.get('decision') in ('accept', 'decline'),
                     'organization_cash_fixed_offer')
                if terms['decision'] == 'accept':
                    need(book.live(grant, now), 'cash_office_or_member_lapsed')
            ref = super()._apply(actor, verb, terms)
            if book.escrow:
                self._cash_check(self._org_cash())
            return ref
        need(set(terms) == TERMS[verb] and integer(terms['amount'], 1, 10000)
             and book.member(actor) and book.life.local(actor), 'cash_authority')
        if verb == 'org_cash_deposit':
            ref = f'org-cash.{self.state["sequence"]+1}'
            other = None
            fields = dict(audience=[actor])
        else:
            other = terms['to']
            need(isinstance(other, str) and book.member(other) and other != actor
                 and actor == book.life.holder() and integer(terms['seconds'], 1, 86400), 'cash_authority')
            payer = book.payer_for(other, terms['amount'], now)
            need(payer is not None, 'cash_grant_unavailable')
            ref = self._native_command(payer, 'social_propose',
                dict(to=other, kind='gift', ttl=terms['seconds'], terms={'amount': terms['amount']}),
                'organization-cash')
            fields = dict(payer=payer, audience=sorted({actor, payer, other}))
            book = self._org_cash()
        fields.update(reference=ref, verb=verb, terms=terms, command_id=self._pending_command[0])
        book.record(dict(kind=EVENT, at=now, sequence=self.state['sequence']+1,
                         actor=actor, other=other, **fields))
        self._cash_check(book)
        self._event(EVENT, actor, other, **fields)
        return ref

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            cut = self.state['sequence']
            layer = self._org_cash(cut).view(actor, view['at'], cut)
            view['organization_cash_v64'] = layer
            view['events'] = sorted([e for e in view['events'] if e['kind'] != EVENT] + layer['events'],
                                    key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                cut = self.state['sequence']
                history = {cut: self._org_cash(cut)}
                self._cash_check(history[cut])
                need(all(cid in history[cut].commands for cid, receipt in self.state['receipts'].items()
                         if receipt['request']['verb'] in TERMS and receipt['receipt']['accepted']), 'cash_event_missing')
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    events = [e for e in view.get('events', ()) if e['kind'] == EVENT]
                    layer = view.get('organization_cash_v64')
                    if layer is None:
                        need(not events, 'cash_projection_missing')
                        continue
                    through, at = layer['through'], view['at']
                    need(integer(through, 0, cut) and view['actor'] == actor
                         and integer(at, 0, self.state['now'])
                         and (not through or self.state['events'][through-1]['at'] <= at), 'cash_projection_origin')
                    if through not in history:
                        history[through] = self._org_cash(through)
                    need(events == layer['events'] and layer == history[through].view(actor, at, through),
                         'cash_private_projection')
            except (Rejected, KeyError, IndexError, TypeError, AttributeError) as error:
                raise ValueError('organization cash checkpoint: ' + str(error)) from error


def options(view):
    layer = view.get('organization_cash_v64')
    if not layer:
        return []
    result = []

    def add(verb, target, **terms):
        action = dict(verb=verb, terms=terms)
        result.append(dict(key=_hash(action), action=action, target=target, route=verb,
                           domain='organization', objective='organization.belong', evidence_refs=[]))

    if layer['can_deposit']:
        spare = view['self']['money'] - layer['restricted']
        for amount in (1, 5, 10):
            if amount <= spare:
                add('org_cash_deposit', view['actor'], amount=amount)
    for recipient, limit in layer['eligible'].items():
        for amount in (1, 5, 10):
            if amount <= limit:
                add('org_cash_offer', recipient, to=recipient, amount=amount, seconds=1200)
    for grant in layer['grants']:
        if grant['to'] == view['actor'] and grant['status'] == 'open':
            for decision in ('accept', 'decline'):
                add('social_respond', grant['office_holder'], proposal=grant['id'], version=1, decision=decision)
    return result
