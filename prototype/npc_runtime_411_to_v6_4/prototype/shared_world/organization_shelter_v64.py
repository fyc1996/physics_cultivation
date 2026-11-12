"""Guild shelter backed by organizational stores and a consenting guard."""
from copy import deepcopy

from .cultivation_world_v57 import SECT
from .g1_execution import Rejected, integer, need
from .life_world_v60 import _Life
from .social_v54 import _hash


EVENT = 'OrganizationShelter'
SUPPLY = 'res.clean_water'
TERMS = {
    'org_shelter_contribute': {'lot', 'quantity'}, 'org_shelter_request': {'seconds'},
    'org_shelter_assign': {'request', 'guard'}, 'org_shelter_reply': {'request', 'decision'},
    'org_shelter_end': {'request'},
}
OPEN = ('requested', 'assigned', 'active')


class _Shelter:
    def __init__(self, world, through):
        self.world = world
        self.life = _Life(world.state)
        self.requests = {}
        self.commands = set()
        self.stores = []
        self.events = []
        self.previous = None
        for event in world.state['events'][:through]:
            actor, verb, kind = event['actor'], event.get('verb'), event['kind']
            if kind == EVENT:
                self.record(event)
            if kind == 'LifeAction' and verb == 'life_invite_contest':
                target = event['result']['players'][1]
                need(not self.active(target, event['at'], 'member'), 'shelter_protection_origin')
            if (kind == 'Died' or (kind == 'SocietyOrganization' and verb == 'organization_leave'
                                   and event['organization'] == SECT)
                    or (kind == 'SocietyJobStarted' and event['job']['verb'] == 'travel')):
                for row in self.requests.values():
                    if actor in (row['member'], row.get('guard')) and self.status(row, event['at']) in OPEN:
                        row['closed'] = 'interrupted'
            world._journal_event(self.life, event)
            self.previous = event

    def status(self, row, now):
        if row.get('closed'):
            return row['closed']
        if now >= row['until']:
            return 'ended' if row.get('started') is not None else 'expired'
        if row.get('started') is not None:
            return 'active'
        if row.get('guard') and (self.life.holder() != row['steward']
                                 or self.life.office['id'] != row['office']):
            return 'unavailable'
        return 'assigned' if row.get('guard') else 'requested'

    def active(self, actor, now, role):
        return next((r for r in self.requests.values() if r.get(role) == actor
                     and self.status(r, now) == 'active'), None)

    def local_member(self, actor):
        return self.life.local(actor) and actor in self.life.members and actor not in self.life.dead

    def budget(self, now):
        total = sum(row['quantity'] for row in self.stores)
        spent = sum(row.get('started') is not None for row in self.requests.values())
        reserved = sum(self.status(row, now) == 'assigned' for row in self.requests.values())
        return dict(contributed=total, spent=spent, reserved=reserved, available=total-spent-reserved)

    def record(self, event):
        who, verb, terms, now, ref, cid = (event[k] for k in
            ('actor', 'verb', 'terms', 'at', 'reference', 'command_id'))
        need(verb in TERMS and set(terms) == TERMS[verb] and cid not in self.commands,
             'shelter_receipt')
        holder = self.life.holder()
        others = [who]
        if verb == 'org_shelter_contribute':
            need(self.local_member(who) and integer(terms['quantity'], 1, 10000), 'shelter_contribution')
            previous = self.previous
            native = dict(organization=SECT, **terms)
            child = 'v54.native.' + _hash([cid, 'shelter-stock', who, 'organization_contribute', native])
            need(previous and previous['kind'] == 'SocietyOrganization'
                 and previous['verb'] == 'organization_contribute' and previous['actor'] == who
                 and previous['terms'] == native and previous['command_id'] == child
                 and previous['at'] == now and ref == f'society-escrow.{previous["sequence"]}',
                 'shelter_stock_origin')
            self.world._command_origin(child, who, ('organization_contribute',), native, SECT, now)
            need(self.world.state['lots'][ref]['item'] == SUPPLY, 'shelter_stock_item')
            self.stores.append(dict(lot=ref, quantity=terms['quantity']))
        elif verb == 'org_shelter_request':
            need(self.local_member(who) and holder is not None and who != holder
                 and integer(terms['seconds'], 120, 3600) and ref == f'shelter.{event["sequence"]}'
                 and not any(row['member'] == who and self.status(row, now) in OPEN
                             for row in self.requests.values()), 'shelter_request')
            others.append(holder)
            self.requests[ref] = dict(id=ref, member=who, steward=holder, until=now+terms['seconds'])
        else:
            row = self.requests.get(ref)
            need(row and terms['request'] == ref, 'shelter_request')
            status = self.status(row, now)
            if verb == 'org_shelter_assign':
                guard = terms['guard']
                need(who == holder and self.local_member(who) and status == 'requested'
                     and isinstance(guard, str) and guard not in (who, row['member'])
                     and self.local_member(guard) and self.local_member(row['member'])
                     and not any(r.get('guard') == guard and self.status(r, now) in ('assigned', 'active')
                                 for r in self.requests.values())
                     and self.budget(now)['available'] >= 1, 'shelter_assignment')
                row.update(steward=holder, office=self.life.office['id'], guard=guard)
            elif verb == 'org_shelter_reply':
                decision = terms['decision']
                need(status == 'assigned' and who == row['guard'] and decision in ('accept', 'decline'),
                     'shelter_response')
                if decision == 'accept':
                    need(self.local_member(who) and self.local_member(row['member']), 'shelter_not_local')
                    row['started'] = now
                else:
                    row['closed'] = 'declined'
            else:
                need(status in OPEN and who in (row['member'], row.get('guard'), holder), 'shelter_end')
                row['closed'] = 'ended'
            others.extend(p for p in (row['member'], row['steward'], row.get('guard')) if p is not None)
        need(event['audience'] == sorted(set(others)), 'shelter_audience')
        self.world._command_origin(cid, who, (verb,), terms, ref, now)
        self.commands.add(cid)
        self.events.append(event)

    def projection(self, actor, now, through):
        holder = self.life.holder()
        rows = [dict(r, status=self.status(r, now)) for r in self.requests.values()
                if actor in (r['member'], r.get('guard'), r['steward'])
                or actor == holder and self.status(r, now) == 'requested']
        visible = [{k: v for k, v in event.items() if k != 'command_id'} for event in self.events
                   if actor in event['audience']]
        return deepcopy(dict(through=through, requests=rows, events=visible,
            protected=self.active(actor, now, 'member') is not None,
            duty=self.active(actor, now, 'guard'),
            budget=self.budget(now) if actor == holder else None,
            request_to=holder if holder != actor and self.local_member(actor) else None,
            guards=sorted(other for other in self.life.members if other != actor and self.local_member(other))
                   if holder == actor and self.local_member(actor) else []))


