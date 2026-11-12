"""Private requests for funded organization aid, paid by native gift consent."""
from collections import Counter
from copy import deepcopy

from .g1_execution import Rejected, integer, need
from .life_world_v60 import _Life
from .social_v54 import DAY, _hash


EVENT = 'OrganizationAidChanged'
TERMS = {
    'org_aid_fund': {'proposal'},
    'org_aid_request': {'amount', 'seconds'},
    'org_aid_offer': {'request', 'amount'},
    'org_aid_decline': {'request'},
}


class _Aid:
    def __init__(self, world, through):
        self.world = world
        self.life = _Life(world.state)
        self.proposals = world.state['social_v54']['proposals']
        self.requests = {}
        self.grants = {}
        self.status = {}
        self.funded = Counter()
        self.deposits = set()
        self.commands = set()
        self.events = []
        self.payments = set()
        for event in world.state['events'][:through]:
            self.ingest(event)

    def ingest(self, event):
        kind, actor, at = event['kind'], event['actor'], event['at']
        if kind == EVENT:
            self.record(event)
        elif kind == 'SocialProposed':
            self.status[event['proposal']] = 'open'
        elif kind == 'SocialResponded':
            proposal = event['proposal']
            if event['decision'] == 'accept' and proposal in self.grants:
                self.check_grant(self.grants[proposal], at)
            self.status[proposal] = 'accepted' if event['decision'] == 'accept' else 'declined'
        elif kind == 'SocialPaid':
            self.payments.add(event['reference'])
        elif kind in ('SocialWithdrawn', 'SocialExpired'):
            self.status[event['proposal']] = 'withdrawn' if kind == 'SocialWithdrawn' else 'expired'
        self.world._journal_event(self.life, event)

    def office(self):
        holder = self.life.holder()
        return (holder, self.life.office['id']) if holder else (None, None)

    def budget(self, steward, now):
        paid = reserved = 0
        for proposal, row in self.grants.items():
            if row['steward'] != steward:
                continue
            if self.status[proposal] == 'accepted':
                paid += row['granted']
            elif self.status[proposal] == 'open' and now < row['due']:
                if self.office() == (steward, row['office']) and self.member(row['member']):
                    reserved += row['granted']
        return dict(funded=self.funded[steward], reserved=reserved, paid=paid,
                    available=self.funded[steward] - reserved - paid)

    def member(self, actor):
        return actor in self.life.members and actor not in self.life.dead

    def fundable(self, gift, steward):
        donor = gift['roles']['initiator']
        key = gift['id']
        return (gift['kind'] == 'gift' and set(gift['terms']) == {'amount'}
                and gift['roles']['recipient'] == steward and self.member(donor)
                and self.status.get(key) == 'accepted' and key in self.payments
                and key not in self.deposits and key not in self.grants)

    def check_grant(self, row, now):
        need(self.office() == (row['steward'], row['office']) and self.member(row['member'])
             and now < row['due'], 'aid_authority_lapsed')

    def request_status(self, row, now):
        if row.get('declined'):
            return 'declined'
        proposal = row.get('proposal')
        status = self.status.get(proposal)
        if status == 'accepted':
            return 'paid'
        if status in ('declined', 'withdrawn'):
            return status
        if status == 'expired' or now >= row['due']:
            return 'expired'
        if self.office() != (row['steward'], row['office']) or not self.member(row['member']):
            return 'unavailable'
        return 'offered' if proposal else 'requested'

    def record(self, event):
        verb, terms = event['verb'], event['terms']
        actor, at, cid = event['actor'], event['at'], event['command_id']
        need(verb in TERMS and set(terms) == TERMS[verb] and cid not in self.commands,
             'aid_command_identity')
        need(event['audience'] == sorted({actor, event['other']}), 'aid_audience')
        steward, office = self.office()
        need(office is not None and event['office'] == office, 'aid_office')
        proposal = event.get('proposal')
        if verb == 'org_aid_fund':
            gift = self.proposals[terms['proposal']]
            donor = gift['roles']['initiator']
            need(actor == steward and event['other'] == donor and self.fundable(gift, steward)
                 and gift['terms'] == {'amount': event['amount']}
                 and event['reference'] == gift['id'], 'aid_funding_unavailable')
            self.deposits.add(gift['id'])
            self.funded[steward] += event['amount']
        elif verb == 'org_aid_request':
            need(actor != steward and self.member(actor) and self.life.local(actor) and event['other'] == steward
                 and event['reference'] == f'org-aid.{event["sequence"]}'
                 and integer(terms['amount'], 1, 10000) and integer(terms['seconds'], 1, 7*DAY)
                 and not any(row['member'] == actor and self.request_status(row, at) in ('requested', 'offered')
                             for row in self.requests.values()), 'aid_request_unavailable')
            self.requests[event['reference']] = dict(id=event['reference'], steward=steward,
                office=office, member=actor, amount=terms['amount'], due=at+terms['seconds'])
        else:
            row = self.requests[terms['request']]
            need(actor == steward and event['other'] == row['member']
                 and self.request_status(row, at) == 'requested', 'aid_request_unavailable')
            if verb == 'org_aid_decline':
                need(event['reference'] == row['id'], 'aid_request_identity')
                row['declined'] = True
            else:
                amount = terms['amount']
                gift = self.proposals[proposal]
                native_terms = dict(to=row['member'], kind='gift', terms={'amount': amount}, ttl=row['due']-at)
                native_id = 'v54.native.' + _hash([cid, row['id'], actor, 'social_propose', native_terms])
                need(integer(amount, 1, min(row['amount'], self.budget(steward, at)['available'])),
                     'aid_budget_unavailable')
                need(proposal not in self.grants and proposal not in self.deposits
                     and event['reference'] == proposal and self.status.get(proposal) == 'open'
                     and gift['roles'] == dict(initiator=steward, recipient=row['member'])
                     and gift['created'] == at and gift['expires'] == row['due'] and gift['command_id'] == native_id
                     and gift['parent'] is None
                     and gift['kind'] == 'gift' and gift['terms'] == {'amount': amount}, 'aid_proposal_binding')
                row.update(proposal=proposal, granted=amount)
                self.grants[proposal] = row
        self.world._command_origin(cid, actor, (verb,), terms, event['reference'], at)
        self.commands.add(cid)
        self.events.append(event)

    def projection(self, actor, now, through):
        holder, _ = self.office()
        events = [{k: v for k, v in event.items() if k != 'command_id'} for event in self.events
                  if actor in (event['actor'], event['other'])]
        requests = [dict(row, status=self.request_status(row, now)) for row in self.requests.values()
                    if actor in (row['member'], row['steward'])]
        office_contact = holder if self.life.local(actor) and self.member(actor) and actor != holder else None
        return deepcopy(dict(through=through, requests=requests, events=events,
                             request_to=office_contact, budget=self.budget(actor, now) if actor == holder else None,
                             fundable=[{'proposal': gift['id'], 'donor': gift['roles']['initiator']}
                                       for gift in self.proposals.values() if actor == holder
                                       and self.fundable(gift, actor)]))


