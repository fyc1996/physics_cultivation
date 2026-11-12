"""Intention, authority and observed outcomes in the v61 shared world."""
from copy import deepcopy
import hashlib
from pathlib import Path
from time import perf_counter

from prototype.npc_policy import goals_v60 as goals, planning_v58 as planning
from prototype.npc_policy.brain_v61 import SCHEMA as ARCHITECTURE
from prototype.npc_policy.brain_v61 import Evidence
from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.mind_v61 import Mind
from prototype.npc_policy.policy_v61 import choose, options
from . import affairs_v60 as affairs
from .cultivation_runtime_v57 import refresh_plans, observable_outcome
from .cultivation_runtime_v59 import MindRuntime as Previous, binding as previous_binding, SCHEMA as OLD_SCHEMA
from .g1_execution import integer
from .interaction_runtime import REVIEW_SECONDS
from .mind_runtime_v55 import current_work as previous_work
from .world_v61 import SocialWorld

SCHEMA = 'mind-runtime/0.6.1'
SOCIAL_PREFIXES = ('Social', 'Society', 'Interaction', 'Agreement', 'Obligation', 'Service')


def current_work(view):
    for contest in view.get('life_v60', {}).get('contests', ()):
        if contest['status'] == 'active':
            return dict(id=contest['id'], kind='contest', started=contest.get('started'), due=contest['due'])
    return previous_work(view)


def binding():
    root = Path(__file__).resolve().parents[2]
    from .cultivation_runtime_v60 import binding as base_binding
    sources = dict(base_binding()['sources'])
    paths = ('prototype/shared_world/cultivation_runtime_v61.py',
             'prototype/shared_world/affairs_v60.py',
             'prototype/shared_world/world_v61.py',
             'prototype/shared_world/interaction_world_v61.py',
             'prototype/shared_world/life_world_v60.py',
             'prototype/npc_policy/goals_v60.py', 'prototype/npc_policy/mind_v61.py',
             'prototype/npc_policy/brain_v61.py', 'prototype/npc_policy/policy_v61.py',
             'prototype/npc_policy/deliberation_v61.py', 'prototype/shared_world/local_world_v61.py')
    sources.update({path: hashlib.sha256((root/path).read_bytes()).hexdigest() for path in paths})
    return dict(schema='npc-event-driver/0.6.1', sha256=digest(sources), sources=sources)


def measure_progress(objective, before, after):
    result = dict(before=goals.amount(objective, before), after=goals.amount(objective, after))
    result['delta'] = result['after'] - result['before']
    if objective == 'exploration.discover':
        start, end = planning.explore(before), planning.explore(after)
        result.update(new_places=sorted(end['places']-start['places']),
                      lead_count=len(end['leads']-start['leads']))
    return result


