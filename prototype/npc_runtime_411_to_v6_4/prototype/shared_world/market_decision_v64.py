"""Decision lifecycle for the expansion driver with source-bound parents."""
from copy import deepcopy
from time import perf_counter

from prototype.npc_policy import planning_v58 as planning
from prototype.npc_policy.brain_v61 import Evidence
from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.policy_v64_regional_market import choose

from . import affairs_v60 as affairs
from .cultivation_runtime_v57 import observable_outcome, refresh_plans
from .cultivation_runtime_v64 import ARCHITECTURE, REVIEW_SECONDS, current_work, integer, measure_progress


def decide(runtime, actor):
    started = perf_counter()
    view = runtime.world.observe(actor)
    now = view['at']
    if not view['self']['alive']:
        runtime.reviews.pop(actor, None)
        return dict(actor=actor, at=now, status='inactive')
    runtime.last_review[actor] = now
    runtime.reviews[actor] = now + REVIEW_SECONDS
    context = runtime._context(view)
    observation = context['observation']
    runtime.affairs[actor], observed_affairs = affairs.update(runtime.affairs[actor], affairs.snapshot(view))
    mind, brain, parked = runtime.minds[actor], runtime.brains[actor], runtime.parked[actor]
    mind.observe(context)
    planning.refresh(brain, parked, view, refresh_plans)
    context.update(mind=mind.dump(), brain=deepcopy(brain), parked_plans=deepcopy(parked))
    selected, trace, hidden = choose(
        context, mind, brain, runtime.scorer, parked=parked, parallel=runtime.parallel,
        neutral_control=runtime.neutral_control, new_interactions=runtime.new_interactions,
        capture=runtime.capture_experience)
    runtime_profile = {}
    for stage in trace:
        runtime_profile.update({'policy_' + k: v for k, v in stage.pop('timing_ms', {}).items()})

    action = selected['action']
    goal_id = selected['goal_id']
    goal = next(g for g in mind.state['personal_goals'] if g['id'] == goal_id)
    runtime.goals[actor] = selected['goal']
    accounting = deepcopy(selected['accounting'])
    profile = Evidence(view, mind, plan=brain['plans'].get(goal_id)).profile(goal, row=selected)
    row = dict(actor=actor, at=now, source=runtime.scorer.source, context=context,
               goal=selected['goal'], goal_id=goal_id, objective=selected['objective'],
               domain=selected.get('domain', 'legacy'), action=deepcopy(action),
               goal_accounting=accounting, affair_changes=observed_affairs,
               observed_goal_changes=runtime.observe_goals(actor, observation, accounting),
               work_before=current_work(view), stimuli=runtime.pending_stimuli[actor],
               mind_decision=dict(schema='mind-decision/0.6.4', architecture=ARCHITECTURE,
                                  control=selected['control'], request=digest(context),
                                  selected=selected['key'], goal_id=goal_id, route=selected['route'],
                                  objective=selected['objective'], trace=trace, model=runtime.scorer.identity,
                                  plans_compared=selected['plans_compared'],
                                  personal_estimate=dict(zip(('time', 'cost', 'risk', 'progress', 'goal_fit',
                                                             'confidence', 'urgency', 'plan_link'), profile))))
    runtime.pending_stimuli[actor] = []
    event_start = len(runtime.world.state['events'])
    receipt, after = None, view
    if action['verb'] == 'wait':
        seconds = action['terms']['seconds']
        if not integer(seconds, 1, 365*86400):
            raise ValueError('v64 invalid review delay')
        routes = next(step['choices'] for step in trace if step['stage'] == 'route')
        runtime.reviews[actor] = now + (max(seconds, runtime.idle_review_seconds) if routes == ['wait'] else seconds)
        row['status'] = 'waiting'
    else:
        receipt = runtime._submit(view, action)
        after = runtime.world.observe(actor)
        row.update(status='submitted', receipt=receipt)
    work_after = current_work(after)
    if receipt and receipt['accepted'] and work_after and work_after['due'] is not None and work_after['due'] > now:
        runtime.reviews[actor] = (min(runtime.reviews[actor], work_after['due'])
                               if runtime.pending_stimuli[actor] else work_after['due'])
    mind.record(context, dict(selected, objective=accounting['action_label']), receipt)
    brain['hidden'] = hidden
    planning.record(brain, parked, view, selected, receipt)
    if receipt is not None:
        planning.refresh(brain, parked, after, refresh_plans)
    runtime._record_agenda(actor, now, selected, receipt)
    row['mind_after'] = mind.dump()
    row['personal_plan'] = dict(
        before=planning.visible(context['brain'], context['parked_plans'], goal_id, view),
        after=planning.visible(brain, parked, goal_id, after), operation=selected['control'])
    personal_after = runtime._context(after)['observation'] if receipt else observation
    if receipt:
        if 'society' in personal_after:
            personal_after['society']['known_places'] = list(mind.state['visited_places'])
        runtime.affairs[actor], consequences = affairs.update(runtime.affairs[actor], affairs.snapshot(after))
        row['affair_changes'].extend(consequences)
    accounting['immediate'] = measure_progress(accounting['objective'], observation, personal_after)
    accounting['receipt'] = deepcopy(receipt)
    row['observed_goal_changes'].extend(runtime.observe_goals(actor, personal_after))
    row['observable_outcome'] = observable_outcome(view, after, selected.get('target', 'self'))
    row['mind_decision']['stages'] = [dict(stage=step['stage'], field=step.get('field'),
                                         selected=step['choices'][step['selected']], options=len(step['choices']))
                                      for step in trace if 'choices' in step]
    deadlines = [work_after['due']] if work_after else []
    for slot in after.get('facility_reservations', ()):
        if slot['status'] == 'reserved':
            deadlines.extend((slot['start']-600, slot['start']-300, slot['start']))
    deadlines.extend(row['due'] for row in after['organization_aid_v64']['requests']
                     if row['status'] in ('requested', 'offered'))
    deadlines.extend(row['due'] for row in after['organization_membership_v64']['invitations']
                     if row['status'] == 'open')
    deadlines.extend(row['until'] for row in after['organization_shelter_v64']['requests']
                     if row['status'] in ('requested', 'assigned', 'active'))
    for pending in (brain['plans'].keys() | parked.keys()):
        deadlines.extend(planning.deadline(plan, after) for plan in planning.branches(brain, parked, pending)
                         if plan['phase'] not in planning.TERMINAL)
    for item in runtime.affairs[actor].values():
        if not affairs.terminal(item):
            deadlines.extend((item['deadline'], item['basis'].get('resume_after')))
    runtime.reviews[actor] = min((runtime.reviews[actor], *(due for due in deadlines if due is not None and due > now)))
    if actor in runtime.pursuits:
        row['pursuit'] = runtime.pursuits[actor].record(view, context['decision_facts'], row, runtime.reviews[actor])
    row['work_after'] = work_after
    row['world_events'] = deepcopy(runtime.world.state['events'][event_start:])
    row['profile_ms'] = dict(total=(perf_counter()-started)*1000, **runtime_profile)
    row['model_ms'] = runtime_profile.get('policy_plan', 0.)
    if runtime.capture_experience:
        row['personal_after'] = personal_after
        row['plan_inputs'] = selected['plan_inputs']
    if action['verb'] == 'wait':
        row['scheduled_review_at'] = runtime.reviews[actor]
    return row
