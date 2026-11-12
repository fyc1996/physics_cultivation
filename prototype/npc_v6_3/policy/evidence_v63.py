"""Follow through on visible v59 evidence with existing native commands."""
from collections import defaultdict
from copy import deepcopy

from prototype.shared_world.social_world_v59 import MAX_DISCLOSURES

from .mind_v5 import digest


LOANS = ('loan', 'borrow')
FOLLOWTHROUGH_VERBS = ('inquire', 'inform', 'social_disclose', 'social_respond', 'withdraw_proposal')


def _event_id(event):
    return f"social-event.{event['sequence']}"


def _topics(proposal, party):
    kind, terms = proposal['kind'], proposal['terms']
    if kind in LOANS:
        return ('money',)
    if kind == 'barter':
        return ('inventory',)
    if kind in ('service', 'help'):
        if party == proposal['roles']['recipient']:
            return ('skills', 'work')
        return ('money',) if terms.get('fee') else ()
    if kind == 'teaching':
        if party == terms['teacher']:
            return ('skills', 'work')
        return ('money', 'work') if terms['fee'] else ('work',)
    return ()


class _Knowledge:
    def __init__(self, view):
        actor, now = view['actor'], view['at']
        interactions = view.get('interactions', {})
        rules = view.get('social_rules', {})
        events = [*interactions.get('events', ()), *rules.get('events', ())]
        self.events = sorted((e for e in events if e['at'] <= now), key=lambda e: e['sequence'])
        self.sequence = {_event_id(e): e['sequence'] for e in self.events}
        self.sent = defaultdict(set)
        self.inquiries = defaultdict(list)
        self.answers = {}
        self.disclosures = defaultdict(list)
        for e in self.events:
            kind = e['kind']
            if kind == 'SocialInquiry':
                self.inquiries[e['actor'], e['other'], e['topic']].append(e)
            elif kind in ('SocialInformed', 'SocialRefused') and e.get('inquiry'):
                self.answers[e['inquiry']] = e
            elif kind == 'SocialRuleDisclosed':
                proof = e['result']
                self.sequence[proof['id']] = e['sequence']
                self.disclosures[e['actor'], e['other'], proof['topic']].append(proof)
                if e['actor'] == actor:
                    self.sent[proof['source_proof']].add(e['other'])

        direct = interactions.get('evidence', ())
        self.reports = {r['id']: r for r in (*direct, *rules.get('disclosures', ()))
                        if r['at'] <= now and r['id'] in self.sequence}
        self.own, self.latest = defaultdict(list), {}
        for proof in self.reports.values():
            if proof['subject'] == actor and proof['source'] == 'verified_personal_snapshot':
                self.own[proof['topic']].append(proof)
            if proof['to'] == actor and proof['source'] != 'speaker_claim':
                key = (proof['subject'], proof['topic'])
                previous = self.latest.get(key)
                if previous is None or self.snapshot_order(proof) > self.snapshot_order(previous):
                    self.latest[key] = proof

        self.checks = {}
        for e in self.events:
            if e['kind'] != 'SocialRuleVerified' or e['actor'] != actor:
                continue
            check = e['result']
            topic = (check['subject'], check['topic'])
            claim, proof = (self.reports.get(check[k]) for k in ('claim', 'proof'))
            if (not claim or not proof or claim['to'] != actor or proof['to'] != actor
                    or (claim['subject'], claim['topic']) != topic
                    or (proof['subject'], proof['topic']) != topic
                    or claim['source'] != 'speaker_claim' or proof['source'] == 'speaker_claim'):
                continue
            # Rechecking an old snapshot cannot renew it. An explicit match can
            # resolve a discrepancy about that same snapshot.
            rank = (proof['at'], self.sequence[proof['id']], check['outcome'] == 'matches_snapshot')
            previous = self.checks.get(topic)
            if previous is None or rank > previous[0]:
                self.checks[topic] = (rank, check, proof)

        self.unavailable = {other for pair in interactions.get('ended_contacts', ())
                            for other in pair if other != actor}
        self.unavailable.update(e['actor'] for e in view.get('events', ())
                                if e['kind'] == 'Died' and e['at'] <= now)

    def disclosed_after(self, inquiry):
        reports = self.disclosures[inquiry['other'], inquiry['actor'], inquiry['topic']]
        return [p for p in reports if p['at'] >= inquiry['at'] and self.sequence[p['id']] > inquiry['sequence']]

    def snapshot_order(self, proof):
        return proof['at'], self.sequence[proof['id']]

    def reply(self, inquiry, response):
        proofs = self.disclosed_after(inquiry)
        if response and response['kind'] == 'SocialInformed':
            proofs.append(self.reports[_event_id(response)])
        return max(proofs, key=self.snapshot_order, default=None)


