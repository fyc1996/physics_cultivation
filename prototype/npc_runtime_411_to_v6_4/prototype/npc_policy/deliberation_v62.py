"""Read-only plans over native actions and an actor's personal projection.

Times are absolute simulation seconds. Physical plans report an earliest
start and an optimistic finish based on known constraints. A conditional
plan still needs consent, presence, funding, or information from the world.
"""
from collections import deque

from prototype.shared_world.g1_execution import ROOM_PHASES
from prototype.shared_world.interaction_world_v61 import (
    DESTINATION, WORK_SECONDS, options as interaction_options,
)
from prototype.shared_world.social_v55 import PLACES

from .choices_interaction import options as society_options
from .mind_v5 import digest
from .protocol_v56 import LEASES, axis_values, compose, domains


REPAIR = ('compensation', 'settlement')
MEDIATION = ('social_request_mediation', 'social_consent_mediation', 'social_mediate')
JOURNEY_CLOSE = ('journey_withdraw', 'journey_exit', 'journey_pause')
MAX_JOURNEY_TTL = max(LEASES)
COUNTER_BUFFER_SECONDS = 2 * WORK_SECONDS
MAX_EVIDENCE_ALTERNATIVES = 3


def _find(rows, key):
    if key is not None:
        return next((row for row in rows if row.get('id') == key), {})
    return {}


def _row(action, objective, domain, route, target, **metadata):
    return dict(action=action, objective=objective, domain=domain, route=route,
                target=target, key=digest((objective, action)), facts54={}, **metadata)


def _step(verb, **fields):
    return dict(verb=verb, **fields)


def _plan(row, family, *, steps=(), start=None, finish=None, deadline=None,
          deadline_kind=None, blocked=None, uncertain=None, evidence=(), first_at=None):
    first = _step(**row['action'])
    return dict(family=family, steps=[first, *steps], earliest_start=start,
                expected_finish=finish, deadline=deadline, deadline_kind=deadline_kind,
                feasibility='blocked' if blocked else 'conditional' if uncertain else 'feasible',
                reason=blocked or uncertain, first_action_at=first_at,
                evidence=list(dict.fromkeys(ref for ref in evidence if isinstance(ref, str))))


def _immediate(view, row, family, **fields):
    now = view['at']
    return _plan(row, family, start=now, finish=now, first_at=now, **fields)


def _own_work(view):
    actor = view['actor']
    society = view.get('society', {})
    records = [*society.get('jobs', ()), view.get('active_work'),
               *view.get('cultivation', {}).get('jobs', ())]
    records.extend(view.get(section, {}).get('ongoing') for section in
                   ('preparation', 'information', 'continuation', 'practice', 'supply'))
    own = [job for job in records if job and job.get('actor', actor) == actor]
    attempt = view.get('attempt') or {}
    if attempt.get('phase') in ROOM_PHASES:
        own.append(attempt)
    if own:
        # The raw society row carries terms omitted from the runtime summary.
        return own[0]
    if (view.get('interaction_v60', {}).get('busy') or view.get('life_v60', {}).get('busy')
            or view.get('preparation', {}).get('recovery_active')):
        return {'due': None}
    return None


def _release(view, job):
    if job is None:
        return view['at']
    due = job.get('due')
    return max(view['at'], due) if type(due) is int else None


def _origin(view, job):
    if job and job.get('verb', job.get('kind')) == 'travel':
        destination = job.get('terms', {}).get('place')
        if destination is not None:
            return destination
    return view.get('society', {}).get('location')


def _path(view, origin, destination, start):
    """Return earliest known route in native 300-second legs, or None."""
    graph = {place['id']: place['adjacent'] for place in view.get('society', {}).get('places', ())}
    graph = graph or PLACES
    routes = {(r['origin'], r['destination']): r for r in view.get('local_v61', {}).get('route_access', ())}
    pending = deque([(origin, ())])
    visited = {origin}
    while pending:
        place, path = pending.popleft()
        if place == destination:
            return path
        for neighbor in graph.get(place, ()):
            gate = routes.get((place, neighbor), {})
            until = gate.get('until')
            denied = not gate.get('allowed', True) and (
                start is None or until is None or start + len(path) * WORK_SECONDS < until)
            if not denied and neighbor not in visited:
                visited.add(neighbor)
                pending.append((neighbor, (*path, neighbor)))
    return None


