"""Versioned event-driver for the contextual recurrent NPC controller."""
from copy import deepcopy
import hashlib
from pathlib import Path
from time import perf_counter

from prototype.npc_policy.brain_v56 import SCHEMA as ARCHITECTURE
from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.mind_v55 import Mind
from prototype.npc_policy import plans_v56 as plans
from prototype.npc_policy.policy_v56 import choose, options
from .g1_execution import integer
from .interaction_runtime import MindRuntime as Previous, binding as previous_binding, REVIEW_SECONDS
from .interaction_world import SocialWorld as PreviousWorld
from .mind_runtime_v55 import current_work

SCHEMA = 'mind-runtime/0.5.6'


def binding():
    root = Path(__file__).resolve().parents[2]
    sources = dict(previous_binding()['sources'])
    for path in ('prototype/shared_world/brain_runtime_v56.py',
                 'prototype/npc_policy/brain_v56.py', 'prototype/npc_policy/brain_features_v56.py',
                 'prototype/npc_policy/policy_v56.py', 'prototype/npc_policy/plans_v56.py',
                 'prototype/npc_policy/protocol_v56.py'):
        sources[path] = hashlib.sha256((root/path).read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.5.6', sha256=digest(sources), sources=sources)


class SocialWorld(PreviousWorld):
    def observe(self, actor):
        with self._lock:
            personal = super().observe(actor)
            own = self.state['actors'][actor]
            known = dict(age_seconds=personal['at']-own['birth_at'],
                         nominal_lifespan_seconds=own['life_limit_s'])
            personal['self'].update(known)
            own['K']['self'].update(known)
            return personal


class MindRuntime(Previous):
    def __init__(self, world, scorer, **flags):
        super().__init__(world, scorer, **flags)
        self.brains = {actor: plans.create() for actor in self.minds}

    def submit_player(self, verb, **terms):
        if self.player is None or verb == 'wait':
            raise ValueError('player action unavailable')
        view = self.world.observe(self.player)
        context = self._context(view)
        mind = Mind.load(self.minds[self.player].dump())
        mind.observe(context)
        rows, _ = options(context, mind, new_interactions=self.new_interactions)
        action = dict(verb=verb, terms=terms)
        if not any(r['action'] == action for r in rows):
            raise ValueError('action is not in personal decision space')
        return self._submit(view, action)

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
        plans.refresh(brain, view)
        context['brain'] = deepcopy(brain)
        prepared = perf_counter()
        selected, trace, next_hidden = choose(context, mind, brain, self.scorer,
                                              new_interactions=self.new_interactions)
        chosen = perf_counter()
        if selected.get('goal_id') not in {g['id'] for g in context['mind']['personal_goals']}:
            raise ValueError('v56 action goal must precede selection')
        # Policy timers are measurements, not replayable cognition/state.
        policy_times = {}
        for stage in trace:
            for key, value in stage.pop('timing_ms', {}).items():
                policy_times['policy_' + key] = value
        action = selected['action']; self.goals[actor] = selected['goal']
        row = dict(actor=actor, at=now, source=self.scorer.source, context=context,
                   goal=selected['goal'], goal_id=selected['goal_id'], objective=selected['objective'],
                   domain=selected.get('domain', 'legacy'), action=deepcopy(action),
                   work_before=current_work(view), stimuli=self.pending_stimuli[actor],
                   mind_decision=dict(schema='mind-decision/0.5.6', architecture=ARCHITECTURE,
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
                raise ValueError('v56 invalid review delay')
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
        mind.record(context, selected, receipt)
        brain['hidden'] = next_hidden
        plans.record(brain, view, selected, receipt)
        plans.refresh(brain, after)
        row['mind_after'] = mind.dump()
        row['personal_plan'] = dict(before=deepcopy(context['brain']['plans'].get(selected['goal_id'])),
                                    after=deepcopy(brain['plans'].get(selected['goal_id'])),
                                    operation=selected['control'])
        row['mind_decision']['stages'] = [
            dict(stage=stage['stage'], field=stage.get('field'), selected=stage['choices'][stage['selected']],
                 options=len(stage['choices'])) for stage in trace if 'choices' in stage
        ]
        recorded = perf_counter(); row['work_after'] = work_after
        if work_after and work_after['due'] is not None and work_after['due'] > now:
            self.reviews[actor] = min(self.reviews[actor], work_after['due'])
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
        row['model_ms'] = row['profile_ms']['choice']
        return row

    def checkpoint(self):
        saved = super().checkpoint()
        saved.update(schema=SCHEMA, execution_driver=binding(), brains=deepcopy(self.brains))
        return saved

    @classmethod
    def restore(cls, saved, scorer):
        if (not isinstance(saved, dict) or saved.get('schema') != SCHEMA
                or saved.get('execution_driver') != binding() or not isinstance(saved.get('brains'), dict)):
            raise ValueError('brain runtime checkpoint protocol')
        from .interaction_runtime import SCHEMA as PREVIOUS_SCHEMA

        prior = {k: v for k, v in saved.items() if k != 'brains'}
        prior.update(schema=PREVIOUS_SCHEMA, execution_driver=previous_binding())
        runtime = super().restore(prior, scorer)
        if set(saved['brains']) != set(runtime.minds):
            raise ValueError('brain population mismatch')
        runtime.world = SocialWorld(runtime.world.state, runtime.world.native)
        runtime.brains = {actor: plans.load(saved['brains'][actor],
                          {g['id'] for g in mind.state['personal_goals']}, runtime.world.state['now'])
                          for actor, mind in runtime.minds.items()}
        return runtime
