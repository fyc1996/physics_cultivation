"""Finite local route institutions, independent of the policy/runtime.

Compose LocalWorldMixin, LifeWorldMixin, InteractionWorldV61 (v60 also works).
No new state store or T0 resources: replay the existing events and receipts.

An office holder may announce a temporary charter for one outward valley edge.
Each pass permanently allocates PASS_GRAMS of actual sealed organizational
herbs as collateral. The herbs remain organizational property; allocation is
not biological consumption and expiration does not manufacture new capacity.
Travel already admitted continues, including when its pass expires in flight.

Commands: local_charter(destination, seconds), local_support(lot, quantity),
local_pass(charter), local_read_archive(record). All local events have explicit
audiences. local_v61.messages are real delivered events, not inferred news;
returning to a notice board delivers unread charter notices at the boundary.
Archive details require an actual local_read_archive command. Only current
guild visitors see current aggregate supply; elsewhere knowledge is memory.
"""
from collections import Counter, defaultdict
from copy import deepcopy

from .cultivation_world_v57 import DUTY_GRAMS, HERB, SECT
from .g1_execution import Rejected, integer, need
from .open_work import current_work
from .social_v54 import DAY, _hash
from .social_v55 import PLACES

__all__ = ['LocalWorldMixin', 'SOCIAL_VERBS', 'options']

SCHEMA = 'local-world/0.6.1'
PASS_GRAMS = 2
PASS_SECONDS = 1800
MAX_WINDOW = 7 * DAY
SOCIAL_VERBS = frozenset()
EVENTS = {
    'local_charter': 'LocalCharterAnnounced',
    'local_support': 'LocalSupplyContributed',
    'local_pass': 'LocalPassGranted',
    'local_read_archive': 'LocalArchiveRead',
}
NOTICE = 'LocalNoticeDelivered'
PASS_EXPIRED = 'LocalPassExpired'
CHARTER_EXPIRED = 'LocalCharterExpired'
LOCAL_EVENTS = frozenset(EVENTS.values()) | {NOTICE, PASS_EXPIRED, CHARTER_EXPIRED}
TERMS = {
    'local_charter': {'destination', 'seconds'},
    'local_support': {'lot', 'quantity'},
    'local_pass': {'charter'},
    'local_read_archive': {'record'},
}
BOARDS = {'guild', 'valley'}


def _id(sequence):
    return f'local.{sequence}'


def _clean(event):
    return {k: deepcopy(v) for k, v in event.items() if k != 'command_id'}


def _event(kind, actor, result, audience, at, sequence, cid=None):
    row = dict(kind=kind, actor=actor, other=None, result=deepcopy(result),
               audience=sorted(set(audience)), at=at, sequence=sequence)
    if cid is not None:
        row['command_id'] = cid
    return row


def _terms(verb, terms, at):
    need(set(terms) == TERMS[verb], 'local_terms')
    if verb == 'local_charter':
        need(isinstance(terms['destination'], str) and terms['destination'] in PLACES['valley'],
             'local_destination')
        need(integer(terms['seconds'], 1, min(MAX_WINDOW, 2**63 - 1 - at)), 'local_duration')
    elif verb == 'local_support':
        need(isinstance(terms['lot'], str) and integer(terms['quantity'], 1, 1000000), 'local_supply_terms')
    else:
        need(all(isinstance(v, str) for v in terms.values()), 'local_terms')


def _support_id(cid, actor, terms):
    native = dict(organization=SECT, lot=terms['lot'], quantity=terms['quantity'])
    return 'v54.native.' + _hash([cid, 'local-support', actor, 'organization_contribute', native])


