"""Reusable, private cooperative journeys over native travel and finite gather.

The compatibility projection stays ``interaction_v60``; its schema is v61.
Explicit sources are known native IDs, never invented scene destinations.
Omitted source means any native source at the destination (legacy basket).
Counters replace only supplied terms; omitted ttl preserves the deadline.
Old v60 events are validated by their original journal before being projected.
"""
from collections import Counter, defaultdict
from copy import deepcopy

from .cultivation_world_v57 import PATCHES
from . import interaction_world_v60 as v60
from .g1_execution import Rejected, integer, need
from .social_v54 import DAY
from .social_v55 import PLACES
from .social_world_v59 import MAX_DISCLOSURES, SOCIAL_VERBS as V59_VERBS, SocialWorld
from .social_world_v59 import options as v59_options


__all__ = ['InteractionWorld', 'options', 'EVENTS', 'SOCIAL_VERBS']

SCHEMA = 'interaction-world/0.6.1'
PREFIX = 'InteractionV61'
PREFIXES = (PREFIX, v60.PREFIX)
DESTINATION = 'fields'
INQUIRY_SECONDS = 3600
WORK_SECONDS = 300
PAUSE_SECONDS = 120
EVENTS = {
    'journey_propose': PREFIX + 'JourneyProposed',
    'journey_respond': PREFIX + 'JourneyResponded',
    'journey_withdraw': PREFIX + 'JourneyWithdrawn',
    'journey_check_in': PREFIX + 'JourneyCheckedIn',
    'journey_contribute': PREFIX + 'JourneyContributed',
    'journey_pause': PREFIX + 'JourneyPaused',
    'journey_resume': PREFIX + 'JourneyResumed',
    'journey_exit': PREFIX + 'JourneyExited',
    'news_ask': PREFIX + 'NewsAsked',
    'news_answer': PREFIX + 'NewsAnswered',
    'news_decline': PREFIX + 'NewsDeclined',
}
EXPIRED = PREFIX + 'JourneyExpired'
SOCIAL_VERBS = V59_VERBS | (EVENTS.keys() - {'journey_check_in'})
LIVE = frozenset(('open', 'accepted', 'paused'))


def _event_id(sequence):
    return f'interaction-event.{sequence}'


def _peer(parties, actor):
    return next(person for person in parties if person != actor)


def _stage(case):
    if case['status'] == 'open':
        return 'negotiate'
    if case['status'] in LIVE:
        return 'survey' if len(case['ready']) == len(case['parties']) else 'rendezvous'
    return 'closed'


def _snapshot_key(proof):
    """Ignore delivery and observation IDs when comparing disclosure substance."""
    topic, value = proof['topic'], proof['value']
    if topic == 'inventory':
        totals = Counter()
        for row in value:
            totals[row['item']] += row['quantity']
        value = tuple(sorted((+totals).items()))
    elif topic == 'skills':
        value = (value['role'], tuple(sorted(set(value['recipes']))), value.get('location'))
    elif topic == 'work':
        value = frozenset(Counter((row['verb'], row['started'], row['due']) for row in value).items())
    return proof['subject'], topic, value


def _disclosure_audiences(evidence):
    audiences = defaultdict(set)
    for proof in evidence:
        if proof['source'] == 'consented_snapshot':
            audiences[_snapshot_key(proof)].add(proof['to'])
    return audiences


def _news_key(actor, proof):
    return actor, proof['place'], proof['source'], proof['item']


