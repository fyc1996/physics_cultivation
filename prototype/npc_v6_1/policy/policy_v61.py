"""Staged choices over personal goals, compatible plans and known alternatives."""
from collections import defaultdict
from copy import deepcopy
from time import perf_counter

import numpy as np

from . import goals_v60 as goals, planning_v58 as planning
from .brain_v61 import Evidence, inputs as brain_inputs, route_summary, utility
from .mind_v5 import digest
from .policy_interaction import options as existing_options
from .policy_v55 import encode
from .policy_v56 import action_row, pause
from .policy_v56 import _continues, _features, _new_route, _replaced, _route, _term_value
from .policy_v57 import options as prior_menu
from .protocol_v56 import axis_values, compose, domains
from prototype.shared_world.social_v55 import LOCAL_NATIVE


NATIVE_OBJECTIVES = {'cultivation.grow': 'growth.advance', 'safety.recover': 'recovery.restore'}
OFFER_REVIEW_SECONDS = 900


def social_rows(context):
    from prototype.shared_world.world_v61 import options as world_options
    return world_options(context['observation'])


def _with_affairs(context):
    if 'affairs' not in context['observation'] and 'affairs' in context:
        return dict(context, observation=dict(context['observation'], affairs=context['affairs']))
    return context


def _local(row, view):
    return row['action']['verb'] not in LOCAL_NATIVE or view.get('society', {}).get('location') in (None, 'valley')


def _native_offer(offer, view):
    objective = NATIVE_OBJECTIVES.get(offer['objective'], offer['objective'])
    verb = offer['action']['verb']
    if verb.startswith('journey_'):
        objective = 'cooperation.produce'
    return dict(offer, objective=objective)


def _recent_failed_offers(view):
    """Reconsider an unproductive proposal after new personal evidence or time."""
    actor, at = view['actor'], view['at']
    newest = {}
    for evidence in view.get('interactions', {}).get('evidence', ()):
        if evidence.get('to') == actor and evidence.get('topic') in ('skills', 'inventory', 'work'):
            key = evidence['subject'], evidence['topic']
            newest[key] = max(newest.get(key, -1), evidence['at'])
    society = set()
    for proposal in view.get('society', {}).get('proposals', ()):
        closed = proposal.get('responded_at')
        if (proposal['author'] != actor or proposal['status'] != 'declined' or closed is None
                or at - closed >= OFFER_REVIEW_SECONDS):
            continue
        peer, kind, terms = proposal['to'], proposal['kind'], proposal['terms']
        topic = 'skills' if kind == 'teaching' else 'inventory'
        if newest.get((peer, topic), -1) <= closed:
            society.add((peer, kind, terms.get('recipe'), terms.get('teacher')))
    interaction = view.get('interaction_v60', {})
    journeys = set()
    for case in interaction.get('agreements', ()):
        closed = case.get('closed_at')
        if (actor not in case['parties'] or case['status'] not in ('declined', 'cancelled', 'withdrawn')
                or closed is None or at - closed >= OFFER_REVIEW_SECONDS):
            continue
        peer = next(p for p in case['parties'] if p != actor)
        if not any(news['subject'] == peer and news['place'] == case['destination']
                   and news['observed_at'] > closed for news in interaction.get('news', ())):
            journeys.add((peer, case['quantity'], case.get('destination'), case.get('source')))
    return society, journeys


def field_values(spec, field, value, prefix, lots, view, goal):
    encoded = _term_value(field, value, lots)
    kind, actor = spec['kind'], view['actor']
    score = 0.
    if field == 'fee':
        earning = kind == 'teaching' and spec['fixed']['teacher'] == actor
        cash = view['self']['money']
        score = (.14 if earning else -.24) * encoded
        if not earning:
            score -= .35 * float(value > goal['budget']['money']) + .70 * float(value > cash)
    elif field in ('seconds', 'duration', 'ttl'):
        score = -.12 * encoded
    elif field == 'initiator_units':
        own_units = 4-value if spec.get('counter') else value
        score = .06 * own_units
    elif field == 'amount':
        score = -.15 * encoded
    return (encoded, *prefix, *([0.] * (10-len(prefix))), score)


def existing_features(goal, route, row, values, obj):
    facts = dict(row.get('facts54', {}))
    if row['action']['verb'].startswith('journey_'):
        ttl = row['action']['terms'].get('ttl')
        if ttl is not None:
            facts['help'] = min(ttl / 86400, 1.)
    return _features(goal, route, 'existing', obj, tuple(
        float(facts.get(k, 0)) for k in ('cost', 'income', 'time', 'uncertainty', 'help',
                                        'commitment', 'progress', 'fulfillment', 'risk')) +
        (values[5], values[6], utility(values)))


