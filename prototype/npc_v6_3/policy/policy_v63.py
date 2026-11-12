"""Compare authorized next steps for work and evidence alongside the v6.2 policy."""
from copy import deepcopy
from math import tanh
from time import perf_counter

from . import goals_v60 as goals, planning_v58 as planning, policy_v62 as previous
from .brain_v61 import Evidence, utility
from .mind_v5 import digest
from .policy_v56 import action_row


PUBLIC_PLAN_FIELDS = (
    'family', 'steps', 'earliest_start', 'expected_finish', 'deadline', 'deadline_kind',
    'feasibility', 'reason', 'first_action_at', 'evidence', 'features', 'tradeoffs',
)


def candidate_order(rows, now):
    eligible = (i for i, row in enumerate(rows) if row['feasibility'] != 'blocked'
                and (row.get('first_action_at') is None or row['first_action_at'] <= now))
    return sorted(eligible, key=lambda i: (-rows[i]['score'], i))


def rebind_selection(rows, index, purposes, goal_scores, *, baseline, plan_inputs=None):
    """Keep the emitted command, history and goal on the same plan."""
    row = rows[index]
    control = baseline['control'] if baseline and row['key'] == baseline['key'] else (
        'interrupt' if row['action']['verb'] == 'cancel' else
        'continue' if row['evidence'] and row['action']['verb'] != 'wait' else 'replan')
    first = dict(stage='personal_goal', selected_goal=row['goal_id'], options=deepcopy(purposes), scores=goal_scores)
    options = [{k: r[k] for k in ('key', 'action', 'route', 'target', 'goal', 'goal_id', 'objective', 'domain')}
               for r in rows]
    selected = dict(options[index], control=control)
    same = baseline and row['key'] == baseline['key']
    account = deepcopy(baseline['accounting']) if same else planning.focus([first], selected)
    refs = set(account['condition'].get('references', ())) | set(row['evidence'])
    account['condition']['references'] = sorted(refs - {'self'})
    account['plan_evidence'] = row.get('plan_evidence', account.get('plan_evidence', []))
    selected.update(accounting=account, objective=next(g['objective'] for g in purposes if g['id'] == row['goal_id']))
    selected['plans_compared'] = [
        dict({k: r[k] for k in PUBLIC_PLAN_FIELDS if k in r}, goal_id=r['goal_id'],
             action=r['action'], score=r['score'], prediction=r['prediction'], selected=i == index)
        for i, r in enumerate(rows)
    ]
    if plan_inputs is not None:
        selected['plan_inputs'] = plan_inputs
    routes = sorted({r['route'] for r in rows})
    scores = [r['score'] for r in rows]
    trace = [first, dict(stage='route', choices=routes, selected=routes.index(row['route'])),
             dict(stage='plan', choices=[r['action'] for r in rows], selected=index, scores=scores),
             dict(stage='final', options=options, selected=index, scores=scores)]
    return selected, trace


def _prioritize(rows, now):
    order = candidate_order(rows, now)
    if not order:
        raise ValueError('v63 decision has no executable plan')
    winner = rows[order[0]]
    wait = next((row for row in rows if row['action']['verb'] == 'wait'), None)
    kept = []
    roots = set()
    audit = [row for row in rows if row.get('family') == 'teaching' and row['feasibility'] == 'blocked'][:2]
    for row in (winner, *([wait] if wait else []), *audit, *(rows[i] for i in order), *rows):
        if row in kept or (row['goal_id'] not in roots and len(roots) >= previous.MAX_GOALS):
            continue
        kept.append(row)
        roots.add(row['goal_id'])
        if len(kept) == previous.MAX_PLANS:
            break
    return kept, roots


def options(context, mind, *, new_interactions=True):
    from . import evidence_v63, teaching_v63

    rows, audit = previous.options(context, mind, new_interactions=new_interactions)
    if not new_interactions:
        return rows, audit
    view = context['observation']
    distinct = {digest(row['action']): row for row in rows}
    for row in (*teaching_v63.candidates(view, mind), *evidence_v63.candidates(view, mind)):
        key = digest(row['action'])
        distinct.setdefault(key, dict(row, key=row.get('key') or key))
    return list(distinct.values()), audit


