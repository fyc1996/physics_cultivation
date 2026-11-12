"""Finite local time reservations, composed above commission_v64.SocialWorld.

Integration::

    class SocialWorld(FacilityWorldMixin, CommissionWorld):
        pass

Append ``options(personal_view)`` to the caller's candidate set. This module
does not select actions, alter models, or execute production on anyone's behalf.
``facility_use`` occupies the actor until release/end and reports reservation
only. Native make/study admission respects the full calendar; starting one
links the booking to actual native work, retaining all resource/skill rules.
All calendar state and explicit notification deliveries replay from events.
"""
from copy import deepcopy

from .cultivation_world_v57 import FURNACE, SCROLL
from .g1_execution import integer, need
from .social_v54 import _hash

MAX_SECONDS = 86400
MAX_WAIT_SECONDS = 7 * 86400
EVENT = 'FacilityReservationChanged'
WATCH_EVENT = 'FacilityWatchChanged'
NOTICE_EVENT = 'FacilityReleaseDelivered'
EVENTS = frozenset((EVENT, WATCH_EVENT, NOTICE_EVENT))
VERBS = frozenset(('facility_reserve', 'facility_enqueue', 'facility_use',
                   'facility_release', 'facility_watch', 'facility_unwatch'))
LIVE = frozenset(('reserved', 'using'))


