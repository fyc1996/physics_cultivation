"""Teaching choices over personal K and native society commands.

An agreement binds a purpose to otherwise ordinary travel. Unknown partner
presence is conditional and resolved by the native work command. A recorded
rejection can postpone another attempt without occupying either participant.
"""
from copy import deepcopy

from prototype.shared_world.g1_execution import integer
from prototype.shared_world.social_v55 import DAY, TEACH_SECONDS

from .deliberation_v62 import _own_work, _origin, _plan, _release
from .mind_v5 import digest
from .protocol_v56 import LEASES


WORKPLACE = 'valley'
TRAVEL_SECONDS = 300  # One native social_v55 leg.
ACTIVE = ('accepted', 'waiting', 'working')
REPEATED_QUOTE = 'unchanged_rejected_quote'
FEES = (2, 8, 16, 32)


def _action(verb, **terms):
    return dict(verb=verb, terms=terms)


def _row(action, actor, peer, lesson, *refs):
    verb, terms = action['verb'], action['terms']
    objective = 'resources.money' if lesson['teacher'] == actor else 'learning.skill'
    return dict(action=deepcopy(action), objective=objective, domain='cooperation',
                route=terms.get('decision', verb), target=peer, evidence_refs=list(refs))


def _valid_lesson(terms, parties):
    return (isinstance(terms, dict) and set(terms) == {'teacher', 'recipe', 'seconds', 'fee'}
            and isinstance(terms['recipe'], str) and terms['recipe'] in TEACH_SECONDS
            and isinstance(terms['teacher'], str) and terms['teacher'] in parties
            and integer(terms['fee'], 0, 10000)
            and integer(terms['seconds'], TEACH_SECONDS[terms['recipe']], 28800))


def _same_lesson(left, right):
    return left['teacher'] == right['teacher'] and left['recipe'] == right['recipe']


