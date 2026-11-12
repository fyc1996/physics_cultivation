"""Compare personal plans across a bounded set of goals before submitting one action."""
from copy import deepcopy
from math import tanh
from time import perf_counter
from types import SimpleNamespace

from . import goals_v60 as goals, planning_v58 as planning, policy_v61 as inherited
from .brain_v61 import Evidence, inputs, utility
from .deliberation_v62 import calendar_plan, describe, expand
from .mind_v5 import digest
from .policy_v56 import action_row, pause
from prototype.shared_world.world_v61 import SOCIAL_VERBS


MAX_GOALS = 3
MAX_PLANS = 12
MAX_ASSESSED_PER_GOAL = 17
FAMILIES = ('journey', 'teaching', 'evidence', 'other')
SUPPORT = frozenset(('inform', 'inquire', 'claim', 'refuse', 'social_verify', 'social_disclose'))
DEADLINE_WINDOW = 900


def _bounded(value, unit=1):
    return min(1., max(0., float(value or 0) / unit))


def encode_context(view, mind, brain, purposes=None):
    purposes = mind.state['personal_goals'] if purposes is None else purposes
    return {name: value.tolist() for name, value in inputs(view, mind, brain, purposes).items()}


def candidate_features(view, mind, row, assessment):
    now = view['at']
    action, peer = row['action'], row.get('target')
    verb, terms = action['verb'], action['terms']
    family = assessment['family']
    earliest, finish, due = (assessment.get(k) for k in ('earliest_start', 'expected_finish', 'deadline'))
    facets = mind.state.get('relation_facets', {}).get(peer, {})
    memory = facets.get('topics', {})
    responses = memory.get('response', {}).get(family, ()) or memory.get('interaction', {}).get(family, ())
    prior_response = (1. + sum(r['outcome'] == 'accepted' for r in responses)) / (
        2. + sum(r['outcome'] in ('accepted', 'declined', 'countered') for r in responses))
    contract = next((step for step in assessment.get('steps', ()) if isinstance(step, dict) and
                     step.get('verb') == 'lesson'), {})
    amount = contract.get('fee', terms.get('terms', terms).get('amount', terms.get('quantity', 0)))
    values = mind.state.get('values', {})
    traits = mind.state.get('traits', {})
    profile = assessment.get('profile', (0.,) * 8)
    numbers = (
        _bounded(earliest-now, 86400) if earliest is not None else 0.,
        _bounded(finish-now, 86400) if finish is not None else 0.,
        _bounded(due-now, 86400) if due is not None else 0.,
        float(earliest is not None), float(finish is not None), float(due is not None),
        float(finish is not None and due is not None and finish >= due),
        float(assessment['feasibility'] == 'conditional'),
        float(assessment['feasibility'] == 'blocked'),
        _bounded(amount, 40),
        prior_response,
        _bounded(facets.get('competence')),
        _bounded(values.get('reciprocity'), 100),
        _bounded(values.get('autonomy'), 100),
        _bounded(traits.get('caution'), 100),
        _bounded(traits.get('sociability'), 100),
        float(terms.get('decision') == 'accept'),
        float(terms.get('decision') in ('decline', 'counter') or verb in ('refuse', 'journey_exit', 'cancel')),
        float('propose' in verb),
        float(verb in SUPPORT),
    )
    return [*(float(family == key) for key in FAMILIES), *numbers, *(float(x) for x in profile)]


def shortlist(rows):
    ordered = sorted(rows, key=lambda row: (-row['rank'], digest(row['action']), row['goal_id']))
    wait = next((row for row in ordered if row['action']['verb'] == 'wait'), None)
    picked = [wait] if wait else []
    ids = {(wait['goal_id'], digest(wait['action']))} if wait else set()
    for group in ([row for row in ordered if row['protected']][:4],
                  [row for row in ordered if row.get('assessment', {}).get('feasibility') == 'blocked'][:1],
                  [next(row for row in ordered if row['goal_id'] == key)
                   for key in dict.fromkeys(row['goal_id'] for row in ordered)],
                  ordered):
        for row in group:
            key = (row['goal_id'], digest(row['action']))
            if key not in ids and len(picked) < MAX_PLANS:
                picked.append(row)
                ids.add(key)
    return picked


def options(context, mind, *, new_interactions=True):
    rows, audit = inherited.options(context, mind, new_interactions=new_interactions)
    if new_interactions:
        rows = expand(context['observation'], mind, rows)
    return list({digest(row['action']): row for row in reversed(rows)}.values())[::-1], audit