class _Journal:
    """Rebuild scoped cases from the same event prefix used to authorize commands."""

    def __init__(self, state):
        self.state = state
        self.count = 0
        self.tail = None
        self.locations = dict.fromkeys(state['actors'], 'valley')
        self.travelling = set()
        self.dead = set()
        self.ended = set()
        self.cases = {}
        self.visible_cases = defaultdict(list)
        self.visible_events = defaultdict(list)
        self.inquiries = {}
        self.visible_inquiries = defaultdict(list)
        self.news_audiences = defaultdict(set)
        self.surveys = defaultdict(dict)
        self.gather_scope = {}
        self.produced = {}
        self.credited = set()
        self.known_sources = defaultdict(dict)
        self.source_evidence = defaultdict(list)
        for actor in self.locations:
            self._learn_place(actor, 'valley', 0, 0)

    def _learn_place(self, actor, place, at, sequence):
        for source in self.state['social_v55']['sources'].values():
            if source['place'] == place:
                self._learn_source(actor, source['id'], 'arrival', at, sequence)

    def _learn_source(self, actor, key, origin, at, sequence):
        source = self.state['social_v55']['sources'][key]
        self.known_sources[actor][key] = dict(
            id=key, place=source['place'], item=source['item'],
            evidence=dict(origin=origin, observed_at=at, source_sequence=sequence))
        self.source_evidence[actor].append(deepcopy(self.known_sources[actor][key]))

    def _journey_terms(self, actor, terms, at, case=None):
        destination = terms.get('destination', case['destination'] if case else DESTINATION)
        source = terms.get('source', case['source'] if case else None)
        quantity = terms.get('quantity', case['quantity'] if case else None)
        ttl = terms.get('ttl', case['ttl'] if case else None)
        need(isinstance(destination, str) and destination in PLACES
             and integer(quantity, 1, 10) and integer(ttl, 1, 7 * DAY), 'journey_terms')
        need(source is None or isinstance(source, str), 'journey_source')
        native = self.state['social_v55']['sources']
        if source is not None:
            need(source in native and native[source]['place'] == destination, 'journey_source')
            need(source in self.known_sources[actor], 'journey_source_unknown')
        else:
            need(any(s['place'] == destination for s in native.values()), 'journey_source')
        due = at + ttl if case is None or 'ttl' in terms else case['due']
        return dict(destination=destination, source=source, quantity=quantity, ttl=ttl, due=due)

    @staticmethod
    def _term_version(case):
        return {k: case[k] for k in ('destination', 'source', 'quantity', 'ttl')}

    def _present(self, case):
        return (len(case['ready']) == len(case['parties'])
                and all(self.locations[p] == case['destination'] and p not in self.travelling
                        and case['consent_versions'].get(p) == case['version'] for p in case['parties']))

    def _close_contact(self, event):
        actor, other = event['actor'], event['other']
        if other is None:
            self.dead.add(actor)
        else:
            self.ended.add(frozenset((actor, other)))
        for key in self.visible_cases[actor]:
            case = self.cases[key]
            if case['status'] in LIVE and (other is None or other in case['parties']):
                case.update(status='cancelled', outcome='participant_unavailable', closed_at=event['at'])

    def ingest(self, event):
        kind, actor = event['kind'], event['actor']
        if kind.startswith(PREFIXES):
            for person in event['audience']:
                self.visible_events[person].append(event)
            normalized = dict(event, kind=kind.replace(v60.PREFIX, PREFIX, 1))
            self._ingest_interaction(normalized)
        elif kind == 'SocialContactEnded' or kind == 'Died':
            self._close_contact(event)
        elif kind == 'SocietyJobStarted':
            job = event['job']
            if job['verb'] == 'travel':
                self.travelling.add(actor)
                for key in self.visible_cases[actor]:
                    case = self.cases[key]
                    if case['status'] in LIVE and actor in case['ready']:
                        case['ready'].remove(actor)
            elif job['verb'] == 'gather' and job['terms']['source'] in self.state['social_v55']['sources']:
                self.gather_scope[job['id']] = {
                    key for key in self.visible_cases[actor]
                    if self._survey_open(self.cases[key], actor, event['at'], job['terms'])
                }
        elif kind == 'SocietyProduced' and event['origin'] in self.gather_scope:
            self.produced[event['origin']] = event
        elif kind == 'SocietyJobEnded':
            job = self.state['social_v55']['history'][event['work']]
            if job['verb'] == 'travel':
                self.travelling.discard(actor)
                if event['outcome'] == 'completed':
                    self.locations[actor] = job['terms']['place']
                    self._learn_place(actor, job['terms']['place'], event['at'], event['sequence'])
            if job['id'] in self.gather_scope and event['outcome'] == 'completed':
                output = self.produced[job['id']]
                source = self.state['social_v55']['sources'][job['terms']['source']]
                self.surveys[actor][job['id']] = dict(
                    work=job['id'], place=source['place'], source=source['id'], item=output['item'],
                    quantity=output['quantity'], lot=output['lot'], observed_at=event['at'],
                    source_sequence=event['sequence'])

    def _survey_open(self, case, actor, at, terms):
        source = self.state['social_v55']['sources'][terms['source']]
        matched = (case['source'] is None or case['source'] == source['id'])
        if case['legacy']:
            matched = source['id'] in PATCHES
        return (case['status'] == 'accepted' and self._present(case)
                and source['place'] == case['destination'] and matched
                and case['quantity'] == terms['quantity'] and actor not in case['contributions']
                and at + WORK_SECONDS < case['due'])

    def _ingest_interaction(self, event):
        result, kind, actor = event['result'], event['kind'], event['actor']
        key = event['case']
        if kind == EVENTS['news_ask']:
            self.inquiries[key] = dict(result, status='open', event_id=result['id'])
            for person in result['parties']:
                self.visible_inquiries[person].append(key)
            return
        if kind in (EVENTS['news_answer'], EVENTS['news_decline']):
            status = 'answered' if kind == EVENTS['news_answer'] else 'declined'
            self.inquiries[key].update(status=status, event_id=result['id'])
            if status == 'answered':
                self.news_audiences[_news_key(actor, result)].add(event['other'])
                self._learn_source(event['other'], result['source'], 'news', event['at'], event['sequence'])
            return
        if kind == EVENTS['journey_propose']:
            self.cases[key] = dict(result, kind='journey', status='open', ready=[], paused_by=[],
                                   resume_after={},
                                   contributions={}, consent=[actor], versions=[result['quantity']],
                                   event_id=result['id'], outcome=None, closed_at=None)
            case = self.cases[key]
            case.update(source=result.get('source'), ttl=result.get('ttl', result['due'] - result['at']),
                        consent_versions={actor: result['version']}, legacy='source' not in result)
            case['term_versions'] = [self._term_version(case)]
            for person in result['parties']:
                self.visible_cases[person].append(key)
                if case['source'] is not None:
                    self._learn_source(person, case['source'], 'proposal', event['at'], event['sequence'])
            return
        case = self.cases[key]
        case['event_id'] = result['id']
        if kind == EVENTS['journey_respond']:
            decision = result['decision']
            if decision == 'counter':
                case.update(author=actor, to=event['other'], version=result['version'],
                            quantity=result['quantity'], consent=[actor])
                case['versions'].append(result['quantity'])
                for field in ('destination', 'source', 'ttl', 'due'):
                    if field in result:
                        case[field] = result[field]
                case['consent_versions'] = {actor: result['version']}
                case['term_versions'].append(self._term_version(case))
                if case['source'] is not None:
                    for person in case['parties']:
                        self._learn_source(person, case['source'], 'counter', event['at'], event['sequence'])
            elif decision == 'accept':
                case.update(status='accepted', consent=[case['author'], actor])
                case['consent_versions'][actor] = case['version']
            else:
                self._close(case, 'declined', result['at'])
        elif kind == EVENTS['journey_check_in']:
            case['ready'].append(actor)
        elif kind == EVENTS['journey_pause']:
            case['paused_by'].append(actor)
            case['resume_after'][actor] = result['resume_after']
            if actor in case['ready']:
                case['ready'].remove(actor)
            case['status'] = 'paused'
        elif kind == EVENTS['journey_resume']:
            case['paused_by'].remove(actor)
            del case['resume_after'][actor]
            if not case['paused_by']:
                case['status'] = 'accepted'
        elif kind == EVENTS['journey_contribute']:
            proof = result['proof']
            self.credited.add(proof['work'])
            case['contributions'][actor] = proof
            if len(case['contributions']) == len(case['parties']):
                self._close(case, 'completed', result['at'])
        else:
            status = {EXPIRED: 'expired', EVENTS['journey_exit']: 'cancelled',
                      EVENTS['journey_withdraw']: 'withdrawn'}[kind]
            self._close(case, status, result['at'])

    @staticmethod
    def _close(case, status, at):
        case.update(status=status, outcome=status, closed_at=at)

    def _contact(self, actor, other):
        need(isinstance(other, str) and other in self.locations and other != actor
             and other not in self.dead and frozenset((actor, other)) not in self.ended,
             'counterparty_unavailable')

    def _news_decision(self, actor, verb, terms, at, key):
        if verb == 'news_ask':
            need(set(terms) == {'to', 'place'} and isinstance(terms['place'], str)
                 and terms['place'] in PLACES, 'news_terms')
            other = terms['to']
            self._contact(actor, other)
            need(not any(self.inquiries[i]['parties'] == [actor, other]
                         and self.inquiries[i]['place'] == terms['place']
                         and self.inquiries[i]['status'] == 'open' and self.inquiries[i]['due'] > at
                         for i in self.visible_inquiries[actor]), 'news_inquiry_pending')
            return key, [actor, other], dict(id=key, at=at, parties=[actor, other],
                                           place=terms['place'], due=at + INQUIRY_SECONDS)
        required = {'inquiry', 'proof'} if verb == 'news_answer' else {'inquiry'}
        need(set(terms) == required and all(isinstance(x, str) for x in terms.values()), 'news_terms')
        inquiry = self.inquiries.get(terms['inquiry'])
        need(inquiry and inquiry['parties'][1] == actor and inquiry['status'] == 'open'
             and at < inquiry['due'], 'news_inquiry_unavailable')
        other = inquiry['parties'][0]
        self._contact(actor, other)
        result = dict(id=key, at=at, inquiry=inquiry['id'], parties=list(inquiry['parties']))
        if verb == 'news_answer':
            proof = self.surveys[actor].get(terms['proof'])
            need(proof and proof['place'] == inquiry['place'], 'news_source_unavailable')
            sent = self.news_audiences.get(_news_key(actor, proof), ())
            need(other not in sent and len(sent) < MAX_DISCLOSURES, 'news_disclosure_unavailable')
            result.update({k: proof[k] for k in ('place', 'source', 'item', 'observed_at', 'source_sequence')},
                          subject=actor, proof=proof['work'])
        return inquiry['id'], inquiry['parties'], result

    def decide(self, actor, verb, terms, at, sequence):
        need(actor in self.locations and actor not in self.dead, 'actor_unavailable')
        key = _event_id(sequence)
        if verb.startswith('news_'):
            return self._news_decision(actor, verb, terms, at, key)
        result = dict(id=key, at=at)
        if verb == 'journey_propose':
            need({'to', 'quantity', 'ttl'} <= set(terms) <= {'to', 'quantity', 'ttl', 'destination', 'source'},
                 'journey_terms')
            journey = self._journey_terms(actor, terms, at)
            other = terms['to']
            self._contact(actor, other)
            need(not any(other in self.cases[i]['parties'] and self.cases[i]['status'] in LIVE
                         for i in self.visible_cases[actor]), 'journey_pending')
            parties = [actor, other]
            result.update(parties=parties, author=actor, to=other, version=1, **journey)
            return key, parties, result
        if verb in ('journey_respond', 'journey_withdraw'):
            decision = terms.get('decision') if verb == 'journey_respond' else 'withdraw'
            required = {'proposal', 'version'}
            if verb == 'journey_respond':
                required.add('decision')
                need(decision in ('accept', 'counter', 'decline'), 'journey_response_terms')
            supplied = set(terms) - required
            need((bool(supplied) and supplied <= {'destination', 'source', 'quantity', 'ttl'}
                  if decision == 'counter' else not supplied)
                 and required <= set(terms) and isinstance(terms['proposal'], str)
                 and integer(terms['version'], 1), 'journey_response_terms')
            case = self.cases.get(terms['proposal'])
            role = 'author' if decision == 'withdraw' else 'to'
            need(case and case[role] == actor and case['status'] == 'open' and at < case['due']
                 and terms['version'] == case['version'], 'journey_proposal_unavailable')
            if decision != 'withdraw':
                self._contact(actor, case['author'])
            result.update(decision=decision, version=case['version'], parent=case['event_id'])
            if decision == 'counter':
                journey = self._journey_terms(actor, terms, at, case)
                need(self._term_version(journey) not in case['term_versions'], 'journey_counter_terms')
                result.update(journey, version=case['version'] + 1)
            return case['id'], case['parties'], result

        required = {'agreement', 'work'} if verb == 'journey_contribute' else {'agreement'}
        need(set(terms) == required and all(isinstance(x, str) for x in terms.values()), 'journey_terms')
        case = self.cases.get(terms['agreement'])
        need(case and actor in case['parties'] and case['status'] in ('accepted', 'paused')
             and at < case['due'], 'journey_agreement_unavailable')
        if verb == 'journey_check_in':
            need(case['status'] == 'accepted' and actor not in case['ready']
                 and self.locations[actor] == case['destination'] and actor not in self.travelling,
                 'journey_arrival_required')
        elif verb == 'journey_pause':
            need(actor not in case['paused_by'], 'journey_already_paused')
            result['resume_after'] = at + PAUSE_SECONDS
        elif verb == 'journey_resume':
            need(actor in case['paused_by'], 'journey_pause_unavailable')
            need(at >= case['resume_after'][actor], 'journey_pause_in_progress')
        elif verb == 'journey_contribute':
            work = terms['work']
            proof = self.surveys[actor].get(work)
            need(case['status'] == 'accepted' and actor not in case['contributions']
                 and self._present(case)
                 and proof and work not in self.credited and case['id'] in self.gather_scope[work]
                 and proof['place'] == case['destination'] and proof['quantity'] == case['quantity']
                 and (case['source'] is None or proof['source'] == case['source']),
                 'journey_work_unavailable')
            result['proof'] = proof
        return case['id'], case['parties'], result

    def expiry(self, case, at, sequence):
        need(case['status'] in LIVE and at == case['due'], 'journey_expiry')
        return self.event(EXPIRED, case['author'], case['id'], case['parties'],
                          dict(id=_event_id(sequence), at=at), at, sequence)

    @staticmethod
    def event(kind, actor, case, parties, result, at, sequence, cid=None):
        fields = dict(kind=kind, actor=actor, other=_peer(parties, actor), case=case,
                      audience=list(parties), result=deepcopy(result), at=at, sequence=sequence)
        if cid is not None:
            fields['command_id'] = cid
        return fields