class _Teaching:
    def __init__(self, view, mind):
        self.view = view
        self.actor, self.now = view['actor'], view['at']
        society = view.get('society', {})
        self.society = society
        self.skills = set(society.get('skills', ()))
        self.proposals = {p['id']: p for p in society.get('proposals', ())
                          if p['kind'] == 'teaching' and self.actor in p['roles'].values()}
        self.open = [p for p in self.proposals.values() if p['status'] == 'open' and p['expires'] > self.now]
        self.agreements = {g['id']: g for g in society.get('agreements', ())
                           if g['kind'] == 'teaching' and self.actor in g['roles'].values()}
        self.active = [g for g in self.agreements.values() if g['status'] in ACTIVE]
        self.contacts = set(view.get('social', {}).get('contacts', ()))
        interactions = view.get('interactions', {})
        self.ended = {p for pair in interactions.get('ended_contacts', ()) if self.actor in pair
                      for p in pair if p != self.actor}
        self.reports = {}
        for record in interactions.get('evidence', ()):
            key = (record.get('subject'), record.get('topic'))
            prior = self.reports.get(key)
            if (record.get('to') == self.actor and record.get('source') == 'verified_personal_snapshot'
                    and record['at'] <= self.now and (prior is None or prior['at'] <= record['at'])):
                self.reports[key] = record
        self.rejected = {digest(ep['action']): ep for ep in getattr(mind, 'state', {}).get('episodes', ())
                         if ep.get('accepted') is False and ep.get('action') and ep['at'] <= self.now
                         and ep['action']['verb'] in ('society_propose', 'society_respond', 'society_work')}
        self.job = _own_work(view)
        self.location = society.get('location')
        cash = view.get('self', {}).get('money')
        reading = view.get('continuation', {}).get('ongoing') or {}
        self.cash = max(0, cash - reading.get('price', 0)) if type(cash) is int else None

    def peer(self, case):
        return next(p for p in case['roles'].values() if p != self.actor)

    def history(self, proposal):
        while proposal:
            yield proposal
            proposal = self.proposals.get(proposal.get('parent'))

    def related(self, cases, peer, lesson):
        return [case for case in cases if peer in case['roles'].values()
                and _same_lesson(case['terms'], lesson)]

    def skill_report(self, peer):
        report = self.reports.get((peer, 'skills'), {})
        value = report.get('value')
        return report if isinstance(value, dict) else {}

    def peer_skills(self, peer):
        value = self.skill_report(peer).get('value', {})
        learned = {g['terms']['recipe'] for g in self.agreements.values() if g['status'] == 'completed'
                   and peer in g['roles'].values() and g['terms']['teacher'] != peer}
        return set(value.get('recipes', ())) | learned

    def return_leg(self):
        opportunity = next((op for op in self.society.get('opportunities', ())
                            if op['kind'] == 'travel' and op['place'] == WORKPLACE), None)
        barred = any(access['origin'] == self.location and access['destination'] == WORKPLACE
                     and not access['allowed'] and (access.get('until') is None or self.now < access['until'])
                     for access in self.view.get('local_v61', {}).get('route_access', ()))
        return opportunity if not barred and self.location != WORKPLACE else None

    def timing(self, lesson):
        release = _release(self.view, self.job)
        origin = _origin(self.view, self.job)
        leg = self.return_leg()
        travel = 0 if origin == WORKPLACE else None
        if origin != WORKPLACE and origin == self.location and leg:
            travel = leg['seconds']
        elif origin != WORKPLACE and origin != self.location:
            # A current native travel job can change the starting place.
            known = any(p['id'] == origin and WORKPLACE in p['adjacent']
                        for p in self.society.get('places', ()))
            if known:
                travel = TRAVEL_SECONDS
        start = release + travel if release is not None and travel is not None else None
        return travel, start, start + lesson['seconds'] if start is not None else None

    def quote_conflict(self, action, proposal, peer, lesson, history):
        open_quotes = self.related(self.open, peer, lesson)
        duplicates = [p['id'] for p in (*open_quotes, *history) if p['terms'] == lesson]
        if duplicates:
            return REPEATED_QUOTE, duplicates
        rejection = self.rejected.get(digest(action), {})
        if rejection.get('reason') == 'duplicate_society_proposal':
            # A closed matching version is evidence that the blocker cleared.
            # Retain an exact rejection if K still shows an open negotiation
            # but is missing the matching version that caused the receipt.
            visible = self.related(self.proposals.values(), peer, lesson)
            if open_quotes and not any(p['terms'] == lesson for p in visible):
                return REPEATED_QUOTE, []
        active = self.related(self.active, peer, lesson) if not proposal else []
        if active:
            return 'teaching_already_accepted', [g['id'] for g in active]
        return None, []

    def assess(self, row):
        action = row['action']
        verb, terms = action['verb'], action['terms']
        if verb == 'wait':
            committed = next((g for g in self.active if self.actor in g['ready']), None)
            if committed:
                lesson = committed['terms']
                finish = committed.get('due')
                return dict(_plan(row, 'teaching', first_at=self.now, start=self.now,
                                  finish=finish, evidence=[committed['id']],
                                  uncertain='agreed_lesson_pending'),
                            selection_adjustment=.45,
                            tradeoffs=dict(preserves_agreed_outcome=True,
                                           lesson_seconds=lesson['seconds'],
                                           role='teacher' if lesson['teacher'] == self.actor else 'student'))
        if verb == 'society_propose' and terms.get('kind') == 'teaching':
            return self.quote(row, None)
        if verb in ('society_respond', 'society_withdraw'):
            proposal = self.proposals.get(terms.get('proposal'))
            if proposal:
                return self.quote(row, proposal)
        if verb in ('society_work', 'society_exit'):
            agreement = self.agreements.get(terms.get('agreement'))
            if agreement:
                return self.follow(row, agreement)
        if verb == 'travel':
            for ref in row.get('evidence_refs', ()):
                agreement = self.agreements.get(ref)
                if agreement:
                    return self.follow(row, agreement)
        return None

    def quote(self, row, proposal):
        action = row['action']
        verb, terms = action['verb'], action['terms']
        decision = terms.get('decision')
        peer = self.peer(proposal) if proposal else terms.get('to')
        history = list(self.history(proposal))
        report = self.skill_report(peer)
        refs = [*(p['id'] for p in history), report.get('id')]
        ttl = terms.get('ttl')
        expiry = proposal['expires'] if proposal else self.now + ttl if integer(ttl, 1, 7*DAY) else None
        blocked = None
        if not self.view.get('self', {}).get('alive', True):
            blocked = 'actor_unavailable'
        elif proposal:
            expected = proposal['author'] if verb == 'society_withdraw' else proposal['to']
            if (proposal not in self.open or self.actor != expected
                    or not integer(terms.get('version'), proposal['version'], proposal['version'])):
                blocked = 'teaching_offer_unavailable'
            required = {'proposal', 'version'}
            if verb == 'society_respond':
                required.add('decision')
                if decision == 'counter':
                    required.add('terms')
                if decision not in ('accept', 'counter', 'decline'):
                    blocked = blocked or 'society_response_terms'
            if set(terms) != required:
                blocked = blocked or 'society_response_terms'
        elif expiry is None or peer not in self.contacts:
            blocked = 'teaching_offer_unavailable'
        elif set(terms) != {'to', 'kind', 'terms', 'ttl'}:
            blocked = 'society_proposal_terms'
        if verb != 'society_withdraw' and peer in self.ended:
            blocked = 'contact_ended'

        def plan(**fields):
            return _plan(row, 'teaching', first_at=self.now, deadline=expiry,
                         deadline_kind='offer_expiry' if expiry is not None else None,
                         blocked=blocked, evidence=refs, **fields)

        if verb == 'society_withdraw' or decision == 'decline':
            return plan(start=self.now, finish=self.now)
        lesson = proposal['terms'] if decision == 'accept' else terms.get('terms')
        if not _valid_lesson(lesson, (self.actor, peer)):
            blocked = blocked or 'teaching_terms'
            return plan(start=self.now, finish=self.now)
        if verb == 'society_propose' or decision == 'counter':
            conflict, evidence = self.quote_conflict(action, proposal, peer, lesson, history)
            blocked = blocked or conflict
            refs.extend(evidence)
        blocked = blocked or self.skill_conflict(peer, lesson)
        travel, start, finish = self.timing(lesson)
        tradeoffs = self.tradeoffs(lesson, travel)
        uncertain = 'tuition_unfunded' if tradeoffs['cash_shortfall'] else 'lesson_readiness_pending'
        followup = [dict(verb='travel', places=[WORKPLACE], seconds=travel)] if travel else []
        adjustment = self.quote_adjustment(peer, lesson, history, decision)
        commitments = [g for g in self.active if self.skill_conflict(self.peer(g), g['terms']) is None]
        if commitments:
            # Another lesson can follow later, but accepting it now competes
            # for the same participant's readiness and attention.
            adjustment -= 1.2 * min(2, len(commitments))
            tradeoffs['unfinished_lessons'] = [g['id'] for g in commitments]
            refs.extend(g['id'] for g in commitments)
        return dict(plan(start=start, finish=finish, steps=[*followup, dict(verb='lesson', **lesson)],
                         uncertain=uncertain), tradeoffs=tradeoffs, selection_adjustment=adjustment)

    def skill_conflict(self, peer, lesson):
        recipe = lesson['recipe']
        if lesson['teacher'] == self.actor:
            if recipe not in self.skills:
                return 'teacher_unqualified'
            if recipe in self.peer_skills(peer):
                return 'skill_already_learned'
        elif recipe in self.skills:
            return 'skill_already_learned'
        return None

    def tradeoffs(self, lesson, travel, *, own_ready=False, peer_ready=False):
        teaching = lesson['teacher'] == self.actor
        fee = lesson['fee']
        shortfall = max(0, fee - self.cash) if not teaching and self.cash is not None else None
        return dict(role='teacher' if teaching else 'student', tuition_delta=fee if teaching else -fee,
                    cash_shortfall=shortfall, lesson_seconds=lesson['seconds'], own_travel_seconds=travel,
                    own_ready=own_ready, peer_ready=peer_ready)

    def quote_adjustment(self, peer, lesson, history, decision):
        fee = lesson['fee']
        extra_time = (lesson['seconds'] - TEACH_SECONDS[lesson['recipe']]) / 28800
        adjustment = -.12 * extra_time
        if decision == 'accept':
            affordable = lesson['teacher'] == self.actor or (self.cash is not None and fee <= self.cash)
            return adjustment + (.20 if fee and affordable else 0.)
        if not history:
            pending = self.related(self.open, peer, lesson)
            past = self.related(self.proposals.values(), peer, lesson)
            repeated = any(p['author'] == self.actor and p['terms'] == lesson and p['status'] == 'declined'
                           and self.now - p['responded_at'] < DAY for p in past)
            # Lower initial asks and serious paid bids leave room to negotiate.
            adjustment += .08 if 0 < fee <= 8 else -.10 if fee == 0 else -.10 * min(1., fee/32)
            return adjustment - .18 * min(2, len(pending)) - .18 * repeated
        opening = history[0]['terms']
        own_quote = next((p['terms'] for p in history if p['author'] == self.actor), None)
        gap = abs(fee - opening['fee'])
        if own_quote is not None and _same_lesson(own_quote, lesson):
            prior_gap = max(1, abs(own_quote['fee'] - opening['fee']))
            adjustment += .24 * max(-1., 1. - gap / prior_gap)
            if fee == opening['fee'] and lesson['seconds'] >= opening['seconds']:
                adjustment -= .12
        else:
            adjustment -= .16 * min(1., gap / max(8, opening['fee']))
        if fee == 0:
            adjustment -= .08
        return adjustment

    def follow(self, row, agreement):
        verb, terms = row['action']['verb'], row['action']['terms']
        peer, lesson = self.peer(agreement), agreement['terms']
        own_ready, peer_ready = (actor in agreement['ready'] for actor in (self.actor, peer))
        refs = [agreement['id'], agreement.get('proposal')]
        blocked = None
        uncertain = None
        start = finish = self.now
        deadline = None
        followup = []
        adjustment = 0.
        tradeoffs = self.tradeoffs(lesson, None, own_ready=own_ready, peer_ready=peer_ready)
        if verb == 'society_exit':
            # Ending an achievable agreement forfeits its expected skill or fee.
            # Known impossibility and a funding shortfall make exit useful again.
            conflict = self.skill_conflict(peer, lesson)
            adjustment = .25 if conflict or tradeoffs['cash_shortfall'] else -.95
            tradeoffs['forgoes_agreed_outcome'] = not bool(conflict or tradeoffs['cash_shortfall'])
        if agreement not in self.active or not self.view.get('self', {}).get('alive', True):
            blocked = 'teaching_agreement_unavailable'
        elif verb != 'travel' and set(terms) != {'agreement'}:
            blocked = 'society_work_terms'
        elif verb != 'society_exit':
            travel, start, finish = self.timing(lesson)
            tradeoffs['own_travel_seconds'] = travel
            followup = [dict(verb='lesson', **lesson)]
            if self.job:
                refs.append(self.job.get('id'))
            if agreement['status'] == 'working':
                start, finish = agreement['started'], agreement['due']
                deadline = finish
            if own_ready or self.job or agreement['status'] == 'working':
                blocked = 'actor_busy'
            elif verb == 'travel':
                if not self.return_leg() or terms != {'place': WORKPLACE}:
                    blocked = 'teaching_route_unavailable'
                else:
                    blocked = self.skill_conflict(peer, lesson)
                    uncertain = 'tuition_unfunded' if tradeoffs['cash_shortfall'] else 'partner_arrival_or_readiness_pending'
                    adjustment = .10 if tradeoffs['cash_shortfall'] else .40
            elif self.location != WORKPLACE:
                blocked = 'participants_not_at_workplace'
            else:
                blocked, uncertain, evidence = self.work_status(row['action'], peer, lesson, peer_ready)
                refs.extend(evidence)
                adjustment = .38 if peer_ready else .24
        return dict(_plan(row, 'teaching', steps=followup, start=start, finish=finish, deadline=deadline,
                          deadline_kind='job_completion' if deadline is not None else None,
                          first_at=self.now, blocked=blocked, uncertain=uncertain, evidence=refs),
                    tradeoffs=tradeoffs, selection_adjustment=adjustment)

    def work_status(self, action, peer, lesson, peer_ready):
        report = self.skill_report(peer)
        location = report.get('value', {}).get('location')
        last = self.rejected.get(digest(action), {})
        refs = [report.get('id')]
        blocked = self.skill_conflict(peer, lesson)
        if lesson['teacher'] != self.actor and self.cash is not None and self.cash < lesson['fee']:
            blocked = 'tuition_unfunded'
        if not blocked and last.get('reason') == 'tuition_unfunded' and lesson['teacher'] == self.actor:
            money = self.reports.get((peer, 'money'), {})
            if (money.get('at', -1) <= last['at'] or type(money.get('value')) is not int
                    or money['value'] < lesson['fee']):
                blocked = 'tuition_unfunded'
            refs.append(money.get('id'))
        if blocked:
            return blocked, None, refs
        if peer_ready:
            return None, 'partner_funding_unknown' if lesson['teacher'] == self.actor else None, refs
        if report.get('at') == self.now and location and location != WORKPLACE:
            return 'participants_not_at_workplace', None, refs
        if last.get('reason') == 'participants_not_at_workplace' and self.now < last['at'] + TRAVEL_SECONDS:
            if location != WORKPLACE or report.get('at', -1) <= last['at']:
                return 'participants_not_at_workplace', None, refs
        reason = ('partner_readiness_pending' if location == WORKPLACE and report.get('at') == self.now
                  else 'partner_location_unknown')
        return None, reason, refs

    def rows(self):
        if not self.society or not self.view.get('self', {}).get('alive', True):
            return
        for agreement in self.active:
            peer, lesson, ref = self.peer(agreement), agreement['terms'], agreement['id']
            yield _row(_action('society_exit', agreement=ref), self.actor, peer, lesson, ref)
            if self.job or self.actor in agreement['ready'] or agreement['status'] == 'working':
                continue
            if self.location == WORKPLACE:
                action = _action('society_work', agreement=ref)
            elif self.return_leg():
                action = _action('travel', place=WORKPLACE)
            else:
                continue
            yield _row(action, self.actor, peer, lesson, ref)
        for proposal in self.open:
            peer, lesson, ref = self.peer(proposal), proposal['terms'], proposal['id']
            base = dict(proposal=ref, version=proposal['version'])
            if proposal['author'] == self.actor:
                yield _row(_action('society_withdraw', **base), self.actor, peer, lesson, ref)
                continue
            for decision in ('accept', 'decline'):
                yield _row(_action('society_respond', decision=decision, **base), self.actor, peer, lesson, ref)
            for revised in self.counters(proposal):
                action = _action('society_respond', decision='counter', terms=revised, **base)
                yield _row(action, self.actor, peer, revised, ref)
        for peer in sorted(self.contacts - self.ended):
            known = self.peer_skills(peer)
            evidence = self.skill_report(peer)
            refs = [evidence['id']] if evidence else []
            for recipe in TEACH_SECONDS:
                if (recipe in self.skills) == (recipe in known):
                    continue
                teacher = self.actor if recipe in self.skills else peer
                if teacher == peer and not evidence:
                    continue
                lesson = dict(teacher=teacher, recipe=recipe, seconds=TEACH_SECONDS[recipe])
                for fee in FEES:
                    if teacher != self.actor and (self.cash is None or fee > self.cash):
                        continue
                    action = _action('society_propose', to=peer, kind='teaching', ttl=DAY,
                                     terms=dict(lesson, fee=fee))
                    yield _row(action, self.actor, peer, lesson, *refs)

    def counters(self, proposal):
        lesson = proposal['terms']
        fee = lesson['fee']
        minimum = TEACH_SECONDS[lesson['recipe']]
        fees = set(FEES) | {0, max(1, fee - 2), min(10000, fee + 2), fee}
        last = next((p['terms'] for p in self.history(proposal) if p['author'] == self.actor), None)
        if last and _same_lesson(last, lesson):
            fees.add((last['fee'] + fee) // 2)
        if lesson['teacher'] != self.actor and self.cash is not None:
            fees.add(min(10000, self.cash))
            fees = {n for n in fees if n <= self.cash}
        for price in sorted(fees):
            yield dict(lesson, fee=price)
        if lesson['seconds'] != minimum and fee in fees:
            yield dict(lesson, seconds=minimum)
        elif last and last['fee'] in fees and last['seconds'] == minimum:
            yield dict(lesson, fee=last['fee'], seconds=2 * minimum)


def candidates(view, mind) -> list[dict]:
    """Return legal or conditional native teaching rows with their personal bindings."""
    teaching = _Teaching(view, mind)
    return [row for row in teaching.rows() if teaching.assess(row)['feasibility'] != 'blocked']


def assess(view, mind, row) -> dict | None:
    """Assess a teaching command or explicitly agreement-linked travel."""
    return _Teaching(view, mind).assess(row)


def exclusions(view, mind) -> set[str]:
    """Digests of known repeated quote commands, including prior receipts.

    Use assess on inherited rows as well to cover arbitrary native TTLs.
    """
    teaching = _Teaching(view, mind)
    actions = [ep['action'] for ep in teaching.rejected.values()
               if ep.get('reason') == 'duplicate_society_proposal']
    for proposal in teaching.open:
        peer = teaching.peer(proposal)
        lesson = proposal['terms']
        for ttl in sorted({*LEASES, proposal['expires'] - proposal['created']}):
            actions.append(_action('society_propose', to=peer, kind='teaching', terms=lesson, ttl=ttl))
        if proposal['to'] == teaching.actor:
            for old in teaching.related(teaching.open, peer, lesson) + list(teaching.history(proposal)):
                actions.append(_action('society_respond', decision='counter', proposal=proposal['id'],
                                       version=proposal['version'], terms=old['terms']))
    return {digest(action) for action in actions
            if (plan := teaching.assess({'action': action})) and plan['reason'] == REPEATED_QUOTE}