class MindRuntime(Previous):
    def __init__(self, world, scorer, **flags):
        super().__init__(world, scorer, **flags)
        self.minds = {actor: Mind.load(mind.dump()) for actor, mind in self.minds.items()}
        self.affairs = {actor: {} for actor in self.minds}

    def _context(self, view):
        context = super()._context(view)
        actor = view['actor']
        known, _ = affairs.update(self.affairs[actor], affairs.snapshot(view))
        observation = context['observation']
        observation['affairs'] = known
        for key in ('interaction_v60', 'life_v60', 'local_v61'):
            observation[key] = deepcopy(view.get(key, {}))
        for projected in (observation, context['personal_view']):
            projected.get('local_v61', {}).pop('through', None)
        observation['active_work'] = current_work(view)
        return context

    def _wake_events(self, events, *, advance=False):
        super()._wake_events(events, advance=advance)
        for event in events:
            if event['kind'].startswith(SOCIAL_PREFIXES):
                recipients = affairs.audience(event)
            else:
                recipients = tuple(dict.fromkeys(event.get('audience', ())))
                if advance:
                    recipients = tuple(actor for actor in recipients if actor not in
                                       (event.get('actor'), event.get('other')))
            for actor in recipients:
                if actor in self.reviews and actor != getattr(self, '_sender', None):
                    # These actors are explicitly entitled to see the delivered event.
                    stimulus = {key: event[key] for key in ('kind', 'at', 'sequence')}
                    self._wake(actor, stimulus)

    def submit_player(self, verb, **terms):
        if self.player is None or verb == 'wait':
            raise ValueError('player action unavailable')
        view = self.world.observe(self.player)
        context = self._context(view)
        mind = Mind.load(self.minds[self.player].dump())
        mind.observe(context)
        rows, _ = options(context, mind, new_interactions=self.new_interactions)
        action = dict(verb=verb, terms=terms)
        if not any(row['action'] == action for row in rows):
            raise ValueError('action is not in personal decision space')
        return self._submit(view, action)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding(),
                    affairs=deepcopy(self.affairs))

    @classmethod
    def restore(cls, saved, scorer):
        if (not isinstance(saved, dict) or saved.get('schema') != SCHEMA
                or saved.get('execution_driver') != binding() or not isinstance(saved.get('affairs'), dict)):
            raise ValueError('invalid v61 checkpoint binding')
        base = dict(saved, schema=OLD_SCHEMA, execution_driver=previous_binding())
        result = super().restore(base, scorer)
        result.world = SocialWorld(result.world.state, result.world.native)
        result.minds = {actor: Mind.load(mind.dump()) for actor, mind in result.minds.items()}
        if set(saved['affairs']) != set(result.minds):
            raise ValueError('v61 affair population')
        for actor, ledger in saved['affairs'].items():
            if not isinstance(ledger, dict):
                raise ValueError('v61 affair ledger')
            for key, entry in ledger.items():
                if (not isinstance(entry, dict) or entry.get('id') != key
                        or not isinstance(entry.get('participants'), list) or actor not in entry['participants']
                        or not isinstance(entry.get('state'), str) or not isinstance(entry.get('basis'), dict)
                        or entry.get('deadline') is not None and not integer(entry['deadline'])):
                    raise ValueError('v61 affair entry')
        result.affairs = deepcopy(saved['affairs'])
        return result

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

    def _decide(self, actor):
        start = perf_counter(); view = self.world.observe(actor); observed = perf_counter()
        if not view['self']['alive']:
            self.reviews.pop(actor, None)
            return dict(actor=actor, at=view['at'], status='inactive')
        now = view['at']; self.last_review[actor] = now; self.reviews[actor] = now + REVIEW_SECONDS
        context = self._context(view)
        refreshed, observed_affairs = affairs.update(self.affairs[actor], affairs.snapshot(view))
        self.affairs[actor] = refreshed
        mind = self.minds[actor]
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
            raise ValueError('v61 action goal must precede selection')
        # Policy timers are measurements, not replayable cognition/state.
        policy_times = {}
        for stage in trace:
            for key, value in stage.pop('timing_ms', {}).items():
                policy_times['policy_' + key] = value
        action = selected['action']
        estimated = Evidence(view, mind, plan=brain['plans'].get(selected['goal_id'])).profile(
            next(g for g in mind.state['personal_goals'] if g['id'] == selected['goal_id']), row=selected)
        self.goals[actor] = selected['goal']
        accounting = deepcopy(selected['accounting'])
        row = dict(actor=actor, at=now, source=self.scorer.source, context=context,
                   goal=selected['goal'], goal_id=selected['goal_id'], objective=selected['objective'],
                   domain=selected.get('domain', 'legacy'), action=deepcopy(action),
                   goal_accounting=accounting,
                   affair_changes=observed_affairs,
                   observed_goal_changes=self.observe_goals(actor, context['observation'], accounting),
                   work_before=current_work(view), stimuli=self.pending_stimuli[actor],
                   mind_decision=dict(schema='mind-decision/0.6.1', architecture=ARCHITECTURE,
                                      control=selected['control'], request=digest(context),
                                      selected=selected['key'], goal_id=selected['goal_id'],
                                      route=selected['route'], objective=selected['objective'], trace=trace,
                                      model=getattr(self.scorer, 'identity', None)))
        row['mind_decision']['personal_estimate'] = dict(zip(
            ('time', 'cost', 'risk', 'progress', 'goal_fit', 'confidence', 'urgency', 'plan_link'), estimated))
        self.pending_stimuli[actor] = []
        event_start = len(self.world.state['events']); receipt = None
        world_profile_before=dict(getattr(self.world,'performance_counters',{}))
        command_ms = after_ms = 0.
        after = view
        if action['verb'] == 'wait':
            seconds = action['terms']['seconds']
            if not integer(seconds, 1, 365 * 86400):
                raise ValueError('v61 invalid review delay')
            # Coalesce an unopposed wait to the next bounded personal review.
            # Delivered messages, plan deadlines and work completion can still wake earlier.
            wait_route = next((stage for stage in trace if stage['stage'] == 'route'), None)
            single_route = bool(wait_route and wait_route['choices'] == ['wait'])
            review = max(seconds, self.idle_review_seconds) if single_route else seconds
            self.reviews[actor] = now + review
            row['status'] = 'waiting'
            row['scheduled_review_at'] = now + review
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
        if receipt is not None:
            planning.refresh(brain, parked, after, refresh_plans)
        row['mind_after'] = mind.dump()
        row['personal_plan'] = dict(
            before=planning.visible(context['brain'], context['parked_plans'], selected['goal_id'], view),
            after=planning.visible(brain, parked, selected['goal_id'], after),
            operation=selected['control'])
        personal_after = self._context(after)['observation'] if receipt else context['observation']
        if receipt and 'society' in personal_after:
            personal_after['society']['known_places'] = list(mind.state['visited_places'])
        if receipt:
            refreshed, consequences = affairs.update(self.affairs[actor], affairs.snapshot(after))
            self.affairs[actor] = refreshed
            row['affair_changes'].extend(consequences)
        accounting['immediate'] = measure_progress(accounting['objective'], context['observation'], personal_after)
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
        for item in self.affairs[actor].values():
            if not affairs.terminal(item):
                for due in (item['deadline'], item['basis'].get('resume_after')):
                    if due is not None and due > now:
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
        if action['verb'] == 'wait':
            row['scheduled_review_at'] = self.reviews[actor]
        row['model_ms'] = row['profile_ms']['choice']
        return row

