"""Negotiated and time-limited attendance for native teaching agreements."""

from copy import deepcopy

from .g1_execution import Rejected, integer, need
from .life_world_v60 import _Life
from .social_v54 import _hash


EVENT = 'LessonAppointmentChanged'
WINDOW_EVENT = 'LessonAppointmentWindow'
EVENTS = {EVENT, WINDOW_EVENT}
PROPOSE, REPLY, COUNTER = 'lesson_propose_slot', 'lesson_reply_slot', 'lesson_counter_slot'
CHECK_IN, CANCEL = 'lesson_check_in', 'lesson_cancel_slot'
TERMS = {PROPOSE: {'agreement', 'delay', 'window'}, REPLY: {'slot', 'version', 'decision'},
         COUNTER: {'slot', 'version', 'delay', 'window'}, CHECK_IN: {'slot'}, CANCEL: {'slot'}}


class _Appointments:
    def __init__(self, world, cut):
        self.world = world
        self.life = _Life(world.state)
        self.accepted, self.ready, self.started, self.ended = set(), set(), {}, {}
        self.rows, self.commands, self.events = {}, set(), []
        self.notices = set()
        for event in world.state['events'][:cut]:
            kind = event['kind']
            if kind == 'SocietyResponded' and event['decision'] == 'accept':
                group = world.state['social_v55']['proposals'][event['proposal']]['agreement']
                self.accepted.add(group)
            elif kind == 'SocietyReady':
                self.attendance(event['agreement'], event['at'])
                self.ready.add(event['agreement'])
            elif kind == 'SocietyWorkStarted':
                group, at = event['agreement'], event['at']
                linked = next((row['id'] for row in self.rows.values() if row['agreement'] == group
                               and self.status(row, at) == 'booked'), None)
                self.started[group] = linked
            elif kind == 'SocietyWorkEnded':
                self.ended[event['agreement']] = event['outcome']
            elif kind == EVENT:
                self.record(event)
            elif kind == WINDOW_EVENT:
                self.record_notice(event)
            world._journal_event(self.life, event)

    def status(self, row, at, *, authority=True):
        state = row['state']
        if state not in ('offered', 'booked'):
            return state
        group = row['agreement']
        if self.started.get(group) == row['id']:
            return self.ended.get(group, 'working')
        if authority and any(p in self.life.dead for p in row['participants']):
            return 'unavailable'
        if state == 'offered' and at >= row['reply_due']:
            return 'expired'
        if state == 'booked' and at >= row['end']:
            return 'missed'
        if group in self.ended:
            return self.ended[group]
        if group in self.started:
            return 'superseded'
        return state

    def present(self, actor):
        return self.life.places.get(actor) == 'valley' and actor not in self.life.travel and actor not in self.life.dead

    def phase_at(self, row, at):
        status = self.status(row, at)
        if status == 'booked' and at == row['start']:
            return 'opened'
        if status == 'missed' and at == row['end']:
            return 'missed'
        return None

    def record_notice(self, event):
        row = self.rows.get(event['slot'])
        phase = event['phase']
        key = (event['slot'], phase)
        need(row and key not in self.notices and phase in ('opened', 'missed')
             and phase == self.phase_at(row, event['at']) and event['actor'] == row['author']
             and event['other'] is None and event['audience'] == row['participants'], 'lesson_slot_window_origin')
        self.notices.add(key)
        self.events.append(event)

    def attendance(self, agreement, at):
        slot = next((row for row in self.rows.values() if row['agreement'] == agreement
                     and self.status(row, at) == 'booked'), None)
        if slot:
            need(slot['start'] <= at and set(slot['checked']) == set(slot['participants']), 'lesson_slot_not_ready')
            need(all(self.present(actor) for actor in slot['participants']), 'participants_not_at_workplace')

    def window(self, terms, at):
        delay, length = terms['delay'], terms['window']
        need(integer(delay, 60, 4*3600) and integer(length, 300, 3600), 'lesson_slot_time')
        return dict(start=at+delay, end=at+delay+length)

    def expected(self, actor, verb, terms, seq, at):
        need(verb in TERMS and set(terms) == TERMS[verb] and actor in self.life.places
             and actor not in self.life.dead, 'lesson_slot_terms')
        if verb == PROPOSE:
            key = terms['agreement']
            group = (self.world.state['social_v55']['agreements'].get(key)
                     if isinstance(key, str) and key in self.accepted else None)
            need(group and group['kind'] == 'teaching' and actor in group['roles'].values()
                 and key not in self.ready and key not in self.ended
                 and not any(row['agreement'] == key and self.status(row, at) in ('offered', 'booked')
                             for row in self.rows.values()), 'lesson_slot_agreement_unavailable')
            participants = sorted(group['roles'].values())
            need(not any(p in self.life.dead for p in participants), 'lesson_slot_agreement_unavailable')
            peer, = set(participants)-{actor}
            return (dict(id=f'lesson-slot.{seq}', agreement=key, author=actor, responder=peer,
                         participants=participants, reply_due=at+600, version=1, **self.window(terms, at)), participants)
        key = terms['slot']
        row = self.rows.get(key) if isinstance(key, str) else None
        need(row and actor in row['participants'], 'lesson_slot_unavailable')
        status = self.status(row, at)
        result = dict(id=key)
        if verb in (REPLY, COUNTER):
            need(status == 'offered' and actor == row['responder'] and row['agreement'] not in self.ready
                 and integer(terms['version'], row['version'], row['version']), 'lesson_slot_reply_unavailable')
            if verb == COUNTER:
                new_window = self.window(terms, at)
                need((new_window['start'], new_window['end']) != (row['start'], row['end']), 'lesson_slot_unchanged')
                result.update(author=actor, responder=row['author'], version=row['version']+1, **new_window)
            else:
                decision = terms['decision']
                need(decision in ('accept', 'decline') and (decision == 'decline' or at < row['start']), 'lesson_slot_decision')
                result.update(decision=decision)
        elif verb == CHECK_IN:
            need(status == 'booked' and row['start'] <= at and actor not in row['checked'] and self.present(actor),
                 'lesson_slot_check_in_unavailable')
        else:
            need(status in ('offered', 'booked'), 'lesson_slot_cancel_unavailable')
        return result, row['participants']

    def record(self, event):
        actor, verb, terms, seq, at, cid = (event[k] for k in ('actor', 'verb', 'terms', 'sequence', 'at', 'command_id'))
        result, audience = self.expected(actor, verb, terms, seq, at)
        ref = f'lesson-slot-action.{seq}'
        need(event['result'] == result and event['audience'] == audience and event['reference'] == ref
             and event['other'] is None and cid not in self.commands, 'lesson_slot_event_origin')
        self.world._command_origin(cid, actor, (verb,), terms, ref, at)
        key = result['id']
        if verb == PROPOSE:
            self.rows[key] = dict(result, state='offered', checked=[])
        elif verb == COUNTER:
            self.rows[key].update(result)
        elif verb == REPLY:
            self.rows[key]['state'] = 'booked' if result['decision'] == 'accept' else 'declined'
        elif verb == CHECK_IN:
            self.rows[key]['checked'].append(actor)
        else:
            self.rows[key]['state'] = 'withdrawn'
        self.commands.add(cid)
        self.events.append({k: v for k, v in event.items() if k != 'command_id'})

    def projection(self, actor, at, cut):
        rows = [dict(row, status=self.status(row, at, authority=False)) for row in self.rows.values()
                if actor in row['participants']]
        return deepcopy(dict(through=cut, slots=rows, events=[e for e in self.events if actor in e['audience']]))


