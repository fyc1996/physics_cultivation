"""Event driver with concurrent plans and personal goal accounting."""
from copy import deepcopy
import hashlib
from math import isfinite
from pathlib import Path
from time import perf_counter

from prototype.npc_policy.brain_v56 import SCHEMA as ARCHITECTURE
from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy import goals_v55 as goals, planning_v58 as planning
from prototype.npc_policy import plans_v56 as plans
from prototype.npc_policy.policy_v58 import choose
from .cultivation_runtime_v57 import (MindRuntime as Previous, binding as previous_binding,
                                      SocialWorld, refresh_plans, observable_outcome, SCHEMA as OLD_SCHEMA)
from .g1_execution import integer
from .interaction_runtime import REVIEW_SECONDS
from .mind_runtime_v55 import current_work

SCHEMA = 'mind-runtime/0.5.8'


def binding():
    root=Path(__file__).resolve().parents[2]
    sources=dict(previous_binding()['sources'])
    for path in ('prototype/shared_world/cultivation_runtime_v58.py',
                 'prototype/npc_policy/policy_v58.py', 'prototype/npc_policy/planning_v58.py'):
        sources[path]=hashlib.sha256((root/path).read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.5.8', sha256=digest(sources), sources=sources)


class MindRuntime(Previous):
    def __init__(self, world, scorer, *, parallel=True, neutral_control=False, **flags):
        super().__init__(world, scorer, **flags)
        self.parallel = parallel
        self.neutral_control = neutral_control
        self.parked = {actor: {} for actor in self.minds}
        self.observed_goals = {actor: {} for actor in self.minds}

    def checkpoint(self):
        saved=super().checkpoint()
        saved.update(schema=SCHEMA, execution_driver=binding(), parallel=self.parallel,
                     neutral_control=self.neutral_control, capture=self.capture_experience,
                     parked=deepcopy(self.parked), observed_goals=deepcopy(self.observed_goals))
        return saved

    def _decide(self, actor):
        start = perf_counter(); view = self.world.observe(actor); observed = perf_counter()
        if not view['self']['alive']:
            self.reviews.pop(actor, None)
            return dict(actor=actor, at=view['at'], status='inactive')
        now = view['at']; self.last_review[actor] = now; self.reviews[actor] = now + REVIEW_SECONDS
        context = self._context(view); mind = self.minds[actor]
        mind.observe(context)
        context['mind'] = mind.dump()
        brain = self.brains[actor]
        parked = self.parked[actor]
        planning.refresh(brain, parked, view, refresh_plans)
        context['brain'] = deepcopy(brain)
        context['parked_plans'] = deepcopy(parked)
        prepared = perf_counter()
        selected, trace, next_hidden = choose(context, mind, brain, self.scorer,
                                              parked=parked, parallel=self.parallel,
                                              neutral_control=self.neutral_control,
                                              new_interactions=self.new_interactions, capture=self.capture_experience)
        chosen = perf_counter()
        if selected.get('goal_id') not in {g['id'] for g in context['mind']['personal_goals']}:
            raise ValueError('v58 action goal must precede selection')
        # Policy timers are measurements, not replayable cognition/state.
        policy_times = {}
        for stage in trace:
            for key, value in stage.pop('timing_ms', {}).items():
                policy_times['policy_' + key] = value
        action = selected['action']
        self.goals[actor] = selected['goal']
        accounting = deepcopy(selected['accounting'])
        row = dict(actor=actor, at=now, source=self.scorer.source, context=context,
                   goal=selected['goal'], goal_id=selected['goal_id'], objective=selected['objective'],
                   domain=selected.get('domain', 'legacy'), action=deepcopy(action),
                   goal_accounting=accounting,
                   observed_goal_changes=self.observe_goals(actor, context['observation'], accounting),
                   work_before=current_work(view), stimuli=self.pending_stimuli[actor],
                   mind_decision=dict(schema='mind-decision/0.5.8', architecture=ARCHITECTURE,
                                      control=selected['control'], request=digest(context),
                                      selected=selected['key'], goal_id=selected['goal_id'],
                                      route=selected['route'], objective=selected['objective'], trace=trace,
                                      model=getattr(self.scorer, 'identity', None)))
        self.pending_stimuli[actor] = []
        event_start = len(self.world.state['events']); receipt = None
        world_profile_before=dict(getattr(self.world,'performance_counters',{}))
        command_ms = after_ms = 0.
        after = view
        if action['verb'] == 'wait':
            seconds = action['terms']['seconds']
            if not integer(seconds, 1, 365 * 86400):
                raise ValueError('v58 invalid review delay')
            self.reviews[actor] = now + seconds; row['status'] = 'waiting'
            work_after = row['work_before']
        else:
            submitted = perf_counter(); receipt = self._submit(view, action)
            command_ms = (perf_counter() - submitted) * 1000
            after_start = perf_counter(); after = self.world.observe(actor)
            work_after = current_work(after); after_ms = (perf_counter() - after_start) * 1000
            row.update(status='submitted', receipt=receipt)
            if receipt['accepted'] and work_after and work_after['due'] is not None and work_after['due'] > now:
                # Do not erase a wake caused by this same command's new message.
                scheduled = work_after['due']
                self.reviews[actor] = min(self.reviews[actor], scheduled) if self.pending_stimuli[actor] else scheduled
        recording = perf_counter()
        mind.record(context, dict(selected, objective=accounting['action_label']), receipt)
        brain['hidden'] = next_hidden
        planning.record(brain, parked, view, selected, receipt)
        planning.refresh(brain, parked, after, refresh_plans)
        row['mind_after'] = mind.dump()
        row['personal_plan'] = dict(
            before=planning.visible(context['brain'], context['parked_plans'], selected['goal_id'], view),
            after=planning.visible(brain, parked, selected['goal_id'], after),
            operation=selected['control'])
        personal_after = self._context(after)['observation'] if receipt else context['observation']
        if receipt and 'society' in personal_after:
            personal_after['society']['known_places'] = list(mind.state['visited_places'])
        accounting['immediate'] = planning.progress(accounting['objective'], context['observation'], personal_after)
        accounting['receipt'] = deepcopy(receipt)
        row['observed_goal_changes'].extend(self.observe_goals(actor, personal_after))
        row['observable_outcome'] = observable_outcome(view, after, selected.get('target', 'self'))
        row['mind_decision']['stages'] = [
            dict(stage=stage['stage'], field=stage.get('field'), selected=stage['choices'][stage['selected']],
                 options=len(stage['choices'])) for stage in trace if 'choices' in stage
        ]
        recorded = perf_counter(); row['work_after'] = work_after
        if work_after and work_after['due'] is not None and work_after['due'] > now:
            self.reviews[actor] = min(self.reviews[actor], work_after['due'])
        for pending_goal in (brain['plans'].keys() | parked.keys()):
            for plan in planning.branches(brain, parked, pending_goal):
                due = planning.deadline(plan, after)
                if plan['phase'] not in planning.TERMINAL and due is not None and due > now:
                    self.reviews[actor] = min(self.reviews[actor], due)
        if actor in self.pursuits:
            row['pursuit'] = self.pursuits[actor].record(view, context['decision_facts'], row, self.reviews[actor])
        row['world_events'] = deepcopy(self.world.state['events'][event_start:])
        row['profile_ms'] = dict(observe=(observed-start)*1000, context=(prepared-observed)*1000,
                                 choice=(chosen-prepared)*1000, command_submit=command_ms,
                                 after_observe=after_ms, record=(recorded-recording)*1000,
                                 finish=(perf_counter()-recorded)*1000, total=(perf_counter()-start)*1000,
                                 **policy_times)
        for key,value in getattr(self.world,'performance_counters',{}).items():
            row['profile_ms']['world_'+key]=value-world_profile_before.get(key,0.)
        if self.capture_experience:
            row['personal_after'] = personal_after
        row['model_ms'] = row['profile_ms']['choice']
        return row

    def observe_goals(self, actor, view, selected=None):
        records = self.observed_goals[actor]
        exploration = planning.explore(view)
        if selected and selected['goal'] not in records:
            records[selected['goal']] = dict(objective=selected['objective'], value=None,
                                             places=[], leads=[], at=view['at'])
        changes = []
        for goal_id, record in records.items():
            value = goals.amount(record['objective'], view)
            places, leads = set(), set()
            if record['objective'] == 'exploration.discover':
                places = exploration['places']-set(record['places'])
                leads = exploration['leads']-set(record['leads'])
            if record['value'] is not None and (value != record['value'] or places or leads):
                changes.append(dict(goal=goal_id, objective=record['objective'], previous_at=record['at'],
                                    at=view['at'], before=record['value'], after=value,
                                    new_places=sorted(places), new_leads=sorted(leads)))
            record.update(at=view['at'], value=value, places=sorted(set(record['places'])|places),
                          leads=sorted(set(record['leads'])|leads))
        return changes

    @classmethod
    def from_v57(cls, saved, scorer):
        """Resume a verified v5.7 simulation with the new controller."""
        return super().restore(saved, scorer)

    @classmethod
    def restore(cls, saved, scorer):
        modes = ('parallel', 'neutral_control', 'capture')
        if (not isinstance(saved, dict) or saved.get('schema') != SCHEMA
                or saved.get('execution_driver') != binding()
                or any(type(saved.get(key)) is not bool for key in modes)):
            raise ValueError('v58 schema, source or controller mode')
        parent = dict(saved, schema=OLD_SCHEMA, execution_driver=previous_binding())
        result = cls.from_v57(parent, scorer)
        now = result.world.state['now']
        for key in ('parked', 'observed_goals'):
            if not isinstance(saved.get(key), dict) or set(saved[key]) != set(result.minds):
                raise ValueError('invalid v58 population for '+key)
        for actor, mind in result.minds.items():
            valid = {g['id']: g['objective'] for g in mind.state['personal_goals']}
            parked, observations = saved['parked'][actor], saved['observed_goals'][actor]
            if any(not isinstance(data, dict) or not data.keys() <= valid.keys()
                   for data in (parked, observations)):
                raise ValueError('invalid v58 goal ownership')
            for goal, pending in parked.items():
                if not isinstance(pending, list):
                    raise ValueError('invalid pending plans')
                for plan in pending:
                    plans.load(dict(hidden=result.brains[actor]['hidden'], plans={goal: plan}, active=None),
                               valid.keys(), now)
            for goal, entry in observations.items():
                if (not isinstance(entry, dict) or entry.get('objective') != valid[goal]
                        or not integer(entry.get('at'), 0, now)
                        or type(entry.get('value')) not in (int, float) or not isfinite(entry['value'])
                        or any(not isinstance(entry.get(key), list) or
                               any(not isinstance(x, str) for x in entry[key]) for key in ('places', 'leads'))):
                    raise ValueError('invalid v58 goal observation')
        result.parked = deepcopy(saved['parked'])
        result.observed_goals = deepcopy(saved['observed_goals'])
        result.parallel = saved['parallel']
        result.neutral_control = saved['neutral_control']
        result.capture_experience = saved['capture']
        return result

