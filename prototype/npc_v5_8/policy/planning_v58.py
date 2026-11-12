"""Personal goal accounting and the lifecycle of concurrent plan branches."""
from copy import deepcopy

from . import goals_v55 as goals, plans_v56 as plans
from .mind_v5 import digest
from prototype.shared_world.g1_execution import ROOM_PHASES
from prototype.shared_world.interaction_runtime import REVIEW_SECONDS

INQUIRY_REVIEW_SECONDS = 3600
REMINDER_REVIEW_SECONDS = 3600
WAITING = frozenset(('evidence', 'respond', 'result'))
TERMINAL = frozenset(('blocked', 'done'))
COMMUNICATION = frozenset(('inform', 'inquire', 'refuse', 'claim', 'apology', 'thanks',
                           'end_contact', 'remind', 'social_propose', 'social_respond',
                           'withdraw_proposal', 'society_propose', 'society_respond',
                           'society_withdraw', 'wait'))


def focus(trace, selected):
    step = trace[0]
    goal = next(g for g in step['options'] if g['id'] == step['selected_goal'])
    if selected['goal_id'] != goal['id']:
        raise ValueError('action detached from chosen personal goal')
    action = selected['action']
    terms = action['terms']
    dependency = next((key for key in ('inquiry', 'proposal', 'agreement', 'obligation', 'topic',
                                       'recipe', 'lot', 'source', 'scroll', 'place', 'organization')
                       if key in terms), None)
    condition = dict(verb=action['verb'], target=selected.get('target') or 'self',
                     dependency=dependency, terms=deepcopy(terms))
    if 'topic' in terms:
        condition['topic'] = terms['topic']
    return dict(goal=goal['id'], objective=goal['objective'], action_label=selected['objective'],
                predicate=deepcopy(goal.get('desired_state')), condition=condition)


def explore(view):
    society = view.get('society', {})
    places = set(society.get('known_places', []))
    if society.get('location'):
        places.add(society['location'])
    leads = {digest((e.get('subject'), e.get('topic'), e.get('value')))
             for e in view.get('interactions', {}).get('evidence', [])
             if e.get('to') == view['actor'] and e.get('subject') != view['actor']}
    return dict(places=places, leads=leads)


def progress(objective, before, after):
    result = dict(before=goals.amount(objective, before), after=goals.amount(objective, after))
    result['delta'] = result['after'] - result['before']
    if objective == 'exploration.discover':
        start, end = explore(before), explore(after)
        result.update(new_places=sorted(end['places']-start['places']),
                      lead_count=len(end['leads']-start['leads']))
    return result


def deadline(plan, view):
    if plan['phase'] == 'evidence':
        return plan['at'] + INQUIRY_REVIEW_SECONDS
    reference = plan['reference']
    for section in ('interactions', 'society'):
        data = view.get(section, {})
        for category, limit in (('proposals', 'expires'), ('agreements', 'due'),
                                ('obligations', 'due'), ('jobs', 'due')):
            for entry in data.get(category, []):
                if entry.get('id') == reference and entry.get(limit) is not None:
                    return entry[limit]
    for entry in view.get('cultivation', {}).get('jobs', []):
        if entry['id'] == reference:
            return entry['due']
    return None


def is_occupied(view):
    attempt = view.get('attempt') or {}
    return bool(view.get('active_work') or attempt.get('phase') in ROOM_PHASES or
                view.get('cultivation', {}).get('jobs') or view.get('society', {}).get('jobs') or
                view.get('preparation', {}).get('recovery_active') or
                any(view.get(k, {}).get('ongoing') for k in ('supply', 'preparation', 'practice',
                                                           'continuation', 'information')))


def compatible(row, pending, busy):
    action = row['action']
    verb, terms = action['verb'], action['terms']
    if busy and verb not in COMMUNICATION:
        return False
    if verb == 'inquire':
        return not any(p['phase'] == 'evidence' and p['target'] == terms['to']
                       and p['topic'] == terms['topic'] for p in pending)
    return True


def reply(action):
    return action['verb'] in ('social_respond', 'society_respond', 'refuse') or (
        action['verb'] == 'inform' and 'inquiry' in action['terms'])


def closes_plan(row, pending):
    action = row['action']
    verb = action['verb']
    if verb in ('society_withdraw', 'withdraw_proposal', 'society_exit', 'cancel_service'):
        return any(matches(plan, row) for plan in pending)
    if verb == 'end_contact':
        return any(plan['target'] == action['terms']['to'] for plan in pending)
    return False


def open_requests(view):
    return {(p['to'], p['kind'], p['terms'].get('recipe'))
            for section in ('society', 'interactions')
            for p in view.get(section, {}).get('proposals', [])
            if p['author'] == view['actor'] and p['status'] == 'open' and p['expires'] > view['at']}