class ShelterWorldMixin:
    def _shelter(self, cut=None, *, fresh=False):
        sequence = self.state['sequence']
        cut = sequence if cut is None else cut
        if fresh or cut != sequence:
            return _Shelter(self, cut)
        tail = self.state['events'][-1] if cut else None
        state, event, book = getattr(self, '_shelter_cache', (None, None, None))
        if state is not self.state or event is not tail:
            book = _Shelter(self, cut)
            self._shelter_cache = (self.state, tail, book)
        return book

    def _busy(self, actor):
        return (super()._busy(actor)
                or bool(self._shelter().active(actor, self.state['now'], 'guard')))

    def _extra_boundaries(self):
        now = self.state['now']
        return [*super()._extra_boundaries(), *(r['until'] for r in self._shelter().requests.values()
                                               if r['until'] > now)]

    def _apply(self, actor, verb, terms):
        if verb == 'life_invite_contest':
            need(not self._shelter().active(terms.get('to'), self.state['now'], 'member'),
                 'guild_shelter_protected')
        if verb not in TERMS:
            return super()._apply(actor, verb, terms)
        need(set(terms) == TERMS[verb] and self.state['actors'].get(actor, {}).get('alive'), 'shelter_terms')
        book = self._shelter(fresh=True)
        now = self.state['now']
        holder = book.life.holder()
        if verb == 'org_shelter_contribute':
            lot = self.state['lots'].get(terms['lot']) if isinstance(terms['lot'], str) else None
            need(book.local_member(actor) and lot and lot['item'] == SUPPLY
                 and integer(terms['quantity'], 1, 10000), 'shelter_contribution')
            self._native_command(actor, 'organization_contribute', dict(organization=SECT, **terms), 'shelter-stock')
            ref = f'society-escrow.{self.state["sequence"]}'
            peers = {actor}
            book = self._shelter(fresh=True)
        elif verb == 'org_shelter_request':
            need(holder is not None, 'shelter_request')
            ref = f'shelter.{self.state["sequence"]+1}'
            peers = {actor, holder}
        else:
            ref = terms['request']
            row = book.requests.get(ref) if isinstance(ref, str) else None
            need(row is not None, 'shelter_request')
            if verb == 'org_shelter_assign':
                guard = terms['guard']
                need(isinstance(guard, str) and guard in self.state['actors'] and not self._busy(guard),
                     'shelter_guard_busy')
                peers = {actor, guard, row['member']}
            else:
                if verb == 'org_shelter_reply' and terms['decision'] == 'accept':
                    need(not self._busy(actor), 'shelter_guard_busy')
                peers = {actor, row['member'], row['steward'], row.get('guard')} - {None}
        fields = dict(verb=verb, terms=terms, reference=ref, audience=sorted(peers),
                      command_id=self._pending_command[0])
        book.record(dict(kind=EVENT, actor=actor, other=None, at=now,
                         sequence=self.state['sequence']+1, **fields))
        self._event(EVENT, actor, **fields)
        return ref

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            cut = self.state['sequence']
            layer = self._shelter(cut).projection(actor, view['at'], cut)
            view['organization_shelter_v64'] = layer
            view['events'] = sorted([e for e in view['events'] if e['kind'] != EVENT]+layer['events'],
                                    key=lambda event: event['sequence'])
            if layer['duty']:
                duty = layer['duty']
                view['active_work'] = dict(id=duty['id'], verb='org_shelter_duty',
                                           started=duty['started'], due=duty['until'])
                view['local_v61']['busy'] = True
                view['life_v60']['busy'] = True
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                now, cut = self.state['now'], self.state['sequence']
                history = {cut: self._shelter(cut, fresh=True)}
                need(history[cut].budget(now)['available'] >= 0, 'shelter_overdrawn')
                need(all(cid in history[cut].commands for cid, row in self.state['receipts'].items()
                         if row['receipt']['accepted'] and row['request']['verb'] in TERMS), 'shelter_event_missing')
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    events = [e for e in view.get('events', ()) if e['kind'] == EVENT]
                    layer = view.get('organization_shelter_v64')
                    if layer is None:
                        need(not events, 'shelter_projection_missing')
                        continue
                    at, through = view['at'], layer['through']
                    need(integer(through, 0, cut) and integer(at, 0, now) and view['actor'] == actor
                         and (not through or self.state['events'][through-1]['at'] <= at), 'shelter_projection_origin')
                    if through not in history:
                        history[through] = self._shelter(through)
                    need(events == layer['events'] and layer == history[through].projection(actor, at, through),
                         'shelter_private_projection')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('organization shelter checkpoint: '+str(error)) from error


