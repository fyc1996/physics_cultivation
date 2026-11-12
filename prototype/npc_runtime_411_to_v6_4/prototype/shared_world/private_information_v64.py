"""Directed information exchange over native claims and snapshot evidence.

Compose PrivateInformationWorldMixin before a v59-derived SocialWorld. Submit
VERBS through world.command and read observe(actor)['private_information'].
The event's two participants receive it immediately through the native contact
channel. The scheduler can use EVENT and its audience for wakeups.

A sender can mark a copy confidential. Ordinary relays respect that marking
and an explicit report can pass it on with the marking intact. Attribution
shares the disclosed citation path. Anonymous delivery withholds that path
from the recipient while retaining the proposition, including its subject.

* social_relay(to, evidence, attribution='source', confidential=False)
* social_report(to, evidence, attribution='source') for a confidential copy
* social_expose(to, claim, proof) for a contemporaneous native contradiction

The disclosure carries the compared values and their observation time.
It records a discrepancy without assigning intent. Native verification still
uses its existing evidence types. Policy and UI can read evidence_groups(view)
alongside the private delivery events.
"""
from collections import defaultdict
from copy import deepcopy

from .g1_execution import Rejected, integer, need
from .social_v54 import _hash
from .social_world_v59 import EVENTS as NATIVE_EVENTS, _evidence, _matches_snapshot


SCHEMA = 'private-information/1'
EVENT = 'PrivateInformationChanged'
VERBS = frozenset(('social_relay', 'social_report', 'social_expose'))
CLAIM = 'speaker_claim'
NATIVE_DISCLOSURE = NATIVE_EVENTS['social_disclose']


def _content(evidence):
    return {key: evidence[key] for key in ('subject', 'topic', 'value', 'at', 'source')}


def _visible(event):
    return {key: value for key, value in event.items() if key != 'command_id'}