class FacilityWorldMixin:
    """Cooperative super() mixin; no persistent cache outside world.state."""

    def _facility_catalog(self):
        s = self.state
        if 'cultivation_v57' not in s or 'social_v55' not in s:
            return {}
        # These are the existing v57 assets, not additional seats/resources.
        return {
            FURNACE: dict(id=FURNACE, place='valley', capacity=s['supply']['furnace_capacity'],
                          origin='supply.furnace_capacity', effect='reservation_only'),
            SCROLL: dict(id=SCROLL, place='guild', capacity=1,
                         origin='cultivation_v57.cultivation_study_single_user', effect='reservation_only'),
        }

    def _facility_replay(self):
        reservations, watchers = {}, {}
        for event in self.state['events']:
            if event['kind'] == EVENT:
                reservations[event['reservation']['id']] = event['reservation']
            elif event['kind'] == WATCH_EVENT:
                watchers[(event['actor'], event['facility'])] = event['watching']
        return reservations, watchers

    def _facility_native_intervals(self, facility):
        """Already running native work also occupies the calendar."""
        if facility == FURNACE:
            jobs = self.state['supply']['jobs'].values()
            verb = 'make'
        else:
            jobs = self.state.get('cultivation_v57', {}).get('jobs', {}).values()
            verb = 'cultivation_study'
        return [(j['started'], j['due']) for j in jobs if j['verb'] == verb]

    def _facility_fits(self, facility, actor, start, end, reservations):
        live = [r for r in reservations.values() if r['status'] in LIVE]
        if any(r['actor'] == actor and start < r['end'] and r['start'] < end for r in live):
            return False
        intervals = [(r['start'], r['end']) for r in live if r['facility'] == facility]
        intervals += self._facility_native_intervals(facility)
        capacity = self._facility_catalog()[facility]['capacity']
        return all(sum(a <= t < b for a, b in intervals) < capacity
                   for t in {start, *(a for a, b in intervals if start < a < end)})

    def _facility_write(self, row, operation):
        self._event(EVENT, row['actor'], operation=operation,
                    reservation=deepcopy(row), audience=[row['actor']],
                    command_id=self._pending_command[0] if self._pending_command else None)

    def _facility_finish(self, row, status, operation):
        row = deepcopy(row)
        row.update(status=status, finished=self.state['now'], version=row['version']+1)
        self._facility_write(row, operation)
        source = f'facility-event.{self.state["sequence"]}'
        _, watchers = self._facility_replay()
        for (actor, facility), watching in sorted(watchers.items()):
            if watching and facility == row['facility'] and self.state['actors'][actor]['alive']:
                # A delivered historical fact, never an allocation or promise.
                self._event(NOTICE_EVENT, actor, facility=facility, released_at=self.state['now'],
                            source_ref=source, audience=[actor], effect='release_notice_only')
        return row['id']

    def _busy(self, actor):
        rows, _ = self._facility_replay()
        return any(r['actor'] == actor and r['status'] == 'using'
                   and actor != getattr(self, '_facility_native_actor', None)
                   and r['start'] <= self.state['now'] < r['end'] for r in rows.values()) or super()._busy(actor)

    def _facility_native_jobs(self):
        return {j['id']: j for store in (self.state.get('supply', {}),
                                        self.state.get('cultivation_v57', {}))
                for j in store.get('jobs', {}).values() if j['verb'] in ('make', 'cultivation_study')}

    def _facility_sync_native(self):
        rows, _ = self._facility_replay()
        jobs = self._facility_native_jobs()
        for row in rows.values():
            if row['status'] == 'using' and row.get('native_work') and row['native_work'] not in jobs:
                self._facility_finish(row, 'ended', 'native_end')

    def _facility_start_native(self, actor, verb, terms):
        facility = FURNACE if verb == 'make' else SCROLL
        rows, _ = self._facility_replay()
        now = self.state['now']
        own = next((r for r in rows.values() if r['actor'] == actor and r['facility'] == facility
                    and r['status'] in LIVE and r['start'] <= now < r['end']), None)
        # Only our own reservation occupancy is bypassed. super()._busy still
        # rejects travel, reading, teaching, native jobs and every other layer.
        self._facility_native_actor = actor if own else None
        try:
            reference = super()._apply(actor, verb, terms)
        finally:
            self._facility_native_actor = None
        job = self._facility_native_jobs()[reference]
        due = job['due']
        need(own is None or due <= own['end'], 'facility_slot_too_short')
        remaining = {k: r for k, r in rows.items() if own is None or k != own['id']}
        need(not any(r['status'] in LIVE and r['actor'] == actor and now < r['end'] and r['start'] < due
                     for r in remaining.values()), 'facility_actor_time_conflict')
        intervals = [(r['start'], r['end']) for r in remaining.values()
                     if r['status'] in LIVE and r['facility'] == facility]
        intervals += self._facility_native_intervals(facility)
        need(all(sum(a <= t < b for a, b in intervals) <= self._facility_catalog()[facility]['capacity']
                 for t in {now, *(a for a, b in intervals if now < a < due)}), 'facility_reserved')
        if own:
            row = deepcopy(own)
            row.update(status='using', used_at=now, native_work=reference, native_verb=verb,
                       effect='native_work', version=row['version']+1)
            self._facility_write(row, verb)
        return reference

    def _apply(self, actor, verb, terms):
        if verb not in VERBS:
            if verb in ('make', 'cultivation_study') and self._facility_catalog():
                return self._facility_start_native(actor, verb, terms)
            reference = super()._apply(actor, verb, terms)
            self._facility_sync_native()
            return reference
        need(actor in self.state['actors'] and self.state['actors'][actor]['alive'], 'actor_unavailable')
        now = self.state['now']
        rows, _ = self._facility_replay()
        if verb in ('facility_reserve', 'facility_enqueue', 'facility_watch', 'facility_unwatch'):
            facility = terms.get('facility')
            catalog = self._facility_catalog()
            need(isinstance(facility, str) and facility in catalog, 'facility_unavailable')
            need(self._place(actor) == catalog[facility]['place'], 'facility_not_local')
            if verb in ('facility_watch', 'facility_unwatch'):
                need(set(terms) == {'facility'}, 'facility_terms')
                self._event(WATCH_EVENT, actor, facility=facility, watching=verb == 'facility_watch',
                            audience=[actor], command_id=self._pending_command[0])
                return facility
            need(set(terms) == {'facility', 'seconds'} and integer(terms['seconds'], 1, MAX_SECONDS),
                 'facility_terms')
            need(not self._busy(actor), 'actor_busy')
            seconds = terms['seconds']
            starts = {now}
            if verb == 'facility_enqueue':
                starts.update(r['end'] for r in rows.values() if r['status'] in LIVE)
                starts.update(end for _, end in self._facility_native_intervals(facility))
            start = next((t for t in sorted(starts) if now <= t <= now+MAX_WAIT_SECONDS
                          and self._facility_fits(facility, actor, t, t+seconds, rows)), None)
            need(start is not None, 'facility_capacity_or_time_conflict')
            row = dict(id=f'facility.{self.state["sequence"]+1}', actor=actor, facility=facility,
                       place=catalog[facility]['place'], seconds=seconds, start=start, end=start+seconds,
                       status='reserved', version=1, created=now, effect='reservation_only')
            self._facility_write(row, verb)
            return row['id']
        need(set(terms) == {'reservation'} and isinstance(terms['reservation'], str), 'facility_terms')
        key = terms['reservation']
        need(key in rows and rows[key]['actor'] == actor and rows[key]['status'] in LIVE
             and rows[key]['end'] > now, 'facility_reservation_unavailable')
        row = deepcopy(rows[key])
        if verb == 'facility_release':
            need(not row.get('native_work') or row['native_work'] not in self._facility_native_jobs(),
                 'facility_native_active')
            return self._facility_finish(row, 'released', verb)
        need(row['status'] == 'reserved' and row['start'] <= now, 'facility_slot_not_started')
        need(self._place(actor) == row['place'], 'facility_not_local')
        need(not self._busy(actor), 'actor_busy')
        # Native commands may have started since this reservation was made.
        need(sum(a <= now < b for a, b in self._facility_native_intervals(row['facility']))
             + sum(r['status'] == 'using' and r['facility'] == row['facility'] for r in rows.values())
             < self._facility_catalog()[row['facility']]['capacity'], 'facility_native_busy')
        row.update(status='using', used_at=now, version=row['version']+1)
        self._facility_write(row, verb)
        return key

    def _extra_boundaries(self):
        rows, _ = self._facility_replay()
        return [*super()._extra_boundaries(),
                *(r['end'] for r in rows.values() if r['status'] in LIVE and r['end'] > self.state['now'])]

    def _boundary(self):
        super()._boundary()
        self._facility_sync_native()
        rows, _ = self._facility_replay()
        for row in rows.values():
            if row['status'] in LIVE:
                if not self.state['actors'][row['actor']]['alive']:
                    self._facility_finish(row, 'released', 'death')
                elif row['end'] <= self.state['now']:
                    self._facility_finish(row, 'ended' if row['status'] == 'using' else 'expired', 'expiry')

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            rows, watchers = self._facility_replay()
            view['facilities'] = [dict(f, watching=watchers.get((actor, f['id']), False))
                                  for f in self._facility_catalog().values() if f['place'] == self._place(actor)]
            view['facility_reservations'] = deepcopy([r for r in rows.values() if r['actor'] == actor])
            private = [deepcopy(e) for e in self.state['events'] if e['kind'] in EVENTS and e['audience'] == [actor]]
            view['facility_notifications'] = [e for e in private if e['kind'] == NOTICE_EVENT]
            view['events'] = sorted([e for e in view['events'] if e['kind'] not in EVENTS] + private[-12:],
                                    key=lambda e: e['sequence'])
            active = next((r for r in view['facility_reservations'] if r['status'] == 'using'), None)
            if active:
                if not active.get('native_work'):
                    view['active_work'] = dict(id=active['id'], verb='facility_use', due=active['end'],
                                               effect='reservation_only')
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        previous = {}
        releases = {}
        catalog = self._facility_catalog()
        for e in self.state['events']:
            if e['kind'] not in EVENTS:
                continue
            if e['actor'] not in self.state['actors'] or e['audience'] != [e['actor']] or e['other'] is not None:
                raise ValueError('facility audience')
            if e['kind'] != EVENT:
                if e['facility'] not in catalog:
                    raise ValueError('facility origin')
                if e['kind'] == NOTICE_EVENT and releases.get(e['source_ref']) != (e['facility'], e['released_at']):
                    raise ValueError('facility release notice origin')
                continue
            r = e['reservation']
            old = previous.get(r['id'])
            if (r['actor'] != e['actor'] or r['facility'] not in catalog
                    or r['place'] != catalog[r['facility']]['place']
                    or r['effect'] not in ('reservation_only', 'native_work') or not integer(r['seconds'], 1, MAX_SECONDS)
                    or not integer(r['start']) or r['end'] != r['start']+r['seconds']):
                raise ValueError('facility reservation terms')
            if old is None:
                if (r['id'] != f'facility.{e["sequence"]}' or r['version'] != 1 or r['status'] != 'reserved'
                        or e['operation'] not in ('facility_reserve', 'facility_enqueue')
                        or r['created'] != e['at'] or not e['at'] <= r['start'] <= e['at']+MAX_WAIT_SECONDS):
                    raise ValueError('facility reservation origin')
                live = [v for v in previous.values() if v['status'] in LIVE]
                intervals = [(v['start'], v['end']) for v in live if v['facility'] == r['facility']]
                if (any(v['actor'] == r['actor'] and r['start'] < v['end'] and v['start'] < r['end'] for v in live)
                        or any(sum(a <= t < b for a, b in intervals) >= catalog[r['facility']]['capacity']
                               for t in {r['start'], *(a for a, b in intervals if r['start'] < a < r['end'])})):
                    raise ValueError('facility calendar capacity')
            else:
                immutable = ('id', 'actor', 'facility', 'place', 'seconds', 'start', 'end', 'created')
                if (any(r[k] != old[k] for k in immutable) or old['status'] not in LIVE
                        or r['version'] != old['version']+1):
                    raise ValueError('facility transition')
                if r['status'] == 'using':
                    promoted = (old['status'] == 'using' and not old.get('native_work')
                                and r.get('native_work') and e['operation'] in ('make', 'cultivation_study'))
                    if ((old['status'] != 'reserved' and not promoted)
                            or not r['start'] <= e['at'] < r['end'] or r['used_at'] != e['at']):
                        raise ValueError('facility use time')
                elif r['status'] in ('released', 'ended', 'expired'):
                    if (r['finished'] != e['at'] or
                            r['status'] in ('ended', 'expired') and e['operation'] != 'native_end' and
                            (e['at'] != r['end'] or (r['status'] == 'ended') != (old['status'] == 'using'))):
                        raise ValueError('facility end time')
                else:
                    raise ValueError('facility status')
            previous[r['id']] = r
            if r['status'] not in LIVE:
                releases[f'facility-event.{e["sequence"]}'] = (r['facility'], e['at'])


