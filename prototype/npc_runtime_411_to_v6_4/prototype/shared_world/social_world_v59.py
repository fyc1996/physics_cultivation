"""Private evidence, obligation repair, and local guild mediation over v57.

A case closes on reviewed, consented payment of its specific offer. Review
does not transfer assets, enforce terms, or forgive the remainder of a debt.
"""
from collections import Counter, defaultdict
from copy import deepcopy

from .cultivation_world_v57 import DUTY_GRAMS, HERB, SECT, SocialWorld as PreviousWorld
from .g1_execution import Rejected, need


SCHEMA = 'social-rules/0.5.9'
PREFIX = 'SocialRule'
MAX_DISCLOSURES = 3
EVENTS = {
    'social_disclose': 'SocialRuleDisclosed',
    'social_verify': 'SocialRuleVerified',
    'social_request_mediation': 'SocialRuleMediationRequested',
    'social_consent_mediation': 'SocialRuleMediationConsent',
    'social_mediate': 'SocialRuleMediated',
}
SOCIAL_VERBS = frozenset(EVENTS)
REPAIR = frozenset(('compensation', 'settlement'))
CONDUCT = {
    'SocialRepaid': 'repaid', 'SocialOverdue': 'overdue',
    'SocialWorkFailed': 'work_failed', 'SocialServiceCancelled': 'service_cancelled',
}


def _evidence(event):
    return dict(id=f'social-event.{event["sequence"]}', subject=event['actor'], to=event['other'],
                topic=event['topic'], value=event['value'], at=event['at'],
                source=('speaker_claim' if event['kind'] == 'SocialClaimed'
                        else 'verified_personal_snapshot'))


def _matches_snapshot(claim, proof):
    stated, observed = claim['value'], proof['value']
    topic = claim['topic']
    if topic == 'money':
        return stated == observed
    if topic == 'skills':
        return stated['role'] == observed['role'] and set(stated['recipes']) == set(observed['recipes'])
    by_id = {row.get('id'): row for row in observed}
    if any('id' in row and row != by_id.get(row['id']) for row in stated):
        return False
    if topic == 'work':
        fields = ('verb', 'started', 'due')
        return (Counter(tuple(row[k] for k in fields) for row in stated) ==
                Counter(tuple(row[k] for k in fields) for row in observed))
    totals = []
    for rows in (stated, observed):
        counts = Counter()
        for row in rows:
            counts[row['item']] += row['quantity']
        totals.append(+counts)
    return totals[0] == totals[1]


