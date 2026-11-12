"""Consented help using the native wound, recovery capacity and world clock."""

from copy import deepcopy

from .g1_execution import Rejected, integer, need
from .life_world_v60 import _Life
from .social_v54 import _hash


EVENT = 'AssistedRecoveryChanged'
REQUEST, REPLY, START, STOP = ('care_request', 'care_reply', 'care_begin', 'care_stop')
TERMS = {REQUEST: {'to', 'seconds'}, REPLY: {'care', 'decision'}, START: {'care'}, STOP: {'care'}}


class _Care:
    def __init__(self, world, cut):
        self.world = world
        self.life = _Life(world.state)
        self.wounds, self.active, self.rows, self.events, self.commands = {}, {}, {}, [], set()
        self.milestones = []
        for event in world.state['events'][:cut]:
            kind, actor, at = (event[k] for k in ('kind', 'actor', 'at'))
            if kind == EVENT:
                self.record(event)
            elif kind == 'BacklashReceived':
                self.wounds[actor] = f'wound.{event["attempt"]}'
            elif kind == 'RecoveryStarted':
                care = event.get('care')
                if care is not None:
                    row = self.rows[care]
                    need(row['state'] == 'beginning' and row['patient'] == actor and row['started'] == at
                         and row['wound'] == event['wound'], 'care_native_start_origin')
                    row['state'] = 'active'
                    self.milestone(row, event)
                self.active[actor] = care
            elif kind == 'RecoveryPaused':
                care = self.active.pop(actor, None)
                need(care == event.get('care'), 'care_native_pause_origin')
                if care is not None:
                    row = self.rows[care]
                    reason = event.get('care_reason')
                    expected = ('stopped' if row['state'] == 'stopping' and row['stop_at'] == at else
                                'time_elapsed' if at == row['due'] else
                                'helper_unavailable' if self.life.dead.get(row['helper']) == at else None)
                    need(expected and reason == expected and row['wound'] == event['wound'], 'care_pause_origin')
                    row.update(state=reason, ended=at)
                    self.milestone(row, event)
            elif kind in ('RecoveryCompleted', 'Died'):
                care = self.active.pop(actor, None)
                if care is not None:
                    row = self.rows[care]
                    need(row['state'] == 'active' and at <= row['due'], 'care_completion_origin')
                    row.update(state='completed' if kind == 'RecoveryCompleted' else 'patient_unavailable', ended=at)
                    self.milestone(row, event)
                if kind == 'RecoveryCompleted':
                    self.wounds.pop(actor, None)
            world._journal_event(self.life, event)

    def helper(self, actor):
        return next((r for r in self.rows.values() if r['helper'] == actor and r['state'] == 'active'), None)

    def milestone(self, row, event):
        note = {k: event[k] for k in ('kind', 'actor', 'at', 'sequence')}
        self.milestones.append(dict(note, other=row['helper'], reference=row['id'], phase=row['state']))

    def local(self, actor):
        return self.life.places.get(actor) == 'valley' and actor not in self.life.travel and actor not in self.life.dead

    def status(self, row, now, *, authority=True):
        state = row['state']
        if state in ('requested', 'accepted'):
            if now >= row['until']:
                return 'expired'
            if authority and (self.wounds.get(row['patient']) != row['wound']
                              or any(a in self.life.dead for a in (row['patient'], row['helper']))):
                return 'unavailable'
        return state

    def expected(self, actor, verb, terms, at, seq):
        need(verb in TERMS and set(terms) == TERMS[verb] and actor in self.life.places
             and actor not in self.life.dead, 'care_terms')
        if verb == REQUEST:
            other = terms['to']
            need(self.local(actor) and actor in self.wounds and actor not in self.active
                 and isinstance(other, str) and other != actor and other in self.life.places and other not in self.life.dead
                 and frozenset((actor, other)) not in self.life.ended_contacts
                 and integer(terms['seconds'], 600, 14*86400)
                 and not any(r['patient'] == actor and self.status(r, at) in ('requested', 'accepted')
                             for r in self.rows.values()), 'care_request_unavailable')
            return other, dict(id=f'care.{seq}', patient=actor, helper=other, wound=self.wounds[actor],
                               seconds=terms['seconds'], until=at+1800)
        key = terms['care']
        row = self.rows.get(key) if isinstance(key, str) else None
        need(row and actor in (row['patient'], row['helper']), 'care_participant_required')
        patient, helper = row['patient'], row['helper']
        other = helper if actor == patient else patient
        state = self.status(row, at)
        if verb == REPLY:
            decision = terms['decision']
            need(actor == helper and state == 'requested' and decision in ('accept', 'decline')
                 and (decision == 'decline' or self.world.state['actors'][helper]['recovery_learned']), 'care_reply_unavailable')
            return other, dict(id=key, decision=decision)
        if verb == START:
            need(actor == patient and state == 'accepted' and self.local(patient) and self.local(helper)
                 and patient not in self.active and not self.helper(helper)
                 and self.world.state['actors'][helper]['recovery_learned']
                 and frozenset((patient, helper)) not in self.life.ended_contacts, 'care_begin_unavailable')
            return other, dict(id=key, started=at, due=at+row['seconds'])
        need(state in ('requested', 'accepted', 'active'), 'care_stop_unavailable')
        return other, dict(id=key)

    def record(self, event):
        actor, verb, terms, seq, at, cid = (event[k] for k in ('actor', 'verb', 'terms', 'sequence', 'at', 'command_id'))
        other, result = self.expected(actor, verb, terms, at, seq)
        ref = f'care-action.{seq}'
        need(event['result'] == result and event['other'] == other and event['audience'] == sorted((actor, other))
             and event['reference'] == ref and cid not in self.commands, 'care_event_origin')
        self.world._command_origin(cid, actor, (verb,), terms, ref, at)
        key = result['id']
        if verb == REQUEST:
            self.rows[key] = dict(result, state='requested')
        elif verb == REPLY:
            self.rows[key]['state'] = 'accepted' if result['decision'] == 'accept' else 'declined'
        elif verb == START:
            self.rows[key].update(state='beginning', started=at, due=result['due'])
        elif self.rows[key]['state'] == 'active':
            self.rows[key].update(state='stopping', stop_at=at)
        else:
            self.rows[key]['state'] = 'withdrawn'
        self.commands.add(cid)
        self.events.append({k: v for k, v in event.items() if k != 'command_id'})

    def projection(self, actor, now, through):
        rows = [dict({k: v for k, v in row.items() if k not in ('state', 'stop_at')},
                     status=self.status(row, now, authority=False),
                     together=self.local(row['patient']) and self.local(row['helper'])) for row in self.rows.values()
                if actor in (row['patient'], row['helper'])]
        return deepcopy(dict(through=through, cases=rows, events=[event for event in self.events
                                                                  if actor in event['audience']],
                             milestones=[event for event in self.milestones if actor in (event['actor'], event['other'])]))