class _Ledger:
    def __init__(self, world):
        self.world = world
        self.people = world.state['actors']
        self.native = {}
        self.copies = {}
        self.parents = {}
        self.visible = defaultdict(list)
        self.dead = set()
        self.ended = set()
        self.sent = set()
        self.commands = set()

    def native_evidence(self, actor, ref):
        evidence = self.native.get(ref)
        need(evidence and actor in (evidence['subject'], evidence['to']),
             'private_evidence_unavailable')
        return evidence

    def deliver(self, actor, verb, terms, cid, at, sequence):
        to = terms.get('to')
        need(actor in self.people and actor not in self.dead, 'actor_unavailable')
        need(isinstance(to, str) and to in self.people and to != actor and to not in self.dead,
             'counterparty_unavailable')
        need(frozenset((actor, to)) not in self.ended, 'contact_ended')
        ref = f'private-information.{sequence}'
        if verb == 'social_expose':
            parents, result = self.expose(actor, terms)
        else:
            parents, result = self.relay(actor, verb, terms, ref)
        need((actor, to, verb, parents) not in self.sent, 'private_information_already_sent')
        event = dict(kind=EVENT, actor=actor, other=to, audience=[actor, to], at=at,
                     sequence=sequence, operation=verb, command_id=cid,
                     result=dict(result, id=ref))
        return event, parents

    def relay(self, actor, verb, terms, new_ref):
        need({'to', 'evidence'} <= terms.keys() <= {'to', 'evidence', 'attribution', 'confidential'},
             'private_relay_terms')
        ref = terms['evidence']
        mode = terms.get('attribution', 'source')
        confidential = terms.get('confidential', False)
        need(isinstance(ref, str) and mode in ('source', 'anonymous') and type(confidential) is bool,
             'private_relay_terms')
        if ref in self.copies:
            previous = self.copies[ref]
            need(actor in previous['audience'], 'private_evidence_unavailable')
            info = previous['result']
            evidence = info['evidence']
            path = info['attribution']
            restricted = info['confidential']
        else:
            evidence = self.native_evidence(actor, ref)
            root = evidence.get('source_proof', ref)
            path = [dict(evidence=root, speaker=evidence['subject'])]
            if root != ref:
                path.append(dict(evidence=ref, speaker=evidence['subject']))
            restricted = False
        if verb == 'social_report':
            need(restricted, 'private_report_requires_confidential_evidence')
        else:
            need(not restricted, 'private_evidence_confidential')
        attribution = [*path, dict(evidence=new_ref, speaker=actor)] if path and mode == 'source' else []
        return (ref,), dict(evidence=_content(evidence), confidential=restricted or confidential,
                            attribution=attribution)

    def expose(self, actor, terms):
        need(set(terms) == {'to', 'claim', 'proof'} and
             all(isinstance(terms[key], str) for key in ('claim', 'proof')), 'private_exposure_terms')
        refs = terms['claim'], terms['proof']
        claim, proof = (self.native_evidence(actor, ref) for ref in refs)
        need(claim['source'] == CLAIM and proof['source'] != CLAIM and
             (claim['subject'], claim['topic'], claim['at']) ==
             (proof['subject'], proof['topic'], proof['at']), 'private_exposure_incomparable')
        need(not _matches_snapshot(claim, proof), 'private_exposure_no_conflict')
        return refs, dict(claim=_content(claim), proof=_content(proof), outcome='differs_from_snapshot')

    def ingest(self, event):
        kind = event['kind']
        if kind in ('SocialClaimed', 'SocialInformed'):
            evidence = _evidence(event)
            self.native[evidence['id']] = evidence
        elif kind == NATIVE_DISCLOSURE:
            proof = event['result']
            self.native[proof['id']] = proof
            self.parents[proof['id']] = (proof['source_proof'],)
        elif kind == 'Died':
            self.dead.add(event['actor'])
        elif kind == 'SocialContactEnded':
            self.ended.add(frozenset((event['actor'], event['other'])))
        elif kind == EVENT:
            cid = event['command_id']
            need(isinstance(cid, str) and cid not in self.commands, 'private_information_command')
            saved = self.world.state['receipts'].get(cid)
            if saved is None:
                pending = self.world._pending_command
                need(pending and pending[0] == cid, 'private_information_command_missing')
                _, actor, verb, terms = pending
            else:
                request = saved['request']
                actor, verb, terms = (request[key] for key in ('actor', 'verb', 'terms'))
            need(verb in VERBS, 'private_information_verb')
            expected, parents = self.deliver(actor, verb, terms, cid, event['at'], event['sequence'])
            ref = expected['result']['id']
            need(event == expected, 'private_information_event_payload')
            self.world._command_origin(cid, actor, (verb,), terms, ref, event['at'])
            self.commands.add(cid)
            self.sent.add((actor, event['other'], verb, parents))
            self.parents[ref] = parents
            if verb != 'social_expose':
                self.copies[ref] = event
            for recipient in event['audience']:
                self.visible[recipient].append(_visible(event))