class _Ledger:
    """Transient index of the canonical log. Decisions use the same prefix on restore."""

    def __init__(self, state):
        self.state = state
        self.count = 0
        self.tail = None
        self.places = dict.fromkeys(state['actors'], 'valley')
        self.members = {}
        self.dead = set()
        self.ended = defaultdict(set)
        self.evidence = {}
        self.disclosures = defaultdict(set)
        self.verifications = set()
        self.cases = {}
        self.filed = set()
        self.proposals = {}
        self.remaining = {}
        self.payments = {}
        self.conduct = defaultdict(list)
        self.visible_events = defaultdict(list)
        self.visible_cases = defaultdict(list)

    def ingest(self, event):
        kind, actor, other = event['kind'], event['actor'], event['other']
        if kind.startswith(PREFIX):
            for person in event['audience']:
                self.visible_events[person].append(event)
        if kind in ('SocialClaimed', 'SocialInformed'):
            proof = _evidence(event)
            self.evidence[proof['id']] = proof
        elif kind == 'SocialContactEnded':
            self.ended[actor].add(other)
            self.ended[other].add(actor)
        elif kind == 'Died':
            self.dead.add(actor)
        elif kind == 'SocietyJobEnded' and event['outcome'] == 'completed':
            job = self.state['social_v55']['history'][event['work']]
            if job['verb'] == 'travel':
                self.places[actor] = job['terms']['place']
        elif kind == 'SocietyOrganization' and event['organization'] == SECT:
            verb = event['verb']
            if verb == 'organization_join':
                self.members[actor] = 0
            elif verb == 'organization_leave':
                self.members.pop(actor)
            elif verb == 'organization_contribute':
                terms = event['terms']
                if self.state['lots'][terms['lot']]['item'] == HERB:
                    self.members[actor] += terms['quantity']
        elif kind == 'SocialProposed':
            key = event['proposal']
            proposal = self.state['social_v54']['proposals'][key]
            if proposal['parent']:
                self.proposals[proposal['parent']] = 'superseded'
            self.proposals[key] = 'open'
        elif kind == 'SocialResponded':
            key = event['proposal']
            proposal = self.state['social_v54']['proposals'][key]
            self.proposals[key] = 'accepted' if event['decision'] == 'accept' else 'declined'
            if event['decision'] == 'accept' and proposal['kind'] in ('loan', 'borrow', 'help', 'service'):
                self.remaining[proposal['obligation']] = proposal['terms'].get('amount', 0)
        elif kind in ('SocialExpired', 'SocialWithdrawn'):
            self.proposals[event['proposal']] = 'expired' if kind == 'SocialExpired' else 'withdrawn'
        elif kind == 'SocialWorkCompleted':
            self.remaining[event['obligation']] = event['fee']
        elif kind in CONDUCT:
            self._record_conduct(event)
        elif kind == EVENTS['social_disclose']:
            proof = event['result']
            self.evidence[proof['id']] = proof
            self.disclosures[proof['source_proof']].add(other)
        elif kind == EVENTS['social_verify']:
            self.verifications.add((event['result']['claim'], event['result']['proof']))
        elif kind == EVENTS['social_request_mediation']:
            case = event['result']
            self.cases[case['id']] = dict(case, consent=None, review=None)
            self.filed.add(case['proposal'])
            self.visible_cases[actor].append(case['id'])
            self.visible_cases[other].append(case['id'])
        elif kind == EVENTS['social_consent_mediation']:
            case = self.cases[event['result']['case']]
            case['consent'] = event['result']
            if case['consent']['decision'] == 'accept':
                self.visible_cases[case['mediator']].append(case['id'])
        elif kind == EVENTS['social_mediate']:
            self.cases[event['result']['case']]['review'] = event['result']

    def _record_conduct(self, event):
        kind, key = event['kind'], event['obligation']
        outcome = CONDUCT[kind]
        proposal, amount = None, event.get('amount', 0)
        if kind == 'SocialRepaid':
            self.remaining[key] -= amount
            if event['payment_reference'] != key:
                proposal = event['payment_reference']
                outcome = 'compensated' if self.state['social_v54']['proposals'][proposal]['kind'] == 'compensation' else 'settlement_paid'
        row = dict(id=f'social-event.{event["sequence"]}', obligation=key,
                   actor=event['actor'], other=event['other'], at=event['at'],
                   source=kind, outcome=outcome, amount=amount, remaining=self.remaining[key],
                   proposal=proposal)
        if kind == 'SocialWorkFailed':
            row.update(work=event['work'], failure=event['outcome'])
        self.conduct[row['actor']].append(row)
        self.conduct[row['other']].append(row)
        if proposal:
            self.payments[proposal] = (event['sequence'], row)

    def _contact(self, actor, other):
        need(other in self.places and other != actor and other not in self.dead
             and other not in self.ended[actor], 'counterparty_unavailable')

    def _open_offer(self, key, at):
        proposal = self.state['social_v54']['proposals'].get(key)
        return (proposal is not None and self.proposals.get(key) == 'open'
                and proposal['expires'] > at)

    def duty(self, actor):
        grams = self.members.get(actor, 0)
        local = self.places[actor] == 'guild'
        return dict(organization=SECT, member=actor in self.members, local=local,
                    contributed_grams=grams, required_grams=DUTY_GRAMS,
                    authorized=local and grams >= DUTY_GRAMS and actor not in self.dead)

    def payment(self, case):
        match = self.payments.get(case['proposal'])
        if match and case['consent'] and case['consent']['decision'] == 'accept':
            sequence, row = match
            if sequence > case['consent']['sequence']:
                return row
        return None

    def case_view(self, key):
        case = self.cases[key]
        offer = self.proposals[case['proposal']]
        consent, review, payment = case['consent'], case['review'], self.payment(case)
        resolution = None
        if review and payment:
            status = 'resolved'
            remaining = payment['remaining']
            resolution = dict(outcome='partial_payment' if remaining else 'settled',
                              evidence=payment['id'], remaining=remaining)
        elif review:
            status = 'reviewed' if offer == 'open' else 'closed'
        elif consent:
            status = 'awaiting_review' if consent['decision'] == 'accept' else 'declined'
        else:
            status = 'awaiting_consent' if offer == 'open' else 'closed'
        return dict(case, offer_status=offer, payment=payment, status=status, resolution=resolution)

    def decide(self, actor, verb, terms, at, sequence):
        need(actor in self.places and actor not in self.dead, 'actor_unavailable')
        key = f'social-rule.{sequence}'
        if verb == 'social_disclose':
            need(set(terms) == {'to', 'proof'} and all(isinstance(x, str) for x in terms.values()),
                 'disclosure_terms')
            proof = self.evidence.get(terms['proof'])
            need(proof and proof['subject'] == actor and proof['source'] == 'verified_personal_snapshot',
                 'proof_unavailable')
            other = terms['to']
            self._contact(actor, other)
            sent = self.disclosures[proof['id']]
            need(other != proof['to'] and other not in sent and len(sent) < MAX_DISCLOSURES,
                 'disclosure_unavailable')
            result = dict(proof, id=key, to=other, source='consented_snapshot',
                          source_proof=proof['id'], delivered_at=at)
            return other, [actor, other], result
        if verb == 'social_verify':
            need(set(terms) == {'claim', 'proof'} and all(isinstance(x, str) for x in terms.values()),
                 'verification_terms')
            claim, proof = (self.evidence.get(terms[k]) for k in ('claim', 'proof'))
            need(claim and proof and claim['to'] == proof['to'] == actor
                 and claim['source'] == 'speaker_claim' and proof['source'] != 'speaker_claim'
                 and (claim['subject'], claim['topic']) == (proof['subject'], proof['topic']),
                 'proof_unavailable')
            need((claim['id'], proof['id']) not in self.verifications, 'already_verified')
            result = dict(id=key, claim=claim['id'], proof=proof['id'], topic=claim['topic'],
                          subject=claim['subject'], source=proof['source'],
                          source_proof=proof.get('source_proof', proof['id']), claim_at=claim['at'],
                          observed_at=proof['at'], compared_at=at,
                          outcome=('matches_snapshot' if _matches_snapshot(claim, proof)
                                   else 'differs_from_snapshot'))
            return None, [actor], result
        if verb == 'social_request_mediation':
            need(set(terms) == {'proposal', 'mediator'} and all(isinstance(x, str) for x in terms.values()),
                 'mediation_terms')
            proposal_id, mediator = terms['proposal'], terms['mediator']
            proposal = self.state['social_v54']['proposals'].get(proposal_id)
            need(proposal and proposal['author'] == actor and proposal['kind'] in REPAIR
                 and self._open_offer(proposal_id, at) and proposal_id not in self.filed,
                 'mediation_offer_unavailable')
            other = proposal['to']
            obligation = proposal['terms']['obligation']
            debt = self.state['social_v54']['obligations'].get(obligation)
            amount = proposal['terms']['amount']
            need(debt and (debt['debtor'], debt['creditor']) == (actor, other)
                 and self.remaining[obligation] >= amount, 'mediation_offer_unavailable')
            need(self.places[actor] == 'guild', 'mediation_not_local')
            need(mediator != other, 'counterparty_unavailable')
            self._contact(actor, other)
            self._contact(actor, mediator)
            result = dict(id=key, proposal=proposal_id, obligation=obligation, amount=amount,
                          debtor=actor, creditor=other, mediator=mediator, organization=SECT, filed_at=at)
            return other, [actor, other], result

        required = {'case', 'decision'} if verb == 'social_consent_mediation' else {'case'}
        need(set(terms) == required and isinstance(terms['case'], str), 'mediation_terms')
        case = self.cases.get(terms['case'])
        if verb == 'social_consent_mediation':
            decision = terms['decision']
            need(decision in ('accept', 'decline'), 'mediation_terms')
            need(case and actor == case['creditor'] and case['consent'] is None
                 and self._open_offer(case['proposal'], at), 'mediation_case_unavailable')
            other = case['debtor']
            audience = [other, actor]
            if decision == 'accept':
                need(self.places[actor] == 'guild', 'mediation_not_local')
                self._contact(actor, case['mediator'])
                self._contact(actor, other)
                audience.append(case['mediator'])
            return other, audience, dict(id=key, case=case['id'], decision=decision, at=at, sequence=sequence)

        need(case and actor == case['mediator'] and case['review'] is None
             and case['consent'] and case['consent']['decision'] == 'accept', 'mediation_case_unavailable')
        duty = self.duty(actor)
        need(duty['authorized'], 'mediation_duty_required')
        payment = self.payment(case)
        open_offer = self._open_offer(case['proposal'], at)
        remaining = self.remaining[case['obligation']]
        if payment:
            outcome = 'payment_recorded'
        elif open_offer and remaining >= case['amount']:
            outcome = 'offer_confirmed'
        elif open_offer:
            outcome = 'offer_changed'
        else:
            outcome = 'offer_closed'
        result = dict(id=key, case=case['id'], proposal=case['proposal'], obligation=case['obligation'],
                      at=at, outcome=outcome, remaining=remaining,
                      payment=payment['id'] if payment else None, duty=duty)
        return case['debtor'], [case['debtor'], case['creditor'], actor], result


