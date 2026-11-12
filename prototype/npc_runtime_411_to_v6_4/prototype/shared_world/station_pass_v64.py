"""Station sponsorship and review of a member's native pass application."""

from copy import deepcopy

from . import field_stewardship_v64 as fields
from .g1_execution import Rejected, integer, need
from .social_v54 import _hash


EVENT = 'StationPassChanged'
SEEK, SPONSOR, REVIEW, WITHDRAW = ('station_pass_seek', 'station_pass_sponsor',
                                   'station_pass_review', 'station_pass_withdraw')
TERMS = {SEEK: {'charter', 'station', 'seconds'}, SPONSOR: {'case', 'decision'},
         REVIEW: {'case', 'decision'}, WITHDRAW: {'case'}}
PENDING = ('sought', 'sponsored', 'reviewed')


class _Applications:
    def __init__(self, world, cut):
        self.world = world
        self.rows, self.events, self.outcomes, self.commands = {}, [], [], set()
        for event in world.state['events'][:cut]:
            if event['kind'] == EVENT:
                self.record(event)
            elif event['kind'] == fields.EVENT and event['verb'] == fields.ANSWER:
                self.finish(event)

    def active(self, row, book, station_book, now, cut):
        field = book.rows[row['charter']]
        group = station_book.groups[row['station']]
        return (row['status'] in PENDING and now < row['due']
                and book.status(field, now, cut) == 'active'
                and field['office'] == row['field_office']
                and field['requests'].get(row['applicant']) == row['application']
                and group['office'] == row['office']
                and station_book.status(group, now) in ('open', 'depleted')
                and row['applicant'] in station_book.members(group))

    def can_seek(self, actor, field, group, book, stations, now, cut):
        return (field and group and book.status(field, now, cut) == 'active'
                and group['id'] not in (field['station'], field['reviewer'])
                and actor in stations.members(group) and actor in field['requests']
                and stations.status(group, now) in ('open', 'depleted')
                and len({actor, group['holder'], field['approver'], field['author']}) == 4
                and not any(r['charter'] == field['id'] and r['applicant'] == actor
                            and r['application'] == field['requests'][actor] for r in self.rows.values()))

    def expected(self, actor, verb, terms, now, seq):
        need(verb in TERMS and set(terms) == TERMS[verb], 'station_pass_terms')
        cut = seq-1
        book = self.world._fields(cut)
        stations = self.world._station_book(cut)
        need(book.board(actor), 'station_pass_unavailable')
        if verb == SEEK:
            charter, station = terms['charter'], terms['station']
            field = book.rows.get(charter) if isinstance(charter, str) else None
            group = stations.groups.get(station) if isinstance(station, str) else None
            need(integer(terms['seconds'], 300, 900)
                 and self.can_seek(actor, field, group, book, stations, now, cut), 'station_pass_application_required')
            applicant, sponsor, reviewer, steward = actor, group['holder'], field['approver'], field['author']
            return dict(id=f'station-pass.{seq}', charter=charter, station=station, applicant=applicant,
                        sponsor=sponsor, reviewer=reviewer, steward=steward, office=group['office'],
                        field_office=field['office'], application=field['requests'][actor],
                        districts=list(fields.districts(field)),
                        due=min(field['until'], now+terms['seconds'])), {applicant, sponsor}
        key = terms['case']
        row = self.rows.get(key) if isinstance(key, str) else None
        need(row and self.active(row, book, stations, now, cut), 'station_pass_case_unavailable')
        audience = set(row['audience'])
        if verb == WITHDRAW:
            need(actor == row['applicant'], 'station_pass_applicant_required')
            return dict(id=key, status='withdrawn'), audience
        decision = terms['decision']
        need(decision in ('accept', 'decline'), 'station_pass_decision')
        if verb == SPONSOR:
            need(actor == row['sponsor'] and row['status'] == 'sought', 'station_pass_sponsor_required')
            if decision == 'accept':
                audience.add(row['reviewer'])
            return dict(id=key, status='sponsored' if decision == 'accept' else 'sponsor_declined'), audience
        need(actor == row['reviewer'] and row['status'] == 'sponsored', 'station_pass_reviewer_required')
        if decision == 'accept':
            audience.add(row['steward'])
        return dict(id=key, status='reviewed' if decision == 'accept' else 'review_declined'), audience

    def record(self, event):
        actor, verb, terms, now, seq, cid = (event[k] for k in
            ('actor', 'verb', 'terms', 'at', 'sequence', 'command_id'))
        result, audience = self.expected(actor, verb, terms, now, seq)
        ref = f'station-pass-action.{seq}'
        need(event['result'] == result and event['audience'] == sorted(audience) and event['other'] is None
             and event['reference'] == ref and cid not in self.commands, 'station_pass_event_origin')
        self.world._command_origin(cid, actor, (verb,), terms, ref, now)
        key = result['id']
        if verb == SEEK:
            self.rows[key] = dict(result, status='sought', audience=event['audience'])
        else:
            self.rows[key].update(status=result['status'], audience=event['audience'])
        self.commands.add(cid)
        self.events.append({k: v for k, v in event.items() if k != 'command_id'})

    def finish(self, event):
        result = event['result']
        candidates = [r for r in self.rows.values() if r['charter'] == result['id']
                      and r['applicant'] == result['holder'] and r['status'] in PENDING]
        if not candidates:
            return
        cut, now = event['sequence']-1, event['at']
        book = self.world._fields(cut)
        stations = self.world._station_book(cut)
        for row in candidates:
            if self.active(row, book, stations, now, cut):
                status = 'granted' if result['decision'] == 'accept' else 'denied'
                row.update(status=status, permit_until=result['until'], answer=event['reference'])
                self.outcomes.append(dict(kind='StationPassResolved', sequence=event['sequence'], at=now,
                                          actor=event['actor'], other=row['applicant'], reference=event['reference'],
                                          phase=status, audience=row['audience']))

    def projection(self, actor, now, cut):
        book = self.world._fields(cut)
        eligible = []
        if book.board(actor):
            requested = [field for field in book.rows.values() if actor in field['requests']]
            if requested:
                stations = self.world._station_book(cut)
                groups = [g for g in stations.groups.values() if actor in g['members']]
                eligible = [dict(charter=field['id'], station=group['id'], sponsor=group['holder'])
                            for field in requested for group in groups
                            if self.can_seek(actor, field, group, book, stations, now, cut)]
        rows = []
        for row in self.rows.values():
            if actor in row['audience']:
                public = {k: v for k, v in row.items() if k not in ('office', 'field_office', 'audience')}
                public['status'] = 'expired' if public['status'] in PENDING and now >= row['due'] else public['status']
                rows.append(public)
        return deepcopy(dict(through=cut, cases=rows, eligible=eligible,
                             events=[e for e in self.events if actor in e['audience']],
                             outcomes=[e for e in self.outcomes if actor in e['audience']]))