class PrivateInformationWorldMixin:
    """Use the native receipt path and validate deliveries from event history."""

    def _private_information_ledger(self):
        ledger = _Ledger(self)
        for event in self.state['events']:
            ledger.ingest(event)
        return ledger

    def _apply(self, actor, verb, terms):
        if verb not in VERBS:
            return super()._apply(actor, verb, terms)
        state = self.state
        ledger = self._private_information_ledger()
        event, _ = ledger.deliver(actor, verb, terms, self._pending_command[0],
                                  state['now'], state['sequence'] + 1)
        self._counterparty(actor, event['other'])
        self._event(**{key: deepcopy(value) for key, value in event.items()
                       if key not in ('at', 'sequence')})
        return event['result']['id']

    def private_information_provenance(self, reference):
        """Return the full ancestry graph for authority-side diagnostics only."""
        with self._lock:
            ledger = self._private_information_ledger()
            if reference not in ledger.native and reference not in ledger.parents:
                raise KeyError(reference)
            graph = {}
            pending = [reference]
            while pending:
                ref = pending.pop()
                if ref not in graph:
                    graph[ref] = ledger.parents.get(ref, ())
                    pending.extend(graph[ref])
            return graph

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            events = deepcopy(self._private_information_ledger().visible.get(actor, []))
            view['private_information'] = dict(schema=SCHEMA, events=events)
            view['events'] = sorted([e for e in view['events'] if e['kind'] != EVENT] + deepcopy(events),
                                    key=lambda event: event['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                ledger = self._private_information_ledger()
                need(all(cid in ledger.commands for cid, row in self.state['receipts'].items()
                         if row['request']['verb'] in VERBS and row['receipt']['accepted']),
                     'private_information_event_missing')
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    layer = view.get('private_information')
                    events = [e for e in view.get('events', ()) if e['kind'] == EVENT]
                    history = ledger.visible.get(actor, ())
                    if layer is None:
                        need(not events and (not view or not history or history[0]['at'] >= view['at']),
                             'private_information_projection_missing')
                        continue
                    at = view['at']
                    need(view['actor'] == actor and integer(at, 0, self.state['now']),
                         'private_information_projection_origin')
                    # A view taken before another delivery in the same tick can
                    # have a shorter prefix. Earlier ticks must be complete.
                    need(events == list(history[:len(events)]) and
                         (not events or events[-1]['at'] <= at) and
                         (len(events) == len(history) or history[len(events)]['at'] >= at) and
                         layer == dict(schema=SCHEMA, events=events),
                         'private_information_projection_payload')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('private information save: ' + str(error)) from error


def evidence_groups(view):
    """Group received native and relayed evidence by the origin the actor can cite."""
    actor = view['actor']
    attributed, unknown = {}, []
    native = (*view.get('interactions', {}).get('evidence', ()),
              *view.get('social_rules', {}).get('disclosures', ()))
    for evidence in native:
        if evidence['to'] == actor:
            ref = evidence['id']
            attributed.setdefault(evidence.get('source_proof', ref), []).append(ref)
    for event in view.get('private_information', {}).get('events', ()):
        if event['other'] != actor or event['operation'] == 'social_expose':
            continue
        report = event['result']
        path = report['attribution']
        if path:
            attributed.setdefault(path[0]['evidence'], []).append(report['id'])
        else:
            unknown.append(report['id'])
    return dict(attributed=attributed, unknown=unknown)


def options(view):
    """Bind visible evidence to known recipients for the shared action menu."""
    actor = view['actor']
    if not view['self']['alive']:
        return []
    known = {*view.get('social', {}).get('contacts', ())}
    for pair in view.get('interactions', {}).get('ended_contacts', ()):
        if actor in pair:
            known.difference_update(pair)
    layer = view.get('private_information', {})
    evidence = [e for e in (*view.get('interactions', {}).get('evidence', ()),
                            *view.get('social_rules', {}).get('disclosures', ()))
                if actor in (e['subject'], e['to'])]
    copies = [(e['id'], e, e['to'], False) for e in evidence]
    copies.extend((e['result']['id'], e['result']['evidence'], actor, e['result']['confidential'])
                  for e in layer.get('events', ()) if e['other'] == actor and e['operation'] != 'social_expose')
    sent = {(e['other'], e['operation'], _hash(e['result'].get('evidence') or e['result']['claim']),
             _hash(e['result'].get('proof')))
            for e in layer.get('events', ()) if e['actor'] == actor}
    rows = []

    def add(verb, to, refs, **terms):
        action = dict(verb=verb, terms=dict(to=to, **terms))
        rows.append(dict(key=_hash(action), action=action, target=to, route=verb,
                         domain='information', objective='relationships.exchange', evidence_refs=refs))

    for ref, fact, recipient, secret in copies[-8:]:
        verb = 'social_report' if secret else 'social_relay'
        for to in sorted(known - {actor, recipient, fact['subject']}):
            if (to, verb, _hash(_content(fact)), _hash(None)) not in sent:
                for mode in ('source', 'anonymous'):
                    add(verb, to, [ref], evidence=ref, attribution=mode)
    for claim in evidence[-8:]:
        if claim['source'] != CLAIM:
            continue
        for proof in evidence[-8:]:
            if (proof['source'] != CLAIM and (claim['subject'], claim['topic'], claim['at'])
                    == (proof['subject'], proof['topic'], proof['at']) and not _matches_snapshot(claim, proof)):
                for to in sorted(known - {actor}):
                    if (to, 'social_expose', _hash(_content(claim)), _hash(_content(proof))) not in sent:
                        add('social_expose', to, [claim['id'], proof['id']], claim=claim['id'], proof=proof['id'])
    return list({row['key']: row for row in rows}.values())
