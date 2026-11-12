"""Location-bound shelter duties for the player-founded aid stations."""

from copy import deepcopy

from .g1_execution import Rejected, integer, need
from .life_world_v60 import _Life
from .local_station_v64 import EVENT as STATION_EVENT
from .social_v54 import _hash


EVENT = 'StationShelterChanged'
REQUEST = 'station_shelter_request'
ASSIGN = 'station_shelter_assign'
REPLY = 'station_shelter_reply'
END = 'station_shelter_end'
TERMS = {REQUEST: {'station', 'seconds'}, ASSIGN: {'request', 'guard'},
         REPLY: {'request', 'decision'}, END: {'request'}}
OPEN = ('requested', 'assigned', 'active')


class _Duties:
    def __init__(self, world, cut):
        self.world = world
        self.life = _Life(world.state)
        self.rows, self.events, self.commands = {}, [], set()
        for event in world.state['events'][:cut]:
            actor, kind, seq, now = (event[k] for k in ('actor', 'kind', 'sequence', 'at'))
            changes_funding = kind == STATION_EVENT or (kind == 'SocialResponded' and event['decision'] == 'accept')
            if changes_funding:
                self.lapse(now, seq-1)
            if kind == EVENT:
                self.record(event)
            elif kind == 'LifeAction' and event['verb'] == 'life_invite_contest' and self.rows:
                need(not self.active(event['result']['players'][1], now, seq-1, 'guest'),
                     'station_shelter_protection_origin')
            elif kind == 'SocietyJobStarted' and event['job']['verb'] == 'travel':
                for row in self.rows.values():
                    if (row['state'] == 'active' and actor in (row['guest'], row['guard'])
                            and self.status(row, now, seq-1) == 'active'):
                        row.update(state='left', departure=actor, departure_event=seq)
            world._journal_event(self.life, event)
            if changes_funding or kind == 'Died':
                self.lapse(now, seq)

    def lapse(self, now, cut):
        for row in self.rows.values():
            if row['state'] in OPEN and self.status(row, now, cut) == 'lapsed':
                everyone = (row['guest'], row['steward'], row.get('guard'))
                row.update(state='lapsed', before_loss=row['state'], witnessed_loss=[p for p in everyone
                           if p is not None and self.there(p, row['place'])])

    def there(self, actor, place):
        return actor not in self.life.dead and actor not in self.life.travel and self.life.places.get(actor) == place

    def status(self, row, now, cut, *, truth=True):
        state = row['state']
        if state not in OPEN:
            return state
        if now >= row['until']:
            return 'expired'
        if truth:
            book = self.world._station_book(cut)
            station = book.groups[row['station']]
            if (book.status(station, now) != 'open' or station['office'] != row['office']
                    or row['guest'] in self.life.dead
                    or row.get('guard') is not None and row['guard'] not in book.members(station)):
                return 'lapsed'
        return state

    def active(self, actor, now, cut, role):
        return next((row for row in self.rows.values()
                     if row.get(role) == actor and row['state'] == 'active'
                     and self.there(row['guest'], row['place']) and self.there(row['guard'], row['place'])
                     and self.status(row, now, cut) == 'active'), None)

    def expected(self, actor, verb, terms, seq, now):
        need(verb in TERMS and set(terms) == TERMS[verb] and actor in self.life.places
             and actor not in self.life.dead, 'station_shelter_terms')
        book = self.world._station_book(seq-1)
        if verb == REQUEST:
            key = terms['station']
            station = book.groups.get(key) if isinstance(key, str) else None
            place = self.life.places[actor]
            pact = (next((row for row in book.pacts.values() if row['donor'] == key and book.live_pact(row, now)
                          and actor in book.members(book.groups[row['requester']])), None)
                    if station and place != 'guild' and actor not in book.members(station) else None)
            need(station and book.status(station, now) == 'open' and actor != station['holder']
                 and self.there(actor, place) and integer(terms['seconds'], 600, 3600)
                 and (place == 'guild' or actor in book.members(station) or pact)
                 and not any(row['guest'] == actor and self.status(row, now, seq-1) in OPEN
                             for row in self.rows.values()), 'station_shelter_request_unavailable')
            result = dict(id=f'station-shelter.{seq}', station=key, office=station['office'],
                          steward=station['holder'], guest=actor, place=place, until=now+terms['seconds'])
            if pact:
                result['pact'] = pact['id']
            return result, {actor, station['holder']}
        key = terms['request']
        row = self.rows.get(key) if isinstance(key, str) else None
        need(row is not None, 'station_shelter_request_unavailable')
        status = self.status(row, now, seq-1)
        peers = {row['guest'], row['steward']}
        if 'guard' in row:
            peers.add(row['guard'])
        if verb == ASSIGN:
            guard = terms['guard']
            station = book.groups[row['station']]
            need(actor == row['steward'] and self.life.local(actor) and status == 'requested'
                 and isinstance(guard, str) and guard not in peers and guard in book.members(station)
                 and not any(other.get('guard') == guard and self.status(other, now, seq-1) in ('assigned', 'active')
                             for other in self.rows.values()), 'station_shelter_assignment_unavailable')
            return dict(id=key, guard=guard), peers | {guard}
        if verb == REPLY:
            decision = terms['decision']
            need(actor == row.get('guard') and status == 'assigned' and decision in ('accept', 'decline')
                 and (decision == 'decline' or all(self.there(p, row['place']) for p in (actor, row['guest']))),
                 'station_shelter_reply_unavailable')
            return dict(id=key, decision=decision), peers
        need(actor in peers and status in OPEN, 'station_shelter_end_unavailable')
        return dict(id=key), peers

    def record(self, event):
        actor, verb, terms, seq, now, cid = (event[k] for k in
            ('actor', 'verb', 'terms', 'sequence', 'at', 'command_id'))
        result, audience = self.expected(actor, verb, terms, seq, now)
        ref = f'station-shelter-action.{seq}'
        need(event['result'] == result and event['audience'] == sorted(audience)
             and event['reference'] == ref and event['other'] is None and cid not in self.commands,
             'station_shelter_event_origin')
        self.world._command_origin(cid, actor, (verb,), terms, ref, now)
        key = result['id']
        if verb == REQUEST:
            self.rows[key] = dict(result, state='requested')
        elif verb == ASSIGN:
            self.rows[key].update(state='assigned', guard=result['guard'])
        elif verb == REPLY:
            self.rows[key]['state'] = 'active' if result['decision'] == 'accept' else 'declined'
        else:
            self.rows[key]['state'] = 'ended'
        self.commands.add(cid)
        self.events.append({k: v for k, v in event.items() if k != 'command_id'})

    def projection(self, actor, now, cut):
        rows = []
        for row in self.rows.values():
            if actor not in (row['guest'], row['steward'], row.get('guard')):
                continue
            # Away from the site, use the shared agreement and explicitly sent events.
            visible = {k: v for k, v in row.items()
                       if k not in ('state', 'departure', 'departure_event', 'before_loss', 'witnessed_loss')}
            there = self.there(actor, row['place'])
            status = self.status(row, now, cut, truth=there)
            if status == 'left' and not there and row['departure'] != actor:
                status = 'active' if now < row['until'] else 'expired'
            if row['state'] == 'lapsed' and not there and actor not in row['witnessed_loss']:
                status = row['before_loss'] if now < row['until'] else 'expired'
            rows.append(dict(visible, status=status))
        return deepcopy(dict(through=cut, requests=rows, events=[e for e in self.events if actor in e['audience']]))