class StationPassWorldMixin:
    def _station_passes(self, cut=None, *, fresh=False):
        seq = self.state['sequence']
        if fresh or cut is not None and cut != seq:
            return _Applications(self, seq if cut is None else cut)
        tail = self.state['events'][-1] if seq else None
        state, previous, book = getattr(self, '_station_pass_cache', (None, None, None))
        if state is not self.state or tail is not previous:
            book = _Applications(self, seq)
            self._station_pass_cache = (self.state, tail, book)
        return book

    def _apply(self, actor, verb, terms):
        if verb not in TERMS:
            return super()._apply(actor, verb, terms)
        seq, now = self.state['sequence']+1, self.state['now']
        result, audience = self._station_passes().expected(actor, verb, terms, now, seq)
        ref = f'station-pass-action.{seq}'
        self._event(EVENT, actor, verb=verb, terms=terms, result=result, audience=sorted(audience),
                    command_id=self._pending_command[0], reference=ref)
        return ref

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            layer = self._station_passes().projection(actor, view['at'], self.state['sequence'])
            view['station_pass_v64'] = layer
            view['events'] = sorted([e for e in view['events'] if e['kind'] != EVENT]+layer['events'],
                                    key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                seq, now = self.state['sequence'], self.state['now']
                books = {seq: self._station_passes(seq, fresh=True)}
                need(all(cid in books[seq].commands for cid, row in self.state['receipts'].items()
                         if row['request']['verb'] in TERMS and row['receipt']['accepted']), 'station_pass_event_missing')
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    layer = view.get('station_pass_v64')
                    events = [e for e in view.get('events', ()) if e['kind'] == EVENT]
                    if layer is None:
                        need(not events, 'station_pass_projection_missing')
                        continue
                    cut, at = layer['through'], view['at']
                    need(integer(cut, 0, seq) and integer(at, 0, now) and view['actor'] == actor
                         and (not cut or self.state['events'][cut-1]['at'] <= at), 'station_pass_view_origin')
                    if cut not in books:
                        books[cut] = self._station_passes(cut)
                    need(events == layer['events'] and layer == books[cut].projection(actor, at, cut),
                         'station_pass_private_projection')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('station pass checkpoint: '+str(error)) from error


def options(view):
    layer = view.get('station_pass_v64')
    if not layer or not view['self']['alive']:
        return []
    actor = view['actor']
    rows = []

    def add(verb, target, refs, **terms):
        action = dict(verb=verb, terms=terms)
        rows.append(dict(key=_hash(action), action=action, target=target, route=verb,
                         domain='cooperation', objective='agreement.resolve', evidence_refs=refs))

    for opportunity in layer['eligible']:
        charter = opportunity['charter']
        for seconds in (600, 900):
            add(SEEK, opportunity['sponsor'], [charter],
                charter=charter, station=opportunity['station'], seconds=seconds)
    native_answers = None
    for row in layer['cases']:
        status, key, charter = row['status'], row['id'], row['charter']
        if status not in PENDING:
            continue
        if actor == row['applicant']:
            add(WITHDRAW, row['sponsor'], [key, charter], case=key)
        if (actor, status) == (row['sponsor'], 'sought') or (actor, status) == (row['reviewer'], 'sponsored'):
            for decision in ('accept', 'decline'):
                add(SPONSOR if status == 'sought' else REVIEW, row['applicant'], [key, charter],
                    case=key, decision=decision)
        if actor == row['steward'] and status == 'reviewed':
            if native_answers is None:
                native_answers = [r for r in fields.options(view) if r['action']['verb'] == fields.ANSWER]
            for option in native_answers:
                action = option['action']
                if action['terms']['to'] == row['applicant'] and action['terms']['charter'] == charter:
                    rows.append(dict(option, evidence_refs=[key, charter]))
    return rows