class SocialWorld(PreviousWorld):
    def _apply(self, actor, verb, terms):
        if verb not in SOCIAL_VERBS:
            return super()._apply(actor, verb, terms)
        s = self.state
        ledger = self._social_ledger()
        need(actor in s['actors'] and s['actors'][actor]['alive'], 'actor_unavailable')
        other, audience, result = ledger.decide(actor, verb, terms, s['now'], s['sequence'] + 1)
        self._event(EVENTS[verb], actor, other, audience=audience, result=deepcopy(result),
                    command_id=self._pending_command[0])
        return result['id']

    def _social_ledger(self):
        s = self.state
        events = s['events']
        count = len(events)
        if s['sequence'] != count:
            raise ValueError('v59 social rules event extent')
        ledger = getattr(self, '_social_cache', None)
        if (ledger is None or ledger.state is not s or ledger.count > count
                or (ledger.count and events[ledger.count - 1] is not ledger.tail)):
            ledger = _Ledger(s)
        for index in range(ledger.count, count):
            ledger.ingest(events[index])
        ledger.count = count
        ledger.tail = events[-1] if events else None
        self._social_cache = ledger
        return ledger

    def _validate_social_rules(self):
        s = self.state
        ledger = _Ledger(s)
        commands = set()
        for event in s['events']:
            if event['kind'].startswith(PREFIX):
                cid = event['command_id']
                if cid in s['receipts']:
                    request = s['receipts'][cid]['request']
                    actor, verb, terms = (request[k] for k in ('actor', 'verb', 'terms'))
                else:
                    pending = self._pending_command
                    need(pending and pending[0] == cid, 'missing command')
                    _, actor, verb, terms = pending
                need(cid not in commands and EVENTS.get(verb) == event['kind'], 'event origin')
                other, audience, result = ledger.decide(actor, verb, terms, event['at'], event['sequence'])
                need(event == dict(kind=EVENTS[verb], actor=actor, other=other, at=event['at'],
                                   sequence=event['sequence'], audience=audience, result=result,
                                   command_id=cid), 'event payload')
                self._command_origin(cid, actor, (verb,), terms, result['id'], event['at'])
                commands.add(cid)
            ledger.ingest(event)
        need(all(cid in commands for cid, row in s['receipts'].items()
                 if row['receipt']['accepted'] and row['request']['verb'] in SOCIAL_VERBS), 'missing event')

    def validate(self):
        super().validate()
        try:
            self._validate_social_rules()
        except (Rejected, KeyError, TypeError, IndexError) as error:
            raise ValueError('v59 social rules save: ' + str(error)) from error

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            ledger = self._social_ledger()
            events = [{k: v for k, v in event.items() if k != 'command_id'}
                      for event in ledger.visible_events.get(actor, ())]
            rules = deepcopy(dict(
                schema=SCHEMA, duty=ledger.duty(actor), events=events,
                cases=[ledger.case_view(key) for key in ledger.visible_cases.get(actor, ())],
                disclosures=[e['result'] for e in events if e['kind'] == EVENTS['social_disclose']],
                verifications=[e['result'] for e in events if e['kind'] == EVENTS['social_verify']],
                conduct=ledger.conduct.get(actor, []),
            ))
            view['events'] = sorted([e for e in view['events'] if not e['kind'].startswith(PREFIX)] + rules['events'],
                                    key=lambda e: e['sequence'])
            view['interactions']['events'] = [e for e in view['interactions']['events']
                                               if not e['kind'].startswith(PREFIX)]
            view['social_rules'] = rules
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view