def _journey_case(view, row):
    layer = view.get('interaction_v60', {})
    action = row['action']
    terms = action['terms']
    key = terms.get('proposal') or terms.get('agreement')
    if key:
        return _find(layer.get('agreements', ()), key)
    if action['verb'] not in ('travel', 'gather'):
        return {}
    # The same primitive action can serve several purposes. Match only native
    # links, using any existing binding before breaking ties by deadline.
    linked = {entry['agreement'] for entry in layer.get('opportunities', ())
              if entry.get('agreement') and entry['action'] == action}
    preferred = set(row.get('evidence_refs', ()))
    cases = [case for case in layer.get('agreements', ()) if case['id'] in linked]
    return min(cases, key=lambda c: (c['id'] not in preferred, c['due'], c['id']), default={})


def _journey_plan(view, row, case):
    actor, now = view['actor'], view['at']
    verb, terms = row['action']['verb'], row['action']['terms']
    decision = terms.get('decision')
    ttl = terms.get('ttl')
    deadline = now + ttl if type(ttl) is int else case.get('due')
    kind = 'journey_completion' if deadline is not None else None
    source = terms.get('source', case.get('source'))
    proof = terms.get('work')
    refs = [case.get('id'), case.get('event_id'), source, proof]
    expired = case.get('due', now + 1) <= now or case.get('status') not in (
        None, 'open', 'accepted', 'paused')
    if expired or (not case and verb.startswith('journey_') and verb != 'journey_propose'):
        return _immediate(view, row, 'journey', deadline=deadline, deadline_kind=kind,
                          blocked='journey_unavailable', evidence=refs)
    if verb in JOURNEY_CLOSE or decision == 'decline':
        return _immediate(view, row, 'journey', deadline=deadline, deadline_kind=kind, evidence=refs)

    layer = view.get('interaction_v60', {})
    job = _own_work(view)
    release = _release(view, job)
    origin = _origin(view, job)
    destination = terms.get('destination', case.get('destination', DESTINATION))
    physical = verb in ('travel', 'journey_check_in', 'gather')
    start = release
    if verb == 'journey_contribute':
        # This native submission is a communication action and may precede unrelated work.
        start = now
        origin = view.get('society', {}).get('location')
    if case.get('paused_by') and start is not None:
        start = max(start, max(case.get('resume_after', {}).values(), default=start))
    path = _path(view, origin, destination, start)
    travel_seconds = len(path) * WORK_SECONDS if path is not None else None
    parties = case.get('parties', (actor, terms.get('to')))
    partner = next((p for p in parties if p != actor), None)
    ready = set(case.get('ready', ()))
    contributions = case.get('contributions', {})
    eligible = layer.get('eligible_work', {}).get(case.get('id'), ())
    own_gather = actor not in contributions and not eligible and verb != 'journey_contribute'
    partner_pending = partner not in contributions
    gather_seconds = WORK_SECONDS if own_gather else 0
    finish = start + travel_seconds + gather_seconds if start is not None and travel_seconds is not None else None
    stock = _find(layer.get('known_sources', ()), source)
    quantity = terms.get('quantity', case.get('quantity'))
    blocked = None
    lower_bound = (start if start is not None else now) + (travel_seconds or 0) + gather_seconds
    if deadline is not None and lower_bound >= deadline:
        blocked = 'journey_deadline'
    elif verb == 'journey_contribute' and not set(parties) <= ready:
        blocked = 'journey_rendezvous_required'
    elif path is None and origin is not None:
        blocked = 'journey_route_unavailable'
    elif (own_gather and stock.get('local') and type(stock.get('stock')) is int and type(quantity) is int
          and stock['stock'] < quantity):
        blocked = 'observed_source_stock'

    uncertain = None
    if start is None:
        uncertain = 'own_work_release_unknown'
    elif path is None:
        uncertain = 'location_unknown'
    elif case.get('paused_by') and (verb != 'journey_resume' or any(p != actor for p in case['paused_by'])):
        uncertain = 'journey_resumption_pending'
    elif case.get('status') in (None, 'open'):
        uncertain = 'partner_consent_or_arrival'
    elif partner not in ready or partner_pending:
        uncertain = 'partner_arrival_or_contribution'
    elif own_gather and (not stock.get('local') or not source):
        uncertain = 'source_stock_unconfirmed'

    follow = []
    # Group future rendezvous and collection so the native first action is
    # always visible, including when a route spans multiple travel legs.
    future_path = path[1:] if path and verb == 'travel' and terms.get('place') == path[0] else path
    if future_path:
        follow.append(_step('travel', places=list(future_path), seconds=len(future_path) * WORK_SECONDS))
    if verb != 'journey_contribute' and (own_gather or verb == 'gather' or eligible or partner_pending):
        follow.append(_step('journey_collection', rendezvous=verb not in ('journey_check_in', 'gather')
                            and (actor not in ready or partner not in ready),
                            gather=own_gather and verb != 'gather', contribute=actor not in contributions,
                            source=source, quantity=quantity, seconds=gather_seconds))
    if job and start != now:
        refs.append(job.get('id'))
    return _plan(row, 'journey', steps=follow, start=start, finish=finish, deadline=deadline,
                 deadline_kind=kind, blocked=blocked, uncertain=uncertain, evidence=refs,
                 first_at=start if physical else now)