def _cheap_priority(row):
    verb, terms = row['action']['verb'], row['action']['terms']
    facts = row.get('facts54', {})
    return (float(verb in ('journey_contribute', 'journey_check_in', 'society_work', 'social_verify', 'social_mediate')),
            float('agreement' in terms or 'proposal' in terms),
            float(terms.get('decision') in ('counter', 'decline')),
            float(facts.get('progress', 0) or facts.get('fulfillment', 0)),
            digest(row['action']))


def _candidate_rows(view, mind, brain, parked, purposes, rows, baseline):
    active = {goal['id']: goal for goal in purposes}
    pending = [p for gid in (brain['plans'].keys() | parked.keys())
               for p in planning.branches(brain, parked, gid) if p['phase'] not in planning.TERMINAL]
    blocked_routes = {r['destination'] for r in view.get('local_v61', {}).get('route_access', ())
                      if r['origin'] == view.get('society', {}).get('location') and not r['allowed']}
    failed_society, failed_journeys = inherited._recent_failed_offers(view)
    busy = planning.is_occupied(view)
    cooling = planning.counter_cooldown(view)
    grouped = {goal['id']: [] for goal in purposes}
    for row in rows:
        verb, terms = row['action']['verb'], row['action']['terms']
        if verb == 'wait' or (verb == 'travel' and terms.get('place') in blocked_routes):
            continue
        if verb not in SOCIAL_VERBS | {'cancel'} and not planning.compatible(row, pending, busy):
            continue
        if verb != 'cancel' and not planning.reconsider(row, mind, view['at'], cooling):
            continue
        if verb == 'journey_propose' and (terms['to'], terms['quantity'], terms.get('destination', 'fields'),
                                          terms.get('source')) in failed_journeys:
            continue
        if verb == 'society_propose':
            inner = terms['terms']
            if (terms['to'], terms['kind'], inner.get('recipe'), inner.get('teacher')) in failed_society:
                continue
        inferred = row.get('goal_id') or goals.for_row(row, mind.state['personal_goals'])['id']
        goal = active.get(inferred)
        if goal is not None:
            candidate = dict(action_row(goal, row['action'], row['route'], row.get('target', 'self')), **{
                k: row[k] for k in ('objective', 'domain', 'evidence_refs', 'facts54', 'dependencies')
                if k in row
            })
            grouped[goal['id']].append(candidate)
    prioritized = []
    for goal in purposes:
        ranked = sorted(grouped[goal['id']], key=_cheap_priority, reverse=True)
        # Keep different replies, targets and routes ahead of repeated term variants.
        distinct = {}
        for row in ranked:
            verb, terms = row['action']['verb'], row['action']['terms']
            key = (verb, terms.get('decision'), row['target'], terms.get('agreement'),
                   terms.get('proposal'))
            distinct.setdefault(key, row)
        seen = {row['key'] for row in distinct.values()}
        diverse = [*distinct.values(), *(row for row in ranked if row['key'] not in seen)]
        prioritized.extend(diverse[:MAX_ASSESSED_PER_GOAL])
    prioritized.append(pause(purposes[0]))
    prioritized = [row for row in prioritized if row['key'] != baseline['key']]
    return [baseline, *prioritized]


def _personal_profile(view, goal, row, plan, evaluator):
    estimation = list(evaluator.profile(goal, row=row))
    now = view['at']
    finish = plan.get('expected_finish')
    if finish is not None:
        estimation[0] = max(estimation[0], _bounded(finish-now, 86400))
    lesson = next((step for step in plan['steps'] if isinstance(step, dict) and step.get('verb') == 'lesson'), None)
    if lesson:
        tuition = lesson['fee']
        if lesson['teacher'] == view['actor']:
            # Revenue comes after finding a willing student and completing the lesson.
            estimation[3] = max(estimation[3], _bounded(tuition, 80))
            estimation[2] = max(estimation[2], .45 * _bounded(tuition, 40))
        else:
            estimation[1] = max(estimation[1], _bounded(tuition, 40))
            estimation[2] = max(estimation[2], .35 * _bounded(tuition, max(1, view['self']['money'])))
    return tuple(estimation)


def encode_action(view, mind, brain, row, assessment):
    purposes = mind.state['personal_goals']
    goal = next((g for g in purposes if g['id'] == row.get('goal_id')), None) or goals.for_row(row, purposes)
    evaluator = Evidence(view, mind, plan=brain['plans'].get(goal['id']))
    scheduled = calendar_plan(view, row, assessment)
    profile = _personal_profile(view, goal, row, scheduled, evaluator)
    return candidate_features(view, mind, row, dict(scheduled, profile=profile))