def counter_cooldown(view):
    """Review a new counter independently, allowing time between repeat counters."""
    now = view['at']
    result = set()
    for section in ('interactions', 'society'):
        proposals = {p['id']: p for p in view.get(section, {}).get('proposals', [])}
        for proposal in proposals.values():
            if proposal['to'] != view['actor'] or proposal['status'] != 'open':
                continue
            parent = proposals.get(proposal.get('parent'))
            if parent and parent['author'] == view['actor'] and now < parent['created'] + REVIEW_SECONDS:
                result.add(proposal['id'])
    return result


def reconsider(row, mind, now, cooling):
    action = row['action']
    terms = action['terms']
    if terms.get('decision') == 'counter' and terms.get('proposal') in cooling:
        return False
    if action['verb'] == 'remind':
        last = mind.state['retry_index'].get(mind.semantic(action))
        if last and now < last['at'] + REMINDER_REVIEW_SECONDS:
            return False
    return not mind.repeated(action, now)


def branches(brain, parked, goal_id):
    primary = brain['plans'].get(goal_id)
    return ([primary] if primary else []) + list(parked.get(goal_id, ()))


def matches(plan, row):
    action = row['action']
    terms = action['terms']
    if action['verb'] == 'wait':
        return False
    if plan['reference'] and plan['reference'] in (
            terms.get('proposal'), terms.get('agreement'), terms.get('obligation'), terms.get('inquiry')):
        return True
    return (plan['phase'] == 'act' and row.get('target') == plan['target']
            and action['verb'] not in COMMUNICATION)


def _refresh(plan, view, refresh_inherited):
    # Keep the real reference when a counteroffer or a consent advances it.
    refresh_inherited(dict(plans={'current': plan}), view)
    if plan['phase'] == 'evidence' and view['at'] >= deadline(plan, view):
        plans.phase(plan, 'blocked', 'review_due_without_new_evidence')


def refresh(brain, parked, view, refresh_inherited):
    closed = {peer for pair in view.get('interactions', {}).get('ended_contacts', [])
              if view['actor'] in pair for peer in pair if peer != view['actor']}

    def update(plan):
        _refresh(plan, view, refresh_inherited)
        if plan['phase'] in ('evidence', 'respond', 'act') and plan['target'] in closed:
            plans.phase(plan, 'blocked', 'contact_ended')

    for plan in brain['plans'].values():
        update(plan)
    for goal_id in list(parked):
        candidates = parked[goal_id]
        for plan in candidates:
            update(plan)
        primary = brain['plans'].get(goal_id)
        live = {p['reference']: p for p in candidates if p['phase'] not in TERMINAL
                and (primary is None or p['reference'] != primary['reference'])}
        live = list(live.values())
        if live and (primary is None or primary['phase'] in TERMINAL):
            brain['plans'][goal_id] = live.pop(0)
        if live:
            parked[goal_id] = live
        else:
            del parked[goal_id]


def record(brain, parked, view, selected, receipt):
    goal_id = selected['goal_id']
    primary = brain['plans'].get(goal_id)
    pending = parked.get(goal_id, [])
    linked = next((p for p in branches(brain, parked, goal_id)
                   if p['phase'] not in TERMINAL and matches(p, selected)), None)
    verb = selected['action']['verb']
    if verb == 'wait':
        brain['active'] = None if selected.get('operation') else goal_id
        return
    if selected['control'] == 'interrupt':
        job = next(iter(view.get('society', {}).get('jobs', [])), view.get('active_work') or {})
        refs = {job.get('id'), job.get('agreement')} - {None}
        linked = linked or next((p for p in branches(brain, parked, goal_id)
                                 if p['phase'] == 'result' and p['reference'] in refs), None)
    local = dict(plans={goal_id: linked} if linked else {}, active=brain['active'])
    plans.record(local, view, dict(selected, control='continue'), receipt)
    brain['active'] = local['active']
    result = local['plans'].get(goal_id)
    reference = (receipt or {}).get('reference')
    if receipt and receipt['accepted'] and verb.startswith('cultivation_') and str(reference).startswith('cultivation-work.'):
        result = dict(kind=verb, target=selected.get('target') or 'self', reference=reference,
                      at=view['at'], topic=None, basis=None)
        plans.phase(result, 'result')
    if not result:
        return
    if (linked is primary and linked is not None) or primary is None or primary['phase'] in TERMINAL:
        brain['plans'][goal_id] = result
    elif linked in pending:
        pending[pending.index(linked)] = result
    elif all(p['reference'] != result['reference'] for p in [primary, *pending]):
        parked[goal_id] = [*pending, result]


def visible(brain, parked, goal_id, view):
    result = []
    for plan in branches(brain, parked, goal_id):
        retry = dict(phase=plan['phase'])
        if plan['phase'] == 'evidence':
            retry = dict(topic=plan['topic'], source=plan['target'], after_evidence=plan['basis'])
        result.append(dict(deepcopy(plan), deadline=deadline(plan, view), review_on=retry))
    return result