class InteractionWorld(SocialWorld):
    def _interaction_journal(self):
        state = self.state
        events = state['events']
        cached = getattr(self, '_interaction_cache', None)
        if (cached is None or cached.state is not state or cached.count > len(events)
                or (cached.count and events[cached.count - 1] is not cached.tail)):
            cached = _Journal(state)
            self._interaction_cache = cached
        for index in range(cached.count, len(events)):
            cached.ingest(events[index])
        cached.count = len(events)
        cached.tail = events[-1] if events else None
        return cached

    def _apply(self, actor, verb, terms):
        if verb == 'social_disclose' and isinstance(terms.get('proof'), str):
            ledger = self._social_ledger()
            proof = ledger.evidence.get(terms['proof'])
            other = terms.get('to')
            if (proof and proof['subject'] == actor and proof['source'] == 'verified_personal_snapshot'
                    and isinstance(other, str)):
                snapshots = (event['result'] for event in ledger.visible_events[actor]
                             if event['kind'] == 'SocialRuleDisclosed')
                sent = _disclosure_audiences(snapshots).get(_snapshot_key(proof), ())
                need(other not in sent and len(sent) < MAX_DISCLOSURES, 'disclosure_unavailable')
        if verb not in EVENTS:
            return super()._apply(actor, verb, terms)
        state = self.state
        journal = self._interaction_journal()
        at, sequence = state['now'], state['sequence'] + 1
        case, parties, result = journal.decide(actor, verb, terms, at, sequence)
        event = journal.event(EVENTS[verb], actor, case, parties, result, at, sequence, self._pending_command[0])
        self._append_interaction(event)
        return result['id']

    def _append_interaction(self, event):
        fields = {k: v for k, v in event.items() if k not in ('at', 'sequence')}
        self._event(**fields)

    def _extra_boundaries(self):
        now = self.state['now']
        cases = self._interaction_journal().cases.values()
        return [*super()._extra_boundaries(), *(c['due'] for c in cases if c['status'] in LIVE and c['due'] > now)]

    def _boundary(self):
        super()._boundary()
        state = self.state
        journal = self._interaction_journal()
        for case in journal.cases.values():
            if case['status'] in LIVE and case['due'] == state['now']:
                self._append_interaction(journal.expiry(case, state['now'], state['sequence'] + 1))

    def validate(self):
        super().validate()
        try:
            self._validate_interaction()
        except (Rejected, KeyError, TypeError, IndexError) as error:
            raise ValueError('v61 interaction save: ' + str(error)) from error

    def _validate_interaction(self):
        state = self.state
        journal = _Journal(state)
        legacy = v60._Journal(state)
        commands = set()
        for event in state['events']:
            kind = event['kind']
            if kind in (EXPIRED, v60.EXPIRED):
                authority = legacy if kind == v60.EXPIRED else journal
                expected = authority.expiry(authority.cases[event['case']], event['at'], event['sequence'])
                need(event == expected, 'expiry event payload')
            elif kind.startswith(PREFIXES):
                cid = event['command_id']
                if cid in state['receipts']:
                    request = state['receipts'][cid]['request']
                    actor, verb, terms = (request[k] for k in ('actor', 'verb', 'terms'))
                else:
                    pending = self._pending_command
                    need(pending and pending[0] == cid, 'missing command')
                    _, actor, verb, terms = pending
                need(cid not in commands and (v60.EVENTS if kind.startswith(v60.PREFIX) else EVENTS).get(verb) == kind, 'event origin')
                at, sequence = event['at'], event['sequence']
                authority = legacy if kind.startswith(v60.PREFIX) else journal
                case, parties, result = authority.decide(actor, verb, terms, at, sequence)
                need(event == journal.event(kind, actor, case, parties, result, at, sequence, cid),
                     'event payload')
                self._command_origin(cid, actor, (verb,), terms, result['id'], at)
                commands.add(cid)
            journal.ingest(event)
            legacy.ingest(event)
        need(all(cid in commands for cid, row in state['receipts'].items()
                 if row['receipt']['accepted'] and row['request']['verb'] in EVENTS), 'missing event')
        need(all(c['due'] > state['now'] for c in journal.cases.values() if c['status'] in LIVE), 'missing expiry')
        # K can be stale. Any interaction event it contains must still be a scoped log event.
        for actor, person in state['actors'].items():
            view = person['K'] or {}
            visible = {e['sequence']: _clean(e) for e in journal.visible_events.get(actor, ())}
            layer = view.get('interaction_v60', {})
            for e in (*layer.get('events', ()), *(e for e in view.get('events', ()) if e['kind'].startswith(PREFIXES))):
                need(visible.get(e['sequence']) == e and e['at'] <= view['at'], 'private event projection')
            for source in layer.get('known_sources', ()):
                fact = {k: source[k] for k in ('id', 'place', 'item', 'evidence')}
                need(fact in journal.source_evidence.get(actor, ())
                     and fact['evidence']['observed_at'] <= view['at'], 'private source knowledge')
            for proof in layer.get('surveys', ()):
                need(journal.surveys.get(actor, {}).get(proof['work']) == proof
                     and proof['observed_at'] <= view['at'], 'private gather evidence')
            for case in layer.get('agreements', ()):
                need(actor in journal.cases[case['id']]['parties'], 'private agreement projection')
            for inquiry in layer.get('inquiries', ()):
                need(actor in journal.inquiries[inquiry['id']]['parties'], 'private news projection')
            for news in layer.get('news', ()):
                event = visible.get(int(news['id'].rsplit('.', 1)[-1]))
                need(event and event['kind'] in (EVENTS['news_answer'], v60.EVENTS['news_answer']) and event['result'] == news,
                     'private news evidence')

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            journal = self._interaction_journal()
            now = view['at']
            events = [_clean(event) for event in journal.visible_events.get(actor, ())]
            agreements = [dict(journal.cases[key], stage=_stage(journal.cases[key]))
                          for key in journal.visible_cases.get(actor, ())]
            inquiries = [dict(journal.inquiries[key]) for key in journal.visible_inquiries.get(actor, ())]
            for inquiry in inquiries:
                if inquiry['status'] == 'open' and inquiry['due'] <= now:
                    inquiry['status'] = 'expired'
            busy = self._busy(actor)
            layer = deepcopy(dict(
                schema=SCHEMA, agreements=agreements, inquiries=inquiries, events=events, busy=busy,
                news=[e['result'] for e in events if e['kind'] in (EVENTS['news_answer'], v60.EVENTS['news_answer'])],
                known_sources=list(journal.known_sources.get(actor, {}).values()),
                surveys=list(journal.surveys.get(actor, {}).values()),
                eligible_work={key: [work for work in journal.surveys.get(actor, {})
                                     if key in journal.gather_scope[work] and work not in journal.credited]
                               for key in journal.visible_cases.get(actor, ())},
            ))
            # Stock is a direct local observation, never a remote truth refresh.
            for source in layer['known_sources']:
                source['local'] = (actor not in journal.travelling
                                   and source['place'] == view['society']['location'])
                source['stock'] = (self.state['social_v55']['sources'][source['id']]['stock']
                                   if source['local'] else None)
            view['interaction_v60'] = layer
            layer['opportunities'] = _opportunities(view)
            view['events'] = sorted([e for e in view['events'] if not e['kind'].startswith(PREFIXES)] + events,
                                    key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view


def _clean(event):
    return {k: deepcopy(v) for k, v in event.items() if k != 'command_id'}


def _opportunities(view):
    layer = view['interaction_v60']
    if not view['self']['alive']:
        return []
    actor, at = view['actor'], view['at']
    place = view['society']['location']
    rows = []
    ended = {p for pair in view['interactions']['ended_contacts'] for p in pair if p != actor}
    contacts = {p for section in (view['interactions'], layer) for event in section['events']
                for p in (event['actor'], event['other']) if p and p != actor} - ended

    def add(case, verb, route, terms, target, **facts):
        kind = case['kind']
        objective = ('relationships.exchange' if kind == 'news' else
                     'exploration.discover' if verb in ('travel', 'gather') else 'agreement.resolve')
        rows.append(dict(
            id=f"{case['id']}/{len(rows)}", agreement=case['id'] if kind == 'journey' else None,
            case=case['id'], kind=kind, status=case['status'], stage=case['stage'],
            parties=list(case['parties']), due=case['due'], event_id=case.get('event_id'),
            action=dict(verb=verb, terms=terms), route=route, objective=objective,
            domain='cooperation' if kind == 'journey' else 'information',
            target=target, facts54=facts,
            evidence={k: deepcopy(case[k]) for k in ('source', 'destination', 'quantity', 'ttl',
                       'version', 'consent_versions', 'source_evidence') if k in case},
        ))

    active_peers = {_peer(case['parties'], actor) for case in layer['agreements'] if case['status'] in LIVE}
    asked = {i['parties'][1] for i in layer['inquiries'] if i['parties'][0] == actor}
    for other in sorted(contacts):
        if other not in active_peers:
            intro = dict(id=f'journey-offer.{other}', kind='journey', status='available',
                         stage='negotiate', parties=[actor, other], due=None)
            # Preserve the exact basket candidate used by existing collectors.
            basket = dict(intro, source=None, destination=DESTINATION, quantity=10, ttl=3600)
            add(basket, 'journey_propose', 'propose', dict(to=other, quantity=10, ttl=3600), other, invite=1.)
            for source in layer.get('known_sources', ()):
                stock = source.get('stock')
                quantities = [q for q in (1, 5, 10) if stock is None or 2 * q <= stock]
                for quantity in quantities:
                    for ttl in (1800, 3600):
                        offer = dict(intro, source=source['id'], destination=source['place'],
                                     quantity=quantity, ttl=ttl, source_evidence=source['evidence'])
                        add(offer, 'journey_propose', 'propose', dict(to=other, source=source['id'],
                            destination=source['place'], quantity=quantity, ttl=ttl), other, invite=1.)
        if other not in asked:
            intro = dict(id=f'news-lead.{other}', kind='news', status='available',
                         stage='ask', parties=[actor, other], due=None)
            add(intro, 'news_ask', 'inquire', dict(to=other, place=DESTINATION), other, ask=1.)

    for case in layer['agreements']:
        status, key = case['status'], case['id']
        if status not in LIVE or at >= case['due']:
            continue
        other = _peer(case['parties'], actor)
        if status == 'open':
            terms = dict(proposal=key, version=case['version'])
            if case['author'] == actor:
                add(case, 'journey_withdraw', 'withdraw', terms, other, exit=1.)
                continue
            add(case, 'journey_respond', 'accept', dict(terms, decision='accept'), other, accept=1.)
            add(case, 'journey_respond', 'decline', dict(terms, decision='decline'), other, refuse=1.)
            revised = next((q for q in range(case['quantity'] - 1, 0, -1)
                            if dict(_Journal._term_version(case), quantity=q) not in case['term_versions']), None)
            if revised is not None:
                add(case, 'journey_respond', 'counter', dict(terms, decision='counter', quantity=revised),
                    other, counter=1., terms_revision=1.)
            for source in layer.get('known_sources', ()):
                revision = dict(_Journal._term_version(case), source=source['id'], destination=source['place'])
                if revision not in case['term_versions']:
                    add(case, 'journey_respond', 'counter', dict(terms, decision='counter',
                        source=source['id'], destination=source['place']), other, counter=1., terms_revision=1.)
            continue
        terms = dict(agreement=key)
        add(case, 'journey_exit', 'exit', terms, other, exit=1.)
        if actor in case['paused_by']:
            if at >= case['resume_after'][actor]:
                add(case, 'journey_resume', 'resume', terms, other, commitment=1.)
        else:
            add(case, 'journey_pause', 'pause', terms, other, commitment=.1)
        if status != 'accepted':
            continue
        for work in layer['eligible_work'].get(key, ()):
            add(case, 'journey_contribute', 'contribute', dict(terms, work=work), key, fulfillment=1.)
        if layer['busy']:
            continue
        destination = case['destination']
        if place != destination:
            next_place = destination if destination in PLACES[place] else 'valley'
            seconds = WORK_SECONDS * (1 if next_place == destination else 2)
            if at + seconds < case['due']:
                add(case, 'travel', 'travel', dict(place=next_place), next_place, progress=.5)
        elif actor not in case['ready']:
            add(case, 'journey_check_in', 'rendezvous', terms, key, progress=.5)
        elif (case['stage'] == 'survey' and actor not in case['contributions']
              and not layer['eligible_work'].get(key) and at + WORK_SECONDS < case['due']):
            for source in layer.get('known_sources', ()):
                quantity = case['quantity']
                if (source['place'] == destination and source['local']
                        and (case['source'] is None or source['id'] == case['source'])
                        and source['stock'] >= quantity):
                    add(case, 'gather', 'gather', dict(source=source['id'], quantity=quantity),
                        source['id'], progress=1.)

    sent = defaultdict(set)
    for news in layer['news']:
        if news['subject'] == actor:
            sent[_news_key(actor, news)].add(news['parties'][0])
    for inquiry in layer['inquiries']:
        other, recipient = inquiry['parties']
        if recipient != actor or inquiry['status'] != 'open' or other in ended:
            continue
        case = dict(inquiry, kind='news', stage='answer')
        key = inquiry['id']
        add(case, 'news_decline', 'refuse', dict(inquiry=key), other, refuse=1.)
        newest = {}
        for proof in layer['surveys']:
            if proof['place'] == inquiry['place']:
                newest[_news_key(actor, proof)] = proof
        for meaning, proof in newest.items():
            if other not in sent[meaning] and len(sent[meaning]) < MAX_DISCLOSURES:
                add(case, 'news_answer', 'inform', dict(inquiry=key, proof=proof['work']),
                    other, inform=1., information=1., disclosure=1.)
    return rows


def options(view):
    """Return generic candidates from personal knowledge, including inherited v59 rules."""
    rows = []
    rules = view.get('social_rules', {})
    proofs = {p['id']: p for p in view.get('interactions', {}).get('evidence', ())}
    sent = _disclosure_audiences(rules.get('disclosures', ()))
    duplicates = set()
    for row in v59_options(view):
        action = row['action']
        if action['verb'] == 'social_disclose':
            terms = action['terms']
            meaning = _snapshot_key(proofs[terms['proof']])
            other = terms['to']
            if other in sent[meaning] or len(sent[meaning]) >= MAX_DISCLOSURES or (meaning, other) in duplicates:
                continue
            duplicates.add((meaning, other))
        rows.append(row)
    fields = ('action', 'objective', 'route', 'domain', 'target', 'facts54', 'evidence')
    rows.extend({k: row[k] for k in fields} for row in view.get('interaction_v60', {}).get('opportunities', ()))
    return deepcopy(rows)