def _selection_score(row, plan, profile, priority, baseline, predictions=None):
    action = row['action']
    verb = action['verb']
    same_choice = baseline['key'] == row['key']
    rank = .65 * tanh(priority) + utility(profile)
    rank += .23 if same_choice else 0.
    rank += .32 if plan.get('evidence') and verb in ('journey_contribute', 'society_work', 'social_verify', 'social_mediate') else 0.
    rank -= .30 if plan['feasibility'] == 'blocked' else 0.
    rank -= .17 if verb == 'wait' and not same_choice else 0.
    if verb == 'cancel' and not row.get('interrupt_for'):
        rank -= .65
    elif verb == 'cancel':
        rank -= .30
    if predictions is not None and plan['family'] != 'other':
        voluntary = verb in ('journey_propose', 'society_propose', 'social_propose') or action['terms'].get('decision') == 'counter'
        rank += .22 * (predictions['completion'] - .5)
        rank += .18 * (predictions['response'] - .5) * voluntary
        rank -= .10 * predictions['duration'] + .17 * predictions['cost']
    return rank


def _interrupt_option(view, mind, candidates, assessed):
    job = view.get('active_work') or {}
    if job.get('kind') not in ('attempt', 'gather', 'cultivation_study', 'cultivation_identify'):
        return None
    cancel = next((r['action'] for r in candidates if r['action']['verb'] == 'cancel'), None)
    if cancel is None:
        return None
    without_work = dict(view, active_work=None, attempt={},
                        society=dict(view.get('society', {}), jobs=[]),
                        cultivation=dict(view.get('cultivation', {}), jobs=[]),
                        interaction_v60=dict(view.get('interaction_v60', {}), busy=False))
    blocked = sorted((row for row in assessed if row['assessment'].get('reason') == 'journey_deadline'
                      and row['action']['verb'] in ('journey_propose', 'journey_respond')),
                     key=lambda row: (-row['rank'], row['key']))
    for row in blocked:
        follow = calendar_plan(without_work, row, describe(without_work, mind, row))
        if follow['expected_finish'] is None or follow['feasibility'] == 'blocked':
            continue
        plan = dict(follow, steps=[cancel, *follow['steps'][:2]],
                    first_action_at=view['at'], reason='release_own_work_first',
                    evidence=[*follow['evidence'], *([job['id']] if job.get('id') else [])])
        profile = list(row['profile'])
        profile[1] = max(profile[1], .45)
        profile[2] = max(profile[2], .35)
        result = {k: v for k, v in row.items() if k not in ('features', 'assessment', 'profile', 'rank')}
        result.update(action=deepcopy(cancel), route='interrupt', target='self',
                      key=digest((row['goal_id'], cancel, row['action'])), assessment=plan,
                      profile=profile, interrupt_for=deepcopy(row['action']), protected=True)
        result['features'] = candidate_features(view, mind, result, dict(plan, profile=profile))
        return result
    return None


