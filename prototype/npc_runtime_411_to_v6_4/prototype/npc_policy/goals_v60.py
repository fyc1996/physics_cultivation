"""Personal predicates and the known conditions for pursuing them."""
from collections import Counter
from math import log1p

import numpy as np

from . import goals_v55 as inherited
from .brain_v59 import _reports
from .mind_v5 import TRAITS, VALUES, digest

KINDS = inherited.KINDS
DAY = 86400
MEDIUM = 'res.medium_g1'
TERMINAL = frozenset(('settled', 'released', 'completed', 'resolved', 'paid', 'cancelled',
                      'failed', 'expired', 'declined', 'withdrawn', 'superseded', 'done',
                      'offer_closed', 'payment_observed', 'fulfilled'))
TASK_KEYS = ('proposal', 'agreement', 'obligation', 'case', 'inquiry', 'work', 'reference',
             'claim', 'proof', 'scroll', 'recipe', 'lot', 'source', 'place', 'organization',
             'offer', 'access', 'copy', 'job', 'contest', 'handover', 'permit', 'record')


def scopes(view):
    return (view.get('social_rules', {}), view.get('interaction_v60', {}), view.get('life_v60', {}))


def due(row):
    return next((row[k] for k in ('deadline', 'due', 'expires', 'review_at')
                 if type(row.get(k)) is int), None)


def known_at(row, names):
    return next((row[k] for k in names if type(row.get(k)) is int), None)


def affairs(view):
    now = view['at']
    return {ref: task for ref, task in view.get('affairs', {}).items()
            if isinstance(ref, str) and isinstance(task, dict)
            and (known_at(task, ('delivered_at', 'known_at', 'at')) or 0) <= now}


def task_state(task):
    return task.get('state', task.get('status', task.get('phase')))


def action_refs(action):
    terms = action.get('terms', {})
    return {value for part in (terms, terms.get('terms', {})) if isinstance(part, dict)
            for key in TASK_KEYS if isinstance(value := part.get(key), str)}


def learned(view):
    return set(view.get('society', {}).get('skills', ())) | set(view.get('cultivation', {}).get('knowledge', ()))


def visited(view):
    society = view.get('society', {})
    return (set(society.get('known_places', ())) | {society.get('location')}) - {None}


def contacts(view):
    actor = view['actor']
    ended = {p for pair in view.get('interactions', {}).get('ended_contacts', ())
             if actor in pair for p in pair if p != actor}
    return (set(view.get('social', {}).get('contacts', ())) | {p for p, _ in _reports(view)}) - ended - {actor}


def relevant_contacts(view, topic):
    reports = _reports(view)
    return sorted(contacts(view), key=lambda p: (-(reports.get((p, topic)) or {}).get('at', -1), p))[:16]


def _verified(view):
    now = view['at']
    for scope in scopes(view):
        for row in scope.get('verifications', ()):
            stamp = known_at(row, ('delivered_at', 'compared_at', 'known_at', 'at'))
            if (stamp is not None and stamp <= now and row.get('id') and row.get('subject')
                    and row.get('topic') and row.get('outcome') in ('matches_snapshot', 'differs_from_snapshot')
                    and row.get('claim') and row.get('proof')):
                yield row


def _conduct(view):
    actor, now = view['actor'], view['at']
    for scope in scopes(view):
        for row in scope.get('conduct', ()):
            stamp = known_at(row, ('delivered_at', 'known_at', 'at'))
            if (stamp is not None and stamp <= now and row.get('id')
                    and actor in (row.get('actor'), row.get('other'), row.get('to'))):
                yield row


def _exchange(view):
    # Repeated claims or disclosures about the same peer/topic cannot farm progress.
    result = {(r['subject'], r['topic']): r['id'] for r in _verified(view)}
    for row in _conduct(view):
        if row.get('outcome') in ('repaid', 'compensated', 'settlement_paid', 'delivered', 'fulfilled'):
            peer = row.get('actor') if row.get('actor') != view['actor'] else row.get('other')
            if peer:
                result[peer, row.get('topic') or 'agreement'] = row['id']
    return result


def obligations(view):
    return {row['id']: row for row in view.get('interactions', {}).get('obligations', ())
            if view['actor'] in (row.get('debtor'), row.get('creditor')) and row.get('status') not in TERMINAL
            and row.get('remaining', 0) > 0}


