"""Run the v6.2 policy through the shared world's existing command authority."""
from copy import deepcopy
import hashlib
from pathlib import Path
from time import perf_counter

from prototype.npc_policy import planning_v58 as planning
from prototype.npc_policy.brain_v61 import Evidence
from prototype.npc_policy.brain_v62 import SCHEMA as ARCHITECTURE
from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.mind_v62 import Mind
from prototype.npc_policy.policy_v62 import choose, options
from . import affairs_v60 as affairs
from .cultivation_runtime_v61 import (
    SCHEMA as PARENT_SCHEMA, MindRuntime as Previous, binding as parent_binding, current_work,
    measure_progress,
)
from .cultivation_runtime_v57 import observable_outcome, refresh_plans
from .g1_execution import integer
from .interaction_runtime import REVIEW_SECONDS
from .world_v61 import SocialWorld


SCHEMA = 'mind-runtime/0.6.2'


def binding():
    root = Path(__file__).resolve().parents[2]
    sources = dict(parent_binding()['sources'])
    for path in ('prototype/shared_world/cultivation_runtime_v62.py',
                 'prototype/npc_policy/brain_v62.py',
                 'prototype/npc_policy/checkpoint_v62.py',
                 'prototype/npc_policy/deliberation_v62.py',
                 'prototype/npc_policy/mind_v62.py',
                 'prototype/npc_policy/policy_v62.py'):
        sources[path] = hashlib.sha256((root / path).read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.6.2', sha256=digest(sources), sources=sources)


class MindRuntime(Previous):
    def __init__(self, world, scorer, **flags):
        super().__init__(world, scorer, **flags)
        self.minds = {actor: Mind.load(mind.dump()) for actor, mind in self.minds.items()}
        self.agendas = {actor: {} for actor in self.minds}

    def _context(self, view):
        context = super()._context(view)
        context['plan_agenda'] = deepcopy(self.agendas[view['actor']])
        return context

    def submit_player(self, verb, **terms):
        if self.player is None or verb == 'wait':
            raise ValueError('player action unavailable')
        view = self.world.observe(self.player)
        context = self._context(view)
        mind = type(self.minds[self.player]).load(self.minds[self.player].dump())
        mind.observe(context)
        rows, _ = options(context, mind, new_interactions=self.new_interactions)
        action = dict(verb=verb, terms=terms)
        if not any(row['action'] == action for row in rows):
            raise ValueError('action is not in personal decision space')
        return self._submit(view, action)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding(),
                    agendas=deepcopy(self.agendas))

    @classmethod
    def restore(cls, saved, scorer):
        if (not isinstance(saved, dict) or saved.get('schema') != SCHEMA
                or saved.get('execution_driver') != binding() or not isinstance(saved.get('agendas'), dict)):
            raise ValueError('invalid v62 checkpoint binding')
        old = dict(saved, schema=PARENT_SCHEMA, execution_driver=parent_binding())
        result = super().restore(old, scorer)
        result.minds = {actor: Mind.load(mind.dump()) for actor, mind in result.minds.items()}
        if set(saved['agendas']) != set(result.minds):
            raise ValueError('invalid v62 agenda population')
        for actor, agenda in saved['agendas'].items():
            goal_ids = {g['id'] for g in result.minds[actor].state['personal_goals']}
            if not isinstance(agenda, dict) or not set(agenda) <= goal_ids:
                raise ValueError('invalid v62 agenda goals')
            for info in agenda.values():
                if (not isinstance(info, dict) or not integer(info.get('at'))
                        or not isinstance(info.get('action'), dict)
                        or not isinstance(info.get('steps'), list) or len(info['steps']) > 3
                        or info.get('deadline') is not None and not integer(info['deadline'])):
                    raise ValueError('invalid v62 agenda entry')
        result.agendas = deepcopy(saved['agendas'])
        return result

    def _record_agenda(self, actor, now, selected, receipt):
        agenda = self.agendas[actor]
        active = {g['id'] for g in self.minds[actor].state['personal_goals']
                  if g['status'] not in ('completed', 'abandoned')}
        for goal_id in set(agenda) - active:
            del agenda[goal_id]
        goal_id = selected['goal_id']
        if goal_id in active and (receipt is not None or selected['control'] in ('abandon', 'defer')):
            chosen = next(item for item in selected['plans_compared'] if item['selected'])
            agenda[goal_id] = dict(at=now, action=deepcopy(selected['action']),
                                   steps=deepcopy(chosen['steps']), deadline=chosen.get('deadline'),
                                   reference=receipt.get('reference') if receipt else None,
                                   accepted=receipt.get('accepted') if receipt else None)

    def _decide(self, actor):
        started = perf_counter()
        view = self.world.observe(actor)
        now = view['at']
        if not view['self']['alive']:
            self.reviews.pop(actor, None)
            return dict(actor=actor, at=now, status='inactive')
        self.last_review[actor] = now
        self.reviews[actor] = now + REVIEW_SECONDS
        context = self._context(view)
        observation = context['observation']
        self.affairs[actor], observed_affairs = affairs.update(self.affairs[actor], affairs.snapshot(view))
        mind, brain, parked = self.minds[actor], self.brains[actor], self.parked[actor]
        mind.observe(context)
        planning.refresh(brain, parked, view, refresh_plans)
        context.update(mind=mind.dump(), brain=deepcopy(brain), parked_plans=deepcopy(parked))
        selected, trace, hidden = choose(
            context, mind, brain, self.scorer, parked=parked, parallel=self.parallel,
            neutral_control=self.neutral_control, new_interactions=self.new_interactions,
            capture=self.capture_experience)
        runtime_profile = {}
        for stage in trace:
            runtime_profile.update({'policy_' + k: v for k, v in stage.pop('timing_ms', {}).items()})

        action = selected['action']
        goal_id = selected['goal_id']
        goal = next(g for g in mind.state['personal_goals'] if g['id'] == goal_id)
        self.goals[actor] = selected['goal']
        accounting = deepcopy(selected['accounting'])
        profile = Evidence(view, mind, plan=brain['plans'].get(goal_id)).profile(goal, row=selected)
        row = dict(actor=actor, at=now, source=self.scorer.source, context=context,
                   goal=selected['goal'], goal_id=goal_id, objective=selected['objective'],
                   domain=selected.get('domain', 'legacy'), action=deepcopy(action),
                   goal_accounting=accounting, affair_changes=observed_affairs,
                   observed_goal_changes=self.observe_goals(actor, observation, accounting),
                   work_before=current_work(view), stimuli=self.pending_stimuli[actor],
                   mind_decision=dict(schema='mind-decision/0.6.2', architecture=ARCHITECTURE,
                                      control=selected['control'], request=digest(context),
                                      selected=selected['key'], goal_id=goal_id, route=selected['route'],
                                      objective=selected['objective'], trace=trace, model=self.scorer.identity,
                                      plans_compared=selected['plans_compared'],
                                      personal_estimate=dict(zip(('time', 'cost', 'risk', 'progress', 'goal_fit',
                                                                 'confidence', 'urgency', 'plan_link'), profile))))
        self.pending_stimuli[actor] = []
        event_start = len(self.world.state['events'])
        receipt, after = None, view
        if action['verb'] == 'wait':
            seconds = action['terms']['seconds']
            if not integer(seconds, 1, 365*86400):
                raise ValueError('v62 invalid review delay')
            routes = next(step['choices'] for step in trace if step['stage'] == 'route')
            self.reviews[actor] = now + (max(seconds, self.idle_review_seconds) if routes == ['wait'] else seconds)
            row['status'] = 'waiting'
        else:
            receipt = self._submit(view, action)
            after = self.world.observe(actor)
            row.update(status='submitted', receipt=receipt)
        work_after = current_work(after)
        if receipt and receipt['accepted'] and work_after and work_after['due'] is not None and work_after['due'] > now:
            self.reviews[actor] = (min(self.reviews[actor], work_after['due'])
                                   if self.pending_stimuli[actor] else work_after['due'])
        mind.record(context, dict(selected, objective=accounting['action_label']), receipt)
        brain['hidden'] = hidden
        planning.record(brain, parked, view, selected, receipt)
        if receipt is not None:
            planning.refresh(brain, parked, after, refresh_plans)
        self._record_agenda(actor, now, selected, receipt)
        row['mind_after'] = mind.dump()
        row['personal_plan'] = dict(
            before=planning.visible(context['brain'], context['parked_plans'], goal_id, view),
            after=planning.visible(brain, parked, goal_id, after), operation=selected['control'])
        personal_after = self._context(after)['observation'] if receipt else observation
        if receipt:
            if 'society' in personal_after:
                personal_after['society']['known_places'] = list(mind.state['visited_places'])
            self.affairs[actor], consequences = affairs.update(self.affairs[actor], affairs.snapshot(after))
            row['affair_changes'].extend(consequences)
        accounting['immediate'] = measure_progress(accounting['objective'], observation, personal_after)
        accounting['receipt'] = deepcopy(receipt)
        row['observed_goal_changes'].extend(self.observe_goals(actor, personal_after))
        row['observable_outcome'] = observable_outcome(view, after, selected.get('target', 'self'))
        row['mind_decision']['stages'] = [dict(stage=step['stage'], field=step.get('field'),
                                             selected=step['choices'][step['selected']], options=len(step['choices']))
                                          for step in trace if 'choices' in step]
        deadlines = [work_after['due']] if work_after else []
        for pending in (brain['plans'].keys() | parked.keys()):
            deadlines.extend(planning.deadline(plan, after) for plan in planning.branches(brain, parked, pending)
                             if plan['phase'] not in planning.TERMINAL)
        for item in self.affairs[actor].values():
            if not affairs.terminal(item):
                deadlines.extend((item['deadline'], item['basis'].get('resume_after')))
        self.reviews[actor] = min((self.reviews[actor], *(due for due in deadlines if due is not None and due > now)))
        if actor in self.pursuits:
            row['pursuit'] = self.pursuits[actor].record(view, context['decision_facts'], row, self.reviews[actor])
        row['work_after'] = work_after
        row['world_events'] = deepcopy(self.world.state['events'][event_start:])
        row['profile_ms'] = dict(total=(perf_counter()-started)*1000, **runtime_profile)
        row['model_ms'] = runtime_profile.get('policy_plan', 0.)
        if self.capture_experience:
            row['personal_after'] = personal_after
            row['plan_inputs'] = selected['plan_inputs']
        if action['verb'] == 'wait':
            row['scheduled_review_at'] = self.reviews[actor]
        return row
