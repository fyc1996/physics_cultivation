"""Member-founded aid stations backed by reserved money and native gifts."""

from collections import Counter
from copy import deepcopy

from .g1_execution import Rejected, integer, need
from .life_world_v60 import _Life
from .social_v54 import _hash


EVENT = 'AidStationChanged'
INTERVAL = 3 * 86400
TERMS = {
    'station_propose': {'to'}, 'station_reply': {'station', 'decision'},
    'station_fund': {'station', 'amount'}, 'station_nominate': {'station', 'to'},
    'station_invite': {'station', 'to'}, 'station_answer_invite': {'station', 'decision'},
    'station_take_office': {'station'}, 'station_leave': {'station'},
    'station_close': {'station'}, 'station_offer': {'station', 'to', 'amount'},
    'station_request_pact': {'station', 'from_station', 'limit', 'seconds'},
    'station_reply_pact': {'pact', 'version', 'decision'}, 'station_end_pact': {'pact'},
    'station_counter_pact': {'pact', 'version', 'limit', 'seconds'},
    'station_refer': {'pact', 'to', 'amount'},
}
PAYMENTS = {'station_offer', 'station_refer'}


class _Stations:
    def __init__(self, world, through):
        self.world = world
        self.life = _Life(world.state)
        self.groups, self.offers, self.pacts, self.commands, self.events = {}, {}, {}, set(), []
        for event in world.state['events'][:through]:
            if event['kind'] == EVENT:
                self.record(event)
            elif event['kind'] in ('SocialResponded', 'SocialExpired', 'SocialWithdrawn'):
                offer = self.offers.get(event['proposal'])
                if offer is not None:
                    need(offer['status'] == 'open', 'station_offer_transition')
                    if event.get('decision') == 'accept':
                        need(self.live(offer, event['at']), 'station_aid_unavailable')
                        self.groups[offer['station']]['funds'][offer['payer']] -= offer['amount']
                        if 'pact' in offer:
                            self.pacts[offer['pact']]['spent'] += offer['amount']
                        offer['status'] = 'paid'
                    else:
                        offer['status'] = 'ended'
            world._journal_event(self.life, event)

    def members(self, group):
        return set(group['members']) - self.life.dead.keys()

    def status(self, group, at, *, personal=False):
        if group['state'] != 'founded':
            if group['state'] == 'proposed' and at >= group['due']:
                return 'expired'
            return group['state']
        members = set(group['members']) if personal else self.members(group)
        if len(members) < 2 or group['holder'] not in members or at >= group['funded_until']:
            return 'dormant'
        return 'open' if sum(group['funds'].get(actor, 0) for actor in members) else 'depleted'

    def live(self, row, at):
        group = self.groups[row['station']]
        pact = self.pacts.get(row.get('pact'))
        return (self.status(group, at) == 'open' and row['payer'] in self.members(group)
                and group['office'] == row['office'] and at < row['due']
                and self.life.local(row['to']) and row['to'] not in self.life.dead
                and (pact is None or self.live_pact(pact, at)
                     and row['to'] in self.members(self.groups[pact['requester']])
                     and pact['spent'] + row['amount'] <= pact['limit']))

    def live_pact(self, pact, at):
        requester, donor = (self.groups[pact[key]] for key in ('requester', 'donor'))
        return (pact['state'] == 'accepted' and at < pact['due']
                and requester['office'] == pact['requester_office'] and donor['office'] == pact['donor_office']
                and self.status(requester, at) in ('open', 'depleted') and self.status(donor, at) == 'open')

    def available(self, group, payer, at):
        return group['funds'].get(payer, 0) - sum(offer['amount'] for offer in self.offers.values()
            if offer['station'] == group['id'] and offer['payer'] == payer
            and offer['status'] == 'open' and self.live(offer, at))

    def reserves(self):
        totals = Counter()
        for group in self.groups.values():
            if group['state'] == 'founded':
                totals.update(group['funds'])
        return totals

    def result(self, actor, verb, terms, at, sequence):
        need(verb in TERMS and set(terms) == TERMS[verb] and self.life.local(actor)
             and actor not in self.life.dead, 'station_local_authority')
        if verb == 'station_propose':
            other = terms['to']
            need(isinstance(other, str) and other in self.life.places and other != actor
                 and other not in self.life.dead and frozenset((actor, other)) not in self.life.ended_contacts
                 and not any(actor in group['members'] and self.status(group, at) not in
                             ('closed', 'declined', 'expired') for group in self.groups.values()), 'station_proposal_unavailable')
            return dict(id=f'station.{sequence}', people=[actor, other], due=at+600), [actor, other]
        if verb in ('station_reply_pact', 'station_counter_pact', 'station_end_pact', 'station_refer'):
            return self.pact_action(actor, verb, terms, at)
        key = terms['station']
        group = self.groups.get(key) if isinstance(key, str) else None
        if verb == 'station_answer_invite':
            invite = group['invites'].get(actor) if group else None
            decision = terms['decision']
            need(invite and group['state'] == 'founded' and invite['office'] == group['office']
                 and group['holder'] in self.members(group) and at < invite['due']
                 and frozenset((actor, invite['from_actor'])) not in self.life.ended_contacts
                 and decision in ('accept', 'decline') and actor not in group['members'], 'station_invite_unavailable')
            return dict(id=key, decision=decision), [*group['members'], actor]
        need(group and actor in group['members'], 'station_membership_required')
        people = group['members']
        status = self.status(group, at)
        if verb == 'station_reply':
            decision = terms['decision']
            need(status == 'proposed' and actor == group['founders'][1] and decision in ('accept', 'decline')
                 and group['founders'][0] not in self.life.dead, 'station_reply_unavailable')
            return dict(id=key, decision=decision), people
        need(group['state'] == 'founded', 'station_not_founded')
        if verb == 'station_request_pact':
            donor_key = terms['from_station']
            donor = self.groups.get(donor_key) if isinstance(donor_key, str) else None
            need(group['holder'] == actor and status in ('open', 'depleted') and donor and donor is not group
                 and donor['holder'] != actor and self.life.local(donor['holder'])
                 and self.status(donor, at) == 'open' and integer(terms['limit'], 1, 10000)
                 and integer(terms['seconds'], 600, 3*86400)
                 and not any(p['requester'] == key and p['donor'] == donor_key and
                             (self.live_pact(p, at) or p['state'] == 'requested' and at < p['reply_due']
                              and p['requester_office'] == group['office'] and p['donor_office'] == donor['office'])
                             for p in self.pacts.values()), 'station_pact_unavailable')
            result = dict(id=f'station-pact.{sequence}', requester=key, donor=donor_key, limit=terms['limit'],
                          requester_office=group['office'], donor_office=donor['office'],
                          reply_due=at+600, seconds=terms['seconds'])
            return result, [*people, *donor['members']]
        if verb == 'station_fund':
            need(integer(terms['amount'], 1, 10000), 'station_funding_terms')
            return dict(id=key, amount=terms['amount'], until=at+INTERVAL), people
        if verb == 'station_nominate':
            others = self.members(group) - {actor}
            nominee = terms['to']
            need(group['holder'] == actor and not group['nominee'] and isinstance(nominee, str) and nominee in others,
                 'station_nomination_unavailable')
            return dict(id=key, to=nominee), people
        if verb == 'station_invite':
            recipient = terms['to']
            need(group['holder'] == actor and isinstance(recipient, str) and recipient in self.life.places
                 and recipient not in self.life.dead and recipient not in people
                 and frozenset((actor, recipient)) not in self.life.ended_contacts, 'station_invite_unavailable')
            old = group['invites'].get(recipient)
            need(not old or old['due'] <= at or old['office'] != group['office'], 'station_invite_already_open')
            return dict(id=key, to=recipient, office=group['office'], due=at+600), [*people, recipient]
        if verb == 'station_take_office':
            need(group['nominee'] == actor, 'station_nomination_unavailable')
            return dict(id=key, office=f'station-office.{sequence}'), people
        if verb == 'station_leave':
            need(len(self.members(group)) > 1, 'station_last_member')
            return dict(id=key), people
        if verb == 'station_close':
            need(group['holder'] == actor or group['holder'] not in self.members(group), 'station_office_required')
            return dict(id=key), people
        recipient, amount = terms['to'], terms['amount']
        need(status == 'open' and group['holder'] == actor and isinstance(recipient, str)
             and recipient != actor and self.life.local(recipient) and recipient not in self.life.dead
             and integer(amount, 1, 10000), 'station_aid_unavailable')
        payer = next((p for p in sorted(self.members(group)) if p != recipient
                      and frozenset((p, recipient)) not in self.life.ended_contacts
                      and self.available(group, p, at) >= amount), None)
        need(payer is not None, 'station_funds_unavailable')
        return dict(id=key, to=recipient, payer=payer, amount=amount, office=group['office'], due=at+600), [*people, recipient]

    def pact_action(self, actor, verb, terms, at):
        key = terms['pact']
        pact = self.pacts.get(key) if isinstance(key, str) else None
        need(pact, 'station_pact_unavailable')
        requester, donor = (self.groups[pact[field]] for field in ('requester', 'donor'))
        audience = [*requester['members'], *donor['members']]
        offices_match = (requester['office'] == pact['requester_office'] and donor['office'] == pact['donor_office'])
        if verb in ('station_reply_pact', 'station_counter_pact'):
            responder = self.groups[pact[pact['responder']]]['holder']
            need(actor == responder and pact['state'] == 'requested' and offices_match
                 and self.status(requester, at) in ('open', 'depleted') and self.status(donor, at) == 'open'
                 and at < pact['reply_due'] and integer(terms['version'], pact['version'], pact['version']),
                 'station_pact_reply_unavailable')
            if verb == 'station_counter_pact':
                limit, seconds = terms['limit'], terms['seconds']
                need(integer(limit, 1, 10000) and integer(seconds, 600, 3*86400)
                     and (limit, seconds) != (pact['limit'], pact['seconds']), 'station_pact_counter_terms')
                return dict(id=key, limit=limit, seconds=seconds, version=pact['version']+1,
                            responder='donor' if pact['responder'] == 'requester' else 'requester'), audience
            decision = terms['decision']
            need(decision in ('accept', 'decline'), 'station_pact_decision')
            return dict(id=key, decision=decision, due=at+pact['seconds']), audience
        if verb == 'station_end_pact':
            need(actor in (requester['holder'], donor['holder']) and offices_match
                 and (pact['state'] == 'accepted' and at < pact['due']
                      or pact['state'] == 'requested' and at < pact['reply_due']),
                 'station_pact_end_unavailable')
            return dict(id=key), audience
        recipient, amount = terms['to'], terms['amount']
        reserved = sum(o['amount'] for o in self.offers.values() if o.get('pact') == key
                       and o['status'] == 'open' and self.live(o, at))
        need(actor == requester['holder'] and self.live_pact(pact, at) and isinstance(recipient, str)
             and recipient != actor and recipient in self.members(requester) and self.life.local(recipient)
             and integer(amount, 1, pact['limit'] - pact['spent'] - reserved), 'station_referral_unavailable')
        payer = next((p for p in sorted(self.members(donor)) if p != recipient
                      and frozenset((p, recipient)) not in self.life.ended_contacts
                      and self.available(donor, p, at) >= amount), None)
        need(payer is not None, 'station_funds_unavailable')
        return dict(id=donor['id'], pact=key, to=recipient, payer=payer, amount=amount,
                    office=donor['office'], due=at+600), [*audience, recipient]

    def record(self, event):
        actor, verb, terms, at, seq, cid = (event[k] for k in ('actor', 'verb', 'terms', 'at', 'sequence', 'command_id'))
        result, audience = self.result(actor, verb, terms, at, seq)
        reference = event['reference']
        need(event['audience'] == sorted(set(audience)) and event['result'] == result
             and cid not in self.commands and event['other'] is None, 'station_event_origin')
        self.world._command_origin(cid, actor, (verb,), terms, reference, at)
        key = result['id']
        if verb in PAYMENTS:
            payment = dict(to=result['to'], kind='gift', ttl=600, terms={'amount': result['amount']})
            native = 'v54.native.' + _hash([cid, 'station-aid', result['payer'], 'social_propose', payment])
            self.world._command_origin(native, result['payer'], ('social_propose',), payment, reference, at)
            need(reference not in self.offers, 'station_offer_duplicate')
            self.offers[reference] = dict(result, station=key, proposal=reference, status='open')
        else:
            need(reference == f'station-action.{seq}', 'station_reference')
        if verb == 'station_propose':
            self.groups[key] = dict(id=key, founders=result['people'], members=list(result['people']), state='proposed',
                                    due=result['due'], holder=actor, nominee=None, office=None, funds={}, invites={},
                                    funded_until=0)
        elif verb == 'station_reply':
            if result['decision'] == 'accept':
                self.groups[key].update(state='founded', office=f'station-office.{seq}', funded_until=at+INTERVAL)
            else:
                self.groups[key]['state'] = 'declined'
        elif verb == 'station_fund':
            group = self.groups[key]
            group['funds'][actor] = group['funds'].get(actor, 0) + result['amount']
            group['funded_until'] = result['until']
        elif verb == 'station_nominate':
            self.groups[key]['nominee'] = result['to']
        elif verb == 'station_invite':
            self.groups[key]['invites'][result['to']] = dict(result, from_actor=actor)
        elif verb == 'station_answer_invite':
            group = self.groups[key]
            del group['invites'][actor]
            if result['decision'] == 'accept':
                group['members'].append(actor)
        elif verb == 'station_take_office':
            self.groups[key].update(holder=actor, office=result['office'], nominee=None)
        elif verb == 'station_leave':
            group = self.groups[key]
            group['members'].remove(actor)
            if group['nominee'] == actor:
                group['nominee'] = None
        elif verb == 'station_close':
            self.groups[key]['state'] = 'closed'
        elif verb == 'station_request_pact':
            self.pacts[key] = dict(result, state='requested', spent=0, due=None, version=1, responder='donor')
        elif verb == 'station_counter_pact':
            self.pacts[key].update(result)
        elif verb == 'station_reply_pact':
            self.pacts[key].update(state='accepted' if result['decision'] == 'accept' else 'declined', due=result['due'])
        elif verb == 'station_end_pact':
            self.pacts[key]['state'] = 'ended'
        self.commands.add(cid)
        self.events.append(event)

    def projection(self, actor, at, through):
        groups = [dict(id=g['id'], members=g['members'], holder=g['holder'], nominee=g['nominee'],
                       founders=g['founders'], status=self.status(g, at, personal=True),
                       funds=sum(g['funds'].values()), funded_until=g['funded_until'],
                       member_funds=sum(g['funds'].get(p, 0) for p in g['members']))
                  for g in self.groups.values() if actor in g['members']]
        offers = [dict(proposal=o['proposal'], station=o['station'], amount=o['amount'], payer=o['payer'],
                       status=o['status'] if at < o['due'] or o['status'] != 'open' else 'expired')
                  for o in self.offers.values() if actor == o['to']]
        invitations = [dict(invite, status='open' if at < invite['due'] else 'lapsed') for g in self.groups.values()
                       if (invite := g['invites'].get(actor)) is not None]
        directory = [dict(id=g['id'], holder=g['holder'], office=g['office']) for g in self.groups.values()
                     if g['state'] == 'founded' and self.life.local(actor)]
        offices = {row['id']: row['office'] for row in directory}
        known = {g['id'] for g in groups}
        pacts = []
        for pact in self.pacts.values():
            if not known.intersection((pact['requester'], pact['donor'])):
                continue
            deadline = pact['reply_due'] if pact['state'] == 'requested' else pact['due']
            status = pact['state']
            if status in ('requested', 'accepted') and at >= deadline:
                status = 'expired'
            elif status in ('requested', 'accepted') and self.life.local(actor) and any(
                    offices.get(pact[side]) != pact[side+'_office'] for side in ('requester', 'donor')):
                status = 'lapsed'
            pending = sum(offer['amount'] for offer in self.offers.values() if offer.get('pact') == pact['id']
                          and offer['status'] == 'open' and at < offer['due']) if status == 'accepted' else 0
            pacts.append(dict(pact, status=status, pending=pending))
        events = [{k: v for k, v in e.items() if k != 'command_id'} for e in self.events if actor in e['audience']]
        return deepcopy(dict(through=through, groups=groups, offers=offers, invitations=invitations,
                             directory=directory, pacts=pacts, events=events))