def _teaching_context(view, action):
    society = view.get('society', {})
    terms = action['terms']
    proposal = _find(society.get('proposals', ()), terms.get('proposal'))
    agreement = _find(society.get('agreements', ()), terms.get('agreement'))
    kind = terms.get('kind') or proposal.get('kind') or agreement.get('kind')
    if action['verb'].startswith('society_') and kind == 'teaching':
        return proposal, agreement, terms.get('terms') or proposal.get('terms') or agreement.get('terms')
    return None


def _teaching_objective(view, row):
    if row['objective'] == 'learning.skill':
        context = _teaching_context(view, row['action'])
        if context and context[2]['teacher'] == view['actor']:
            return dict(row, objective='resources.money')
    return row


def _teaching_plan(view, row, proposal, agreement, lesson):
    now, actor = view['at'], view['actor']
    verb, terms = row['action']['verb'], row['action']['terms']
    teacher = lesson['teacher']
    ready = agreement.get('ready', ())
    peer = terms.get('to') or next((p for p in agreement.get('roles', {}).values() if p != actor),
                                 proposal.get('author') if proposal.get('author') != actor else proposal.get('to'))
    offer = verb in ('society_propose', 'society_respond', 'society_withdraw')
    expiry = proposal.get('expires') if proposal else now + terms['ttl'] if offer else None
    refs = [proposal.get('id'), agreement.get('id')]
    reports = view.get('interactions', {}).get('evidence', ())
    skill = max((r for r in reports if r.get('subject') == peer and r.get('to') == actor
                 and r.get('topic') == 'skills' and r.get('at', now) <= now),
                key=lambda r: r['at'], default={})
    refs.append(skill.get('id'))
    kind = 'offer_expiry' if expiry is not None else None
    if proposal and (proposal['status'] != 'open' or now >= expiry):
        return _immediate(view, row, 'teaching', deadline=expiry, deadline_kind=kind,
                          blocked='teaching_offer_unavailable', evidence=refs)
    if verb in ('society_withdraw', 'society_exit') or terms.get('decision') == 'decline':
        return _immediate(view, row, 'teaching', deadline=expiry, deadline_kind=kind, evidence=refs)

    job = _own_work(view)
    same_job = (job and agreement and actor in ready
                and (job.get('agreement') == agreement['id'] or job.get('id') == agreement['id']))
    if same_job and agreement.get('status') == 'working':
        due = agreement.get('due')
        return _plan(row, 'teaching', start=agreement.get('started'), finish=due, deadline=due,
                     deadline_kind='job_completion', evidence=[*refs, job.get('id')])
    release = now if same_job else _release(view, job)
    path = _path(view, _origin(view, job), 'valley', release)
    start = release + len(path) * WORK_SECONDS if release is not None and path is not None else None
    finish = start + lesson['seconds'] if start is not None else None
    blocked = None
    uncertain = None
    cash = view.get('self', {}).get('money')
    if type(cash) is int and teacher != actor and lesson['fee'] > cash:
        if verb == 'society_work' and peer in ready and start == now:
            blocked = 'tuition_unfunded'
        else:
            uncertain = 'tuition_unfunded'
    if job and not same_job:
        refs.append(job.get('id'))
    if path is None and _origin(view, job) is not None:
        blocked = 'teaching_workplace_unreachable'
    if start is None:
        uncertain = uncertain or 'own_work_release_or_location_unknown'
    elif offer:
        uncertain = uncertain or 'lesson_readiness_pending'
    elif peer not in ready:
        uncertain = uncertain or 'partner_readiness_unknown'
    elif teacher == actor and lesson['fee'] > 0:
        uncertain = uncertain or 'partner_funding_unknown'

    follow = []
    if path:
        follow.append(_step('travel', places=list(path), seconds=len(path) * WORK_SECONDS))
    follow.append(_step('lesson', teacher=teacher, recipe=lesson['recipe'],
                        fee=lesson['fee'], seconds=lesson['seconds']))
    return _plan(row, 'teaching', steps=follow, start=start, finish=finish, deadline=expiry,
                 deadline_kind=kind, blocked=blocked, uncertain=uncertain, evidence=refs,
                 first_at=now if offer else start)


