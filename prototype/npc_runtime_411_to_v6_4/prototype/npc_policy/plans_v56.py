"""Persistent personal plans advanced by observed evidence, consent and work."""
from copy import deepcopy
from math import isfinite

from .brain_features_v56 import HIDDEN

PHASE_STEPS = {
    'evidence': ['receive_evidence', 'choose_followup', 'observe_result'],
    'act': ['choose_followup', 'observe_result'],
    'respond': ['observe_response', 'choose_fulfillment', 'observe_result'],
    'ready': ['choose_fulfillment', 'observe_result'],
    'result': ['observe_result'],
    'blocked': [],
    'done': [],
}
FAILURES = {'declined', 'withdrawn', 'expired', 'cancelled', 'failed', 'death'}


def create():
    return dict(hidden=[0.]*HIDDEN, plans={}, active=None)


def load(state, goals, now):
    if (not isinstance(state, dict) or set(state) != {'hidden', 'plans', 'active'}
            or not isinstance(state['hidden'], list) or len(state['hidden']) != HIDDEN
            or any(type(x) not in (int, float) or not isfinite(x) or abs(x) > 1 for x in state['hidden'])
            or not isinstance(state['plans'], dict) or not set(state['plans']) <= goals
            or state['active'] is not None and state['active'] not in goals):
        raise ValueError('invalid individual brain state')
    for plan in state['plans'].values():
        if (not isinstance(plan, dict)
                or set(plan) != {'phase', 'kind', 'target', 'reference', 'at', 'topic', 'basis', 'steps', 'blocked_by'}
                or not isinstance(plan['phase'], str) or plan['phase'] not in PHASE_STEPS
                or plan['steps'] != PHASE_STEPS[plan['phase']]
                or not isinstance(plan['target'], str) or not isinstance(plan['kind'], str)
                or type(plan['at']) is not int or not 0 <= plan['at'] <= now
                or any(v is not None and not isinstance(v, str)
                       for v in (plan['reference'], plan['topic'], plan['basis'], plan['blocked_by']))):
            raise ValueError('invalid personal plan')
    return deepcopy(state)


def phase(plan, status, blocked_by=None):
    plan.update(phase=status, steps=list(PHASE_STEPS[status]), blocked_by=blocked_by)


def refresh(brain, view):
    society = view.get('society', {})
    interactions = view.get('interactions', {})
    proposals = {p['id']: p for p in society.get('proposals', [])+interactions.get('proposals', [])}
    agreements = {p['id']: p for p in society.get('agreements', [])+interactions.get('obligations', [])}
    events = view.get('events', [])
    replies = interactions.get('evidence', [])
    for plan in brain['plans'].values():
        ref = plan['reference']
        if plan['phase'] == 'evidence':
            newest = [r for r in replies if r.get('subject') == plan['target'] and r.get('to') == view['actor']
                      and r.get('topic') == plan['topic'] and r['at'] >= plan['at']]
            if newest and newest[-1]['id'] != plan['basis']:
                phase(plan, 'act')
            elif any(e.get('kind') == 'SocialRefused' and e.get('inquiry') == ref
                     and e.get('other') == view['actor'] for e in events):
                phase(plan, 'blocked', 'refused')
        elif plan['phase'] == 'respond' and ref in proposals:
            proposal = proposals[ref]
            status = proposal['status']
            if status == 'superseded':
                child = next((p for p in proposals.values() if p.get('parent') == ref), None)
                if child:
                    plan['reference'] = child['id']
                    phase(plan, 'act' if child['to'] == view['actor'] else 'respond')
            elif status == 'accepted':
                linked = proposal.get('agreement') or proposal.get('obligation')
                if linked:
                    plan['reference'] = linked
                    phase(plan, 'ready')
                else:
                    phase(plan, 'done')
            elif status in FAILURES:
                phase(plan, 'blocked', status)
        elif plan['phase'] in ('ready', 'result') and ref in agreements:
            agreement = agreements[ref]
            status = agreement['status']
            if status in ('completed', 'settled', 'released'):
                phase(plan, 'done')
            elif status in FAILURES:
                phase(plan, 'blocked', status)
            elif status == 'working' or view['actor'] in agreement.get('ready', []):
                phase(plan, 'result')
            elif agreement.get('due') is not None and agreement['due'] <= view['at']:
                phase(plan, 'blocked', status)
        elif plan['phase'] == 'result' and ref:
            ended = next((e for e in reversed(events) if e.get('work') == ref
                          and e.get('kind') == 'SocietyJobEnded'), None)
            if ended:
                phase(plan, 'done' if ended['outcome'] == 'completed' else 'blocked',
                      None if ended['outcome'] == 'completed' else ended['outcome'])


def record(brain, view, selected, receipt):
    goal_id = selected['goal_id']
    action = selected['action']
    verb, terms = action['verb'], action['terms']
    operation = selected.get('operation')
    brain['active'] = goal_id
    if operation == 'abandon':
        brain['plans'].pop(goal_id, None)
        brain['active'] = None
        return
    if operation == 'defer':
        brain['active'] = None
        return
    before = brain['plans'].get(goal_id)
    if selected.get('control') == 'replan':
        brain['plans'].pop(goal_id, None)
    if not receipt:
        return
    if not receipt['accepted']:
        if before and selected.get('control') == 'continue':
            phase(before, 'blocked', receipt['reason'])
        return
    reference = receipt.get('reference')
    target = selected.get('target') or 'self'
    topic, basis = terms.get('topic'), None
    if verb == 'inquire':
        phase_name = 'evidence'
        evidence = [r['id'] for r in view.get('interactions', {}).get('evidence', [])
                    if r.get('subject') == target and r.get('topic') == topic and r.get('to') == view['actor']]
        basis = evidence[-1] if evidence else None
    elif verb in ('society_propose', 'social_propose') or (
            verb in ('society_respond', 'social_respond') and terms['decision'] in ('accept', 'counter')):
        phase_name = 'respond'
    elif verb in ('society_work', 'service_work', 'travel', 'gather'):
        phase_name = 'result'
    elif verb in ('cancel', 'society_exit'):
        if before:
            phase(before, 'blocked', 'interrupted')
        return
    else:
        return
    plan = dict(kind=verb, target=target, reference=reference, at=view['at'], topic=topic, basis=basis)
    phase(plan, phase_name)
    brain['plans'][goal_id] = plan