class OrganizationAidWorldMixin:
    def _aid_index(self, through=None):
        return _Aid(self, self.state['sequence'] if through is None else through)

    def _apply(self, actor, verb, terms):
        if verb == 'social_respond':
            proposal = terms.get('proposal')
            if isinstance(proposal, str):
                ledger = self._aid_index()
                row = ledger.grants.get(proposal)
                if row and actor == row['member']:
                    need(terms.get('decision') in ('accept', 'decline'), 'aid_grant_fixed_terms')
                    if terms['decision'] == 'accept':
                        ledger.check_grant(row, self.state['now'])
        if verb not in TERMS:
            return super()._apply(actor, verb, terms)
        need(actor in self.state['actors'] and self.state['actors'][actor]['alive'], 'aid_actor_unavailable')
        need(set(terms) == TERMS[verb], 'aid_terms')
        ledger = self._aid_index()
        now = self.state['now']
        steward, office = ledger.office()
        need(office is not None, 'aid_office')
        extra = {}
        if verb == 'org_aid_fund':
            ref = terms['proposal']
            gift = ledger.proposals.get(ref) if isinstance(ref, str) else None
            need(gift and set(gift['terms']) == {'amount'}, 'aid_funding_unavailable')
            other = gift['roles']['initiator']
            extra['amount'] = gift['terms']['amount']
        elif verb == 'org_aid_request':
            other = steward
            ref = f'org-aid.{self.state["sequence"]+1}'
            self._counterparty(actor, other)
        else:
            ref = terms['request']
            row = ledger.requests.get(ref) if isinstance(ref, str) else None
            need(actor == steward and row and ledger.request_status(row, now) == 'requested',
                 'aid_request_unavailable')
            other = row['member']
            if verb == 'org_aid_offer':
                budget = ledger.budget(steward, now)
                reading = sum(job['price'] for job in self.state['continuation']['jobs'].values()
                              if job['actor'] == steward)
                cash = self.state['actors'][steward]['money'] - reading - budget['reserved']
                need(integer(terms['amount'], 1, min(row['amount'], budget['available'], cash)),
                     'aid_budget_unavailable')
                ref = self._native_command(actor, 'social_propose', dict(
                    to=other, kind='gift', terms={'amount': terms['amount']}, ttl=row['due']-now), row['id'])
                extra['proposal'] = ref
                ledger = self._aid_index()
        fields = dict(verb=verb, terms=terms, office=office, reference=ref, **extra,
                      command_id=self._pending_command[0], audience=sorted({actor, other}))
        event = dict(kind=EVENT, actor=actor, other=other, at=now, sequence=self.state['sequence']+1, **fields)
        ledger.record(event)
        self._event(EVENT, actor, other, **fields)
        return ref

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            through = self.state['sequence']
            layer = self._aid_index(through).projection(actor, view['at'], through)
            view['organization_aid_v64'] = layer
            view['events'] = sorted([e for e in view['events'] if e['kind'] != EVENT] + layer['events'],
                                    key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                ledger = self._aid_index()
                need(all(cid in ledger.commands for cid, row in self.state['receipts'].items()
                         if row['request']['verb'] in TERMS and row['receipt']['accepted']), 'aid_event_missing')
                historical = {self.state['sequence']: ledger}
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    layer = view.get('organization_aid_v64')
                    events = [event for event in view.get('events', ()) if event['kind'] == EVENT]
                    if layer is None:
                        need(not events, 'aid_projection_missing')
                        continue
                    through, at = layer['through'], view['at']
                    need(integer(through, 0, self.state['sequence']) and view['actor'] == actor
                         and integer(at, 0, self.state['now'])
                         and (not through or self.state['events'][through-1]['at'] <= at), 'aid_view_origin')
                    if through not in historical:
                        historical[through] = self._aid_index(through)
                    need(layer == historical[through].projection(actor, at, through)
                         and events == layer['events'], 'aid_private_projection')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('v64 organization aid save: ' + str(error)) from error


def options(view):
    """Candidate actions from facts the person has already received."""
    layer = view.get('organization_aid_v64', {})
    if not layer or not view['self']['alive']:
        return []
    actor = view['actor']
    rows = []

    def add(verb, terms, target, refs=()):
        action = dict(verb=verb, terms=terms)
        rows.append(dict(key=_hash(action), action=action, target=target, route=verb,
                         objective='organization.aid', domain='organization', evidence_refs=list(refs)))

    if layer['request_to'] and not any(r['member'] == actor and r['status'] in ('requested', 'offered')
                                       for r in layer['requests']):
        for amount in (5, 12, 24):
            add('org_aid_request', dict(amount=amount, seconds=3600), layer['request_to'])
    budget = layer['budget']
    if budget is not None:
        for gift in layer['fundable']:
            add('org_aid_fund', dict(proposal=gift['proposal']), gift['donor'], (gift['proposal'],))
    for row in layer['requests']:
        if row['status'] == 'requested' and row['steward'] == actor and budget is not None:
            limit = min(row['amount'], budget['available'], view['self']['money'] - budget['reserved'])
            for amount in sorted({limit // 2, limit} - {0}) if limit > 0 else ():
                add('org_aid_offer', dict(request=row['id'], amount=amount), row['member'], (row['id'],))
            add('org_aid_decline', dict(request=row['id']), row['member'], (row['id'],))
        elif row['status'] == 'offered' and row['member'] == actor:
            for decision in ('accept', 'decline'):
                add('social_respond', dict(proposal=row['proposal'], version=1, decision=decision),
                    row['steward'], (row['id'], row['proposal']))
    return rows