def _inquiry_id(event):
    return event.get('id') or f"social-event.{event['sequence']}"


def _evidence_plan(view, row):
    action = row['action']
    verb, terms = action['verb'], action['terms']
    interactions = view.get('interactions', {})
    if verb == 'refuse':
        inquiry = next((e for e in interactions.get('events', ()) if e['kind'] == 'SocialInquiry'
                        and _inquiry_id(e) == terms.get('inquiry')), {})
        if inquiry.get('topic') != 'money':
            return None
    elif verb in ('claim', 'inform', 'inquire'):
        if terms.get('topic') != 'money':
            return None
    elif verb not in ('social_verify', 'social_disclose', 'social_propose', 'social_respond',
                       'withdraw_proposal', 'repay', *MEDIATION):
        return None

    case = _find(view.get('social_rules', {}).get('cases', ()), terms.get('case'))
    proposal = _find(interactions.get('proposals', ()), terms.get('proposal') or case.get('proposal'))
    if verb in ('social_propose', 'social_respond', 'withdraw_proposal'):
        if (terms.get('kind') or proposal.get('kind')) not in REPAIR:
            return None
    obligation = (terms.get('obligation') or terms.get('terms', {}).get('obligation')
                  or proposal.get('terms', {}).get('obligation') or case.get('obligation'))
    refs = (terms.get('claim'), terms.get('proof'), terms.get('inquiry'),
            obligation, proposal.get('id') or case.get('proposal'), case.get('id'))
    deadline = None
    if verb == 'social_propose':
        deadline = view['at'] + terms['ttl']
    elif verb in ('social_respond', 'withdraw_proposal', 'social_request_mediation', 'social_consent_mediation'):
        deadline = proposal.get('expires')
    pending = (verb in ('inquire', 'social_propose', 'social_request_mediation')
               or (verb == 'social_consent_mediation' and terms.get('decision') == 'accept'))
    if pending:
        following = {'inquire': 'response', 'social_propose': 'repair_response',
                     'social_request_mediation': 'mediation_consent',
                     'social_consent_mediation': 'mediator_review'}
        return _plan(row, 'evidence', steps=[_step(following[verb])], start=view['at'],
                     first_at=view['at'], deadline=deadline,
                     deadline_kind='offer_expiry' if deadline is not None else None,
                     uncertain='response_pending', evidence=refs)
    return _immediate(view, row, 'evidence', deadline=deadline,
                      deadline_kind='offer_expiry' if deadline is not None else None, evidence=refs)


def describe(view, mind, row):
    """Describe a candidate with the native command first and at most two follow-ups.

    earliest_start is the earliest known start of own physical work when the
    plan has any. first_action_at also covers communication during that work.
    """
    verb = row['action']['verb']
    case = _journey_case(view, row)
    if case or verb.startswith('journey_'):
        return _journey_plan(view, row, case)
    teaching = _teaching_context(view, row['action'])
    if teaching:
        return _teaching_plan(view, row, *teaching)
    evidence = _evidence_plan(view, row)
    if evidence:
        return evidence
    job = _own_work(view) if verb == 'cancel' else None
    return _immediate(view, row, 'other', evidence=[job.get('id')] if job else ())


