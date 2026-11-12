"""Independently ratified jurisdiction over field access and native sources."""

from copy import deepcopy

from .cultivation_world_v57 import PATCHES
from .g1_execution import Rejected, integer, need
from .life_world_v60 import _Life
from .local_station_v64 import EVENT as STATION_EVENT
from .social_v54 import _hash


EVENT = 'FieldStewardshipChanged'
PROPOSE, REPLY, END = 'field_propose', 'field_reply', 'field_end'
REQUEST, ANSWER = 'field_request_pass', 'field_answer_pass'
OFFER_TRANSFER, ANSWER_TRANSFER = 'field_offer_transfer', 'field_answer_transfer'
RATIFY_TRANSFER, CANCEL_TRANSFER = 'field_ratify_transfer', 'field_cancel_transfer'
TRANSFER_OPEN = ('offered', 'awaiting_ratification')
APPEAL, EXPLAIN, RULE, WITHDRAW_APPEAL = ('field_appeal_pass', 'field_explain_denial',
                                        'field_rule_appeal', 'field_withdraw_appeal')
APPEAL_OPEN = ('filed', 'answered')
TERMS = {PROPOSE: {'station', 'reviewer', 'seconds', 'capacity'}, REPLY: {'charter', 'decision'},
         END: {'charter'}, REQUEST: {'charter'}, ANSWER: {'charter', 'to', 'decision'},
         OFFER_TRANSFER: {'charter', 'to_station', 'permit_policy'}, ANSWER_TRANSFER: {'transfer', 'decision'},
         RATIFY_TRANSFER: {'transfer', 'decision'}, CANCEL_TRANSFER: {'transfer'},
         APPEAL: {'charter', 'denial'}, EXPLAIN: {'appeal', 'position'}, RULE: {'appeal', 'decision'},
         WITHDRAW_APPEAL: {'appeal'}}
SOURCE, PLACE, PASS_SECONDS = 'rice_fields', 'fields', 900
RETRY_SECONDS = 120
ENTRANCE = 'fields_entrance'
DISTRICTS = (ENTRANCE, SOURCE, *PATCHES)


def action_district(verb, terms):
    if verb == 'travel' and terms.get('place') == PLACE:
        return ENTRANCE
    source = terms.get('source')
    if verb == 'gather' and isinstance(source, str) and source in DISTRICTS and source != ENTRANCE:
        return source
    return None


def districts(row):
    # Earlier charters combined the entrance and rice into one agreement.
    district = row.get('district')
    return (district,) if district is not None else (ENTRANCE, SOURCE)