def organizations(view):
    rows = {r['id']: r for r in view.get('society', {}).get('organizations', ())}
    sect = view.get('cultivation', {}).get('sect')
    if sect:
        rows[sect['id']] = dict(rows.get(sect['id'], {}), **sect)
    return rows


def _outputs(view):
    actor = view['actor']
    result = {r['lot']: r['quantity'] for a in view.get('society', {}).get('agreements', ())
              if a.get('kind') == 'cooperation' and a.get('status') == 'completed'
              for r in a.get('outputs', ()) if r.get('owner') == actor}
    for agreement in view.get('interaction_v60', {}).get('agreements', ()):
        if agreement.get('kind') != 'journey' or agreement.get('status') != 'completed' or actor not in agreement.get('parties', ()):
            continue
        proof = agreement.get('contributions', {}).get(actor) or {}
        if proof.get('lot') and proof.get('work') and type(proof.get('quantity')) is int and proof['quantity'] > 0:
            result[proof['work']] = proof['quantity']
    return result


def amount(objective, view):
    if objective == 'learning.skill':
        return len(learned(view))
    if objective == 'exploration.discover':
        return len(visited(view))
    if objective == 'relationships.exchange':
        return len(_exchange(view))
    if objective == 'cooperation.produce':
        return sum(_outputs(view).values())
    if objective == 'organization.belong':
        return max((.5 + .5 * min(1, r.get('contributed_grams', 0) / r['required_grams'])
                    if r.get('required_grams') else 1. for r in organizations(view).values()
                    if r.get('member')), default=0.)
    if objective == 'agreement.resolve':
        return -sum(r['remaining'] for r in obligations(view).values())
    return inherited.amount(objective, view)


def _proof(objective, view):
    if objective == 'learning.skill':
        return sorted(learned(view))
    if objective == 'exploration.discover':
        return sorted(visited(view))
    if objective == 'relationships.exchange':
        return sorted(_exchange(view).values())
    if objective == 'resources.materials':
        return sorted(r['id'] for r in view['inventory'] if r['item'] == MEDIUM and r['quantity'] > 0)
    if objective == 'cooperation.produce':
        return sorted(_outputs(view))
    if objective == 'organization.belong':
        return sorted(ref for ref, r in organizations(view).items() if r.get('member'))
    if objective == 'agreement.resolve':
        return sorted({r['id'] for r in _conduct(view) if r.get('remaining') == 0
                       and r.get('outcome') in ('repaid', 'compensated', 'settlement_paid', 'fulfilled')})
    if objective == 'learning.practice':
        return sorted(str(r.get('id') or r.get('work') or digest(r)) if isinstance(r, dict) else str(r)
                      for r in view.get('practice', {}).get('evidence', ()))
    return []


