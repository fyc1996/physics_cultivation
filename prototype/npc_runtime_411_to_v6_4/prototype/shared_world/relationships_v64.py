"""Private relationship interactions composed above commission_v64.SocialWorld.

Integration: ``class World(RelationshipWorldMixin, SocialWorld): pass``; append
``options(view)`` to the v64 candidates. No model/runtime imports or new required
state store. Requests, personal histories and attitudes replay authoritative
events; observe publishes a detached projection and finally assigns private K.

Prototype design assumptions / rulings:
* Native social.contacts declares the initially known people. Only those contacts
  or peers already encountered in delivered history can become candidate targets.
  This layer never exports another actor's K, attitudes, inventory or intentions.
* These are synchronous directed conversations: actor/other AND audience are the
  two participants. The private event delivers the conversation immediately.
  No public relationship broadcast, third-party inference, or automatic acceptance occurs.
* Invitations request mutual friendship, closeness or affection. Acceptance
  establishes the named relationship, not travel, marriage, ownership or consent
  to later actions. An apology expresses regret without certifying wrongdoing;
  its recipient may accept, decline or leave it unanswered. Support means an
  actual emotional-support exchange upon acceptance, not money, healing or work.
  Resource help must use existing finite-resource authorities separately.
* Request seconds are a response window (1 second to 7 days), not simulated work.
  Silence expires at due without invented refusal or attitude loss. Responses
  need the current version, live parties and continuing contact. Only one live
  request of a given kind per unordered pair is allowed. A closed request cannot
  be answered again; repeated command IDs use the native atomic receipt path.
* Attitude deltas are explicit replaceable prototype rules, not learned feelings:
  accepted invitations give each participant trust +1/closeness +2; accepting an
  apology gives the recipient trust +2/hostility -1 and the author closeness +1;
  accepted support gives the requester trust +2/closeness +1 and helper closeness
  +1. Decline gives the requester trust -1, leaving the recipient unchanged.
  Scores are bounded; fear is retained independently at zero until a rule exists.
  Historic native thanks increments its recipient's closeness; contact termination
  clears mutual recognition. Other supported legacy expressions/transfers only
  enter delivered history: they do not invent forgiveness or hidden motivations.
* All histories are retained, deduplicated by event identity, per actor and peer.
  Legacy saves lacking this projection load normally. Saved projections, including
  stale K, are checked against their exact event prefix and observation time.
  Existing validation always runs; each new event must bind to a native command
  receipt (or the in-flight command during atomic validation), with exact replay.
"""
from copy import deepcopy

from .g1_execution import Rejected, integer, need
from .social_v54 import _hash


__all__ = ['RelationshipWorldMixin', 'options', 'VERBS', 'SOCIAL_VERBS', 'EVENT']
SCHEMA = 'relationships-v64/1'
EVENT = 'RelationshipV64Changed'
VERBS = frozenset(('relationship_invite', 'relationship_apology',
                   'relationship_support', 'relationship_reply'))
SOCIAL_VERBS = VERBS
KINDS = frozenset(('friendship', 'closeness', 'affection'))
MAX_SECONDS = 7 * 86400
LEGACY = frozenset(('SocialApology', 'SocialThanks', 'SocialContactEnded',
                    'SocialRefused', 'SocialTransfer', 'SocialRepaid'))


def _event_ref(sequence):
    return f'relationship-event.{sequence}'


def _clean(event):
    return {k: deepcopy(v) for k, v in event.items() if k != 'command_id'}


