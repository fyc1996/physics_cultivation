"""Goal → plan decision → route → known object → typed terms."""
from collections import defaultdict
from copy import deepcopy
import hashlib
from time import perf_counter

import numpy as np

from . import goals_v55 as goals
from .brain_features_v56 import OPTION_WIDTH, DAY, evidence_by_peer, person, scale, token
from .mind_v5 import digest
from .policy_interaction import options as existing_options
from .policy_v55 import encode
from .protocol_v56 import domains, axis_values, compose

CONTROLS = ('continue', 'replan', 'defer', 'abandon', 'interrupt')

def action_row(goal, action, route, target='self'):
    return dict(key=digest((goal['id'], action)), action=action, route=route, target=target,
                goal=goal['objective'].split('.')[0], goal_id=goal['id'], objective=goal['objective'],
                domain='cooperation' if action['verb'].startswith('society_') else 'agreement',
                dependencies=[], facts54={})


def pause(goal, operation=None):
    seconds = 3600 if operation else 300
    row = action_row(goal, dict(verb='wait', terms=dict(seconds=seconds)), operation or 'wait')
    row.update(domain='self', facts54=dict(wait=1., time=seconds/DAY))
    if operation:
        row['operation'] = operation
    return row


def options(context, mind, *, new_interactions=True):
    # The existing player projection remains available, plus examples of the
    # parameter domain. NPCs score the independent axes below.
    rows, audit = existing_options(context, mind, new_interactions=new_interactions)
    if not new_interactions:
        return rows, audit
    view = context['observation']
    existing = {digest(r['action']) for r in rows}
    for spec in domains(view, mind.state):
        if spec.get('counter'):
            continue
        terms = {}
        for key in spec['axes']:
            terms[key] = axis_values(spec, key, terms)[-1]
        action = compose(spec, terms)
        marker = digest(action)
        if marker not in existing:
            old = dict(action=action, objective=(
                'learning.skill' if spec['kind'] == 'teaching' else
                'cooperation.produce' if spec['kind'] == 'cooperation' else
                'resources.money' if spec['kind'] in ('loan', 'borrow') else 'resources.materials'))
            goal = goals.for_row(old, mind.state['personal_goals'])
            rows.append(action_row(goal, action, spec['kind'], spec['peer']))
            existing.add(marker)
    return rows, audit


def _vocabulary_code(label, width):
    # Only protocol vocabulary goes in this encoding. No actor or lot identifier.
    return np.frombuffer(hashlib.blake2s(label.encode(), digest_size=width).digest(), np.uint8)/255.


def _features(goal, route, label='', entity=None, values=()):
    x = np.zeros(OPTION_WIDTH, np.float32)
    if entity is not None:
        x[:24] = entity
    x[24+goals.KINDS.index(goal['objective'])] = 1.
    x[37:45] = _vocabulary_code(route, 8)
    if label in CONTROLS:
        x[45+CONTROLS.index(label)] = 1.
    elif label:
        x[45:52] = _vocabulary_code(label, 7)
    x[52:52+len(values)] = values
    return x


def _route(row):
    action = row['action']
    return action['verb']+('/'+action['terms']['decision'] if 'decision' in action['terms'] else '')


def _new_route(spec):
    return ('counter/' if spec.get('counter') else 'propose/')+spec['kind']


def _continues(plan, target, action=None):
    if action and action['verb'] == 'wait':
        return True
    if target != plan['target']:
        return False
    if plan['phase'] == 'act':
        return not action or action['verb'] != 'inquire'
    if plan['phase'] == 'ready' and action:
        terms = action['terms']
        return plan['reference'] in (terms.get('agreement'), terms.get('obligation'))
    return False


def _replaced(action):
    verb, terms = action['verb'], action['terms']
    return (verb == 'society_propose' or verb == 'society_respond' and terms.get('decision') == 'counter'
            or verb == 'social_propose' and terms.get('kind') in ('service', 'loan', 'borrow'))


def _term_value(field, value, lots):
    if type(value) is int:
        return scale(value, DAY if field in ('seconds', 'ttl', 'duration') else 1)
    if field in ('own_rice', 'own_water', 'peer_rice', 'peer_water'):
        return scale(lots.get(value))
    return float(value == 'controlled')


def choose(context, mind, brain, scorer, *, new_interactions=True):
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
    goal_done = perf_counter()
    plan = brain['plans'].get(goal['id'])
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
        if values.shape != (len(labels),) or not np.isfinite(values).all():
            raise ValueError(stage+' scores')
        index = int(values.argmax())
        trace.append(dict(stage=stage, choices=list(labels), selected=index,
                          scores=values.tolist(), **metadata))
        return index, float(values[index])

    prior, audit = existing_options(context, mind, new_interactions=new_interactions, selected_goal=goal)
    prior = [r for r in prior if not r.get('operation')]
    rows = [r for r in prior if not _replaced(r['action'])]
    if not any(r['action']['verb'] == 'wait' for r in rows):
        rows.append(pause(goal))
    interrupts = [r for r in rows if view.get('active_work') and r['action']['verb'] == 'cancel']
    own_job = next(iter(society.get('jobs', [])), {})
    if own_job.get('agreement'):
        interrupts.extend(r for r in rows if r['action']['verb'] == 'society_exit'
                          and r['action']['terms']['agreement'] == own_job['agreement'])
    operations = ['replan']
    if plan and plan['phase'] not in ('blocked', 'done'):
        operations.insert(0, 'continue')
    if goal['decisions'] > 0 and not no_goal:
        operations.extend(('defer', 'abandon'))
    if interrupts and view.get('active_work'):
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
            rows = [r for r in rows if _continues(plan, r.get('target') or 'self', r['action'])]
        else:
            # Interrupting work is a distinct control choice. Exiting an
            # inactive agreement remains an ordinary interaction.
            interrupt_ids = {r['key'] for r in interrupts}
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
            for spec in domains(view, state, preferred=(plan['target'],) if plan else ()):
                if operation != 'continue' or _continues(plan, spec['peer']):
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
    selected = dict(selected, control=operation)
    final_rows = list(final_rows)
    final_rows[index] = selected
    trace.append(dict(stage='final', selected=index, scores=final_scores, options=final_rows,
                      audit=dict(audit, protocol='sequential/1', generated_terms='propose' in selected['action']['verb']
                                 and selected['route'].startswith('propose/')),
                      timing_ms=dict(goal_network=(goal_done-start)*1000, decision=(perf_counter()-goal_done)*1000)))
    return selected, trace, hidden