def options(context, mind, *, new_interactions=True):
    context = _with_affairs(context)
    rows, audit = prior_menu(context, mind, new_interactions=new_interactions)
    if new_interactions:
        for offer in social_rows(context):
            offer = _native_offer(offer, context['observation'])
            goal = goals.for_row(offer, mind.state['personal_goals'])
            row = action_row(goal, offer['action'], offer['route'], offer['target'])
            row.update(objective=offer['objective'], domain=offer['domain'], facts54=offer.get('facts54', {}))
            rows.append(row)
    return [row for row in rows if _local(row, context['observation'])], audit


def choose(context, mind, brain, scorer, *, parked, parallel=True, neutral_control=False, new_interactions=True, capture=False):
    start = perf_counter()
    context = _with_affairs(context)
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

    evidence = Evidence(view, mind, plan)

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
        from prototype.shared_world.cultivation_world_v57 import options as cultivation_options
        native = []
        linked = defaultdict(set)
        for entry in view.get('interaction_v60', {}).get('opportunities', ()):
            if entry.get('agreement') in evidence.tasks:
                linked[digest(entry['action'])].add(entry['agreement'])
        for offer in (*social_rows(context), *cultivation_options(view)):
            offer = _native_offer(offer, view)
            row = action_row(goal, offer['action'], offer['route'], offer['target'])
            row.update(objective=offer['objective'], domain=offer['domain'], facts54=offer.get('facts54', {}))
            row['evidence_refs'] = sorted(linked.get(digest(row['action']), ()))
            native.append(row)
        # These rows carry more specific evidence than overlapping inherited choices.
        prior = native + [r for r in prior if not r.get('operation')]
    prior = [r for r in prior if r['action']['verb'] != 'wait'] + [pause(goal)]
    unique = {}
    for row in prior:
        if _local(row, view):
            unique.setdefault(digest(row['action']), row)
    prior = list(unique.values())
    interrupts = [r for r in prior if busy and r['action']['verb'] == 'cancel']
    own_job = next(iter(society.get('jobs', [])), {})
    if own_job.get('agreement'):
        interrupts.extend(r for r in prior if r['action']['verb'] == 'society_exit'
                          and r['action']['terms']['agreement'] == own_job['agreement'])
    interrupt_ids = {r['key'] for r in interrupts}
    cooling = planning.counter_cooldown(view) if parallel else set()
    failed_society, failed_journeys = _recent_failed_offers(view)

    def new_basis(row):
        verb, terms = row['action']['verb'], row['action']['terms']
        if verb == 'journey_propose':
            return (terms['to'], terms['quantity'], terms.get('destination', 'fields'),
                    terms.get('source')) not in failed_journeys
        if verb == 'society_propose':
            inner = terms['terms']
            return (terms['to'], terms['kind'], inner.get('recipe'), inner.get('teacher')) not in failed_society
        return True

    prior = [row for row in prior if new_basis(row)]
    # A known hard prerequisite belongs in the route's options as the
    # permit request. Unannounced rules still resolve at world authority.
    forbidden_here = {access['destination'] for access in view.get('local_v61', {}).get('route_access', ())
                      if access['origin'] == society.get('location') and not access['allowed']}
    prior = [row for row in prior if row['action']['verb'] != 'travel'
             or row['action']['terms']['place'] not in forbidden_here]
    if parallel:
        from prototype.shared_world.world_v61 import SOCIAL_VERBS
        def available(row):
            action = row['action']
            if action['verb'] not in SOCIAL_VERBS and not planning.compatible(row, pending, busy):
                return False
            if planning.reconsider(row, mind, view['at'], cooling):
                return True
            if action['terms'].get('proposal') in cooling:
                return False
            details = evidence.details(evidence.linked(row=row))
            # A newly observed change to the same affair can permit another attempt.
            if not details or action['verb'] in ('remind', 'inquire'):
                return False
            old = next((ep for ep in reversed(state['episodes']) if ep['action'] == action), None)
            return bool(old and old.get('commitment') and details != old['commitment'].get('evidence'))
        prior = [r for r in prior if r['key'] in interrupt_ids or available(r)]
    rows = [r for r in prior if not _replaced(r['action'])]
    candidates_done = perf_counter()
    operations = ['replan']
    def matches(branch, row):
        ref = branch.get('reference')
        return bool(ref and ref in evidence.linked(row=row)) or planning.matches(branch, row)

    if plan and plan['phase'] not in planning.TERMINAL and (
            plan['phase'] in planning.WAITING or any(matches(p, r) for p in same_goal for r in rows)):
        operations.insert(0, 'continue')
    if goal['decisions'] > 0 and not no_goal:
        operations.extend(('defer', 'abandon'))
    if interrupts and busy:
        operations.append('interrupt')
    i, _ = rank('control', operations, [_features(goal, 'control', op, values=(
        float(plan is not None), float(bool(view.get('active_work'))), float(brain['active'] == goal['id']),
        float(bool(plan and plan['phase'] == 'blocked')), goal['progress'],
        float(any(matches(p, r) for p in same_goal for r in rows)),
        float(bool(plan and plan['phase'] in planning.WAITING)))) for op in operations])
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
                    any(matches(p, r) for p in same_goal)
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
            inherited_rows = [r for r in prior if r['key'] not in interrupt_ids and r.get('domain') == 'legacy']
            if inherited_rows:
                route_rows['legacy'] = inherited_rows
        offered = defaultdict(list)
        if new_interactions and operation in ('replan', 'continue'):
            open_requests = planning.open_requests(view) if parallel else set()
            for spec in domains(view, state, preferred=(plan['target'],) if plan else ()):
                if spec.get('counter') in cooling:
                    continue
                if not spec.get('counter') and (spec['peer'], spec['kind'], spec['fixed'].get('recipe'),
                                                spec['fixed'].get('teacher')) in failed_society:
                    continue
                if not spec.get('counter') and (spec['peer'], spec['kind'],
                                                spec['fixed'].get('recipe')) in open_requests:
                    continue
                if (operation != 'continue' or _continues(plan, spec['peer']) or
                        parallel and spec.get('counter')):
                    offered[_new_route(spec)].append(spec)
        routes = sorted(set(route_rows)|set(offered))
        summaries = [route_summary(view, mind, goal, route, route_rows.get(route, ()),
                                   offered.get(route, ()), operation, evidence=evidence) for route in routes]
        i, _ = rank('route', routes, [_features(goal, route, operation, obj, values)
                                     for route, (values, obj) in zip(routes, summaries)])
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
            grouped = defaultdict(list)
            for candidate in candidates:
                grouped[candidate.get(key) or 'self'].append(candidate)

            def describe(candidate):
                kwargs = {'spec' if offered[route] else 'row': candidate}
                return evidence.profile(goal, **kwargs), evidence.entity(candidate.get(key) or 'self', **kwargs)

            def target_features(target):
                values, obj = max(map(describe, grouped[target]), key=lambda pair: utility(pair[0]))
                match = float(bool(plan and target == plan['target']))
                return _features(goal, route, operation, obj, (match, *values, 0., 0., utility(values)))

            i, _ = rank('target', targets, [target_features(target) for target in targets], route=route)
            target = targets[i]
            local = grouped[target]
            if offered[route]:
                labels = [dict(spec['fixed'], counter=spec.get('counter')) for spec in local]
                i, _ = rank('terms', labels, [_features(goal, route, spec['fixed'].get('recipe', spec['kind']),
                            evidence.entity(target, spec=spec, recipe=spec['fixed'].get('recipe'),
                                            topic='skills' if spec['kind'] == 'teaching' else None),
                            (float(spec['fixed'].get('teacher') == view['actor']),
                             float(spec.get('counter') is not None), *evidence.profile(goal, spec=spec),
                             0., utility(evidence.profile(goal, spec=spec)))) for spec in local], field='variant')
                spec = local[i]
                obj = evidence.entity(target, spec=spec, recipe=spec['fixed'].get('recipe'),
                                      topic='skills' if spec['kind'] == 'teaching' else None)
                chosen = {}
                lots = {r['id']: r['quantity'] for r in view['inventory']}
                for report in view.get('interactions', {}).get('evidence', []):
                    if report['subject'] == target and report['topic'] == 'inventory' and isinstance(report['value'], list):
                        lots.update({r['id']: r['quantity'] for r in report['value']})
                for field in spec['axes']:
                    possibilities = axis_values(spec, field, chosen)
                    prefix = tuple(_term_value(k, v, lots) for k, v in chosen.items())
                    i, score = rank('terms', possibilities, [_features(goal, route, field, obj,
                        field_values(spec, field, value, prefix, lots, view, goal))
                        for value in possibilities], field=field)
                    chosen[field] = possibilities[i]
                selected = action_row(goal, compose(spec, chosen), route, target)
                selected['objective'] = {'teaching': 'learning.skill' if spec['fixed'].get('teacher') != view['actor'] else 'resources.money',
                    'cooperation': 'cooperation.produce', 'service': 'resources.materials'}.get(spec['kind'], 'agreement.resolve')
                final_rows, final_scores = [selected], [score]
            else:
                final_rows = local
                features = []
                for row in local:
                    values, obj = describe(row)
                    features.append(existing_features(goal, route, row, values, obj))
                i, _ = rank('terms', [r['action'] for r in local], features, field='existing')
                final_scores = trace[-1]['scores']
                selected = local[i]
    index = next(i for i, row in enumerate(final_rows) if row is selected)
    account = planning.focus(trace, selected)
    refs = evidence.linked(row=selected)
    account['plan_evidence'] = evidence.details(refs)
    account['condition']['references'] = sorted(refs - {'self'})
    account['condition']['known_basis'] = [deepcopy(gap) for gap in goal.get('believed_gap', ())
                                           if gap['reference'] in refs][:12]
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
