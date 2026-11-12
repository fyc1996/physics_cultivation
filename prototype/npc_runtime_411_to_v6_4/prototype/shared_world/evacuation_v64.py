"""Private escorted relocation using the native route, clock and gift ledger."""

from copy import deepcopy

from .g1_execution import Rejected, integer, need
from .social_v54 import _hash
from .social_v55 import PLACES


EVENT = 'EvacuationChanged'
REQUEST = 'evacuation_request'
REPLY = 'evacuation_reply'
MEET = 'evacuation_meet'
FINISH = 'evacuation_finish'
EXIT = 'evacuation_exit'
REPORT_CARE = 'evacuation_report_recovery'
VERBS = {REQUEST, REPLY, MEET, FINISH, EXIT, REPORT_CARE}
WATER = 'res.clean_water'


class _Evacuations:
    def __init__(self, world, through):
        self.world = world
        self.locations = dict.fromkeys(world.state['actors'], 'valley')
        self.dead, self.closed, self.commands = set(), set(), set()
        self.travelling, self.departures, self.arrivals = {}, {}, {}
        self.gifts, self.used_supply, self.cases, self.events = {}, set(), {}, {}
        self.wounds, self.recovering, self.recovered = {}, set(), {}
        for event in world.state['events'][:through]:
            kind, actor = event['kind'], event['actor']
            if kind == 'Died':
                self.dead.add(actor)
            elif kind == 'BacklashReceived':
                self.wounds[actor] = (f'wound.{event["attempt"]}', event['sequence'])
            elif kind == 'RecoveryStarted':
                self.recovering.add(actor)
            elif kind in ('RecoveryPaused', 'RecoveryCompleted'):
                self.recovering.discard(actor)
                if kind == 'RecoveryCompleted' and actor in self.wounds:
                    wound, _ = self.wounds.pop(actor)
                    self.recovered[wound] = event['sequence']
            elif kind == 'SocialContactEnded':
                self.closed.add(frozenset((actor, event['other'])))
            elif kind == 'SocietyJobStarted' and event['job']['verb'] == 'travel':
                key = event['work']
                self.travelling[actor] = key
                self.departures[key] = (self.locations[actor], event['sequence'])
            elif kind == 'SocietyJobEnded' and event['work'] == self.travelling.get(actor):
                job = world.state['social_v55']['history'][event['work']]
                self.travelling.pop(actor)
                if event['outcome'] == 'completed':
                    origin, started = self.departures[event['work']]
                    destination = job['terms']['place']
                    self.locations[actor] = destination
                    self.arrivals[actor] = dict(origin=origin, destination=destination, start=started,
                                                end=event['sequence'], seconds=job['ended']-job['started'])
            elif kind == 'SocialTransfer' and event['item'] == WATER:
                proposal = world.state['social_v54']['proposals'].get(event['reference'])
                if proposal and proposal['kind'] == 'gift':
                    self.gifts[event['sequence']] = event
            elif kind == EVENT:
                self.record(event)

    def status(self, case, at, *, personal=False):
        state = case['state']
        if state in ('requested', 'accepted', 'met'):
            if (frozenset(case['people']) in self.closed
                    or not personal and any(actor in self.dead for actor in case['people'])):
                return 'unavailable'
            if at >= case['due']:
                return 'expired'
        return state

    def there(self, actor, location):
        return self.locations.get(actor) == location and actor not in self.travelling

    def crossing(self, case, actor):
        row = self.arrivals.get(actor)
        if (row and case.get('meeting') and row['start'] > case['meeting']
                and row['origin'] == case['origin'] and row['destination'] == case['destination']
                and self.there(actor, case['destination'])):
            return row
        return None

    def supplies(self, case):
        return [seq for seq, event in self.gifts.items() if seq not in self.used_supply
                and case.get('meeting', float('inf')) < seq and event['quantity'] == case['water']
                and [event['other'], event['actor']] == case['people']]

    def result(self, actor, verb, terms, seq, at):
        need(actor in self.locations and actor not in self.dead and verb in VERBS, 'evacuation_actor')
        if verb == REQUEST:
            other, destination = terms.get('to'), terms.get('destination')
            origin = self.locations[actor]
            fields = {'to', 'destination', 'water', 'seconds'}
            care = 'care' in terms
            need(set(terms) == (fields | {'care'} if care else fields) and isinstance(other, str)
                 and other != actor and other in self.locations and other not in self.dead
                 and frozenset((actor, other)) not in self.closed and self.there(actor, origin)
                 and destination in PLACES[origin] and integer(terms['water'], 0, 1)
                 and integer(terms['seconds'], 600, 86400)
                 and not any(case['people'][0] == actor and self.status(case, at) in ('accepted', 'met', 'requested')
                             for case in self.cases.values()), 'evacuation_request_unavailable')
            result = dict(id=f'evacuation.{seq}', people=[actor, other], origin=origin, destination=destination,
                          water=terms['water'], due=at+terms['seconds'])
            if care:
                need(terms['care'] is True and destination == 'valley' and actor in self.wounds,
                     'evacuation_care_unavailable')
                wound, source = self.wounds[actor]
                result['injury'] = dict(id=wound, source=source)
            return other, result
        key = terms.get('evacuation')
        case = self.cases.get(key) if isinstance(key, str) else None
        need(case and actor in case['people'], 'evacuation_unavailable')
        other, = set(case['people']) - {actor}
        state = self.status(case, at)
        if verb == REPORT_CARE:
            wound = case.get('injury', {}).get('id')
            recovered = self.recovered.get(wound)
            need(set(terms) == {'evacuation'} and state == 'completed' and actor == case['people'][0]
                 and recovered and 'care_report' not in case and other not in self.dead
                 and frozenset(case['people']) not in self.closed, 'evacuation_recovery_report_unavailable')
            return other, dict(id=key, recovery_event=recovered)
        if verb == REPLY:
            need(set(terms) == {'evacuation', 'decision'} and state == 'requested'
                 and actor == case['people'][1] and terms['decision'] in ('accept', 'decline'), 'evacuation_reply_unavailable')
            return other, dict(id=key, decision=terms['decision'])
        if verb == EXIT:
            need(set(terms) == {'evacuation'} and state in ('requested', 'accepted', 'met'), 'evacuation_exit_unavailable')
            return other, dict(id=key)
        if verb == MEET:
            need(set(terms) == {'evacuation'} and state == 'accepted'
                 and all(self.there(p, case['origin']) for p in case['people']), 'evacuation_meeting_required')
            return other, dict(id=key)
        need(set(terms) == {'evacuation', 'supply'} and state == 'met', 'evacuation_finish_unavailable')
        legs = [self.crossing(case, p) for p in case['people']]
        need(all(legs), 'evacuation_actual_arrival_required')
        supply = terms['supply']
        need((case['water'] == 0 and supply is None) or (type(supply) is int and supply in self.supplies(case)),
             'evacuation_supply_required')
        return other, dict(id=key, arrivals={p: leg['end'] for p, leg in zip(case['people'], legs)},
                           travel_seconds={p: leg['seconds'] for p, leg in zip(case['people'], legs)}, supply=supply)

    def record(self, event):
        actor, verb, terms, at, seq, cid = (event[k] for k in ('actor', 'verb', 'terms', 'at', 'sequence', 'command_id'))
        other, result = self.result(actor, verb, terms, seq, at)
        ref = f'evacuation-action.{seq}'
        audience = sorted((actor, other))
        need(event['other'] == other and event['result'] == result and event['reference'] == ref
             and event['audience'] == audience and cid not in self.commands, 'evacuation_event_origin')
        self.world._command_origin(cid, actor, (verb,), terms, ref, at)
        key = result['id']
        if verb == REQUEST:
            self.cases[key] = dict(result, state='requested')
        elif verb == REPLY:
            self.cases[key]['state'] = 'accepted' if result['decision'] == 'accept' else 'declined'
        elif verb == MEET:
            self.cases[key].update(state='met', meeting=seq)
        elif verb == EXIT:
            self.cases[key]['state'] = 'withdrawn'
        elif verb == REPORT_CARE:
            self.cases[key]['care_report'] = result
        else:
            self.cases[key].update(state='completed', receipt=result)
            if result['supply'] is not None:
                self.used_supply.add(result['supply'])
        self.commands.add(cid)
        for person in audience:
            self.events.setdefault(person, []).append({k: v for k, v in event.items() if k != 'command_id'})

    def projection(self, actor, at, through):
        cases = []
        for case in self.cases.values():
            if actor not in case['people']:
                continue
            status = self.status(case, at, personal=True)
            row = dict({k: v for k, v in case.items() if k != 'state'}, status=status)
            if status == 'met':
                # Shared check-in and transfers are actual receipts delivered to both participants.
                row.update(own_arrival=self.crossing(case, actor), supplies=self.supplies(case))
            if 'injury' in case and actor == case['people'][0]:
                wound = case['injury']['id']
                recovered = self.recovered.get(wound)
                row['own_care'] = dict(status=('recovered' if recovered else
                                              'recovering' if actor in self.recovering else 'untreated'),
                                       recovery_event=recovered)
            cases.append(row)
        return deepcopy(dict(through=through, cases=cases, events=self.events.get(actor, [])))