def _option(view, proposal, peer, action, refs, reason, adjustment, *, route,
            feasibility='feasible', pending=False, offer=True, facts=None):
    verb = action['verb']
    now, deadline = view['at'], proposal['expires']
    refs = list(dict.fromkeys((proposal['id'], *refs)))
    objective = ('resources.money' if route == 'accept' else 'agreement.resolve'
                 if verb in ('social_respond', 'withdraw_proposal') else 'relationships.exchange')
    support = {'inquire': dict(ask=1., information=1.), 'inform': dict(inform=1., requested=1.),
               'social_disclose': dict(inform=1., disclosure=1., requested=1.)}
    row = dict(action=action, target=peer, domain='social_rules', route=route, objective=objective,
               key=digest((objective, action)), evidence_refs=refs, facts54=facts or support.get(verb, {}))
    steps = [deepcopy(action)]
    if pending:
        steps.append(dict(verb='response', subject=peer, topic=action['terms']['topic']))
    plan = dict(family='evidence', steps=steps, earliest_start=now, first_action_at=now,
                expected_finish=None if pending or feasibility == 'blocked' else now,
                deadline=deadline, deadline_kind='offer_expiry', feasibility=feasibility,
                reason=reason, evidence=refs, selection_adjustment=adjustment)
    return row, plan, offer


def _loan_options(view, proposal, peer, check, proof, refs, corroborated, refused):
    actor = view['actor']
    base = dict(proposal=proposal['id'], version=proposal['version'])
    lender = proposal['roles']['initiator' if proposal['kind'] == 'loan' else 'recipient']
    amount = proposal['terms']['amount']
    own_reserved = (view.get('continuation', {}).get('ongoing') or {}).get('price', 0)
    own_funded = lender != actor or view['self']['money'] - own_reserved >= amount
    peer_supported = proof['at'] >= proposal['created'] and proof['value'] >= amount
    favorable = corroborated and peer_supported and own_funded
    if not favorable:
        if not own_funded:
            reason, adjustment = 'own_loan_funds_unavailable', .40
        elif corroborated:
            reason, adjustment = 'loan_snapshot_does_not_support_terms', .32
        elif refused:
            reason, adjustment = 'information_request_declined', .40
        elif check['claim_at'] != check['observed_at']:
            reason, adjustment = 'snapshot_times_differ', .12
        else:
            reason, adjustment = 'snapshot_conflict', .34
        if proposal['to'] == actor:
            action = dict(verb='social_respond', terms=dict(base, decision='decline'))
            yield _option(view, proposal, peer, action, refs, reason, adjustment, route='decline',
                          facts=dict(refuse=1., requested=1.))
        else:
            action = dict(verb='withdraw_proposal', terms=base)
            yield _option(view, proposal, peer, action, refs, reason, adjustment, route='withdraw',
                          facts=dict(exit=1.))
    if proposal['to'] != actor:
        return

    if not own_funded:
        reason, feasibility, adjustment = 'own_loan_funds_unavailable', 'blocked', -.55
    elif favorable:
        reason, feasibility, adjustment = 'loan_snapshot_corroborated', 'conditional', .54 if lender == peer else .20
    elif corroborated:
        reason, feasibility, adjustment = 'loan_snapshot_does_not_support_terms', 'conditional', -.44
    else:
        reason, feasibility, adjustment = 'loan_evidence_unresolved', 'conditional', -.48
    action = dict(verb='social_respond', terms=dict(base, decision='accept'))
    receiving = lender != actor
    facts = dict(accept=1., requested=1., commitment=.4, income=amount/40 if receiving else 0.,
                 cost=0. if receiving else amount/40)
    yield _option(view, proposal, peer, action, refs, reason, adjustment, route='accept',
                  feasibility=feasibility, offer=favorable, facts=facts)