class StationShelterWorldMixin:
    def _station_duties(self, cut=None, *, fresh=False):
        now = self.state['sequence']
        if fresh or cut is not None and cut != now:
            return _Duties(self, now if cut is None else cut)
        tail = self.state['events'][-1] if now else None
        state, previous, book = getattr(self, '_station_duty_cache', (None, None, None))
        if state is not self.state or previous is not tail:
            book = _Duties(self, now)
            self._station_duty_cache = (self.state, tail, book)
        return book

    def _busy(self, actor):
        return (super()._busy(actor) or bool(self._station_duties().active(
            actor, self.state['now'], self.state['sequence'], 'guard')))

    def _extra_boundaries(self):
        now = self.state['now']
        return [*super()._extra_boundaries(), *(row['until'] for row in self._station_duties().rows.values()
                                                if row['until'] > now)]

    def _apply(self, actor, verb, terms):
        cut, now = self.state['sequence'], self.state['now']
        if verb == 'life_invite_contest':
            need(not self._station_duties().active(terms.get('to'), now, cut, 'guest'), 'station_shelter_protected')
        if verb == 'org_shelter_reply' and terms.get('decision') == 'accept':
            need(not self._station_duties().active(actor, now, cut, 'guard'), 'station_guard_busy')
        if verb not in TERMS:
            return super()._apply(actor, verb, terms)
        if verb == REPLY and terms.get('decision') == 'accept':
            need(not self._busy(actor), 'station_guard_busy')
        book = self._station_duties(fresh=True)
        result, audience = book.expected(actor, verb, terms, cut+1, now)
        ref = f'station-shelter-action.{cut+1}'
        self._event(EVENT, actor, result=result, audience=sorted(audience), verb=verb, terms=terms,
                    reference=ref, command_id=self._pending_command[0])
        return ref

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            cut = self.state['sequence']
            layer = self._station_duties().projection(actor, view['at'], cut)
            view['station_shelter_v64'] = layer
            view['events'] = sorted([event for event in view['events'] if event['kind'] != EVENT]+layer['events'],
                                    key=lambda event: event['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                cut = self.state['sequence']
                ledgers = {cut: self._station_duties(cut, fresh=True)}
                need(all(cid in ledgers[cut].commands for cid, row in self.state['receipts'].items()
                         if row['request']['verb'] in TERMS and row['receipt']['accepted']), 'station_shelter_event_missing')
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    layer = view.get('station_shelter_v64')
                    events = [e for e in view.get('events', ()) if e['kind'] == EVENT]
                    if layer is None:
                        need(not events, 'station_shelter_projection_missing')
                        continue
                    through, at = layer['through'], view['at']
                    need(integer(through, 0, cut) and integer(at, 0, self.state['now']) and view['actor'] == actor
                         and (not through or self.state['events'][through-1]['at'] <= at), 'station_shelter_view_origin')
                    if through not in ledgers:
                        ledgers[through] = self._station_duties(through)
                    need(events == layer['events'] and layer == ledgers[through].projection(actor, at, through),
                         'station_shelter_private_projection')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('station shelter checkpoint: '+str(error)) from error


def options(view):
    layer = view.get('station_shelter_v64')
    if not layer or not view['self']['alive']:
        return []
    actor, place = view['actor'], view['society']['location']
    affiliations = view['local_station_v64']
    groups = {g['id']: g for g in affiliations['groups']}
    rows = []

    def add(verb, target, ref, **terms):
        action = dict(verb=verb, terms=terms)
        rows.append(dict(key=_hash(action), action=action, target=target, route=verb,
                         domain='organization', objective='agreement.resolve', evidence_refs=[ref]))

    live = [r for r in layer['requests'] if r['status'] in OPEN]
    if not any(row['guest'] == actor for row in live) and not any(
            job['verb'] == 'travel' for job in view['society']['jobs']):
        known = {g['id']: g['holder'] for g in affiliations['directory']}
        known.update({g['id']: g['holder'] for g in groups.values() if g['status'] == 'open'})
        for pact in affiliations['pacts']:
            if pact['status'] == 'accepted' and pact['requester'] in groups:
                known.setdefault(pact['donor'], pact['donor'])
        for station, holder in known.items():
            if holder != actor:
                add(REQUEST, holder, station, station=station, seconds=1200)
    for row in live:
        key, status = row['id'], row['status']
        if status == 'requested' and row['steward'] == actor and place == 'guild':
            group = groups.get(row['station'], {})
            for peer in group.get('members', ()):
                if peer not in (actor, row['guest']):
                    add(ASSIGN, peer, key, request=key, guard=peer)
        if status == 'assigned' and row.get('guard') == actor:
            if place == row['place'] and not (view.get('active_work') or view['life_v60']['busy']):
                add(REPLY, row['guest'], key, request=key, decision='accept')
            else:
                travel = [p['place'] for p in view['society']['opportunities'] if p['kind'] == 'travel']
                destination = row['place'] if row['place'] in travel else 'valley'
                if destination in travel and not view.get('active_work'):
                    add('travel', row['guest'], key, place=destination)
            add(REPLY, row['guest'], key, request=key, decision='decline')
        add(END, row['steward'] if actor != row['steward'] else row['guest'], key, request=key)
    return rows
