"""A private experiment over an independently accepted cooperative work order."""

from copy import deepcopy

from .g1_execution import Rejected, integer, need
from .social_v54 import _hash


EVENT = 'ResearchTrialChanged'
PROPOSE = 'research_propose'
REPLY = 'research_reply'
REVIEW = 'research_review'
VERBS = {PROPOSE, REPLY, REVIEW}


class _Trials:
    def __init__(self, world, through):
        self.world = world
        self.accepted = set()
        self.started = set()
        self.ended = {}
        self.produced = {}
        self.dead = set()
        self.trials = {}
        self.events = {}
        self.commands = set()
        society = world.state['social_v55']
        for event in world.state['events'][:through]:
            kind = event['kind']
            if kind == 'SocietyResponded' and event['decision'] == 'accept':
                self.accepted.add(society['proposals'][event['proposal']]['agreement'])
            elif kind == 'SocietyWorkStarted':
                self.started.add(event['agreement'])
            elif kind == 'SocietyWorkEnded':
                self.ended[event['agreement']] = event
            elif kind == 'SocietyProduced':
                self.produced.setdefault(event['origin'], []).append(event)
            elif kind == 'Died':
                self.dead.add(event['actor'])
            elif kind == EVENT:
                self.record(event)

    def result(self, actor, verb, terms, at):
        agreement = terms.get('agreement')
        need(isinstance(agreement, str) and agreement in self.accepted, 'research_agreement_unavailable')
        group = self.world.state['social_v55']['agreements'][agreement]
        parties = set(group['roles'].values())
        need(group['kind'] == 'cooperation' and actor in parties and actor not in self.dead,
             'research_participant_required')
        other, = parties - {actor}
        trial = self.trials.get(agreement)
        if verb == PROPOSE:
            need(set(terms) == {'agreement', 'minimum'} and integer(terms['minimum'], 1, 12)
                 and agreement not in self.started and agreement not in self.ended
                 and trial is None and other not in self.dead, 'research_proposal_unavailable')
            return other, dict(agreement=agreement, author=actor, recipient=other,
                               minimum=terms['minimum'], expires=at+600)
        if verb == REPLY:
            need(set(terms) == {'agreement', 'decision'} and terms['decision'] in ('accept', 'decline')
                 and trial and actor == trial['recipient'] and trial['state'] == 'offered'
                 and at < trial['expires'] and agreement not in self.started and agreement not in self.ended
                 and other not in self.dead, 'research_reply_unavailable')
            return other, dict(agreement=agreement, decision=terms['decision'])
        ended = self.ended.get(agreement)
        need(set(terms) == {'agreement'} and trial and trial['state'] == 'accepted' and ended
             and actor not in trial['reviewed'], 'research_review_unavailable')
        outputs = self.produced.get(agreement, [])
        observed = sum(event['quantity'] for event in outputs)
        outcome = ('supported' if observed >= trial['minimum'] else 'refuted') if ended['outcome'] == 'completed' else 'inconclusive'
        return other, dict(agreement=agreement, minimum=trial['minimum'], observed=observed,
                           outcome=outcome, work_seconds=ended['work_s'],
                           evidence=[ended['sequence'], *(event['sequence'] for event in outputs)])

    def record(self, event):
        actor, verb, terms, cid = (event[key] for key in ('actor', 'verb', 'terms', 'command_id'))
        other, result = self.result(actor, verb, terms, event['at'])
        ref = f'research.{event["sequence"]}'
        audience = [actor] if verb == REVIEW else sorted((actor, other))
        need(verb in VERBS and cid not in self.commands and event['other'] == other
             and event['audience'] == audience and event['reference'] == ref
             and event['result'] == result, 'research_event_origin')
        self.world._command_origin(cid, actor, (verb,), terms, ref, event['at'])
        agreement = result['agreement']
        if verb == PROPOSE:
            self.trials[agreement] = dict(result, state='offered', reviewed={})
        elif verb == REPLY:
            self.trials[agreement]['state'] = 'accepted' if result['decision'] == 'accept' else 'declined'
        else:
            self.trials[agreement]['reviewed'][actor] = result
        self.commands.add(cid)
        for party in audience:
            self.events.setdefault(party, []).append({key: value for key, value in event.items() if key != 'command_id'})

    def projection(self, actor, at, through):
        records = []
        for agreement, trial in self.trials.items():
            if actor not in (trial['author'], trial['recipient']):
                continue
            status = trial['state']
            if status == 'offered' and (at >= trial['expires'] or agreement in self.started or agreement in self.ended):
                status = 'lapsed'
            records.append(dict({key: value for key, value in trial.items() if key not in ('state', 'reviewed')},
                                status=status, review=trial['reviewed'].get(actor)))
        return deepcopy(dict(through=through, trials=records, events=self.events.get(actor, [])))