def calendar_plan(view, row, plan):
    """Account for one's existing accepted work before promising more time."""
    action = row['action']
    verb, terms = action['verb'], action['terms']
    joining = verb in ('journey_propose', 'society_propose') or (
        verb in ('journey_respond', 'society_respond') and terms.get('decision') in ('accept', 'counter'))
    not_before, finish = plan.get('earliest_start'), plan.get('expected_finish')
    if (not joining or plan['family'] not in ('journey', 'teaching')
            or not_before is None or finish is None or plan['feasibility'] == 'blocked'):
        return plan
    actor, now = view['actor'], view['at']
    job = _own_work(view)
    release = _release(view, job)
    origin = _origin(view, job)
    if release is None:
        return plan
    own_time = release
    reservations = []
    journeys = view.get('interaction_v60', {}).get('agreements', ())
    for case in sorted(journeys, key=lambda c: (c.get('due') or 0, c['id'])):
        if (case['status'] != 'accepted' or case['id'] == terms.get('proposal')
                or actor not in case['parties'] or actor in case.get('contributions', {})
                or case.get('paused_by') or case['due'] <= now):
            continue
        distance = _path(view, origin, case['destination'], own_time)
        if distance is None:
            continue
        available = own_time + (1 + len(distance)) * WORK_SECONDS
        if available < case['due']:
            own_time, origin = available, case['destination']
            reservations.append(case['id'])
    for session in sorted(view.get('society', {}).get('agreements', ()), key=lambda item: item['id']):
        if (session.get('kind') != 'teaching' or session['status'] != 'accepted'
                or actor not in session.get('roles', {}).values()
                or (job and job.get('agreement') == session['id'])):
            continue
        distance = _path(view, origin, 'valley', own_time)
        if distance is not None:
            own_time += len(distance)*WORK_SECONDS + session['terms']['seconds']
            origin = 'valley'
            reservations.append(session['id'])
    if not reservations:
        return plan
    delay = own_time - release
    finish += delay
    blocked = (plan['deadline_kind'] == 'journey_completion' and plan['deadline'] is not None
               and finish >= plan['deadline'])
    return dict(plan, expected_finish=finish, earliest_start=not_before+delay,
                feasibility='blocked' if blocked else 'conditional',
                reason='already_committed_time' if blocked else plan['reason'] or 'scheduled_after_commitments',
                evidence=list(dict.fromkeys([*plan.get('evidence', ()), *reservations])))