def choose(context, mind, brain, scorer, *, parked, parallel=True, neutral_control=False,
           new_interactions=True, capture=False):
    started = perf_counter()
    view = context['observation']
    all_goals = [goal for goal in mind.state['personal_goals'] if goal['status'] not in ('completed', 'abandoned')]
    all_goals = all_goals or mind.state['personal_goals']
    encoded = scorer.context(view, mind, brain, all_goals)
    latent, hidden, goal_scores = encoded
    # Both policies consume this same pre-action observation and goal set.
    previous = SimpleNamespace(context=lambda *_: encoded, stage=scorer.stage,
                               legacy=scorer.legacy, model=scorer.model)
    baseline, _, _ = inherited.choose(
        context, mind, brain, previous, parked=parked, parallel=parallel,
        neutral_control=neutral_control, new_interactions=new_interactions)
    ranked_goals = sorted(zip(goal_scores.tolist(), all_goals), key=lambda pair: (-pair[0], pair[1]['id']))
    priority = {goal['id']: score-ranked_goals[0][0] for score, goal in ranked_goals}
    baseline_goal = next(g for g in mind.state['personal_goals'] if g['id'] == baseline['goal_id'])
    urgent = next((g for _, g in ranked_goals if any(
        goals.relevant_task(item, g['objective']) and goals.task_state(item) not in goals.TERMINAL
        and (due := goals.due(item)) is not None and view['at'] < due <= view['at'] + DEADLINE_WINDOW
        for item in view.get('affairs', {}).values())), None)
    wanted = [ranked_goals[0][1], baseline_goal, *([urgent] if urgent else []), *(g for _, g in ranked_goals)]
    purposes = list({g['id']: g for g in wanted}.values())[:MAX_GOALS]
    priority.setdefault(baseline_goal['id'], -1.)
    goal_by_id = {goal['id']: goal for goal in purposes}
    rows, _ = options(context, mind, new_interactions=new_interactions)
    candidates = _candidate_rows(view, mind, brain, parked, purposes, rows, baseline)
    assessed = []
    assessments_by_goal = {g['id']: Evidence(view, mind, plan=brain['plans'].get(g['id'])) for g in purposes}
    pending_offers = sum(case['status'] == 'open' and case['author'] == view['actor']
                         for case in view.get('interaction_v60', {}).get('agreements', ()))
    for row in candidates:
        goal = goal_by_id[row['goal_id']]
        evaluator = assessments_by_goal[goal['id']]
        plan = calendar_plan(view, row, describe(view, mind, row))
        profile = _personal_profile(view, goal, row, plan, evaluator)
        assumptions = dict(plan, profile=profile)
        protected = bool(plan.get('deadline') is not None and plan['deadline'] <= view['at'] + DEADLINE_WINDOW
                         or row['action']['verb'] in ('journey_contribute', 'society_work', 'social_verify', 'wait'))
        agenda = context.get('plan_agenda', {}).get(goal['id'], {})
        # The forecast itself supplies no new evidence. An extant authority
        # reference or the unsent remainder of an explicit interruption can
        # give the NPC a reason to resume an otherwise feasible branch.
        intended_step = next(iter(agenda.get('steps', [])[1:]), {})
        continuation = bool(agenda.get('accepted') and (
            agenda.get('reference') in plan.get('evidence', ()) or (
                agenda.get('action', {}).get('verb') == 'cancel' and intended_step == row['action'])))
        repeated_proposal_cost = .24 * min(3, pending_offers) if row['action']['verb'] == 'journey_propose' else 0.
        continuity = .12 * continuation - repeated_proposal_cost
        assessed.append(dict(row, assessment=plan, profile=profile, protected=protected,
                             continuity=continuity,
                             features=candidate_features(view, mind, row, assumptions),
                             rank=_selection_score(row, plan, profile, priority[goal['id']], baseline)
                                  + continuity))
    interrupt = _interrupt_option(view, mind, candidates, assessed)
    if interrupt:
        interrupt['rank'] = _selection_score(interrupt, interrupt['assessment'], interrupt['profile'],
                                              priority[interrupt['goal_id']], baseline)
        assessed.append(interrupt)
    selected_candidates = shortlist(assessed)
    predictions = scorer.outcomes(latent, [row['features'] for row in selected_candidates])
    for row, estimate in zip(selected_candidates, predictions):
        row['rank'] = (_selection_score(row, row['assessment'], row['profile'],
                                       priority[row['goal_id']], baseline, estimate) + row.get('continuity', 0.))
    feasible = [i for i, row in enumerate(selected_candidates) if row['assessment']['feasibility'] != 'blocked'
                and (row['assessment'].get('first_action_at') is None
                     or row['assessment']['first_action_at'] <= view['at'])]
    index = max(feasible, key=lambda i: (selected_candidates[i]['rank'], -i))
    row = selected_candidates[index]
    if row['key'] == baseline['key']:
        control = baseline['control']
    else:
        control = ('interrupt' if row['action']['verb'] == 'cancel' else
                   'continue' if row['assessment'].get('evidence') else 'replan')
    goal = goal_by_id[row['goal_id']]
    first = dict(stage='personal_goal', selected_goal=goal['id'], options=deepcopy(purposes),
                 scores=[priority[g['id']] for g in purposes])
    keep = ('assessment', 'rank', 'features', 'profile', 'protected', 'continuity')
    selected = {key: value for key, value in row.items() if key not in keep}
    account = planning.focus([first], selected)
    evaluator = assessments_by_goal[goal['id']]
    refs = evaluator.linked(row=selected)
    account['plan_evidence'] = evaluator.details(refs)
    account['condition']['references'] = sorted(refs - {'self'})
    selected.update(control=control, objective=goal['objective'], accounting=account)
    selected['plans_compared'] = [
        dict(r['assessment'], action=deepcopy(r['action']), goal_id=r['goal_id'], selected=i == index,
             prediction=predictions[i], score=r['rank'], **({'features': r['features']} if capture else {}))
        for i, r in enumerate(selected_candidates)
    ]
    if capture:
        selected['plan_inputs'] = encode_context(view, mind, brain, all_goals)
    routes = sorted({r['route'] for r in selected_candidates})
    trace = [first, dict(stage='route', choices=routes, selected=routes.index(row['route'])),
             dict(stage='plan', choices=[r['action'] for r in selected_candidates], selected=index,
                  scores=[r['rank'] for r in selected_candidates]),
             dict(stage='final', options=[{k: v for k, v in r.items() if k not in keep}
                                          for r in selected_candidates],
                  selected=index, scores=[r['rank'] for r in selected_candidates],
                  timing_ms=dict(plan=(perf_counter()-started)*1000))]
    return selected, trace, hidden