class _Field:
    def __init__(self, world, through):
        self.world = world
        self.life = _Life(world.state)
        self.rows, self.transfers, self.commands, self.events = {}, {}, set(), []
        self.appeals, self.denials, self.appealed = {}, {}, set()
        for event in world.state['events'][:through]:
            kind, seq, now = (event[k] for k in ('kind', 'sequence', 'at'))
            changed = kind == STATION_EVENT or kind == 'SocialResponded' and event['decision'] == 'accept'
            if changed:
                self.lapse(now, seq-1)
            if kind == EVENT:
                self.record(event)
            elif kind == 'SocietyJobStarted':
                district = action_district(event['job']['verb'], event['job']['terms'])
                if district:
                    self.check_access(event['actor'], district, now, seq-1)
            world._journal_event(self.life, event)
            if changed or kind in (EVENT, 'Died'):
                self.lapse(now, seq)

    def status(self, row, now, cut):
        state = row['state']
        if state not in ('proposed', 'active'):
            return state
        if now >= row['until']:
            return 'expired'
        stations = self.world._station_book(cut)
        owner, reviewer = (stations.groups[row[k]] for k in ('station', 'reviewer'))
        if (owner['office'] != row['office'] or reviewer['office'] != row['reviewer_office']
                or stations.status(owner, now) != 'open'
                or stations.status(reviewer, now) not in ('open', 'depleted')):
            return 'lapsed'
        return state

    def lapse(self, now, cut):
        for row in self.rows.values():
            if row['state'] in ('proposed', 'active'):
                status = self.status(row, now, cut)
                if status in ('lapsed', 'expired'):
                    row['prior_state'] = row['state']
                    row['state'] = status
        for transfer in self.transfers.values():
            if transfer['state'] in TRANSFER_OPEN:
                status = self.transfer_status(transfer, now, cut)
                if status not in TRANSFER_OPEN:
                    transfer['state'] = status
        for appeal in self.appeals.values():
            if appeal['state'] in APPEAL_OPEN:
                status = self.appeal_status(appeal, now, cut)
                if status not in APPEAL_OPEN:
                    appeal['state'] = status

    def appeal_status(self, appeal, now, cut):
        state = appeal['state']
        if state not in APPEAL_OPEN:
            return state
        if now >= appeal['due']:
            return 'expired'
        row = self.rows[appeal['charter']]
        if (self.status(row, now, cut) != 'active' or row['office'] != appeal['office']
                or appeal['applicant'] in self.life.dead or self.pass_active(row, appeal['applicant'], now)):
            return 'lapsed'
        return state

    def transfer_status(self, transfer, now, cut):
        state = transfer['state']
        if state not in TRANSFER_OPEN:
            return state
        if now >= transfer['due']:
            return 'expired'
        row = self.rows[transfer['charter']]
        if self.status(row, now, cut) != 'active' or row['office'] != transfer['from_office']:
            return 'lapsed'
        stations = self.world._station_book(cut)
        destination = stations.groups[transfer['destination']]
        if destination['office'] != transfer['to_office'] or stations.status(destination, now) != 'open':
            return 'lapsed'
        return state

    def active(self, district, now, cut):
        return next((r for r in self.rows.values()
                     if district in districts(r) and self.status(r, now, cut) == 'active'), None)

    def pass_active(self, row, actor, now):
        permission = row['passes'].get(actor)
        return bool(permission and now < permission['until'])

    def check_access(self, actor, district, now, cut):
        row = self.active(district, now, cut)
        if row:
            stations = self.world._station_book(cut)
            need(actor in stations.members(stations.groups[row['station']]) or self.pass_active(row, actor, now),
                 'field_stewardship_pass_required')

    def board(self, actor):
        return actor in self.life.places and actor not in self.life.travel and actor not in self.life.dead

    def expected(self, actor, verb, terms, seq, now):
        keys = TERMS.get(verb)
        if verb == PROPOSE and 'district' in terms:
            keys = keys | {'district'}
        need(set(terms) == keys and self.board(actor), 'field_authority')
        stations = self.world._station_book(seq-1)
        if verb in (ANSWER_TRANSFER, RATIFY_TRANSFER, CANCEL_TRANSFER):
            return self.expected_transfer(actor, verb, terms, seq, now)
        if verb in (EXPLAIN, RULE, WITHDRAW_APPEAL):
            return self.expected_appeal(actor, verb, terms, seq, now)
        if verb == PROPOSE:
            source, approval = terms['station'], terms['reviewer']
            district = terms.get('district')
            need('district' not in terms or isinstance(district, str) and district in DISTRICTS, 'field_district_unknown')
            scope = districts(terms)
            owner = stations.groups.get(source) if isinstance(source, str) else None
            reviewer = stations.groups.get(approval) if isinstance(approval, str) else None
            need(self.life.local(actor) and owner and reviewer and owner is not reviewer and owner['holder'] == actor
                 and reviewer['holder'] != actor and stations.status(owner, now) == 'open'
                 and stations.status(reviewer, now) in ('open', 'depleted')
                 and integer(terms['seconds'], 600, 2*86400) and integer(terms['capacity'], 1, 16)
                 and not any(r['station'] == source and set(scope).intersection(districts(r))
                             and self.status(r, now, seq-1) in ('proposed', 'active')
                             for r in self.rows.values()), 'field_proposal_unavailable')
            result = dict(id=f'field.{seq}', station=source, reviewer=approval, author=actor,
                          approver=reviewer['holder'], office=owner['office'], reviewer_office=reviewer['office'],
                          seconds=terms['seconds'], capacity=terms['capacity'], until=now+600)
            if district is not None:
                result['district'] = district
            return result, {actor, reviewer['holder']}
        key = terms['charter']
        row = self.rows.get(key) if isinstance(key, str) else None
        need(row, 'field_charter_unavailable')
        status = self.status(row, now, seq-1)
        audience = {row['author'], row['approver']}
        if verb == REPLY:
            decision = terms['decision']
            need(self.life.local(actor) and actor == row['approver'] and status == 'proposed'
                 and decision in ('accept', 'decline') and (decision == 'decline' or not any(
                     self.active(district, now, seq-1) for district in districts(row))),
                 'field_approval_unavailable')
            return dict(id=key, decision=decision, until=now+row['seconds']), audience
        if verb == END:
            need(self.life.local(actor) and actor in audience and status in ('proposed', 'active'), 'field_end_unavailable')
            return dict(id=key), audience
        need(status == 'active', 'field_charter_unavailable')
        if verb == APPEAL:
            denial = terms['denial']
            proof = self.denials.get(denial) if type(denial) is int else None
            need(proof and denial not in self.appealed and proof['holder'] == actor and proof['charter'] == key
                 and proof['office'] == row['office'] and now < proof['at']+900
                 and not self.pass_active(row, actor, now) and not any(
                     a['charter'] == key and a['applicant'] == actor and self.appeal_status(a, now, seq-1) in APPEAL_OPEN
                     for a in self.appeals.values()), 'field_appeal_evidence_unavailable')
            result = dict(id=f'field-appeal.{seq}', charter=key, denial=denial, applicant=actor,
                          steward=row['author'], reviewer=row['approver'], office=row['office'],
                          reply_due=min(row['until'], now+300), due=min(row['until'], now+900), districts=list(districts(row)))
            return result, audience | {actor}
        if verb == OFFER_TRANSFER:
            station = terms['to_station']
            destination = stations.groups.get(station) if isinstance(station, str) else None
            policy = terms['permit_policy']
            need(self.life.local(actor) and actor == row['author'] and destination
                 and station not in (row['station'], row['reviewer']) and destination['holder'] not in audience
                 and stations.status(destination, now) == 'open' and policy in ('honor', 'reissue')
                 and not any(t['charter'] == key and self.transfer_status(t, now, seq-1) in TRANSFER_OPEN
                             for t in self.transfers.values()), 'field_transfer_unavailable')
            result = dict(id=f'field-transfer.{seq}', charter=key, origin=row['station'], destination=station,
                          from_actor=actor, to_actor=destination['holder'], reviewer=row['approver'],
                          from_office=row['office'], to_office=destination['office'], permit_policy=policy,
                          due=min(row['until'], now+600), districts=list(districts(row)))
            return result, audience | {destination['holder']}
        if verb == REQUEST:
            need(actor not in stations.members(stations.groups[row['station']]) and actor not in row['requests']
                 and not self.pass_active(row, actor, now) and row['issued'] < row['capacity']
                 and now >= row['retry_after'].get(actor, 0), 'field_request_unavailable')
            return dict(id=key, applicant=actor), {actor, row['author']}
        recipient, decision = terms['to'], terms['decision']
        need(self.life.local(actor) and actor == row['author'] and isinstance(recipient, str)
             and recipient in row['requests'] and recipient not in self.life.dead and decision in ('accept', 'decline')
             and (decision == 'decline' or row['issued'] < row['capacity']), 'field_pass_unavailable')
        return (dict(id=key, holder=recipient, decision=decision,
                     until=min(row['until'], now+PASS_SECONDS) if decision == 'accept' else None), {actor, recipient})

    def expected_transfer(self, actor, verb, terms, seq, now):
        key = terms['transfer']
        transfer = self.transfers.get(key) if isinstance(key, str) else None
        need(transfer and self.life.local(actor), 'field_transfer_unavailable')
        state = self.transfer_status(transfer, now, seq-1)
        audience = {transfer['from_actor'], transfer['to_actor'], transfer['reviewer']}
        if verb == CANCEL_TRANSFER:
            need(actor in audience and state in TRANSFER_OPEN, 'field_transfer_cancel_unavailable')
            return dict(id=key), audience
        decision = terms['decision']
        authorized = (actor == transfer['to_actor'] and state == 'offered' if verb == ANSWER_TRANSFER
                      else actor == transfer['reviewer'] and state == 'awaiting_ratification')
        need(authorized and decision in ('accept', 'decline'), 'field_transfer_response_unavailable')
        return dict(id=key, decision=decision), audience

    def expected_appeal(self, actor, verb, terms, seq, now):
        key = terms['appeal']
        appeal = self.appeals.get(key) if isinstance(key, str) else None
        need(appeal, 'field_appeal_unavailable')
        state = self.appeal_status(appeal, now, seq-1)
        need(state in APPEAL_OPEN, 'field_appeal_closed')
        audience = {appeal['applicant'], appeal['steward'], appeal['reviewer']}
        if verb == WITHDRAW_APPEAL:
            need(actor == appeal['applicant'], 'field_appeal_applicant_required')
            return dict(id=key), audience
        if verb == EXPLAIN:
            position = terms['position']
            need(actor == appeal['steward'] and self.life.local(actor) and state == 'filed'
                 and now < appeal['reply_due'] and position in ('capacity', 'allocation', 'reconsider'),
                 'field_appeal_explanation_unavailable')
            return dict(id=key, position=position), audience
        decision = terms['decision']
        charter = self.rows[appeal['charter']]
        need(actor == appeal['reviewer'] and self.life.local(actor)
             and (state == 'answered' or now >= appeal['reply_due']) and decision in ('uphold', 'grant')
             and (decision == 'uphold' or charter['issued'] < charter['capacity']), 'field_appeal_ruling_unavailable')
        return dict(id=key, decision=decision, until=min(now+PASS_SECONDS, charter['until']) if decision == 'grant' else None), audience

    def record(self, event):
        actor, verb, terms, seq, now, cid = (event[k] for k in
            ('actor', 'verb', 'terms', 'sequence', 'at', 'command_id'))
        result, audience = self.expected(actor, verb, terms, seq, now)
        ref = f'field-action.{seq}'
        need(event['result'] == result and event['audience'] == sorted(audience)
             and event['reference'] == ref and event['other'] is None and cid not in self.commands, 'field_event_origin')
        self.world._command_origin(cid, actor, (verb,), terms, ref, now)
        key = result['id']
        if verb == PROPOSE:
            self.rows[key] = dict(result, state='proposed', requests={}, passes={}, retry_after={}, issued=0)
        elif verb == REPLY:
            self.rows[key].update(state='active' if result['decision'] == 'accept' else 'declined', until=result['until'])
        elif verb == END:
            self.rows[key]['state'] = 'ended'
        elif verb == REQUEST:
            self.rows[key]['requests'][actor] = seq
        elif verb == OFFER_TRANSFER:
            self.transfers[key] = dict(result, state='offered')
        elif verb in (ANSWER_TRANSFER, RATIFY_TRANSFER, CANCEL_TRANSFER):
            self.apply_transfer(key, verb, result)
        elif verb == APPEAL:
            self.appeals[key] = dict(result, state='filed')
            self.appealed.add(result['denial'])
        elif verb in (EXPLAIN, RULE, WITHDRAW_APPEAL):
            self.apply_appeal(key, verb, result)
        else:
            row = self.rows[key]
            row['requests'].pop(result['holder'])
            if result['decision'] == 'accept':
                row['passes'][result['holder']] = result
                row['issued'] += 1
            else:
                row['retry_after'][result['holder']] = now+RETRY_SECONDS
                self.denials[seq] = dict(charter=key, holder=result['holder'], office=row['office'], at=now)
        self.commands.add(cid)
        self.events.append({k: v for k, v in event.items() if k != 'command_id'})

    def apply_transfer(self, key, verb, result):
        transfer = self.transfers[key]
        if verb == CANCEL_TRANSFER:
            transfer['state'] = 'cancelled'
        elif result['decision'] == 'decline':
            transfer['state'] = 'declined'
        elif verb == ANSWER_TRANSFER:
            transfer['state'] = 'awaiting_ratification'
        else:
            row = self.rows[transfer['charter']]
            row.update(station=transfer['destination'], author=transfer['to_actor'], office=transfer['to_office'],
                       requests={}, retry_after={})
            if transfer['permit_policy'] == 'reissue':
                row['passes'].clear()
            transfer['state'] = 'transferred'

    def apply_appeal(self, key, verb, result):
        appeal = self.appeals[key]
        if verb == WITHDRAW_APPEAL:
            appeal['state'] = 'withdrawn'
        elif verb == EXPLAIN:
            appeal.update(state='answered', position=result['position'])
        elif result['decision'] == 'uphold':
            appeal['state'] = 'upheld'
        else:
            row = self.rows[appeal['charter']]
            actor = appeal['applicant']
            row['passes'][actor] = dict(id=row['id'], holder=actor, decision='accept', until=result['until'])
            row['requests'].pop(actor, None)
            row['issued'] += 1
            appeal['state'] = 'granted'

    def projection(self, actor, now, cut):
        district_access = {}
        if self.board(actor):
            active = [row for row in self.rows.values() if self.status(row, now, cut) == 'active']
            if active:
                stations = self.world._station_book(cut)
            for current in active:
                member = actor in stations.groups[current['station']]['members']
                access = dict(charter=current['id'], steward=current['author'], until=current['until'],
                              allowed=member or self.pass_active(current, actor, now), requested=actor in current['requests'],
                              slots=current['capacity']-current['issued'], pass_until=current['passes'].get(actor, {}).get('until'),
                              retry_after=current['retry_after'].get(actor))
                district_access.update(dict.fromkeys(districts(current), access))
        rows = [dict(id=row['id'], station=row['station'], author=row['author'], approver=row['approver'],
                     until=row['until'], capacity=row['capacity'], seconds=row['seconds'],
                     districts=list(districts(row)),
                     status=self.status(row, now, cut) if self.board(actor) else
                            ('expired' if row['until'] <= now and row['state'] in ('active', 'proposed', 'lapsed')
                             else row.get('prior_state', row['state']) if row['state'] == 'lapsed' else row['state']),
                     requests=list(row['requests']) if actor == row['author'] else [])
                for row in self.rows.values() if actor in (row['author'], row['approver'])]
        transfers = [dict(t, status=self.transfer_status(t, now, cut) if self.board(actor) else t['state'])
                     for t in self.transfers.values() if actor in (t['from_actor'], t['to_actor'], t['reviewer'])]
        appeals = [dict(appeal, status=self.appeal_status(appeal, now, cut) if self.board(actor) else appeal['state'])
                   for appeal in self.appeals.values() if actor in (appeal['applicant'], appeal['steward'], appeal['reviewer'])]
        evidence = [dict(charter=proof['charter'], denial=seq) for seq, proof in self.denials.items()
                    if proof['holder'] == actor and seq not in self.appealed and now < proof['at']+900
                    and self.board(actor) and self.status(self.rows[proof['charter']], now, cut) == 'active'
                    and self.rows[proof['charter']]['office'] == proof['office']
                    and not self.pass_active(self.rows[proof['charter']], actor, now)
                    and not any(a['charter'] == proof['charter'] and a['applicant'] == actor
                                and self.appeal_status(a, now, cut) in APPEAL_OPEN for a in self.appeals.values())]
        return deepcopy(dict(through=cut, access=district_access.get(ENTRANCE) or district_access.get(SOURCE),
                             district_access=district_access, charters=rows, transfers=transfers,
                             appeals=appeals, appeal_evidence=evidence,
                             events=[event for event in self.events if actor in event['audience']]))


