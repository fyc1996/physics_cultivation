"""A station member can staff a local water handover using native gifts."""

from copy import deepcopy

from .evacuation_v64 import WATER
from .g1_execution import Rejected, integer, need
from .social_v54 import _hash
from .social_v55 import PLACES


EVENT = 'OutpostChanged'
DEPLOY, REPLY, REQUEST, OFFER, END = ('outpost_deploy', 'outpost_reply', 'outpost_request',
                                    'outpost_offer', 'outpost_end')
CLOSE_REQUEST = 'outpost_close_request'
TERMS = {DEPLOY: {'station', 'to', 'place', 'seconds'}, REPLY: {'post', 'decision'},
         REQUEST: {'post', 'quantity'}, OFFER: {'request', 'lot'}, END: {'post'},
         CLOSE_REQUEST: {'request'}}


def there(book, actor, place):
    return (book.life.places.get(actor) == place and actor not in book.life.travel
            and actor not in book.life.dead)


def gift(result):
    return dict(to=result['guest'], kind='gift', ttl=result['ttl'],
                terms=dict(lot=result['lot'], quantity=result['quantity']))


class _Outposts:
    def __init__(self, world, cut):
        self.world = world
        self.posts, self.requests, self.gifts, self.events, self.commands = {}, {}, {}, [], set()
        self.outcomes = []
        for event in world.state['events'][:cut]:
            kind = event['kind']
            if kind == EVENT:
                self.record(event)
            elif kind in ('SocialResponded', 'SocialExpired', 'SocialWithdrawn'):
                row = self.gifts.get(event['proposal'])
                if row is None:
                    continue
                decision = event.get('decision')
                if decision == 'accept':
                    book = world._station_book(event['sequence']-1)
                    need(self.handover(row, book, event['at']), 'outpost_handover_origin')
                need(row['status'] == 'offered' and decision != 'counter', 'outpost_native_response')
                row.update(status=('delivered' if decision == 'accept' else 'ended'),
                           resolved=event['sequence'])
                self.outcomes.append(dict(kind='OutpostHandoverResolved', sequence=event['sequence'],
                                          at=event['at'], actor=row['guest'], other=row['worker'],
                                          reference=row['id'], phase=row['status']))

    def standing(self, row, book, now):
        group = book.groups[row['station']]
        return (row['status'] in ('assigned', 'staffed') and now < row['until']
                and group['office'] == row['office'] and book.status(group, now) == 'open'
                and row['worker'] in book.members(group))

    def serving(self, row, book, now):
        return (row['status'] == 'staffed' and self.standing(row, book, now)
                and there(book, row['worker'], row['place']))

    def handover(self, request, book, now):
        post = self.posts[request['post']]
        return (now < request['due'] and self.serving(post, book, now)
                and there(book, request['guest'], post['place']))

    def expected(self, actor, verb, terms, now, seq):
        need(verb in TERMS and set(terms) == TERMS[verb], 'outpost_terms')
        book = self.world._station_book(seq-1)
        need(actor in book.life.places and actor not in book.life.dead, 'outpost_actor')
        if verb == DEPLOY:
            key, worker, place = (terms[k] for k in ('station', 'to', 'place'))
            group = book.groups.get(key) if isinstance(key, str) else None
            need(group and group['holder'] == actor and there(book, actor, 'guild')
                 and book.status(group, now) == 'open' and isinstance(worker, str)
                 and worker != actor and worker in book.members(group)
                 and place in ('valley', 'fields') and integer(terms['seconds'], 900, 86400)
                 and not any(self.standing(row, book, now) and (row['worker'] == worker
                             or (row['station'], row['place']) == (key, place))
                             for row in self.posts.values()), 'outpost_deployment_unavailable')
            return dict(id=f'outpost.{seq}', station=key, office=group['office'], steward=actor,
                        worker=worker, place=place, until=now+terms['seconds']), {actor, worker}
        if verb in (OFFER, CLOSE_REQUEST):
            key = terms['request']
            request = self.requests.get(key) if isinstance(key, str) else None
            need(request and request['status'] == 'requested' and now < request['due'],
                 'outpost_request_unavailable')
            peers = {request['guest'], request['worker']}
            if verb == CLOSE_REQUEST:
                need(actor in peers, 'outpost_request_participant')
                return dict(id=key, status='declined' if actor == request['worker'] else 'withdrawn'), peers
            lot = terms['lot']
            stock = self.world.state['lots'].get(lot) if isinstance(lot, str) else None
            need(request['worker'] == actor and stock and stock['item'] == WATER
                 and self.handover(request, book, now), 'outpost_offer_unavailable')
            return dict(id=key, lot=lot, guest=request['guest'], quantity=request['quantity'],
                        ttl=min(600, request['due']-now)), peers
        key = terms['post']
        post = self.posts.get(key) if isinstance(key, str) else None
        need(post and self.standing(post, book, now), 'outpost_unavailable')
        if verb == REQUEST:
            need(actor != post['worker'] and integer(terms['quantity'], 1, 2)
                 and self.serving(post, book, now) and there(book, actor, post['place'])
                 and not any(r['post'] == key and r['guest'] == actor and now < r['due']
                             and r['status'] in ('requested', 'offered') for r in self.requests.values()),
                 'outpost_request_unavailable')
            return dict(id=f'outpost-request.{seq}', post=key, worker=post['worker'], guest=actor,
                        quantity=terms['quantity'], due=min(post['until'], now+900)), {actor, post['worker']}
        audience = {post['steward'], post['worker']}
        if verb == REPLY:
            decision = terms['decision']
            need(actor == post['worker'] and post['status'] == 'assigned' and decision in ('accept', 'decline')
                 and (decision == 'decline' or there(book, actor, post['place'])), 'outpost_reply_unavailable')
            return dict(id=key, status='staffed' if decision == 'accept' else 'declined'), audience
        need(actor in audience, 'outpost_end_unavailable')
        return dict(id=key, status='ended'), audience

    def record(self, event):
        actor, verb, terms, seq, now, cid, ref = (event[k] for k in
            ('actor', 'verb', 'terms', 'sequence', 'at', 'command_id', 'reference'))
        result, audience = self.expected(actor, verb, terms, now, seq)
        need(event['result'] == result and event['audience'] == sorted(audience) and event['other'] is None
             and cid not in self.commands, 'outpost_event_origin')
        self.world._command_origin(cid, actor, (verb,), terms, ref, now)
        key = result['id']
        if verb == OFFER:
            payment = gift(result)
            native = 'v54.native.' + _hash([cid, 'outpost-water', actor, 'social_propose', payment])
            self.world._command_origin(native, actor, ('social_propose',), payment, ref, now)
            need(ref not in self.gifts, 'outpost_proposal_reused')
            row = self.requests[key]
            row.update(status='offered', proposal=ref)
            self.gifts[ref] = row
        else:
            need(ref == f'outpost-action.{seq}', 'outpost_reference')
            if verb == DEPLOY:
                self.posts[key] = dict(result, status='assigned')
            elif verb == REQUEST:
                self.requests[key] = dict(result, status='requested')
            elif verb == CLOSE_REQUEST:
                self.requests[key]['status'] = result['status']
            else:
                self.posts[key]['status'] = result['status']
        self.events.append({k: v for k, v in event.items() if k != 'command_id'})
        self.commands.add(cid)

    def projection(self, actor, now, cut):
        book = self.world._station_book(cut) if self.posts else None
        assignments, directory = [], []
        for post in self.posts.values():
            brief = {k: v for k, v in post.items() if k != 'office'}
            if actor in (post['steward'], post['worker']):
                if post['status'] in ('assigned', 'staffed') and now >= post['until']:
                    brief['status'] = 'expired'
                assignments.append(brief)
            if there(book, actor, post['place']) and self.serving(post, book, now):
                directory.append({k: post[k] for k in ('id', 'station', 'worker', 'place', 'until')})
        requests = [dict(row, status=('expired' if row['status'] in ('requested', 'offered') and now >= row['due']
                                     else row['status'])) for row in self.requests.values()
                    if actor in (row['worker'], row['guest'])]
        return deepcopy(dict(through=cut, assignments=assignments, directory=directory, requests=requests,
                             events=[e for e in self.events if actor in e['audience']],
                             outcomes=[e for e in self.outcomes if actor in (e['actor'], e['other'])]))