def options(view):
    """Actor-local choices only; generation never reserves or starts work."""
    if not view['self']['alive']:
        return
    at = view['at']
    for row in view.get('facility_reservations', ()):
        if row['status'] in LIVE and row['end'] > at:
            yield _row('facility_release', dict(reservation=row['id']), row['facility'], [row['id']])
            if row['status'] == 'reserved' and row['start'] <= at and not view.get('active_work'):
                if row['place'] == view.get('society', {}).get('location'):
                    yield _row('facility_use', dict(reservation=row['id']), row['facility'], [row['id']])
    for f in view.get('facilities', ()):
        verb = 'facility_unwatch' if f.get('watching') else 'facility_watch'
        yield _row(verb, dict(facility=f['id']), f['id'], [f['id']])
        if view.get('active_work'):
            continue
        if any(r['status'] in LIVE and r['end'] > at for r in view.get('facility_reservations', ())):
            continue
        for verb in ('facility_reserve', 'facility_enqueue'):
            seconds = 1200 if f['id'] == SCROLL else 600
            yield _row(verb, dict(facility=f['id'], seconds=seconds), f['id'], [f['id']])


def _row(verb, terms, target, refs):
    action = dict(verb=verb, terms=terms)
    return dict(key=_hash(action), action=action, target=target, objective='resources.facility_time',
                domain='facility', route=verb, evidence_refs=refs)