def conditions(objective, view):
    """Observed alternatives and gaps. A contact is a lead until there is proof."""
    result = []
    actor, now = view['actor'], view['at']
    society, content = view.get('society', {}), view.get('cultivation', {})
    stock = Counter()
    for lot in view['inventory']:
        stock[lot['item']] += lot['quantity']

    def add(kind, ref, state, route, **facts):
        result.append(dict(kind=kind, reference=ref, state=state, route=route, **facts))

    if objective == 'learning.skill':
        own = learned(view)
        for scroll in content.get('scrolls', ()):
            if scroll['id'] not in own:
                add('scroll', scroll['id'], 'available' if scroll.get('available') else 'pending', 'study',
                    seconds=scroll.get('seconds'), place=society.get('location'))
        reports = _reports(view)
        for person in relevant_contacts(view, 'skills'):
            report = reports.get((person, 'skills'))
            if not report or now - report['at'] > 2 * DAY:
                add('skill_report', person, 'unknown', 'inquire', topic='skills')
                continue
            value = report.get('value')
            for recipe in sorted(set(value.get('recipes', ())) - own if isinstance(value, dict) else ()):
                add('teacher', person, 'conditional', 'teach', recipe=recipe, topic='skills',
                    proof=report.get('id'), source=report.get('source'), consent=False)
        for job in content.get('jobs', ()):
            if job.get('verb') == 'cultivation_study':
                add('study_work', job['id'], 'pending', 'study', deadline=due(job))
    elif objective == 'exploration.discover':
        known = visited(view)
        for row in society.get('opportunities', ()):
            if row.get('kind') == 'travel' and row['place'] not in known:
                add('unvisited_passage', row['place'], 'available', 'travel', seconds=row.get('seconds'))
    elif objective == 'resources.materials':
        required = view['routes']['material_count']
        add('stock', MEDIUM, 'met' if stock[MEDIUM] >= required else 'missing', 'obtain',
            missing=max(0, required - stock[MEDIUM]), quantity=stock[MEDIUM], required=required)
        for offer in view.get('offers', ()):
            if offer.get('maker', offer.get('seller')) == actor or offer.get('status') in TERMINAL:
                continue
            if offer.get('item') == MEDIUM and (due(offer) is None or due(offer) > now):
                add('offer', offer['id'], 'conditional', 'exchange', cost=offer.get('price'), deadline=due(offer))
        facility = content.get('facility', {})
        if facility.get('id'):
            if not facility.get('local'):
                add('facility_location', facility['id'], 'missing', 'produce')
            elif facility.get('busy'):
                add('facility_availability', facility['id'], 'pending', 'produce')
            else:
                add('facility', facility['id'], 'conditional', 'produce', seconds=facility.get('seconds'))
            if not content.get('sect', {}).get('authorized'):
                add('facility_permission', content.get('sect', {}).get('id'), 'missing', 'produce')
            if not facility.get('controlled_heat'):
                add('controlled_heat', facility['id'], 'missing', 'produce')
            if facility.get('recipe') not in learned(view):
                add('recipe', facility.get('recipe'), 'missing', 'produce')
            for item, quantity in sorted(facility.get('inputs', {}).items()):
                if stock[item] < quantity:
                    add('ingredient', item, 'missing', 'produce', missing=quantity-stock[item])
    elif objective == 'organization.belong':
        for ref, org in sorted(organizations(view).items()):
            if not org.get('member'):
                add('membership', ref, 'available' if org.get('vacancies', 0) > 0 else 'pending',
                    'participate', place=org.get('place'))
            else:
                remaining = org.get('required_grams', 0) - org.get('contributed_grams', 0)
                if remaining > 0:
                    add('contribution', ref, 'conditional' if org.get('local') else 'missing', 'contribute',
                        missing=remaining, item='res.dew_herb', quantity=stock['res.dew_herb'])
    elif objective == 'agreement.resolve':
        for ref, row in sorted(obligations(view).items(), key=lambda p: (due(p[1]) or 2**63, p[0]))[:24]:
            own = row.get('debtor') == actor
            cash = view['self']['money']
            add('obligation', ref, ('conditional' if cash > 0 else 'missing') if own else 'conditional',
                'fulfill' if own else 'resolve', deadline=due(row), missing=row['remaining'],
                peer=row.get('creditor') if own else row.get('debtor'), status=row.get('status'))
    elif objective == 'relationships.exchange':
        reports = _reports(view)
        for person in relevant_contacts(view, 'inventory'):
            claims = [(topic, row['id']) for (peer, topic), row in reports.items()
                      if peer == person and row.get('source') == 'speaker_claim' and row.get('id')]
            for topic, ref in claims:
                add('claim', ref, 'conditional', 'verify', peer=person, topic=topic)
            if not claims:
                add('contact', person, 'unknown', 'inquire')
    elif objective == 'cooperation.produce':
        missing = {item: required-stock[item] for item, required in (('res.rice', 2), ('res.clean_water', 1))
                   if stock[item] < required}
        for item, quantity in missing.items():
            add('basket', item, 'missing', 'cooperate', missing=quantity)
        reports = _reports(view)
        for person in relevant_contacts(view, 'inventory'):
            report = reports.get((person, 'inventory'), {})
            lots = report.get('value')
            ready = isinstance(lots, list) and all(
                any(r['item'] == item and r['quantity'] >= n for r in lots)
                for item, n in (('res.rice', 2), ('res.clean_water', 1)))
            add('partner', person, 'conditional' if ready and not missing else 'unknown', 'cooperate',
                topic='inventory', proof=report.get('id'), consent=False)
    elif objective in ('learning.theory', 'learning.practice'):
        theory = objective == 'learning.theory'
        data = view['continuation' if theory else 'practice']
        seconds = data['theory_seconds' if theory else 'progress_seconds']
        required = data['required_theory_seconds' if theory else 'required_practice_seconds']
        if required > seconds:
            add('study_time', None, 'missing', 'study', seconds=required-seconds)
        for collection in (('copies', 'offers') if theory else ('sources', 'access')):
            for row in data.get(collection, ()):
                if (due(row) is None or due(row) > now) and row.get('status') not in TERMINAL and not row.get('revoked_at'):
                    add('study_access', row['id'], 'conditional', 'study', peer=row.get('owner'),
                        cost=row.get('price'), deadline=due(row))
    elif objective == 'learning.control':
        if view['self']['control'] < 100:
            add('control_points', None, 'missing', 'practice', missing=100-view['self']['control'])
    elif objective == 'growth.advance':
        attempt = view.get('attempt') or {}
        location = society.get('location')
        if location not in (None, 'valley'):
            passage = next((p for p in society.get('opportunities', ())
                            if p.get('kind') == 'travel' and p.get('place') == 'valley'), None)
            add('breakthrough_location', 'valley', 'available' if passage else 'missing', 'travel',
                from_place=location, seconds=passage.get('seconds') if passage else None)
        for blocker in view['routes'].get('blockers', ()):
            add('breakthrough_requirement', blocker, 'missing', 'prepare')
        if attempt:
            add('breakthrough_attempt', attempt.get('id'), 'pending', 'prepare', deadline=due(attempt))
        elif not result and amount(objective, view) < 1:
            add('breakthrough_requirements', None, 'available', 'prepare')
    elif objective == 'recovery.restore':
        me = view['self']
        if me['mana'] < me['mana_capacity']:
            add('mana', me['id'], 'missing', 'recover', missing=me['mana_capacity']-me['mana'])
        if view.get('backlash_present'):
            add('symptom', 'backlash', 'missing', 'recover')
    elif objective == 'resources.money':
        for order in view.get('interactions', {}).get('obligations', ()):
            if order.get('kind') == 'service' and order.get('creditor') == actor and order.get('status') not in TERMINAL:
                add('commission', order['id'], 'conditional', 'earn', deadline=due(order), peer=order.get('debtor'))
        for lot in view['inventory']:
            if lot['quantity'] > 0:
                add('sale_asset', lot['id'], 'conditional', 'earn', quantity=lot['quantity'])

    for ref, task in sorted(affairs(view).items(), key=lambda p: (due(p[1]) or 2**63, p[0]))[:24]:
        if relevant_task(task, objective) and task_state(task) not in TERMINAL:
            add('affair', ref, 'pending', 'resolve', deadline=due(task),
                status=task_state(task), peer=task.get('peer', task.get('target')))
    return result[:40]