class StationWorldMixin:
    def _station_book(self, through=None):
        return _Stations(self, self.state['sequence'] if through is None else through)

    def _station_cash(self, book):
        combined = book.reserves()
        if combined:
            combined.update(self._org_cash().escrow)
            reading = Counter()
            for job in self.state['continuation']['jobs'].values():
                reading[job['actor']] += job['price']
            need(all(0 <= n <= self.state['actors'][actor]['money']-reading[actor]
                     for actor, n in combined.items()), 'station_cash_restricted')

    def _apply(self, actor, verb, terms):
        book = self._station_book()
        at = self.state['now']
        if verb not in TERMS:
            proposal = terms.get('proposal')
            offer = book.offers.get(proposal) if isinstance(proposal, str) else None
            if offer and verb == 'social_respond':
                decision = terms.get('decision')
                need(decision in ('accept', 'decline') and (decision == 'decline' or book.live(offer, at)),
                     'station_aid_unavailable')
            ref = super()._apply(actor, verb, terms)
            if book.reserves():
                self._station_cash(self._station_book())
            return ref
        result, audience = book.result(actor, verb, terms, at, self.state['sequence']+1)
        cid = self._pending_command[0]
        if verb in PAYMENTS:
            payment = dict(to=result['to'], kind='gift', ttl=600, terms={'amount': result['amount']})
            ref = self._native_command(result['payer'], 'social_propose', payment, 'station-aid')
            book = self._station_book()
        else:
            ref = f'station-action.{self.state["sequence"]+1}'
        fields = dict(audience=sorted(set(audience)), verb=verb, terms=terms, command_id=cid,
                      reference=ref, result=result)
        book.record(dict(kind=EVENT, actor=actor, other=None, at=at, sequence=self.state['sequence']+1, **fields))
        self._station_cash(book)
        self._event(EVENT, actor, **fields)
        return ref

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            cut = self.state['sequence']
            layer = self._station_book(cut).projection(actor, view['at'], cut)
            view['local_station_v64'] = layer
            view['events'] = sorted([e for e in view['events'] if e['kind'] != EVENT]+layer['events'],
                                    key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                cut = self.state['sequence']
                books = {cut: self._station_book()}
                self._station_cash(books[cut])
                need(all(cid in books[cut].commands for cid, row in self.state['receipts'].items()
                         if row['request']['verb'] in TERMS and row['receipt']['accepted']), 'station_event_missing')
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    layer = view.get('local_station_v64')
                    events = [e for e in view.get('events', ()) if e['kind'] == EVENT]
                    if layer is None:
                        need(not events, 'station_projection_missing')
                        continue
                    through, at = layer['through'], view['at']
                    need(integer(through, 0, cut) and integer(at, 0, self.state['now']) and view['actor'] == actor
                         and (not through or self.state['events'][through-1]['at'] <= at), 'station_projection_origin')
                    if through not in books:
                        books[through] = self._station_book(through)
                    need(events == layer['events'] and layer == books[through].projection(actor, at, through),
                         'station_private_projection')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('station checkpoint: '+str(error)) from error


def options(view):
    layer = view.get('local_station_v64')
    if not layer or not view['self']['alive'] or view['society']['location'] != 'guild':
        return []
    actor = view['actor']
    rows = []
    contacts = [peer for peer in view['social']['contacts']
                if not any({actor, peer} == set(pair) for pair in view['interactions']['ended_contacts'])]

    def add(verb, target, refs=(), **terms):
        action = dict(verb=verb, terms=terms)
        rows.append(dict(key=_hash(action), action=action, target=target, route=verb,
                         domain='organization', objective='organization.belong', evidence_refs=list(refs)))

    groups = [g for g in layer['groups'] if g['status'] not in ('closed', 'declined', 'expired')]
    by_id = {g['id']: g for g in groups}
    if not groups:
        for peer in contacts:
            add('station_propose', peer, to=peer)
    for group in groups:
        key = group['id']
        if group['status'] == 'proposed':
            if group['founders'][1] == actor:
                for decision in ('accept', 'decline'):
                    add('station_reply', group['holder'], [key], station=key, decision=decision)
            continue
        for amount in (1, 2, 5):
            if amount <= view['self']['money']:
                add('station_fund', actor, [key], station=key, amount=amount)
        if group['nominee'] == actor:
            add('station_take_office', actor, [key], station=key)
        if len(group['members']) > 1:
            add('station_leave', actor, [key], station=key)
        if group['holder'] == actor or group['holder'] not in group['members']:
            add('station_close', actor, [key], station=key)
        if group['holder'] == actor:
            for peer in group['members']:
                if peer != actor and not group['nominee']:
                    add('station_nominate', peer, [key], station=key, to=peer)
            for peer in contacts:
                if peer not in group['members']:
                    add('station_invite', peer, [key], station=key, to=peer)
            if group['status'] in ('open', 'depleted'):
                pending = {p['donor'] for p in layer['pacts'] if p['requester'] == key
                           and p['status'] in ('requested', 'accepted')}
                for donor in layer['directory']:
                    if donor['id'] != key and donor['holder'] != actor and donor['id'] not in pending:
                        for limit in (2, 5):
                            add('station_request_pact', donor['holder'], [key, donor['id']], station=key,
                                from_station=donor['id'], limit=limit, seconds=1800)
        if group['holder'] == actor and group['status'] == 'open':
            for peer in contacts:
                for amount in (1, 2):
                    if amount <= group['member_funds']:
                        add('station_offer', peer, [key], station=key, to=peer, amount=amount)
    native = {p['id']: p for p in view['interactions']['proposals'] if p['status'] == 'open' and p['to'] == actor}
    directory = {g['id']: g['holder'] for g in layer['directory']}
    for pact in layer['pacts']:
        key, status = pact['id'], pact['status']
        requester, donor = directory.get(pact['requester']), directory.get(pact['donor'])
        if status in ('requested', 'accepted') and actor in (requester, donor):
            add('station_end_pact', donor if actor == requester else requester, [key], pact=key)
        responder = donor if pact['responder'] == 'donor' else requester
        if status == 'requested' and actor == responder:
            peer = requester if actor == donor else donor
            for decision in ('accept', 'decline'):
                add('station_reply_pact', peer, [key], pact=key, version=pact['version'], decision=decision)
            for limit in sorted({2, 5, pact['limit']}):
                for seconds in sorted({900, 1800, pact['seconds']}):
                    if (limit, seconds) != (pact['limit'], pact['seconds']):
                        add('station_counter_pact', peer, [key], pact=key, version=pact['version'],
                            limit=limit, seconds=seconds)
        if status == 'accepted' and actor == requester:
            for member in by_id[pact['requester']]['members']:
                if member != actor:
                    for amount in (1, 2):
                        if amount <= pact['limit'] - pact['spent'] - pact['pending']:
                            add('station_refer', member, [key], pact=key, to=member, amount=amount)
    for invite in layer['invitations']:
        if invite['status'] == 'open':
            for decision in ('accept', 'decline'):
                add('station_answer_invite', invite['from_actor'], [invite['id']], station=invite['id'], decision=decision)
    for payment in layer['offers']:
        key = payment['proposal']
        if key in native and payment['status'] == 'open':
            for decision in ('accept', 'decline'):
                add('social_respond', payment['payer'], [payment['station']], proposal=key,
                    version=native[key]['version'], decision=decision)
    return rows