def options(view):
    """Return stage 4 candidates using only information already in the actor's view."""
    rules = view.get('social_rules')
    if not rules or not view['self']['alive']:
        return []
    rows = []
    actor = view['actor']
    interactions = view['interactions']
    evidence = interactions['evidence'] + rules['disclosures']
    ended = {other for pair in interactions['ended_contacts'] for other in pair if other != actor}
    contacts = sorted({person for e in interactions['events'] for person in (e['actor'], e['other'])
                       if person and person != actor} - ended)

    def add(verb, target, route, terms, objective='agreement.resolve', **facts):
        rows.append(dict(action=dict(verb=verb, terms=terms), target=target, objective=objective,
                         route=route, domain='social_rules', facts54=facts))

    sent = defaultdict(set)
    for proof in rules['disclosures']:
        if proof['subject'] == actor:
            sent[proof['source_proof']].add(proof['to'])
    checked = {(r['claim'], r['proof']) for r in rules['verifications']}
    received = defaultdict(list)
    for proof in evidence:
        if proof['to'] == actor and proof['source'] != 'speaker_claim':
            received[proof['subject'], proof['topic']].append(proof['id'])
        if proof['subject'] == actor and proof['source'] == 'verified_personal_snapshot':
            audience = sent[proof['id']]
            if len(audience) < MAX_DISCLOSURES:
                for other in contacts:
                    if other != proof['to'] and other not in audience:
                        add('social_disclose', other, 'inform', dict(to=other, proof=proof['id']),
                            objective='relationships.exchange', inform=1., disclosure=1.)
    for claim in interactions['evidence']:
        if claim['to'] == actor and claim['source'] == 'speaker_claim':
            for proof in received[claim['subject'], claim['topic']]:
                if (claim['id'], proof) not in checked:
                    add('social_verify', claim['id'], 'verify', dict(claim=claim['id'], proof=proof),
                        objective='relationships.exchange', information=1.)

    cases = {case['proposal']: case for case in rules['cases']}
    proposals = [p for p in interactions['proposals'] if p['kind'] in REPAIR
                 and p['status'] == 'open' and p['expires'] > view['at']]
    debts = {debt['id']: debt for debt in interactions['obligations']}
    funds = view['self']['money']
    for debt in debts.values():
        if actor != debt['debtor'] or not debt['remaining'] or funds <= 0:
            continue
        key, creditor = debt['id'], debt['creditor']
        amount = min(funds, debt['remaining'], 10000)
        add('repay', key, 'repay', dict(obligation=key, amount=amount), repay=1., cost=amount/40)
        if creditor not in ended and not any(p['author'] == actor and p['terms']['obligation'] == key for p in proposals):
            add('social_propose', key, 'repair', dict(to=creditor, kind='compensation', ttl=3600,
                terms=dict(obligation=key, amount=amount)), repair=1., cost=amount/40)
    for proposal in proposals:
        key = proposal['id']
        debt = debts.get(proposal['terms']['obligation'])
        if not debt or proposal['terms']['amount'] > debt['remaining']:
            continue
        if proposal['author'] == actor and proposal['to'] not in ended and rules['duty']['local'] and key not in cases:
            for mediator in contacts:
                if mediator != proposal['to']:
                    add('social_request_mediation', key, 'mediate', dict(proposal=key, mediator=mediator), repair=1.)
        if proposal['to'] == actor and proposal['author'] not in ended:
            add('social_respond', key, 'accept', dict(proposal=key, version=proposal['version'], decision='accept'), repair=1.)
    for case in rules['cases']:
        key, consent = case['id'], case['consent']
        if actor == case['creditor'] and consent is None and case['offer_status'] == 'open':
            if rules['duty']['local'] and not {case['debtor'], case['mediator']} & ended:
                add('social_consent_mediation', key, 'accept', dict(case=key, decision='accept'), repair=1.)
            add('social_consent_mediation', key, 'refuse', dict(case=key, decision='decline'), exit=1.)
        if actor == case['mediator'] and rules['duty']['authorized'] and case['review'] is None:
            add('social_mediate', key, 'mediate', dict(case=key), repair=1., perform=1.)
    return rows