class ResearchWorldMixin:
    def _apply(self, actor, verb, terms):
        if verb not in VERBS:
            return super()._apply(actor, verb, terms)
        ledger = _Trials(self, self.state['sequence'])
        other, result = ledger.result(actor, verb, terms, self.state['now'])
        ref = f'research.{self.state["sequence"]+1}'
        self._event(EVENT, actor, other, verb=verb, terms=terms, reference=ref, result=result,
                    audience=[actor] if verb == REVIEW else sorted((actor, other)), command_id=self._pending_command[0])
        return ref

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            through = self.state['sequence']
            layer = _Trials(self, through).projection(actor, view['at'], through)
            view['research_v64'] = layer
            view['events'] = sorted([event for event in view['events'] if event['kind'] != EVENT]+layer['events'],
                                    key=lambda event: event['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        with self._lock:
            try:
                now = self.state['sequence']
                ledgers = {now: _Trials(self, now)}
                need(all(cid in ledgers[now].commands for cid, row in self.state['receipts'].items()
                         if row['request']['verb'] in VERBS and row['receipt']['accepted']), 'research_event_missing')
                for actor, person in self.state['actors'].items():
                    view = person['K'] or {}
                    layer = view.get('research_v64')
                    events = [e for e in view.get('events', ()) if e['kind'] == EVENT]
                    if layer is None:
                        need(not events, 'research_projection_missing')
                        continue
                    through = layer['through']
                    at = view['at']
                    need(integer(through, 0, now) and integer(at, 0, self.state['now']) and view['actor'] == actor
                         and (not through or self.state['events'][through-1]['at'] <= at), 'research_view_origin')
                    if through not in ledgers:
                        ledgers[through] = _Trials(self, through)
                    need(events == layer['events'] and layer == ledgers[through].projection(actor, at, through),
                         'research_private_projection')
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('research checkpoint: '+str(error)) from error


def options(view):
    layer = view.get('research_v64')
    if not layer or not view['self']['alive']:
        return []
    actor = view['actor']
    rows = []
    trials = {trial['agreement']: trial for trial in layer['trials']}

    def add(verb, key, peer, **terms):
        action = dict(verb=verb, terms=dict(agreement=key, **terms))
        rows.append(dict(key=_hash(action), action=action, target=peer, route=verb,
                         domain='research', objective='learning.practice', evidence_refs=[key]))

    for group in view['society']['agreements']:
        if group['kind'] != 'cooperation' or actor not in group['roles'].values():
            continue
        peer, = set(group['roles'].values()) - {actor}
        key, status = group['id'], group['status']
        trial = trials.get(key)
        if status in ('accepted', 'waiting'):
            if not trial:
                for minimum in (2, 4, 5):
                    add(PROPOSE, key, peer, minimum=minimum)
            elif trial['status'] == 'offered' and trial['recipient'] == actor:
                for decision in ('accept', 'decline'):
                    add(REPLY, key, peer, decision=decision)
        elif trial and trial['status'] == 'accepted' and status in ('completed', 'cancelled', 'expired') and not trial['review']:
            add(REVIEW, key, peer)
    return rows