class FieldStewardshipWorldMixin:
    def _fields(self, cut=None, *, fresh=False):
        now = self.state['sequence']
        if fresh or cut is not None and cut != now:
            return _Field(self, now if cut is None else cut)
        tail = self.state['events'][-1] if now else None
        state, previous, book = getattr(self, '_field_cache', (None, None, None))
        if state is not self.state or previous is not tail:
            book = _Field(self, now)
            self._field_cache = (self.state, tail, book)
        return book

    def _apply(self, actor, verb, terms):
        cut, now = self.state['sequence'], self.state['now']
        district = action_district(verb, terms)
        if district:
            self._fields().check_access(actor, district, now, cut)
        if verb not in TERMS:
            return super()._apply(actor, verb, terms)
        ref = f'field-action.{cut+1}'
        result, audience = self._fields(fresh=True).expected(actor, verb, terms, cut+1, now)
        self._event(EVENT, actor, verb=verb, terms=terms, result=result, audience=sorted(audience),
                    command_id=self._pending_command[0], reference=ref)
        return ref

    def _extra_boundaries(self):
        now = self.state['now']
        rows = self._fields().rows.values()
        return [*super()._extra_boundaries(), *(row['until'] for row in rows if row['until'] > now),
                *(p['until'] for row in rows for p in row['passes'].values() if p['until'] > now),
                *(t['due'] for t in self._fields().transfers.values() if t['due'] > now),
                *(at for a in self._fields().appeals.values() if a['state'] in APPEAL_OPEN
                  for at in (a['due'], a['reply_due']) if at > now)]

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            cut = self.state['sequence']
            layer = self._fields().projection(actor, view['at'], cut)
            view['field_stewardship_v64'] = layer
            view['events'] = sorted([e for e in view['events'] if e['kind'] != EVENT]+layer['events'],
                                    key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                cut = self.state['sequence']
                books = {cut: self._fields(cut, fresh=True)}
                need(all(cid in books[cut].commands for cid, row in self.state['receipts'].items()
                         if row['request']['verb'] in TERMS and row['receipt']['accepted']), 'field_event_missing')
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    layer = view.get('field_stewardship_v64')
                    events = [e for e in view.get('events', ()) if e['kind'] == EVENT]
                    if layer is None:
                        need(not events, 'field_projection_missing')
                        continue
                    through, at = layer['through'], view['at']
                    need(integer(through, 0, cut) and integer(at, 0, self.state['now']) and view['actor'] == actor
                         and (not through or self.state['events'][through-1]['at'] <= at), 'field_view_origin')
                    if through not in books:
                        books[through] = self._fields(through)
                    book = books[through]
                    expected = book.projection(actor, at, through)
                    if 'transfers' not in layer and not book.transfers:
                        expected.pop('transfers')
                    if 'appeals' not in layer and 'appeal_evidence' not in layer and not book.appeals:
                        expected.pop('appeals')
                        expected.pop('appeal_evidence')
                    if 'district_access' not in layer and all('district' not in row for row in book.rows.values()):
                        expected.pop('district_access')
                        for charter in expected['charters']:
                            charter.pop('districts')
                    need(events == layer['events'] and layer == expected,
                         'field_private_projection')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('field stewardship checkpoint: '+str(error)) from error


def options(view):
    layer = view.get('field_stewardship_v64')
    if not layer or not view['self']['alive']:
        return []
    actor = view['actor']
    affiliations = view['local_station_v64']
    result = []

    def add(verb, target, refs, *, scope=(), **terms):
        action = dict(verb=verb, terms=terms)
        result.append(dict(key=_hash(action), action=action, target=target, route=verb,
                           domain='organization', objective='agreement.resolve', evidence_refs=refs, districts=list(scope)))

    by_charter = {access['charter']: access for access in layer['district_access'].values()}
    for access in by_charter.values():
        if (not access['allowed'] and not access['requested'] and access['slots']
                and view['at'] >= (access['retry_after'] or 0)):
            scope = [district for district, row in layer['district_access'].items() if row['charter'] == access['charter']]
            add(REQUEST, access['steward'], [access['charter']], scope=scope, charter=access['charter'])
    for proof in layer['appeal_evidence']:
        key = proof['charter']
        access = by_charter.get(key)
        if access:
            scope = [d for d, row in layer['district_access'].items() if row['charter'] == key]
            add(APPEAL, access['steward'], [key, f'field-action.{proof["denial"]}'], scope=scope, **proof)
    appeals = [case for case in layer['appeals'] if case['status'] in APPEAL_OPEN]
    for appeal in appeals:
        if appeal['applicant'] == actor:
            add(WITHDRAW_APPEAL, appeal['reviewer'], [appeal['id']], scope=appeal['districts'], appeal=appeal['id'])
    if view['society']['location'] != 'guild' or any(job['verb'] == 'travel' for job in view['society']['jobs']):
        return result
    charters = [r for r in layer['charters'] if r['status'] in ('proposed', 'active')]
    transfers = [t for t in layer['transfers'] if t['status'] in TRANSFER_OPEN]
    for group in affiliations['groups']:
        if group['holder'] != actor or group['status'] != 'open':
            continue
        occupied = {district for row in charters if row['station'] == group['id'] for district in row['districts']}
        for reviewer in affiliations['directory']:
            if reviewer['holder'] != actor:
                for district in DISTRICTS:
                    if district not in occupied:
                        for capacity in (1, 3):
                            add(PROPOSE, reviewer['holder'], [group['id'], reviewer['id'], district], scope=[district], station=group['id'],
                                reviewer=reviewer['id'], seconds=1800, capacity=capacity, district=district)
    for row in charters:
        key = row['id']
        other = row['approver'] if actor == row['author'] else row['author']
        if actor in (row['author'], row['approver']):
            add(END, other, [key], scope=row['districts'], charter=key)
        if row['status'] == 'proposed' and actor == row['approver']:
            for decision in ('accept', 'decline'):
                add(REPLY, row['author'], [key], scope=row['districts'], charter=key, decision=decision)
        if row['status'] == 'active' and actor == row['author']:
            access = by_charter.get(key)
            for visitor in row['requests']:
                for decision in (('accept', 'decline') if access and access['slots'] else ('decline',)):
                    add(ANSWER, visitor, [key], scope=row['districts'], charter=key, to=visitor, decision=decision)
            if not any(t['charter'] == key for t in transfers):
                for destination in affiliations['directory']:
                    if destination['holder'] in (actor, row['approver']):
                        continue
                    for policy in ('honor', 'reissue'):
                        add(OFFER_TRANSFER, destination['holder'], [key, destination['id']], scope=row['districts'],
                            charter=key, to_station=destination['id'], permit_policy=policy)
    for transfer in transfers:
        key, scope = transfer['id'], transfer['districts']
        add(CANCEL_TRANSFER, transfer['reviewer'], [key], scope=scope, transfer=key)
        if transfer['status'] == 'offered' and transfer['to_actor'] == actor:
            for decision in ('accept', 'decline'):
                add(ANSWER_TRANSFER, transfer['from_actor'], [key], scope=scope, transfer=key, decision=decision)
        if transfer['status'] == 'awaiting_ratification' and transfer['reviewer'] == actor:
            for decision in ('accept', 'decline'):
                add(RATIFY_TRANSFER, transfer['to_actor'], [key], scope=scope, transfer=key, decision=decision)
    for appeal in appeals:
        key, scope = appeal['id'], appeal['districts']
        if appeal['steward'] == actor and appeal['status'] == 'filed' and view['at'] < appeal['reply_due']:
            for position in ('capacity', 'allocation', 'reconsider'):
                add(EXPLAIN, appeal['reviewer'], [key], scope=scope, appeal=key, position=position)
        if appeal['reviewer'] == actor and (appeal['status'] == 'answered' or view['at'] >= appeal['reply_due']):
            access = by_charter.get(appeal['charter'])
            for decision in (('uphold', 'grant') if access and access['slots'] else ('uphold',)):
                add(RULE, appeal['applicant'], [key], scope=scope, appeal=key, decision=decision)
    return result