class OutpostWorldMixin:
    def _outposts(self, cut=None, *, fresh=False):
        seq = self.state['sequence']
        if fresh or cut is not None and cut != seq:
            return _Outposts(self, seq if cut is None else cut)
        tail = self.state['events'][-1] if seq else None
        state, previous, book = getattr(self, '_outpost_cache', (None, None, None))
        if state is not self.state or tail is not previous:
            book = _Outposts(self, seq)
            self._outpost_cache = (self.state, tail, book)
        return book

    def _apply(self, actor, verb, terms):
        now = self.state['now']
        if verb not in TERMS:
            if verb == 'social_respond' and isinstance(terms.get('proposal'), str):
                book = self._outposts()
                row = book.gifts.get(terms['proposal'])
                if row:
                    decision = terms.get('decision')
                    need(decision == 'decline' or decision == 'accept'
                         and book.handover(row, self._station_book(), now), 'outpost_handover_requires_presence')
            return super()._apply(actor, verb, terms)
        cid = self._pending_command[0]
        result, audience = self._outposts().expected(actor, verb, terms, now, self.state['sequence']+1)
        ref = (self._native_command(actor, 'social_propose', gift(result), 'outpost-water')
               if verb == OFFER else f'outpost-action.{self.state["sequence"]+1}')
        self._event(EVENT, actor, verb=verb, terms=terms, result=result, audience=sorted(audience),
                    command_id=cid, reference=ref)
        return ref

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            layer = self._outposts().projection(actor, view['at'], self.state['sequence'])
            view['outposts_v64'] = layer
            view['events'] = sorted([e for e in view['events'] if e['kind'] != EVENT]+layer['events'],
                                    key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                seq, now = self.state['sequence'], self.state['now']
                books = {seq: self._outposts(seq, fresh=True)}
                need(all(cid in books[seq].commands for cid, row in self.state['receipts'].items()
                         if row['request']['verb'] in TERMS and row['receipt']['accepted']), 'outpost_event_missing')
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    layer = view.get('outposts_v64')
                    events = [e for e in view.get('events', ()) if e['kind'] == EVENT]
                    if layer is None:
                        need(not events, 'outpost_projection_missing')
                        continue
                    cut, at = layer['through'], view['at']
                    need(integer(cut, 0, seq) and integer(at, 0, now) and view['actor'] == actor
                         and (not cut or self.state['events'][cut-1]['at'] <= at), 'outpost_view_origin')
                    if cut not in books:
                        books[cut] = self._outposts(cut)
                    need(events == layer['events'] and layer == books[cut].projection(actor, at, cut),
                         'outpost_private_projection')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('outpost checkpoint: '+str(error)) from error


def options(view):
    layer = view.get('outposts_v64')
    if not layer or not view['self']['alive']:
        return []
    actor, place = view['actor'], view['society']['location']
    idle = not (view['society']['jobs'] or view.get('active_work') or view['life_v60']['busy']
                or view['preparation']['recovery_active'])
    assignments = [r for r in layer['assignments'] if r['status'] in ('assigned', 'staffed')]
    sites = {r['id']: r for r in layer['directory']}
    active_requests = [r for r in layer['requests'] if r['status'] in ('requested', 'offered')]
    result = []

    def add(verb, target, refs, **terms):
        action = dict(verb=verb, terms=terms)
        result.append(dict(key=_hash(action), action=action, target=target, route=verb,
                           domain='cooperation', objective='agreement.resolve', evidence_refs=refs))

    if place == 'guild' and idle:
        for station in view['local_station_v64']['groups']:
            if station['holder'] != actor or station['status'] != 'open':
                continue
            key = station['id']
            for person in station['members']:
                if person == actor or any(r['worker'] == person for r in assignments):
                    continue
                for destination in ('valley', 'fields'):
                    if not any((r['station'], r['place']) == (key, destination) for r in assignments):
                        add(DEPLOY, person, [key], station=key, to=person, place=destination, seconds=3600)
    for row in assignments:
        key = row['id']
        peer = row['steward'] if actor == row['worker'] else row['worker']
        add(END, peer, [key], post=key)
        if actor != row['worker'] or row['status'] != 'assigned':
            continue
        add(REPLY, peer, [key], post=key, decision='decline')
        if place == row['place'] and not any(j['verb'] == 'travel' for j in view['society']['jobs']):
            add(REPLY, peer, [key], post=key, decision='accept')
        elif idle:
            next_place = row['place'] if row['place'] in PLACES[place] else 'valley'
            add('travel', peer, [key], place=next_place)
    for key, row in sites.items():
        if actor != row['worker'] and not any(r['post'] == key and r['guest'] == actor for r in active_requests):
            for amount in (1, 2):
                add(REQUEST, row['worker'], [key], post=key, quantity=amount)
    for row in active_requests:
        if row['status'] == 'requested':
            peer = row['guest'] if actor == row['worker'] else row['worker']
            add(CLOSE_REQUEST, peer, [row['id'], row['post']], request=row['id'])
        if row['post'] not in sites:
            continue
        if row['worker'] == actor and row['status'] == 'requested':
            for lot in view['inventory']:
                if lot['item'] == WATER and lot['quantity'] >= row['quantity']:
                    add(OFFER, row['guest'], [row['id'], row['post']], request=row['id'], lot=lot['id'])
        elif row['guest'] == actor and row['status'] == 'offered':
            add('social_respond', row['worker'], [row['id'], row['post']],
                proposal=row['proposal'], version=1, decision='accept')
    return result