class _Ledger:
    def __init__(self, world):
        self.world = world
        self.people = set(world.state['actors'])
        self.requests = {}
        self.peers = {actor: {} for actor in self.people}
        self.visible = {actor: [] for actor in self.people}
        self.commands = set()
        self.dead = set()
        self.ended = set()

    def relation(self, actor, peer):
        return self.peers[actor].setdefault(peer, dict(
            peer=peer, relationship='none', trust=0, closeness=0,
            hostility=0, fear=0, history=[]))

    def action(self, actor, verb, terms, cid, at, sequence):
        need(isinstance(actor, str) and actor in self.people and actor not in self.dead,
             'relationship_actor_unavailable')
        need(verb in VERBS and isinstance(terms, dict), 'relationship_terms')
        if verb == 'relationship_reply':
            key = terms.get('request')
            need(set(terms) == {'request', 'version', 'decision'}
                 and isinstance(key, str) and key in self.requests, 'relationship_request_unavailable')
            request = deepcopy(self.requests[key])
            need(actor == request['to'] and request['status'] == 'open' and at < request['due']
                 and integer(terms['version'], request['version'], request['version'])
                 and isinstance(terms['decision'], str) and terms['decision'] in ('accept', 'decline'),
                 'relationship_reply_unavailable')
            peer = request['author']
            request.update(status='accepted' if terms['decision'] == 'accept' else 'declined',
                           decision=terms['decision'], responded_at=at, version=request['version'] + 1)
        else:
            fields = {'to', 'seconds', 'kind'} if verb == 'relationship_invite' else {'to', 'seconds'}
            need(set(terms) == fields and integer(terms.get('seconds'), 1, MAX_SECONDS),
                 'relationship_terms')
            kind = terms.get('kind') if verb == 'relationship_invite' else verb.removeprefix('relationship_')
            need(isinstance(kind, str) and (verb != 'relationship_invite' or kind in KINDS),
                 'relationship_terms')
            peer = terms['to']
            need(isinstance(peer, str) and peer in self.people and peer != actor,
                 'relationship_counterparty_unavailable')
            need(not any({r['author'], r['to']} == {actor, peer} and r['kind'] == kind
                         and r['status'] == 'open' and at < r['due'] for r in self.requests.values()),
                 'relationship_already_open')
            key = f'relationship.{sequence}'
            request = dict(id=key, author=actor, to=peer, kind=kind, opened_at=at,
                           due=at + terms['seconds'], version=1, status='open', decision=None,
                           responded_at=None)
        need(peer not in self.dead and frozenset((actor, peer)) not in self.ended,
             'relationship_contact_unavailable')
        event = dict(sequence=sequence, at=at, kind=EVENT, actor=actor, other=peer,
                     audience=sorted((actor, peer)), command_id=cid,
                     operation=verb, request=request)
        self.requests[key] = deepcopy(request)
        return event

    def ingest(self, event):
        kind = event['kind']
        if kind == 'Died':
            self.dead.add(event['actor'])
        if kind == EVENT:
            cid = event['command_id']
            need(isinstance(cid, str) and cid not in self.commands, 'relationship_command_duplicate')
            saved = self.world.state['receipts'].get(cid)
            if saved is None:
                pending = self.world._pending_command
                need(pending and pending[0] == cid, 'relationship_command_missing')
                _, actor, verb, terms = pending
            else:
                actor, verb, terms = (saved['request'][k] for k in ('actor', 'verb', 'terms'))
            need(verb in VERBS, 'relationship_command_verb')
            expected = self.action(actor, verb, terms, cid, event['at'], event['sequence'])
            self.world._command_origin(cid, actor, (verb,), terms, expected['request']['id'], event['at'])
            need(event == expected, 'relationship_event_payload')
            self.commands.add(cid)
        elif kind not in LEGACY:
            need(not kind.startswith('RelationshipV64'), 'relationship_event_kind')
            return
        actor, peer = event['actor'], event['other']
        # Legacy provenance remains the native validator's responsibility.
        if actor not in self.people or peer not in self.people or actor == peer:
            return
        audience = event.get('audience', [actor, peer])
        for person, other in ((actor, peer), (peer, actor)):
            if person not in audience:
                continue
            row = self.relation(person, other)
            self.visible[person].append(_clean(event))
            entry = dict(id=_event_ref(event['sequence']), at=event['at'], actor=actor,
                         other=peer, kind=kind, source='direct_delivered_event')
            if kind == EVENT:
                request = event['request']
                entry.update(request=request['id'], operation=event['operation'],
                             decision=request['decision'])
                if event['operation'] == 'relationship_reply':
                    requester = person == request['author']
                    if request['decision'] == 'decline':
                        if requester:
                            row['trust'] -= 1
                    elif request['kind'] in KINDS:
                        row['relationship'] = request['kind']
                        row['trust'] += 1
                        row['closeness'] += 2
                    elif request['kind'] == 'apology':
                        if requester:
                            row['closeness'] += 1
                        else:
                            row['trust'] += 2
                            row['hostility'] -= 1
                    else:
                        row['closeness'] += 1
                        if requester:
                            row['trust'] += 2
            elif kind == 'SocialThanks' and person == peer:
                row['closeness'] += 1
            elif kind == 'SocialContactEnded':
                row['relationship'] = 'none'
            row['trust'] = max(-100, min(100, row['trust']))
            for field in ('closeness', 'hostility', 'fear'):
                row[field] = max(0, min(100, row[field]))
            row['history'].append(entry)
        if kind == 'SocialContactEnded':
            self.ended.add(frozenset((actor, peer)))

    def projection(self, actor, at, through):
        requests = []
        for request in self.requests.values():
            if actor not in (request['author'], request['to']):
                continue
            row = deepcopy(request)
            if row['status'] == 'open':
                if row['due'] <= at:
                    row['status'] = 'expired'
                elif row['author'] in self.dead or row['to'] in self.dead:
                    row['status'] = 'unavailable'
                elif frozenset((row['author'], row['to'])) in self.ended:
                    row['status'] = 'unavailable'
            requests.append(row)
        return deepcopy(dict(schema=SCHEMA, through=through, requests=requests,
                             peers=self.peers[actor], events=self.visible[actor]))