def choose(context, mind, brain, scorer, *, parked, parallel=True, neutral_control=False,
           new_interactions=True, capture=False):
    from . import evidence_v63, teaching_v63

    started = perf_counter()
    baseline, trace, hidden = previous.choose(
        context, mind, brain, scorer, parked=parked, parallel=parallel,
        neutral_control=neutral_control, new_interactions=new_interactions, capture=capture)
    if not new_interactions:
        return baseline, trace, hidden
    view = context['observation']
    now = view['at']
    extras = [*teaching_v63.candidates(view, mind), *evidence_v63.candidates(view, mind)]
    combined = [*trace[-1]['options'], *extras]
    assessments = [(row, teaching_v63.assess(view, mind, row) or evidence_v63.assess(view, mind, row))
                   for row in combined]
    if not any(assessment is not None for _, assessment in assessments):
        return baseline, trace, hidden

    base_plans = baseline['plans_compared']
    all_goals = mind.state['personal_goals']
    goal_by_id = {g['id']: g for g in all_goals}
    goal_scores = {g['id']: score for g, score in zip(trace[0]['options'], trace[0]['scores'])}
    cache = {}
    rows = {}
    for i, (source, updated) in enumerate(assessments):
        if i < len(base_plans):
            old = base_plans[i]
            row = dict(source, **{key: value for key, value in old.items()
                                 if key not in ('action', 'goal_id', 'selected')})
            if updated is not None:
                public = {k: v for k, v in updated.items() if k in PUBLIC_PLAN_FIELDS}
                row.update(public, score=row['score'] + updated.get('selection_adjustment', 0.))
        elif updated is not None:
            goal = goals.for_row(source, [g for g in all_goals if g['status'] not in ('completed', 'abandoned')]
                                or all_goals)
            gid = goal['id']
            row = dict(action_row(goal, source['action'], source['route'], source.get('target', 'self')),
                       **{k: source[k] for k in ('domain', 'facts54', 'evidence_refs', 'objective') if k in source})
            if gid not in cache:
                cache[gid] = Evidence(view, mind, plan=brain['plans'].get(gid))
            evaluator = cache[gid]
            profile = previous._personal_profile(view, goal, row, updated, evaluator)
            if 'latent' not in cache:
                latent, _, local = scorer.context(view, mind, brain, all_goals)
                cache['latent'] = latent
                top = max(local)
                goal_scores.update({g['id']: float(s-top) for g, s in zip(all_goals, local)})
            features = previous.candidate_features(view, mind, row, dict(updated, profile=profile))
            prediction, = scorer.outcomes(cache['latent'], [features])
            score = (previous._selection_score(row, updated, profile, goal_scores[gid], baseline, prediction)
                     + updated.get('selection_adjustment', 0.))
            row.update({k: v for k, v in updated.items() if k in PUBLIC_PLAN_FIELDS},
                       score=score, prediction=prediction, plan_evidence=evaluator.details(
                           set(updated.get('evidence', ())) | evaluator.linked(row=row)))
            if capture:
                row['features'] = features
        else:
            continue
        row.setdefault('evidence', [])
        key = digest(row['action'])
        prior = rows.get(key)
        # A branch with a known hard conflict never competes under another objective.
        if prior is None or row['feasibility'] == 'blocked' or (
                prior['feasibility'] != 'blocked' and row['score'] > prior['score']):
            rows[key] = row

    kept, roots = _prioritize(list(rows.values()), now)
    purposes = [goal for goal in all_goals if goal['id'] in roots]
    result, final_trace = rebind_selection(kept, 0, purposes,
                                           [goal_scores.get(g['id'], -1.) for g in purposes],
                                           baseline=baseline, plan_inputs=baseline.get('plan_inputs'))
    final_trace[-1]['timing_ms'] = dict(plan=(perf_counter()-started)*1000)
    return result, final_trace, hidden