def _request_options(view, known, proposal, peer, topic):
    actor = view['actor']
    inquiry = next(reversed(known.inquiries[peer, actor, topic]), None)
    if inquiry is None or inquiry['at'] < proposal['created']:
        return
    ref = _event_id(inquiry)
    if ref in known.answers or known.disclosed_after(inquiry):
        return
    action = dict(verb='inform', terms=dict(to=peer, topic=topic, inquiry=ref))
    yield _option(view, proposal, peer, action, [ref], 'respond_to_scoped_inquiry', .36, route='inform')
    proofs = (p for p in known.own[topic] if p['to'] != peer and p['at'] >= inquiry['at']
              and len(known.sent[p['id']]) < MAX_DISCLOSURES and peer not in known.sent[p['id']])
    proof = max(proofs, key=known.snapshot_order, default=None)
    if proof:
        action = dict(verb='social_disclose', terms=dict(to=peer, proof=proof['id']))
        yield _option(view, proposal, peer, action, [ref, proof['id']], 'share_own_snapshot', .38, route='inform')


def _options(view):
    if not view.get('self', {}).get('alive') or not view.get('social_rules'):
        return
    actor, now = view['actor'], view['at']
    proposals = [*view.get('interactions', {}).get('proposals', ()),
                 *(p for p in view.get('society', {}).get('proposals', ()) if p['kind'] == 'teaching')]
    active = [p for p in proposals if actor in (p['author'], p['to']) and p['status'] == 'open'
              and p['created'] <= now < p['expires'] and (_topics(p, p['author']) or _topics(p, p['to']))]
    if not active:
        return
    known = _Knowledge(view)
    for proposal in sorted(active, key=lambda p: (p['expires'], p['id'])):
        peer = proposal['author'] if proposal['to'] == actor else proposal['to']
        if peer in known.unavailable:
            continue
        for topic in _topics(proposal, peer):
            record = known.checks.get((peer, topic))
            if record is None:
                continue
            (_, proof_seq, _), check, proof = record
            inquiry = next(reversed(known.inquiries[actor, peer, topic]), None)
            asked = inquiry is not None and inquiry['sequence'] > proof_seq
            answer = known.answers.get(_event_id(inquiry)) if asked else None
            reply = known.reply(inquiry, answer) if asked else None
            matched = check['outcome'] == 'matches_snapshot'
            refs = [check['id'], check['claim'], check['proof']]
            if asked:
                refs.append(_event_id(inquiry))
            if answer:
                refs.append(_event_id(answer))
            if reply:
                refs.append(reply['id'])
            if not matched:
                action = dict(verb='inquire', terms=dict(to=peer, topic=topic))
                reason = ('snapshot_times_differ' if check['claim_at'] != check['observed_at']
                          else 'snapshot_conflict')
                yield _option(view, proposal, peer, action, refs, reason if not asked else 'evidence_already_queried',
                              .62 if not asked else -.55, route='inquire', pending=True,
                              feasibility='blocked' if asked else 'conditional', offer=not asked)
            if proposal['kind'] in LOANS:
                latest = known.latest.get((peer, topic), proof)
                refs.append(latest['id'])
                refused = answer is not None and answer['kind'] == 'SocialRefused'
                yield from _loan_options(view, proposal, peer, check, latest, refs, matched or bool(reply), refused)
        for topic in _topics(proposal, actor):
            yield from _request_options(view, known, proposal, peer, topic)


def candidates(view, mind) -> list[dict]:
    """Return distinct native actions grounded in the actor's own projection."""
    rows = {}
    for row, _, offer in _options(view):
        if offer:
            rows.setdefault(digest(row['action']), row)
    return list(rows.values())


def assess(view, mind, row) -> dict | None:
    """Bind a native candidate to its current evidence, including inherited rows."""
    action = row['action']
    if action['verb'] not in FOLLOWTHROUGH_VERBS:
        return None
    return next((plan for option, plan, _ in _options(view) if option['action'] == action), None)