class RelationshipWorldMixin:
    """Cooperative, event-derived authority; preserves all underlying validation."""
    def _relationship_index(self, through=None):
        ledger = _Ledger(self)
        for event in self.state['events'] if through is None else self.state['events'][:through]:
            ledger.ingest(event)
        return ledger

    def _apply(self, actor, verb, terms):
        if verb not in VERBS:
            return super()._apply(actor, verb, terms)
        need(actor in self.state['actors'] and self.state['actors'][actor]['alive'],
             'relationship_actor_unavailable')
        ledger = self._relationship_index()
        event = ledger.action(actor, verb, terms, self._pending_command[0],
                              self.state['now'], self.state['sequence'] + 1)
        self._counterparty(actor, event['other'])
        self._event(**{k: deepcopy(v) for k, v in event.items() if k not in ('at', 'sequence')})
        return event['request']['id']

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            layer = self._relationship_index().projection(actor, view['at'], self.state['sequence'])
            view['relationships_v64'] = layer
            view['events'] = sorted([e for e in view['events'] if e['kind'] != EVENT]
                                    + [deepcopy(e) for e in layer['events'] if e['kind'] == EVENT],
                                    key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                ledger = self._relationship_index()
                need(all(cid in ledger.commands for cid, saved in self.state['receipts'].items()
                         if saved['request']['verb'] in VERBS and saved['receipt']['accepted']),
                     'relationship_event_missing')
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    layer = view.get('relationships_v64')
                    if layer is None:
                        need(not any(e['kind'] == EVENT for e in view.get('events', ())),
                             'relationship_projection_missing')
                        continue
                    through = layer['through']
                    need(integer(through, 0, self.state['sequence']) and view['actor'] == actor
                         and integer(view['at'], 0, self.state['now']), 'relationship_view_origin')
                    need(not through or self.state['events'][through - 1]['at'] <= view['at'],
                         'relationship_view_future')
                    historical = self._relationship_index(through)
                    need(layer == historical.projection(actor, view['at'], through),
                         'relationship_private_projection')
                    need([e for e in view['events'] if e['kind'] == EVENT]
                         == [e for e in layer['events'] if e['kind'] == EVENT],
                         'relationship_private_events')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('v64 relationships save: ' + str(error)) from error


def options(view):
    """Return detached v64 actions from the supplied private snapshot alone."""
    actor, at = view['actor'], view['at']
    if not view.get('self', {}).get('alive', True):
        return []
    layer = view.get('relationships_v64', {})
    contacts = set(view.get('social', {}).get('contacts', ())) | set(layer.get('peers', {}))
    ended = {other for pair in view.get('interactions', {}).get('ended_contacts', ())
             if actor in pair for other in pair if other != actor}
    contacts -= ended | {actor}
    rows, pending = [], set()

    def add(verb, terms, peer, refs):
        action = dict(verb=verb, terms=deepcopy(terms))
        rows.append(dict(key=_hash(action), action=action, target=peer,
                         objective='relationships.support' if verb == 'relationship_support'
                         else 'relationships.repair' if verb == 'relationship_apology'
                         else 'relationships.exchange', domain='relationship', route=verb,
                         evidence_refs=list(refs)))

    for request in layer.get('requests', ()):
        if actor not in (request['author'], request['to']):
            continue
        peer = request['to'] if actor == request['author'] else request['author']
        if request['status'] != 'open' or at >= request['due'] or peer in ended:
            continue
        pending.add((peer, request['kind']))
        if request['to'] == actor:
            for decision in ('accept', 'decline'):
                refs = [h['id'] for h in layer.get('peers', {}).get(peer, {}).get('history', ())
                        if h.get('request') == request['id']]
                add('relationship_reply', dict(request=request['id'], version=request['version'],
                                               decision=decision), peer, refs)
    for peer in sorted(contacts):
        relation = layer.get('peers', {}).get(peer, {})
        refs = [h['id'] for h in relation.get('history', ())[-4:]]
        for kind in sorted(KINDS):
            if (peer, kind) not in pending and relation.get('relationship') != kind:
                add('relationship_invite', dict(to=peer, kind=kind, seconds=3600), peer, refs)
        for verb, kind in (('relationship_apology', 'apology'), ('relationship_support', 'support')):
            if (peer, kind) not in pending:
                add(verb, dict(to=peer, seconds=3600), peer, refs)
    return rows