class _Ledger:
    """Replay-only state; never trusted as a persisted or cached authority."""
    def __init__(self, world):
        self.world = world
        self.state = world.state
        self.places = dict.fromkeys(self.state['actors'], 'valley')
        self.travel = {}
        self.closed = {}
        self.dead = set()
        self.members = {}
        self.office = None
        self.stock = {}
        self.allocated = Counter()
        self.charters = {}
        self.passes = {}
        self.visible = defaultdict(list)
        self.known = defaultdict(list)
        self.read = defaultdict(list)
        self.commands = set()
        self.last_at = None

    def present(self, actor, places):
        return (actor not in self.dead and self.places[actor] in places
                and actor not in self.travel and actor not in self.closed)

    def witnesses(self, places):
        return [a for a in sorted(self.places) if self.present(a, places)]

    def holder(self):
        return self.office if self.office in self.members and self.office not in self.dead else None

    def qualified(self, actor):
        return self.members.get(actor, 0) >= DUTY_GRAMS

    def available(self, at):
        return [(key, row['quantity'] - self.allocated[key]) for key, row in self.stock.items()
                if row['effective'] and (row['expires'] is None or at < row['expires'])
                and row['quantity'] > self.allocated[key]]

    def active_charter(self, destination, at):
        return next((c for c in self.charters.values() if c['destination'] == destination
                     and at < c['until'] and not c['expired']), None)

    def permit(self, actor, charter, at):
        return next((p for p in self.passes.values() if p['holder'] == actor
                     and p['charter'] == charter and at < p['until'] and not p['expired']), None)

    def check_route(self, actor, destination, at):
        if self.places[actor] == 'valley':
            charter = self.active_charter(destination, at)
            need(not charter or self.permit(actor, charter['id'], at), 'local_pass_required')

    @staticmethod
    def record(charter):
        return {k: deepcopy(v) for k, v in charter.items() if k != 'expired'}

    def action(self, actor, verb, terms, cid, at, sequence):
        _terms(verb, terms, at)
        need(actor in self.places and actor not in self.dead, 'local_actor_unavailable')
        key = _id(sequence)
        result = dict(id=key, at=at)
        audience = [actor]
        if verb == 'local_charter':
            need(self.present(actor, {'guild'}) and self.holder() == actor and self.qualified(actor),
                 'local_office_required')
            destination = terms['destination']
            need(self.active_charter(destination, at) is None, 'local_charter_active')
            capacity = sum(n for _, n in self.available(at))
            need(capacity >= PASS_GRAMS, 'local_supply_empty')
            result.update(issuer=actor, organization=SECT, origin='valley', destination=destination,
                          until=at + terms['seconds'], pass_seconds=PASS_SECONDS,
                          grams_per_pass=PASS_GRAMS, announced_supply_grams=capacity)
            self.charters[key] = dict(result, expired=False)
            audience = self.witnesses(BOARDS)
        elif verb == 'local_support':
            need(self.present(actor, {'guild'}) and actor in self.members, 'local_member_required')
            native_id = _support_id(cid, actor, terms)
            # The actual contribution must be the immediately preceding native
            # event, at the same time, bound to an accepted child receipt.
            previous = self.state['events'][sequence - 2]
            native_terms = dict(organization=SECT, lot=terms['lot'], quantity=terms['quantity'])
            need(previous['kind'] == 'SocietyOrganization' and previous['verb'] == 'organization_contribute'
                 and previous['actor'] == actor and previous['at'] == at
                 and previous['command_id'] == native_id and previous['terms'] == native_terms,
                 'local_supply_origin')
            self.world._command_origin(native_id, actor, ('organization_contribute',), native_terms, SECT, at)
            sealed = 'society-escrow.' + str(previous['sequence'])
            need(sealed in self.stock, 'local_herbs_required')
            result.update(contribution=previous['sequence'], escrow=sealed, quantity=terms['quantity'])
            audience = self.witnesses({'guild'})
        elif verb == 'local_pass':
            charter = self.charters.get(terms['charter'])
            need(self.present(actor, BOARDS) and charter and charter['id'] in self.known[actor]
                 and self.active_charter(charter['destination'], at) is charter,
                 'local_charter_unavailable')
            need(not self.permit(actor, charter['id'], at), 'local_pass_active')
            remaining, backing = PASS_GRAMS, []
            until = min(at + PASS_SECONDS, charter['until'])
            for sealed, capacity in self.available(at):
                quantity = min(capacity, remaining)
                backing.append(dict(escrow=sealed, quantity=quantity))
                expiry = self.stock[sealed]['expires']
                if expiry is not None:
                    until = min(until, expiry)
                remaining -= quantity
                if not remaining:
                    break
            need(remaining == 0 and until > at, 'local_supply_empty')
            for row in backing:
                self.allocated[row['escrow']] += row['quantity']
            result.update(holder=actor, charter=charter['id'], until=until, backing=backing)
            self.passes[key] = dict(result, expired=False)
        else:
            record = terms['record']
            need(self.present(actor, {'guild'}) and record in self.charters and record not in self.read[actor],
                 'local_archive_unavailable')
            result['record'] = self.record(self.charters[record])
            self.read[actor].append(record)
            if record not in self.known[actor]:
                self.known[actor].append(record)
        return _event(EVENTS[verb], actor, result, audience, at, sequence, cid)

    def notice(self, actor, at, sequence):
        need(self.present(actor, BOARDS), 'local_notice_location')
        records = [self.record(c) for key, c in self.charters.items() if key not in self.known[actor]]
        need(records, 'local_notice_empty')
        return _event(NOTICE, actor, dict(records=records, place=self.places[actor]), [actor], at, sequence)

    def expire(self, kind, key, at, sequence):
        store = self.passes if kind == PASS_EXPIRED else self.charters
        row = store[key]
        need(not row['expired'] and at == row['until'], 'local_expiry_time')
        row['expired'] = True
        if kind == PASS_EXPIRED:
            actor, audience = row['holder'], [row['holder']]
        else:
            actor = row['issuer']
            audience = [a for a in self.witnesses(BOARDS) if key in self.known[a]]
        return _event(kind, actor, dict(reference=key, until=row['until']), audience, at, sequence)

    def ingest(self, event):
        kind, actor, at, seq = (event[k] for k in ('kind', 'actor', 'at', 'sequence'))
        need(integer(at) and (self.last_at is None or at >= self.last_at), 'local_event_time')
        self.last_at = at
        need(not kind.startswith('Local') or kind in LOCAL_EVENTS, 'local_event_kind')
        if kind in LOCAL_EVENTS:
            if kind in EVENTS.values():
                cid = event['command_id']
                receipt = self.state['receipts'].get(cid)
                if receipt is None:
                    pending = self.world._pending_command
                    need(pending and pending[0] == cid, 'local_receipt_missing')
                    _, issuer, verb, terms = pending
                else:
                    issuer, verb, terms = (receipt['request'][k] for k in ('actor', 'verb', 'terms'))
                need(cid not in self.commands and issuer == actor and EVENTS.get(verb) == kind,
                     'local_command_origin')
                expected = self.action(actor, verb, terms, cid, at, seq)
                self.world._command_origin(cid, actor, (verb,), terms, expected['result']['id'], at)
                self.commands.add(cid)
            elif kind == NOTICE:
                expected = self.notice(actor, at, seq)
            else:
                expected = self.expire(kind, event['result']['reference'], at, seq)
            need(event == expected, 'local_event_payload')
            for person in event['audience']:
                self.visible[person].append(event)
                if kind == EVENTS['local_charter']:
                    self.known[person].append(event['result']['id'])
                elif kind == NOTICE:
                    self.known[person].extend(r['id'] for r in event['result']['records'])
            return
        if kind == 'Died':
            self.dead.add(actor)
        elif kind == 'SocietyOrganization' and event['organization'] == SECT:
            verb, terms = event['verb'], event['terms']
            if verb == 'organization_join':
                self.members[actor] = 0
            elif verb == 'organization_leave':
                del self.members[actor]
                if self.office == actor:
                    self.office = None
            else:
                self.world._command_origin(event['command_id'], actor, (verb,), terms, SECT, at)
                lot = self.state['lots'][terms['lot']]
                if lot['item'] == HERB:
                    self.members[actor] += terms['quantity']
                    sealed = 'society-escrow.' + str(seq)
                    entry = self.state['social_v55']['escrow'][sealed]
                    custody = self.state['lots'][sealed]
                    need(entry['source'] == lot['id'] and entry['contributor'] == actor
                         and entry['quantity'] == terms['quantity'] == custody['quantity']
                         and entry['organization'] == SECT and custody['owner'] == entry['custodian'],
                         'local_supply_custody')
                    self.stock[sealed] = dict(quantity=terms['quantity'], effective=lot['effective'],
                                              expires=lot['expires'])
        elif kind == 'LifeAction':
            if event['verb'] in ('life_claim_office', 'life_accept_handover'):
                self.office = event['result']['holder']
            elif event['verb'] == 'life_retreat':
                self.closed[actor] = event['result']['work']
        elif kind == 'PreparationEnded' and self.closed.get(actor) == event['work']:
            del self.closed[actor]
        elif kind == 'SocietyJobStarted' and event['job']['verb'] == 'travel':
            self.check_route(actor, event['job']['terms']['place'], at)
            self.travel[actor] = event['job']
        elif kind == 'SocietyJobEnded' and actor in self.travel:
            job = self.travel.pop(actor)
            if event['outcome'] == 'completed':
                self.places[actor] = job['terms']['place']

    def projection(self, actor, at, through, busy):
        local = self.present(actor, {'guild'})
        known = [self.charters[key] for key in self.known.get(actor, ())]
        charters = [dict(self.record(c), status='active' if at < c['until'] else 'expired') for c in known]
        passes = [dict(self.record(p), status='active' if at < p['until'] else 'expired')
                  for p in self.passes.values() if p['holder'] == actor]
        routes = []
        for charter in known:
            if at >= charter['until']:
                continue
            permit = self.permit(actor, charter['id'], at)
            routes.append(dict(origin=charter['origin'], destination=charter['destination'],
                               charter=charter['id'], requires_pass=True, allowed=bool(permit),
                               permit=permit['id'] if permit else None,
                               until=permit['until'] if permit else charter['until'],
                               dependency=None if permit else dict(verb='local_pass', terms=dict(charter=charter['id']))))
        return deepcopy(dict(
            schema=SCHEMA, through=through, busy=busy, local=local,
            can_charter=local and self.holder() == actor and self.qualified(actor),
            member=actor in self.members, charters=charters, passes=passes, route_access=routes,
            supply=dict(available_grams=sum(n for _, n in self.available(at)),
                        allocated_grams=sum(self.allocated.values()), grams_per_pass=PASS_GRAMS,
                        use='sealed_collateral_permanent_allocation') if local else None,
            archive_index=[key for key in self.charters if key not in self.read.get(actor, ())] if local else [],
            archive=[self.record(self.charters[key]) for key in self.read.get(actor, ())],
            messages=[_clean(e) for e in self.visible.get(actor, ()) if e['kind'] == NOTICE],
            events=[_clean(e) for e in self.visible.get(actor, ())],
        ))


