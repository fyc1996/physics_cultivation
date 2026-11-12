"""Event driver with the open cultivation world and optional experience capture."""
from collections import Counter, deque
from copy import deepcopy
import hashlib
from pathlib import Path
from time import perf_counter

from prototype.npc_policy.brain_v56 import SCHEMA as ARCHITECTURE
from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.mind_v55 import Mind
from prototype.npc_policy import plans_v56 as plans
from prototype.npc_policy.policy_v57 import choose, options
from .brain_runtime_v56 import MindRuntime as Previous, binding as previous_binding
from .cultivation_world_v57 import SocialWorld
from .g1_execution import integer
from .interaction_runtime import REVIEW_SECONDS
from .mind_runtime_v55 import current_work
from .open_checkpoint import SCHEMA as WORLD_SCHEMA, SCHEDULER

SCHEMA = 'mind-runtime/0.5.7'


def binding():
    root=Path(__file__).resolve().parents[2]
    sources=dict(previous_binding()['sources'])
    for path in ('prototype/shared_world/cultivation_runtime_v57.py',
                 'prototype/shared_world/cultivation_world_v57.py',
                 'prototype/npc_policy/policy_v57.py', 'prototype/npc_policy/brain_v57.py'):
        sources[path]=hashlib.sha256((root/path).read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.5.7', sha256=digest(sources), sources=sources)


def refresh_plans(brain, view):
    plans.refresh(brain, view)
    pending = {p['reference']: p for p in brain['plans'].values()
               if p['phase'] == 'result' and p['kind'].startswith('cultivation_')}
    if pending:
        for event in view['events']:
            if event['kind'] == 'CultivationJobEnded' and event['work'] in pending:
                outcome = event['outcome']
                plans.phase(pending[event['work']], 'done' if outcome == 'completed' else 'blocked',
                            None if outcome == 'completed' else outcome)


def observable_outcome(before, after, target):
    def inventory(view):
        result = Counter()
        for row in view['inventory']:
            result[row['item']] += row['quantity']
        return result

    start, end = inventory(before), inventory(after)
    evidence = before.get('interactions', {}).get('evidence', [])
    return dict(
        已收证据=[deepcopy(row) for row in evidence if row.get('to') == before['actor']
                     and (target == 'self' or target == row.get('subject'))][-4:],
        本人现金变化=after['self']['money']-before['self']['money'],
        本人物资变化={key: end[key]-start[key] for key in sorted(end.keys() | start.keys())
                         if end[key] != start[key]},
        可见地点=after.get('society', {}).get('location'),
        可见义务=[o['id'] for o in after.get('interactions', {}).get('obligations', [])
                     if o['status'] not in ('settled', 'released', 'cancelled', 'failed')][-8:],
    )


class MindRuntime(Previous):
    def __init__(self, world, scorer, *, capture_experience=False, **flags):
        super().__init__(world, scorer, **flags)
        self.capture_experience = capture_experience

    def _context(self, view):
        context = super()._context(view)
        if 'cultivation' in view:
            for key in ('observation', 'personal_view'):
                context[key]['cultivation'] = deepcopy(view['cultivation'])
        return context

    def checkpoint(self):
        saved=super().checkpoint()
        saved.update(schema=SCHEMA, execution_driver=binding())
        return saved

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
        refresh_plans(brain, view)
        context['brain'] = deepcopy(brain)
        prepared = perf_counter()
        selected, trace, next_hidden = choose(context, mind, brain, self.scorer,
                                              new_interactions=self.new_interactions, capture=self.capture_experience)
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
                   mind_decision=dict(schema='mind-decision/0.5.7', architecture=ARCHITECTURE,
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
        if (receipt and receipt['accepted'] and action['verb'].startswith('cultivation_')
                and str(receipt['reference']).startswith('cultivation-work.')):
            plan = dict(kind=action['verb'], target=selected.get('target', 'self'),
                        reference=receipt['reference'], at=now, topic=None, basis=None)
            plans.phase(plan, 'result')
            brain['plans'][selected['goal_id']] = plan
        refresh_plans(brain, after)
        row['mind_after'] = mind.dump()
        row['personal_plan'] = dict(before=deepcopy(context['brain']['plans'].get(selected['goal_id'])),
                                    after=deepcopy(brain['plans'].get(selected['goal_id'])),
                                    operation=selected['control'])
        row['observable_outcome'] = observable_outcome(view, after, selected.get('target', 'self'))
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
        if self.capture_experience:
            row['personal_after'] = self._context(after)['observation']
        row['model_ms'] = row['profile_ms']['choice']
        return row

    @classmethod
    def restore(cls, saved, scorer):
        if (not isinstance(saved, dict) or saved.get('schema') != SCHEMA
                or not isinstance(saved.get('model'), str) or not saved['model']
                or saved.get('model') != getattr(scorer, 'identity', None)
                or not isinstance(saved.get('source'), str) or not saved['source']
                or saved.get('source') != getattr(scorer, 'source', None)
                or saved.get('execution_driver') != binding()):
            raise ValueError('v57 schema/model/source identity')
        try:
            data = deepcopy(saved['runtime'])
            if data.get('schema') != WORLD_SCHEMA: raise ValueError('v57 world schema')
            for flag in ('situational', 'continuity', 'retry_guard', 'routes'):
                if type(data[flag]) is not bool: raise ValueError('v57 runtime flags')
            if not data['continuity'] or not data['routes'] or type(saved['new_interactions']) is not bool:
                raise ValueError('v57 runtime flags')
            authority = SocialWorld(data['world'])
            result = cls(authority, scorer, player=data['player'], planning=bool(data['pursuits']),
                         situational=data['situational'], retry_guard=data['retry_guard'],
                         new_interactions=saved['new_interactions'], boundary_budget=saved['boundary_budget'])
            scheduler = data['scheduler']; now = authority.state['now']
            if (set(scheduler) != set(SCHEDULER) or not set(scheduler['reviews']) <= set(result.reviews)
                    or any(authority.state['actors'][a]['alive'] for a in set(result.reviews)-set(scheduler['reviews']))
                    or any(set(scheduler[k]) != set(getattr(result, k)) for k in
                           ('goals', 'last_review', 'notice_order', 'pending_stimuli', 'preferences'))
                    or set(data['memory']) != set(result.memory) or set(data['pursuits']) != set(result.pursuits)
                    or not integer(scheduler['counter'], result.counter)
                    or any(not integer(at) for at in scheduler['reviews'].values())
                    or any(type(at) is not int or at > now for at in scheduler['last_review'].values())
                    or any(not integer(order) for order in scheduler['notice_order'].values())
                    or any(not isinstance(rows, list) for rows in scheduler['pending_stimuli'].values())):
                raise ValueError('v57 scheduler')
            for key in SCHEDULER: setattr(result, key, scheduler[key])
            for actor, memory in result.memory.items():
                record = data['memory'][actor]
                if not isinstance(record['recent'], list) or len(record['recent']) > 12 or not isinstance(record['blocked'], dict):
                    raise ValueError('v57 memory')
                memory._recent = deque(record['recent'], maxlen=12); memory._busy = record['blocked']
            for actor, plan in result.pursuits.items():
                record = data['pursuits'][actor]; plan.previous = record['previous']
                plan._event_cursor = record['event_cursor']; plan._notice_cursor = record['notice_cursor']; plan._stock = record['stock']
            if set(saved['minds']) != set(result.minds): raise ValueError('v57 population')
            result.minds = {a: Mind.load(s) for a, s in saved['minds'].items()}
            if any(a != m.state['actor'] for a, m in result.minds.items()): raise ValueError('v57 ownership')
            if not isinstance(saved.get('brains'), dict) or set(saved['brains']) != set(result.minds):
                raise ValueError('brain population mismatch')
            result.brains = {actor: plans.load(saved['brains'][actor],
                         {g['id'] for g in mind.state['personal_goals']}, now)
                         for actor, mind in result.minds.items()}
            return result
        except (KeyError, TypeError, AttributeError, IndexError) as error:
            raise ValueError('v57 checkpoint fields: ' + str(error)) from error
