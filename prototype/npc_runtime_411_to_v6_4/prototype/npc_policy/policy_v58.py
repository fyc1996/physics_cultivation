"""Staged control with concurrent personal plans and explicit goal accounting."""
from collections import defaultdict
from copy import deepcopy
from time import perf_counter

import numpy as np

from . import goals_v55 as goals, planning_v58 as planning
from .brain_features_v56 import evidence_by_peer, person, scale, token
from .brain_v57 import inputs as brain_inputs
from .mind_v5 import digest
from .policy_interaction import options as existing_options
from .policy_v55 import encode
from .policy_v56 import action_row, pause
from .policy_v56 import _continues, _features, _new_route, _replaced, _route, _term_value
from .policy_v57 import cultivation_rows
from .protocol_v56 import axis_values, compose, domains


def choose(context, mind, brain, scorer, *, parked, parallel=True, neutral_control=False, new_interactions=True, capture=False):
    start = perf_counter()
    view = context['observation']
    state = mind.state
    purposes = [g for g in state['personal_goals'] if g['status'] not in ('abandoned', 'completed')]
    no_goal = not purposes
    purposes = purposes or state['personal_goals']
    latent, hidden, scores = scorer.context(view, mind, brain, purposes)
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
    observed = evidence_by_peer(view)
    contacts = set(view.get('social', {}).get('contacts', []))
    society = view.get('society', {})

    def entity(target):
        if target in contacts:
            return person(target, state, observed, view['at'])
        if any(target == p['id'] for p in society.get('places', [])):
            return token('place', flags=(float(target in society.get('known_places', [])),
                                         float(target == society.get('location'))))
        lot = next((row for row in view['inventory'] if row['id'] == target), None)
        if lot:
            return token('item', quantity=lot['quantity'], flags=(1., 0.))
        return token('commitment') if target != 'self' else None

    def rank(stage, labels, features, **metadata):
        values = np.asarray(scorer.stage(stage, latent, features))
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

    prior, audit = existing_options(context, mind, new_interactions=new_interactions, selected_goal=goal)
    prior = [r for r in prior if not r.get('operation')]
    if new_interactions:
        native = cultivation_rows(context, mind)
        prior.extend(dict(r, goal_id=goal['id'], key=digest((goal['id'], r['action']))) for r in native)
    rows = [r for r in prior if not _replaced(r['action'])]
    if not any(r['action']['verb'] == 'wait' for r in rows):
        rows.append(pause(goal))
    interrupts = [r for r in rows if busy and r['action']['verb'] == 'cancel']
    own_job = next(iter(society.get('jobs', [])), {})
    if own_job.get('agreement'):
        interrupts.extend(r for r in rows if r['action']['verb'] == 'society_exit'
                          and r['action']['terms']['agreement'] == own_job['agreement'])
    interrupt_ids = {r['key'] for r in interrupts}
    cooling = planning.counter_cooldown(view) if parallel else set()
    if parallel:
        prior = [r for r in prior if r['key'] in interrupt_ids or (
            planning.compatible(r, pending, busy) and planning.reconsider(r, mind, view['at'], cooling))]
        rows = [r for r in rows if r['key'] in interrupt_ids or (
            planning.compatible(r, pending, busy) and planning.reconsider(r, mind, view['at'], cooling))]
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
                    or planning.reply(r['action'])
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
            inherited_rows = [r for r in prior if r['key'] not in interrupt_ids]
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
        i, _ = rank('route', routes, [_features(goal, route, operation, values=(
            scale(len(route_rows.get(route, []))+len(offered.get(route, []))),
            float(route == 'legacy'), float(route in offered), float(route == 'wait'))) for route in routes])
        route = routes[i]
        if route == 'legacy':
            final_rows = route_rows[route]
            final_scores = np.asarray(scorer.legacy(encode(context, mind, final_rows))).tolist()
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
                            target_features, (float(spec['fixed'].get('teacher') == view['actor']),
                                              float(spec.get('counter') is not None))) for spec in local], field='variant')
                spec = local[i]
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
                      audit=dict(audit, protocol='sequential/1', generated_terms='propose' in selected['action']['verb']
                                 and selected['route'].startswith('propose/')),
                      timing_ms=dict(goal_network=(goal_done-start)*1000, decision=(perf_counter()-goal_done)*1000)))
    return selected, trace, hidden