class EvacuationWorldMixin:
    def _apply(self, actor, verb, terms):
        if verb not in VERBS:
            return super()._apply(actor, verb, terms)
        seq = self.state['sequence']+1
        other, result = _Evacuations(self, seq-1).result(actor, verb, terms, seq, self.state['now'])
        ref = f'evacuation-action.{seq}'
        self._event(EVENT, actor, other, verb=verb, terms=terms, result=result, reference=ref,
                    audience=sorted((actor, other)), command_id=self._pending_command[0])
        return ref

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            through = self.state['sequence']
            layer = _Evacuations(self, through).projection(actor, view['at'], through)
            view['evacuation_v64'] = layer
            view['events'] = sorted([e for e in view['events'] if e['kind'] != EVENT]+layer['events'],
                                    key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                cut = self.state['sequence']
                ledgers = {cut: _Evacuations(self, cut)}
                need(all(cid in ledgers[cut].commands for cid, row in self.state['receipts'].items()
                         if row['request']['verb'] in VERBS and row['receipt']['accepted']), 'evacuation_event_missing')
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    layer = view.get('evacuation_v64')
                    events = [e for e in view.get('events', ()) if e['kind'] == EVENT]
                    if layer is None:
                        need(not events, 'evacuation_projection_missing')
                        continue
                    through, at = layer['through'], view['at']
                    need(integer(through, 0, cut) and integer(at, 0, self.state['now']) and view['actor'] == actor
                         and (not through or self.state['events'][through-1]['at'] <= at), 'evacuation_view_origin')
                    if through not in ledgers:
                        ledgers[through] = _Evacuations(self, through)
                    need(events == layer['events'] and layer == ledgers[through].projection(actor, at, through),
                         'evacuation_private_projection')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('evacuation checkpoint: '+str(error)) from error


def options(view):
    layer = view.get('evacuation_v64')
    if not layer or not view['self']['alive']:
        return []
    actor = view['actor']
    place = view['society']['location']
    mobile = not (view['society']['jobs'] or view.get('active_work') or view['life_v60']['busy'])
    rows = []

    def add(verb, target, evidence=(), **terms):
        action = dict(verb=verb, terms=terms)
        rows.append(dict(key=_hash(action), action=action, target=target, route=verb,
                         domain='evacuation', objective='agreement.resolve', evidence_refs=list(evidence)))

    cases = [case for case in layer['cases'] if case['status'] in ('requested', 'accepted', 'met')]
    if mobile and not any(case['people'][0] == actor for case in cases):
        for peer in view['social']['contacts']:
            if any({actor, peer} == set(pair) for pair in view['interactions']['ended_contacts']):
                continue
            for destination in PLACES[place]:
                for water in (0, 1):
                    add(REQUEST, peer, to=peer, destination=destination, water=water, seconds=1800)
                    if destination == 'valley' and view.get('backlash_present'):
                        add(REQUEST, peer, to=peer, destination=destination, water=water, seconds=1800, care=True)
    for case in cases:
        key, state = case['id'], case['status']
        requester, helper = case['people']
        peer = requester if actor == helper else helper
        add(EXIT, peer, [key], evacuation=key)
        if state == 'requested':
            if actor == helper:
                for decision in ('accept', 'decline'):
                    add(REPLY, peer, [key], evacuation=key, decision=decision)
            continue
        if state == 'accepted' and place == case['origin'] and mobile:
            add(MEET, peer, [key], evacuation=key)
        goal = case['origin'] if state == 'accepted' else case['destination']
        if place != goal and mobile:
            add('travel', peer, [key], place=goal if goal in PLACES[place] else 'valley')
        if state == 'met':
            if case['water'] and not case['supplies'] and actor == helper:
                for lot in view['inventory']:
                    if lot['item'] == WATER and lot['quantity'] >= case['water']:
                        add('social_propose', peer, [key], to=peer, kind='gift', ttl=min(600, case['due']-view['at']),
                            terms=dict(lot=lot['id'], quantity=case['water']))
            if case['own_arrival']:
                for supply in (case['supplies'] if case['water'] else [None]):
                    add(FINISH, peer, [key], evacuation=key, supply=supply)
    if place == 'valley' and mobile and view.get('backlash_present') and view['self']['recovery_learned']:
        for case in layer['cases']:
            if case['status'] == 'completed' and case.get('own_care', {}).get('status') == 'untreated':
                add('recover', actor, [case['id'], case['injury']['id']])
    for case in layer['cases']:
        if (case['status'] == 'completed' and case.get('own_care', {}).get('status') == 'recovered'
                and 'care_report' not in case):
            add(REPORT_CARE, case['people'][1], [case['id']], evacuation=case['id'])
    return rows