def _journey_revisions(view, native):
    """Offer at most two timed counters per case and one extra offer per peer."""
    layer = view.get('interaction_v60', {})
    proposals = {}
    counters = {}
    for row in native:
        verb, terms = row['action']['verb'], row['action']['terms']
        if verb == 'journey_propose':
            proposals.setdefault(terms['to'], []).append(row)
        elif verb == 'journey_respond' and terms['decision'] in ('accept', 'counter'):
            counters.setdefault(terms['proposal'], []).append(row)
    now = view['at']
    for group in (*proposals.values(), *counters.values()):
        generated = set()
        for row in group:
            action = row['action']
            terms = action['terms']
            case = _find(layer.get('agreements', ()), terms.get('proposal'))
            plan = calendar_plan(view, row, _journey_plan(view, row, case))
            finish = plan['expected_finish']
            if finish is None:
                continue
            base = dict(destination=case.get('destination', DESTINATION), source=case.get('source'),
                        quantity=case.get('quantity'))
            base.update({k: terms[k] for k in base if k in terms})
            updated = dict(terms)
            if case:
                updated['decision'] = 'counter'
                stock = _find(layer.get('known_sources', ()), base['source'])
                if stock.get('local') and type(stock.get('stock')) is int:
                    # A revised fixed-source offer needs a basket for each party.
                    quantity = min(base['quantity'], stock['stock'] // len(case['parties']))
                    if quantity <= 0:
                        continue
                    if quantity != base['quantity']:
                        base['quantity'] = updated['quantity'] = quantity
            marker = digest(base)
            if marker in generated:
                continue
            ttl = max(1800, finish - now + COUNTER_BUFFER_SECONDS)
            # A proposal's TTL is relative; counters cannot repeat a previous
            # version even if a repeated TTL would reset the absolute date.
            used = {version['ttl'] for version in case.get('term_versions', ())
                    if all(version.get(k) == v for k, v in base.items())}
            if not case:
                used.update(candidate['action']['terms']['ttl'] for candidate in group
                            if all(candidate['action']['terms'].get(k, DESTINATION if k == 'destination' else None)
                                   == v for k, v in base.items()))
            while ttl in used:
                ttl += WORK_SECONDS
            if ttl > MAX_JOURNEY_TTL:
                continue
            updated['ttl'] = ttl
            revised = dict(action, terms=updated)
            revised_row = _row(revised, row['objective'], row['domain'],
                               'counter' if case else row['route'], row['target'])
            revised_plan = calendar_plan(view, revised_row, _journey_plan(view, revised_row, case))
            if revised_plan['feasibility'] != 'blocked':
                yield revised_row
                generated.add(marker)
                if not case or len(generated) == 2:
                    break


def _teaching_candidates(view, mind):
    state = dict(relations={}) if mind is None else mind.state
    # The native term protocol bounds peers and preserves proposal roles.
    projection = dict(view)
    projection.setdefault('inventory', [])
    society = view.get('society', {})
    actor, now = view['actor'], view['at']
    cash = view.get('self', {}).get('money', 0)
    active = [p for p in society.get('proposals', ()) if p['status'] == 'open' and p['expires'] > now]
    for spec in domains(projection, state):
        if spec['kind'] != 'teaching':
            continue
        axes = spec['axes']
        teacher = spec['fixed']['teacher']
        allowed = [fee for fee in axes['fee'] if teacher == actor or fee <= cash]
        if not allowed:
            continue
        durations = axes['seconds']
        paid = [fee for fee in allowed if fee > 0]
        preferred = min(paid, default=0)
        fees = dict.fromkeys(fee for fee in (2, 8, max(allowed), min(allowed)) if fee in allowed)
        profiles = [(next(seconds for seconds in durations
                          if fee in axis_values(spec, 'fee', {'seconds': seconds})), fee)
                    for fee in fees]
        profiles.append((durations[1], preferred))
        counter = spec.get('counter')
        for seconds, fee in dict.fromkeys(profiles):
            selected = dict(seconds=seconds, fee=fee)
            if fee not in axis_values(spec, 'fee', {'seconds': seconds}):
                continue
            if not counter:
                selected['ttl'] = axes['ttl'][0] if seconds == durations[0] else axes['ttl'][1]
            action = compose(spec, selected)
            roles = (_find(active, counter).get('roles') if counter
                     else dict(initiator=actor, recipient=spec['peer']))
            if any(p['id'] != counter and p['roles'] == roles and p['kind'] == 'teaching'
                   and p['terms'] == action['terms']['terms'] for p in active):
                continue
            objective = 'resources.money' if teacher == actor else 'learning.skill'
            yield _row(action, objective, 'cooperation',
                       'counter' if counter else 'society_propose', spec['peer'])


def _money_responses(view):
    interactions = view.get('interactions', {})
    events = interactions.get('events', ())
    actor = view['actor']
    ended = {p for pair in interactions.get('ended_contacts', ()) for p in pair if p != actor}
    answered = {e.get('inquiry') for e in events if e['kind'] in ('SocialInformed', 'SocialRefused')}
    cash = view.get('self', {}).get('money')
    offered_claims = set()
    for event in events:
        if (event['kind'] != 'SocialInquiry' or event['other'] != actor or event['topic'] != 'money'
                or event['actor'] in ended):
            continue
        inquiry, peer = _inquiry_id(event), event['actor']
        if inquiry in answered:
            continue
        for verb, terms in (('inform', dict(to=peer, topic='money', inquiry=inquiry)),
                            ('refuse', dict(to=peer, inquiry=inquiry))):
            yield _row(dict(verb=verb, terms=terms), 'information.respond', 'information', verb, peer)
        if type(cash) is int and peer not in offered_claims:
            offered_claims.add(peer)
            # Claims have no inquiry field and do not close the inquiry.
            for value in sorted({0, min(cash, 1000000), min(cash + 20, 1000000)}):
                action = dict(verb='claim', terms=dict(to=peer, topic='money', value=value))
                yield _row(action, 'information.disclose', 'information', 'claim', peer)


def expand(view, mind, rows):
    """Preserve existing rows and append distinct, view-backed native candidates."""
    result = [_teaching_objective(view, row) for row in rows]
    if not view.get('self', {}).get('alive', True):
        return result
    seen = {digest(row['action']) for row in result}
    native = interaction_options(view)
    relevant = []
    evidence_counts = {}
    for row in native:
        verb = row['action']['verb']
        if row['domain'] == 'social_rules':
            group = (verb, row['target'])
            count = evidence_counts.get(group, 0)
            if count < MAX_EVIDENCE_ALTERNATIVES:
                relevant.append(row)
                evidence_counts[group] = count + 1
        elif verb.startswith('journey_') or _journey_case(view, row):
            objective = 'cooperation.produce' if verb.startswith('journey_') else row['objective']
            relevant.append(dict(row, objective=objective))
    society = view.get('society')
    teaching = []
    if society and mind is not None:
        teaching = [_teaching_objective(view, row) for row in society_options({'observation': view}, mind)
                    if row['action']['verb'] != 'society_propose' and
                    _teaching_context(view, row['action'])]
    for additions in (relevant, _journey_revisions(view, relevant), teaching,
                      _teaching_candidates(view, mind) if society else (), _money_responses(view)):
        for row in additions:
            marker = digest(row['action'])
            if marker not in seen:
                result.append(dict(row, key=row.get('key') or digest((row['objective'], row['action']))))
                seen.add(marker)
    return result