class LessonAppointmentsWorldMixin:
    def _lessons(self, cut=None, *, fresh=False):
        now = self.state['sequence']
        if fresh or cut is not None and cut != now:
            return _Appointments(self, now if cut is None else cut)
        tail = self.state['events'][-1] if now else None
        state, previous, book = getattr(self, '_lesson_slot_cache', (None, None, None))
        if state is not self.state or previous is not tail:
            book = _Appointments(self, now)
            self._lesson_slot_cache = (self.state, tail, book)
        return book

    def _apply(self, actor, verb, terms):
        now, cut = self.state['now'], self.state['sequence']
        if verb == 'society_work' and isinstance(terms.get('agreement'), str):
            self._lessons().attendance(terms['agreement'], now)
        if verb not in TERMS:
            return super()._apply(actor, verb, terms)
        result, audience = self._lessons(fresh=True).expected(actor, verb, terms, cut+1, now)
        ref = f'lesson-slot-action.{cut+1}'
        self._event(EVENT, actor, result=result, audience=audience, verb=verb, terms=terms,
                    reference=ref, command_id=self._pending_command[0])
        return ref

    def _extra_boundaries(self):
        now = self.state['now']
        return [*super()._extra_boundaries(), *(at for row in self._lessons().rows.values()
                  if row['state'] in ('booked', 'offered') for at in (row['start'], row['end'], row['reply_due']) if at > now)]

    def _boundary(self):
        super()._boundary()
        now = self.state['now']
        book = self._lessons()
        for row in book.rows.values():
            phase = book.phase_at(row, now)
            if phase and (row['id'], phase) not in book.notices:
                self._event(WINDOW_EVENT, row['author'], slot=row['id'], phase=phase, audience=row['participants'])

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            cut = self.state['sequence']
            layer = self._lessons().projection(actor, view['at'], cut)
            view['lesson_appointments_v64'] = layer
            view['events'] = sorted([e for e in view['events'] if e['kind'] not in EVENTS]+layer['events'],
                                    key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                cut = self.state['sequence']
                books = {cut: self._lessons(cut, fresh=True)}
                need(all(cid in books[cut].commands for cid, row in self.state['receipts'].items()
                         if row['request']['verb'] in TERMS and row['receipt']['accepted']), 'lesson_slot_event_missing')
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    layer = view.get('lesson_appointments_v64')
                    events = [e for e in view.get('events', ()) if e['kind'] in EVENTS]
                    if layer is None:
                        need(not events, 'lesson_slot_projection_missing')
                        continue
                    through, at = layer['through'], view['at']
                    need(integer(through, 0, cut) and integer(at, 0, self.state['now']) and view['actor'] == actor
                         and (not through or self.state['events'][through-1]['at'] <= at), 'lesson_slot_view_origin')
                    if through not in books:
                        books[through] = self._lessons(through)
                    need(events == layer['events'] and layer == books[through].projection(actor, at, through),
                         'lesson_slot_private_projection')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('lesson appointment checkpoint: '+str(error)) from error


def opens_work(slot, now):
    return slot['start'] <= now and set(slot['checked']) == set(slot['participants'])


def options(view):
    layer = view.get('lesson_appointments_v64')
    if not layer or not view['self']['alive']:
        return []
    actor, now = view['actor'], view['at']
    proposals = {r['agreement']: r for r in layer['slots'] if r['status'] in ('offered', 'booked')}
    here = view['society']['location'] == 'valley' and not any(j['verb'] == 'travel' for j in view['society']['jobs'])
    rows = []

    def add(verb, target, objective, refs, **terms):
        action = dict(verb=verb, terms=terms)
        rows.append(dict(key=_hash(action), action=action, target=target, route=verb,
                         domain='cooperation', objective=objective, evidence_refs=refs))

    for group in view['society']['agreements']:
        if group['kind'] != 'teaching' or group['status'] not in ('accepted', 'waiting'):
            continue
        key = group['id']
        peer, = set(group['roles'].values())-{actor}
        objective = 'resources.money' if group['terms']['teacher'] == actor else 'learning.skill'
        slot = proposals.get(key)
        if not slot:
            if group['status'] == 'accepted':
                for delay in (300, 900, 1800):
                    add(PROPOSE, peer, objective, [key], agreement=key, delay=delay, window=900)
            continue
        ref = slot['id']
        add(CANCEL, peer, objective, [key, ref], slot=ref)
        if slot['status'] == 'offered' and actor == slot['responder'] and group['status'] == 'accepted':
            for decision in (('accept', 'decline') if now < slot['start'] else ('decline',)):
                add(REPLY, peer, objective, [key, ref], slot=ref, version=slot['version'], decision=decision)
            for delay in (300, 900, 1800):
                if (now+delay, now+delay+900) != (slot['start'], slot['end']):
                    add(COUNTER, peer, objective, [key, ref], slot=ref, version=slot['version'], delay=delay, window=900)
        elif slot['status'] == 'booked' and here and slot['start'] <= now:
            if actor not in slot['checked']:
                add(CHECK_IN, peer, objective, [key, ref], slot=ref)
            if opens_work(slot, now) and actor not in group['ready'] and not view.get('active_work'):
                add('society_work', peer, objective, [key, ref], agreement=key)
    return rows