class AssistedRecoveryWorldMixin:
    def _care(self, cut=None, *, fresh=False):
        now = self.state['sequence']
        if fresh or cut is not None and cut != now:
            return _Care(self, now if cut is None else cut)
        tail = self.state['events'][-1] if now else None
        state, previous, book = getattr(self, '_care_cache', (None, None, None))
        if state is not self.state or previous is not tail:
            book = _Care(self, now)
            self._care_cache = (self.state, tail, book)
        return book

    def _busy(self, actor):
        return super()._busy(actor) or bool(self._care().helper(actor))

    def _pause_assisted(self, row, reason):
        self.state['actors'][row['patient']]['wound']['active'] = False
        self._event('RecoveryPaused', row['patient'], wound=row['wound'], care=row['id'], care_reason=reason)

    def _apply(self, actor, verb, terms):
        if verb not in TERMS:
            if verb == 'pause_recovery':
                need(self._care().active.get(actor) is None, 'use_care_stop')
            return super()._apply(actor, verb, terms)
        cut, now = self.state['sequence'], self.state['now']
        book = self._care(fresh=True)
        other, result = book.expected(actor, verb, terms, now, cut+1)
        row = book.rows.get(result['id'])
        if verb == START:
            wound = self.state['actors'][actor]['wound']
            need(wound and wound['id'] == row['wound'], 'care_wound_unavailable')
            need(not self._busy(actor) and not self._busy(other), 'actor_busy')
            need(self._ordinary_count() < self.state['preparation']['ordinary_capacity'], 'ordinary_seats_full')
            need(sum(bool(p['wound'] and p['wound']['active']) for p in self.state['actors'].values())
                 < self.state['recovery_capacity'], 'recovery_environment_full')
        ref = f'care-action.{cut+1}'
        self._event(EVENT, actor, other, result=result, verb=verb, terms=terms, reference=ref,
                    audience=sorted((actor, other)), command_id=self._pending_command[0])
        if verb == START:
            wound['active'] = True
            self._event('RecoveryStarted', actor, wound=row['wound'], care=row['id'])
        elif verb == STOP and row['state'] == 'active':
            self._pause_assisted(row, 'stopped')
        return ref

    def _extra_boundaries(self):
        now = self.state['now']
        return [*super()._extra_boundaries(), *(r['due'] for r in self._care().rows.values()
                                                if r['state'] == 'active' and r['due'] > now)]

    def _boundary(self):
        super()._boundary()
        book = self._care()
        now = self.state['now']
        for row in book.rows.values():
            if row['state'] == 'active':
                if row['due'] == now:
                    self._pause_assisted(row, 'time_elapsed')
                elif book.life.dead.get(row['helper']) == now:
                    self._pause_assisted(row, 'helper_unavailable')

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            cut = self.state['sequence']
            layer = self._care().projection(actor, view['at'], cut)
            view['assisted_recovery_v64'] = layer
            view['events'] = sorted([e for e in view['events'] if e['kind'] != EVENT]+layer['events'],
                                    key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                cut, at = self.state['sequence'], self.state['now']
                books = {cut: self._care(cut, fresh=True)}
                book = books[cut]
                need(all(cid in book.commands for cid, row in self.state['receipts'].items()
                         if row['request']['verb'] in TERMS and row['receipt']['accepted']), 'care_event_missing')
                need(all(row['state'] not in ('beginning', 'stopping') and (row['state'] != 'active' or at <= row['due']
                         and book.life.dead.get(row['helper'], at) == at) for row in book.rows.values()), 'care_window_origin')
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    layer = view.get('assisted_recovery_v64')
                    events = [e for e in view.get('events', ()) if e['kind'] == EVENT]
                    if layer is None:
                        need(not events, 'care_projection_missing')
                        continue
                    through, now = layer['through'], view['at']
                    need(integer(through, 0, cut) and integer(now, 0, at) and view['actor'] == actor
                         and (not through or self.state['events'][through-1]['at'] <= now), 'care_view_origin')
                    if through not in books:
                        books[through] = self._care(through)
                    need(events == layer['events'] and layer == books[through].projection(actor, now, through),
                         'care_private_projection')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('assisted recovery checkpoint: '+str(error)) from error


def options(view):
    layer = view.get('assisted_recovery_v64')
    if not layer or not view['self']['alive']:
        return []
    actor = view['actor']
    place = view['society']['location']
    free = not (view['society']['jobs'] or view.get('active_work') or view['life_v60']['busy']
                or view['preparation']['recovery_active'])
    cases = [row for row in layer['cases'] if row['status'] in ('requested', 'accepted', 'active')]
    rows = []

    def add(verb, target, evidence=(), **terms):
        action = dict(verb=verb, terms=terms)
        rows.append(dict(key=_hash(action), action=action, target=target, route=verb,
                         domain='cooperation', objective='recovery.restore', evidence_refs=list(evidence)))

    if place == 'valley' and free and view['backlash_present'] and not any(row['patient'] == actor for row in cases):
        ended = {frozenset(pair) for pair in view['interactions']['ended_contacts']}
        for peer in view['social']['contacts']:
            if frozenset((actor, peer)) not in ended:
                for seconds in (3600, 7*86400):
                    add(REQUEST, peer, to=peer, seconds=seconds)
    for row in cases:
        case, status = row['id'], row['status']
        patient = row['patient'] == actor
        peer = row['helper'] if patient else row['patient']
        if patient and status != 'active' and not view['backlash_present']:
            continue
        add(STOP, peer, [case], care=case)
        if status == 'requested' and not patient:
            add(REPLY, peer, [case], care=case, decision='decline')
            if view['self']['recovery_learned']:
                add(REPLY, peer, [case], care=case, decision='accept')
        elif status == 'accepted' and free:
            if place != 'valley':
                add('travel', peer, [case], place='valley')
            elif patient and row['together']:
                add(START, peer, [case], care=case)
    return rows