def options(view):
    layer = view.get('organization_shelter_v64')
    if not layer or not view['self']['alive']:
        return []
    actor = view['actor']
    rows = []

    def add(verb, target, refs=(), **terms):
        action = dict(verb=verb, terms=terms)
        rows.append(dict(key=_hash(action), action=action, target=target, route=verb,
                         objective='recovery.restore', domain='organization', evidence_refs=list(refs)))

    here = view['life_v60']['local']
    member = layer['request_to'] is not None or layer['budget'] is not None
    if here and member and not view['life_v60']['busy']:
        for lot in view['inventory']:
            if lot['item'] == SUPPLY and lot['quantity'] > 0:
                add('org_shelter_contribute', 'self', [lot['id']], lot=lot['id'], quantity=1)
    if layer['request_to'] and not any(r['member'] == actor and
                                      (r['status'] in OPEN or r['until'] > view['at'])
                                      for r in layer['requests']):
        add('org_shelter_request', layer['request_to'], seconds=1200)
    for row in layer['requests']:
        request = row['id']
        if row['status'] == 'requested' and layer['budget'] and layer['budget']['available']:
            for guard in layer['guards']:
                if guard not in (actor, row['member']):
                    add('org_shelter_assign', guard, [request], request=request, guard=guard)
        if row['status'] == 'assigned' and row.get('guard') == actor:
            for decision in ('decline',) if view['life_v60']['busy'] else ('accept', 'decline'):
                add('org_shelter_reply', row['member'], [request], request=request, decision=decision)
        if row['status'] == 'active' and actor in (row['member'], row['guard']):
            add('org_shelter_end', row['guard'] if actor == row['member'] else row['member'],
                [request], request=request)
    return rows
