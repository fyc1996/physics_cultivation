"""Staged choices over personal evidence, objects and expected effects."""
from collections import defaultdict
from copy import deepcopy
from functools import lru_cache
from time import perf_counter

import numpy as np

from . import goals_v55 as goals, planning_v58 as planning
from .brain_v59 import inputs as brain_inputs, entity as relation_entity, route_values
from .mind_v5 import digest
from .policy_interaction import options as existing_options
from .policy_v55 import encode
from .policy_v56 import action_row, pause
from .policy_v56 import _continues, _features, _new_route, _replaced, _route, _term_value
from .policy_v57 import cultivation_rows, options as prior_menu
from .protocol_v56 import axis_values, compose, domains


def social_rows(context):
    from prototype.shared_world.social_world_v59 import options as world_options
    return world_options(context['observation'])


def options(context, mind, *, new_interactions=True):
    rows, audit = prior_menu(context, mind, new_interactions=new_interactions)
    if not new_interactions:
        return rows, audit
    for offer in social_rows(context):
        goal = goals.for_row(offer, mind.state['personal_goals'])
        row = action_row(goal, offer['action'], offer['route'], offer['target'])
        row.update(domain=offer['domain'], facts54=offer['facts54'])
        rows.append(row)
    return rows, audit


def choose(context, mind, brain, scorer, *, parked, parallel=True, neutral_control=False, new_interactions=True, capture=False):
    start = perf_counter()
    view = context['observation']
    state = mind.state
    purposes = [g for g in state['personal_goals'] if g['status'] not in ('abandoned', 'completed')]
    no_goal = not purposes
    purposes = purposes or state['personal_goals']
    inference_started = perf_counter()
    latent, hidden, scores = scorer.context(view, mind, brain, purposes)
    scoring_seconds = perf_counter()-inference_started
    scores = np.asarray(scores)
    if scores.shape != (len(purposes),) or not np.isfinite(scores).all():
        raise ValueError('contextual goal score shape or values')
    goal = purposes[int(scores.argmax())]
    trace = [dict(stage='personal_goal', selected_goal=goal['id'], options=deepcopy(purposes),
                  scores=scores.tolist())]
    if capture:
        data=brain_inputs(view, mind, brain, purposes)
        trace[0]['features']={key: arr.tolist() for key,arr in data.items()}
        trace[0]['selected']=int(scores.argmax())
    goal_done = perf_counter()
    plan = brain['plans'].get(goal['id'])
    pending = [p for goal_id in (brain['plans'].keys() | parked.keys())
               for p in planning.branches(brain, parked, goal_id) if p['phase'] not in planning.TERMINAL]
    same_goal = [p for p in planning.branches(brain, parked, goal['id'])
                 if p['phase'] not in planning.TERMINAL]
    busy = planning.is_occupied(view)
    society = view.get('society', {})

    @lru_cache(maxsize=64)
    def entity(target, recipe=None):
        return relation_entity(view, mind, target, recipe=recipe)

    def rank(stage, labels, features, **metadata):
        nonlocal scoring_seconds
        inference_started = perf_counter()
        values = np.asarray(scorer.stage(stage, latent, features))
        scoring_seconds += perf_counter()-inference_started
        if stage == 'control' and neutral_control and 'continue' in labels:
            # Equalize the two initialized priors without modifying any tensor.
            prior = scorer.model.control_prior.detach().cpu().tolist()
            values = values.copy()
            values[labels.index('continue')] -= prior[0] - prior[1]
        if values.shape != (len(labels),) or not np.isfinite(values).all():
            raise ValueError(stage+' scores')
        index = int(values.argmax())
        trace.append(dict(stage=stage, choices=list(labels), selected=index,
                          scores=values.tolist(), **metadata))
        if capture:
            trace[-1]['features'] = np.asarray(features, dtype=np.float32).tolist()
        return index, float(values[index])

    candidates_start = perf_counter()
    prior, audit = existing_options(context, mind, new_interactions=new_interactions, selected_goal=goal)
    prior = [r for r in prior if not r.get('operation')]
    if new_interactions:
        native = cultivation_rows(context, mind)
        for offer in social_rows(context):
            row = action_row(goal, offer['action'], offer['route'], offer['target'])
            row.update(objective=offer['objective'], domain=offer['domain'], facts54=offer['facts54'])
            native.append(row)
        prior.extend(dict(r, goal_id=goal['id'], key=digest((goal['id'], r['action']))) for r in native)
    if not any(r['action']['verb'] == 'wait' for r in prior):
        prior.append(pause(goal))
    unique = {}
    for row in prior:
        unique.setdefault(digest(row['action']), row)
    prior = list(unique.values())
    interrupts = [r for r in prior if busy and r['action']['verb'] == 'cancel']
    own_job = next(iter(society.get('jobs', [])), {})
    if own_job.get('agreement'):
        interrupts.extend(r for r in prior if r['action']['verb'] == 'society_exit'
                          and r['action']['terms']['agreement'] == own_job['agreement'])
    interrupt_ids = {r['key'] for r in interrupts}
    cooling = planning.counter_cooldown(view) if parallel else set()
    if parallel:
        from prototype.shared_world.social_world_v59 import SOCIAL_VERBS
        def available(row):
            action = row['action']
            if action['verb'] in ('tend', 'draw_water', 'sow', 'harvest', 'make') and (
                    society.get('location') not in (None, 'valley')):
                return False
            if action['verb'] not in SOCIAL_VERBS and not planning.compatible(row, pending, busy):
                return False
            return planning.reconsider(row, mind, view['at'], cooling)
        prior = [r for r in prior if r['key'] in interrupt_ids or available(r)]
    rows = [r for r in prior if not _replaced(r['action'])]
    candidates_done = perf_counter()
    operations = ['replan']
    if plan and plan['phase'] not in ('blocked', 'done'):
        operations.insert(0, 'continue')
    if goal['decisions'] > 0 and not no_goal:
        operations.extend(('defer', 'abandon'))
    if interrupts and busy:
        operations.append('interrupt')
    i, _ = rank('control', operations, [_features(goal, 'control', op, values=(
        float(plan is not None), float(bool(view.get('active_work'))), float(brain['active'] == goal['id']),
        float(bool(plan and plan['phase'] == 'blocked')), goal['progress'])) for op in operations])
    operation = operations[i]
    if (no_goal and operation != 'interrupt') or operation in ('defer', 'abandon'):
        selected = pause(goal, 'abandon' if goal['status'] == 'abandoned' else None if no_goal else operation)
        final_rows, final_scores = [selected], [0.]
    else:
        if operation == 'interrupt':
            rows = interrupts
        elif operation == 'continue':
            if parallel:
                rows = [r for r in rows if r['key'] not in interrupt_ids
                        and not planning.closes_plan(r, pending) and (
                    any(planning.matches(p, r) for p in same_goal)
                    or plan['phase'] in planning.WAITING or len(same_goal) > 1
                    or planning.reply(r['action']) or r.get('domain') == 'social_rules'
                    or _continues(plan, r.get('target') or 'self', r['action']))]
            else:
                rows = [r for r in rows if _continues(plan, r.get('target') or 'self', r['action'])]
        else:
            # Interrupting work is a distinct control choice. Exiting an
            # inactive agreement remains an ordinary interaction.
            rows = [r for r in rows if r['key'] not in interrupt_ids]
        route_rows = defaultdict(list)
        for row in rows:
            route_rows[_route(row)].append(row)
        if operation == 'replan' and prior:
            # Only the compatibility route ranks complete v55 commands.
            # The new route/object/field scores do not consult those rankings.
            inherited_rows = [r for r in prior if r['key'] not in interrupt_ids and r.get('domain') != 'social_rules']
            if inherited_rows:
                route_rows['legacy'] = inherited_rows
        offered = defaultdict(list)
        if new_interactions and operation in ('replan', 'continue'):
            open_requests = planning.open_requests(view) if parallel else set()
            for spec in domains(view, state, preferred=(plan['target'],) if plan else ()):
                if spec.get('counter') in cooling:
                    continue
                if not spec.get('counter') and (spec['peer'], spec['kind'],
                                                spec['fixed'].get('recipe')) in open_requests:
                    continue
                if (operation != 'continue' or _continues(plan, spec['peer']) or
                        parallel and spec.get('counter')):
                    offered[_new_route(spec)].append(spec)
        routes = sorted(set(route_rows)|set(offered))
        i, _ = rank('route', routes, [_features(goal, route, operation, values=
            route_values(view, mind, goal, route, route_rows.get(route, ()), offered.get(route, ()), operation))
            for route in routes])
        route = routes[i]
        if route == 'legacy':
            final_rows = route_rows[route]
            features = encode(context, mind, final_rows)
            inference_started = perf_counter()
            final_scores = np.asarray(scorer.legacy(features)).tolist()
            scoring_seconds += perf_counter()-inference_started
            if len(final_scores) != len(final_rows) or not np.isfinite(final_scores).all():
                raise ValueError('inherited branch scores')
            selected = final_rows[int(np.argmax(final_scores))]
        else:
            candidates = offered[route] or route_rows[route]
            key = 'peer' if offered[route] else 'target'
            targets = sorted({r.get(key) or 'self' for r in candidates},
                             key=lambda target: digest((state['random_seed'], target)))
            i, _ = rank('target', targets, [_features(goal, route, operation, entity(target),
                                (float(bool(plan and target == plan['target'])),)) for target in targets], route=route)
            target = targets[i]
            local = [r for r in candidates if (r.get(key) or 'self') == target]
            target_features = entity(target)
            if offered[route]:
                labels = [dict(spec['fixed'], counter=spec.get('counter')) for spec in local]
                i, _ = rank('terms', labels, [_features(goal, route, spec['fixed'].get('recipe', spec['kind']),
                            entity(target, spec['fixed'].get('recipe')),
                            (float(spec['fixed'].get('teacher') == view['actor']),
                                              float(spec.get('counter') is not None))) for spec in local], field='variant')
                spec = local[i]
                target_features = entity(target, spec['fixed'].get('recipe'))
                chosen = {}
                lots = {r['id']: r['quantity'] for r in view['inventory']}
                for report in view.get('interactions', {}).get('evidence', []):
                    if report['subject'] == target and report['topic'] == 'inventory' and isinstance(report['value'], list):
                        lots.update({r['id']: r['quantity'] for r in report['value']})
                for field in spec['axes']:
                    possibilities = axis_values(spec, field, chosen)
                    prefix = tuple(_term_value(k, v, lots) for k, v in chosen.items())
                    i, score = rank('terms', possibilities, [_features(goal, route, field, target_features,
                        (_term_value(field, value, lots), *prefix)) for value in possibilities], field=field)
                    chosen[field] = possibilities[i]
                selected = action_row(goal, compose(spec, chosen), route, target)
                final_rows, final_scores = [selected], [score]
            else:
                final_rows = local
                features = []
                for row in local:
                    facts = row.get('facts54', {})
                    features.append(_features(goal, route, 'existing', target_features, tuple(
                        float(facts.get(k, 0)) for k in ('cost', 'income', 'time', 'uncertainty', 'help',
                                                         'commitment', 'progress', 'fulfillment', 'risk'))))
                i, _ = rank('terms', [r['action'] for r in local], features, field='existing')
                final_scores = trace[-1]['scores']
                selected = local[i]
    index = next(i for i, row in enumerate(final_rows) if row is selected)
    account = planning.focus(trace, selected)
    selected = dict(selected, control=operation, objective=goal['objective'], accounting=account)
    final_rows = list(final_rows)
    final_rows[index] = selected
    trace.append(dict(stage='final', selected=index, scores=final_scores, options=final_rows,
                      audit=dict(audit, protocol='sequential/2', generated_terms='propose' in selected['action']['verb']
                                 and selected['route'].startswith('propose/')),
                      timing_ms=dict(goal_network=(goal_done-start)*1000,
                                     candidates=(candidates_done-candidates_start)*1000,
                                     score=scoring_seconds*1000,
                                     decision=(perf_counter()-goal_done)*1000)))
    return selected, trace, hidden