class LocalWorldMixin:
    """Cooperative authority; does not own or rewrite plans or physical work."""
    def _local_index(self, through=None):
        ledger = _Ledger(self)
        events = self.state['events']
        for event in events if through is None else events[:through]:
            ledger.ingest(event)
        return ledger

    def _apply(self, actor, verb, terms):
        if verb not in TERMS:
            if verb == 'travel' and isinstance(terms.get('place'), str) and actor in self.state['actors']:
                self._local_index().check_route(actor, terms['place'], self.state['now'])
            reference = super()._apply(actor, verb, terms)
            if verb == 'cancel':
                self._deliver_local_notices()
            return reference
        _terms(verb, terms, self.state['now'])
        need(actor in self.state['actors'] and self.state['actors'][actor]['alive'], 'local_actor_unavailable')
        need(not self._busy(actor), 'actor_busy')
        if verb == 'local_support':
            lot = self.state['lots'].get(terms['lot'])
            need(lot and lot['item'] == HERB, 'local_herbs_required')
            self._native_command(actor, 'organization_contribute',
                                 dict(organization=SECT, **terms), 'local-support')
        ledger, s = self._local_index(), self.state
        event = ledger.action(actor, verb, terms, self._pending_command[0], s['now'], s['sequence'] + 1)
        self._append_local(event)
        return event['result']['id']

    def _append_local(self, event):
        self._event(**{k: v for k, v in event.items() if k not in ('at', 'sequence')})

    def _extra_boundaries(self):
        ledger, now = self._local_index(), self.state['now']
        return [*super()._extra_boundaries(),
                *(row['until'] for store in (ledger.charters, ledger.passes) for row in store.values()
                  if not row['expired'] and row['until'] > now)]

    def _boundary(self):
        super()._boundary()
        ledger, s = self._local_index(), self.state
        for kind, store in ((PASS_EXPIRED, ledger.passes), (CHARTER_EXPIRED, ledger.charters)):
            for key, row in store.items():
                if not row['expired'] and row['until'] == s['now']:
                    self._append_local(ledger.expire(kind, key, s['now'], s['sequence'] + 1))
        self._deliver_local_notices()

    def _deliver_local_notices(self):
        ledger, s = self._local_index(), self.state
        for actor in ledger.witnesses(BOARDS):
            if any(key not in ledger.known[actor] for key in ledger.charters):
                self._append_local(ledger.notice(actor, s['now'], s['sequence'] + 1))

    def validate(self):
        super().validate()
        with self._lock:
            try:
                self._validate_local()
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('v61 local save: ' + str(error)) from error

    def _validate_local(self):
        ledger, s = self._local_index(), self.state
        need(all(cid in ledger.commands for cid, row in s['receipts'].items()
                 if row['receipt']['accepted'] and row['request']['verb'] in TERMS), 'local_event_missing')
        need(all(row['expired'] or row['until'] > s['now']
                 for store in (ledger.charters, ledger.passes) for row in store.values()), 'local_expiry_missing')
        need(all(set(ledger.charters) <= set(ledger.known[a]) for a in ledger.witnesses(BOARDS)),
             'local_return_notice_missing')
        # K may be stale or from v60. Rebuild its exact event prefix, including
        # same-time order, instead of accepting current truth as past knowledge.
        observations = []
        for actor, person in s['actors'].items():
            view = person['K'] or {}
            layer = view.get('local_v61')
            if layer is None:
                need(not any(e['kind'] in LOCAL_EVENTS for e in view.get('events', ())), 'local_projection_missing')
                continue
            through = layer['through']
            need(integer(through, 0, s['sequence']) and view['actor'] == actor
                 and view['at'] <= s['now'], 'local_view_origin')
            need(not through or s['events'][through - 1]['at'] <= view['at'], 'local_view_future')
            observations.append((through, actor, view, layer))

        historical = _Ledger(self)
        cursor = 0
        for through, actor, view, layer in sorted(observations):
            for index in range(cursor, through):
                historical.ingest(s['events'][index])
            cursor = through
            busy = bool(view.get('active_work') or current_work(view))
            need(layer == historical.projection(actor, view['at'], through, busy), 'local_private_projection')
            need([e for e in view['events'] if e['kind'] in LOCAL_EVENTS] == layer['events'],
                 'local_private_events')

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            ledger = self._local_index()
            busy = bool(view.get('active_work') or current_work(view))
            layer = ledger.projection(actor, view['at'], self.state['sequence'], busy)
            view['local_v61'] = layer
            view['events'] = sorted([e for e in view['events'] if e['kind'] not in LOCAL_EVENTS]
                                    + deepcopy(layer['events']), key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view


def options(view):
    """Candidates use only this actor's delivered observation, never world truth."""
    layer = view.get('local_v61')
    if not layer or not view['self']['alive'] or layer['busy']:
        return []
    rows = []

    def add(verb, target, objective, route, terms, **facts):
        rows.append(dict(action=dict(verb=verb, terms=terms), objective=objective,
                         route=route, domain='local_v61', target=target, facts54=facts))

    at = view['at']
    if layer['can_charter'] and layer['supply']['available_grams'] >= PASS_GRAMS:
        for destination in PLACES['valley']:
            if not any(c['destination'] == destination and at < c['until'] for c in layer['charters']):
                add('local_charter', destination, 'organization.belong', 'charter',
                    dict(destination=destination, seconds=DAY), commitment=1.)
    if layer['local']:
        for record in layer['archive_index']:
            add('local_read_archive', record, 'relationships.exchange', 'read_archive', dict(record=record), inform=1.)
        if layer['member']:
            listed = {o['lot'] for o in view.get('offers', ()) if o['status'] == 'open' and o['maker'] == view['actor']}
            for lot in view['inventory']:
                if lot['item'] == HERB and lot['quantity'] >= PASS_GRAMS and lot['id'] not in listed:
                    add('local_support', SECT, 'organization.belong', 'support',
                        dict(lot=lot['id'], quantity=min(DUTY_GRAMS, lot['quantity'])),
                        contribution=1., material=PASS_GRAMS / DUTY_GRAMS)
    if view['society']['location'] in BOARDS:
        for charter in layer['charters']:
            if at >= charter['until'] or any(p['charter'] == charter['id'] and at < p['until'] for p in layer['passes']):
                continue
            # Away from the guild the pool may have changed since the notice.
            # Attempting a pass is an honest uncertain option, not global stock.
            if layer['supply'] is None or layer['supply']['available_grams'] >= PASS_GRAMS:
                add('local_pass', charter['id'], 'exploration.discover', 'local_pass',
                    dict(charter=charter['id']), permission=1., time=PASS_SECONDS / DAY)
    return deepcopy(rows)