def relevant_task(task, objective):
    explicit = task.get('objective', task.get('goal_kind'))
    if explicit in KINDS:
        return explicit == objective
    kind = task.get('kind', task.get('type'))
    subject = task.get('basis', {}).get('subject')
    typed = {
        'agreement.resolve': ('agreement', 'case', 'mediation', 'obligation', 'compensation', 'settlement'),
        'relationships.exchange': ('inquiry', 'verification', 'repair'),
        'learning.skill': ('teaching', 'study'), 'cooperation.produce': ('cooperation', 'journey'),
        'resources.materials': ('service',), 'organization.belong': ('duty', 'membership'),
        'recovery.restore': ('treatment', 'recovery'),
    }.get(objective, ())
    if objective == 'agreement.resolve' and kind in ('proposal', 'agreement') and subject:
        return subject in ('repair', 'compensation', 'settlement', 'loan', 'borrow', 'extend')
    return kind in typed or subject in typed


def refresh(state, view):
    now, actor = view['at'], view['actor']
    existing = {g['objective']: g for g in state['personal_goals']}
    increments = {'learning.skill', 'exploration.discover', 'relationships.exchange', 'cooperation.produce'}
    for objective in KINDS:
        gaps = conditions(objective, view)
        value = amount(objective, view)
        proof = _proof(objective, view)
        alternatives = sorted({c['reference'] for c in gaps if c['reference'] and c['state'] in
                               ('available', 'conditional', 'pending')})
        goal = existing.get(objective)
        if goal is None:
            goal = dict(id=actor+'.purpose.'+objective, objective=objective, status='dormant', since=now,
                        decisions=0, dependencies=[], blocked_reason=None, completion_evidence=[],
                        retry_trigger=dict(kind='new_evidence_or_state'))
            state['personal_goals'].append(goal)
        if goal['status'] == 'abandoned':
            continue
        before = (goal['status'], goal.get('progress'))
        migrated = 'measurement' not in goal
        repeat = (objective in ('exploration.discover', 'learning.skill') and goal['status'] == 'completed'
                  and any(c['kind'] in ('scroll', 'teacher', 'unvisited_passage') for c in gaps)
                  and now > goal['completion_evidence'][0]['at']) if goal['completion_evidence'] else False
        if migrated or repeat:
            goal.update(measurement='personal-v60', baseline=value, baseline_refs=proof, completion_evidence=[],
                        status='dormant' if goal['status'] == 'completed' else goal['status'])
        target = (goal['baseline']+1 if objective in increments else 0. if objective == 'agreement.resolve'
                  else 10. if objective == 'resources.money' else 1.)
        goal['desired_state'] = dict(predicate=objective, target=target, alternatives=alternatives)
        goal['believed_gap'] = gaps
        goal['basis'] = dict(at=now, kind='personal_observation', value=value, references=proof)
        goal['budget'] = dict(money=max(0, view['self']['money']//3),
                              seconds=DAY * (1 + state['traits']['patience']//10))
        goal['dependencies'] = sorted({*goal['dependencies'][-8:], *alternatives})[-32:]
        by_route = {}
        for gap in gaps:
            by_route.setdefault(gap['route'], []).append(gap)
        goal['plans'] = [dict(route=route, steps=sorted({r['kind'] for r in rows}),
                             dependencies=sorted({r['reference'] for r in rows if r['reference']}),
                             uncertain=any(r['state'] != 'available' for r in rows))
                         for route, rows in by_route.items()]
        goal['controllability'] = ('depends_on_others' if gaps and all(r.get('peer') or r['kind'] == 'teacher'
                                                                      for r in gaps) else 'direct')
        origin = goal['baseline'] if objective in increments else min(0., goal['baseline'])
        goal['progress'] = (max(0., min(1., (value-origin)/(target-origin))) if target > origin
                            else float(value >= target))
        if value >= target:
            goal['status'] = 'completed'
            if not goal['completion_evidence']:
                references = sorted(set(proof) - set(goal['baseline_refs'])) if objective in increments else proof
                goal['completion_evidence'] = [dict(goal['basis'], predicate=objective, references=references)]
        elif goal['status'] == 'completed':
            goal.update(status='dormant', completion_evidence=[])
        if before != (goal['status'], goal['progress']):
            state['goal_history'] = [*state['goal_history'], dict(at=now, goal=goal['id'], kind='observation',
                status=goal['status'], progress=goal['progress'], references=proof)][-256:]


def features(goal, view, state, *, tasks=None):
    x = np.zeros(32, np.float32)
    objective = goal['objective']
    x[KINDS.index(objective)] = 1.
    gaps = goal.get('believed_gap', ())
    ledger = affairs(view) if tasks is None else tasks
    tasks = [t for t in ledger.values() if relevant_task(t, objective) and task_state(t) not in TERMINAL]
    opportunities = {g['route'] for g in gaps if g['state'] in ('available', 'conditional', 'pending')}
    x[13:15] = (goal['progress'], float(goal['status'] == 'active'))
    x[15] = min(1., log1p(len(opportunities) + bool(tasks))/log1p(4))
    x[16] = min(2., max(0., goal['desired_state']['target']-amount(objective, view))/10)
    deadlines = [deadline for row in (*gaps, *tasks) if (deadline := due(row)) is not None]
    x[17] = max((1/(1+max(0, d-view['at'])/DAY) for d in deadlines), default=0.)
    x[18:32] = [state['traits'][k]/100 for k in TRAITS] + [state['values'][k]/100 for k in VALUES]
    return x


for_row = inherited.for_row
