"""Personal v55 decisions with bounded event handoff and source-bound saves.

No hidden authority state is used to construct policy inputs. Commands, including
new society verbs, go straight to the versioned world authority for validation.
"""
from collections import deque
from copy import deepcopy
import hashlib
from pathlib import Path
import random
from time import perf_counter

from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.mind_v55 import Mind
from prototype.npc_policy.policy_v55 import choose, options
from .g1_execution import integer
from .open_autonomy import OpenRuntime
from .open_checkpoint import SCHEMA as WORLD_SCHEMA, SCHEDULER
from .open_work import current_work as legacy_work

SCHEMA = 'mind-runtime/0.5.5'
DEFAULT_BOUNDARY_BUDGET = 4096


def binding():
    """Executable sources only: independent of reports, tests and output paths."""
    root = Path(__file__).resolve().parents[2]
    names = ['prototype/shared_world/' + name + '.py' for name in
             ('mind_runtime_v55', 'social_v55', 'social_v54', 'open_autonomy',
              'open_checkpoint', 'open_work', 'open_decision_memory', 'open_routes',
              'personal_projection')]
    names += ['prototype/npc_policy/' + name + '.py' for name in
              ('mind_v55', 'goals_v55', 'policy_v55', 'choices_v55')]
    sources = {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in names}
    return dict(schema='npc-event-driver/0.5.5', sha256=digest(sources), sources=sources)


def current_work(view):
    """Use only the actor's observed jobs; never inspect world._busy's stores."""
    jobs = view.get('society', {}).get('jobs', [])
    if jobs:
        job = jobs[0]
        return dict(id=job.get('id', job.get('agreement')), kind=job.get('kind', job.get('verb', 'society')),
                    started=job.get('started'), due=job.get('due'))
    return legacy_work(view)


class MindRuntime(OpenRuntime):
    def __init__(self, world, scorer, *, player=None, planning=True, situational=False,
                 continuity=True, instrument=True, retry_guard=True, routes=True,
                 new_interactions=True, boundary_budget=DEFAULT_BOUNDARY_BUDGET):
        if scorer is None:
            raise ValueError('v55 requires an explicit scorer (Teacher is test-only)')
        if not integer(boundary_budget, 1, 100000):
            raise ValueError('v55 boundary budget')
        super().__init__(world, scorer, player=player, planning=planning, situational=situational,
                         continuity=True, instrument=instrument, retry_guard=retry_guard, routes=True)
        rng = random.Random(world.state['seed'] + 550005)
        self.minds = {a: Mind.create(a, rng.randrange(2**31)) for a in sorted(world.state['actors'])}
        self.scorer = scorer
        self.new_interactions = new_interactions
        self.boundary_budget = boundary_budget
        self.last_run = None

    def _context(self, view):
        context = super()._context(view)
        # The world owns the unabridged event log. Legacy decision features use
        # recent events; do not duplicate the entire log into every row.
        personal = {k: v for k, v in view.items() if k != 'events'}
        context['personal_view'] = deepcopy(personal)
        context['personal_view']['events'] = deepcopy(view.get('events', [])[-12:])
        context['personal_view']['version'] = self.minds[view['actor']].state['revision']
        context['mind'] = self.minds[view['actor']].dump()
        # v55 typed choices accept observation alone. Include the legacy work
        # and stock sections from that same projection, never an authority read.
        for name in ('preparation', 'supply', 'information', 'attempt',
                     'backlash_present', 'rooms', 'offers'):
            context['observation'][name] = deepcopy(view[name])
        context['observation']['interactions'] = deepcopy(view.get('interactions', {}))
        # Preserve the entire personal projection, including future society fields.
        context['observation']['society'] = deepcopy(view.get('society', {}))
        context['personal_view']['society'] = deepcopy(view.get('society', {}))
        context['observation']['active_work'] = current_work(view)
        if view.get('society', {}).get('jobs'):
            context['observation']['ongoing'].append('society')
        return context

    def _wake_events(self, events, *, advance=False):
        super()._wake_events(events, advance=advance)
        for event in events:
            if event['kind'].startswith(('Social', 'Society', 'Interaction', 'Agreement',
                                         'Obligation', 'Service')):
                for actor in dict.fromkeys((event.get('actor'), event.get('other'))):
                    if actor:
                        self._wake(actor, deepcopy(event))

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
        now = view['at']; self.last_review[actor] = now; self.reviews[actor] = now + 60
        context = self._context(view); mind = self.minds[actor]
        mind.observe(context); context['mind'] = mind.dump(); prepared = perf_counter()
        if hasattr(self.scorer, 'begin_decision'):
            self.scorer.begin_decision(actor, mind.state['random_cursor'])
        selected, trace = choose(context, mind, self.scorer, collect=getattr(self, 'collect', None),
                                 new_interactions=self.new_interactions)
        chosen = perf_counter()
        if selected.get('goal_id') not in {g['id'] for g in context['mind']['personal_goals']}:
            raise ValueError('v55 action goal must precede selection')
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
                   mind_decision=dict(schema='mind-decision/0.5.5', request=digest(context),
                                      selected=selected['key'], goal_id=selected['goal_id'],
                                      route=selected['route'], objective=selected['objective'], trace=trace,
                                      model=getattr(self.scorer, 'identity', None)))
        self.pending_stimuli[actor] = []
        event_start = len(self.world.state['events']); receipt = None
        world_profile_before=dict(getattr(self.world,'performance_counters',{}))
        command_ms = after_ms = 0.
        if action['verb'] == 'wait':
            seconds = action['terms']['seconds']
            if not integer(seconds, 1, 365 * 86400):
                raise ValueError('v55 invalid review delay')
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
        recording = perf_counter(); mind.record(context, selected, receipt); row['mind_after'] = mind.dump()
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

    def iter_run(self, turns, seconds):
        if not integer(turns, 1, 1000) or not integer(seconds, 1, 365 * 86400):
            raise ValueError('bounded v55 run')
        end = self.world.state['now'] + seconds; decisions = advances = 0
        try:
            while decisions < turns and self.world.state['now'] < end:
                self._wake_deliveries()
                actor = min(self.reviews, key=lambda a: (self.reviews[a], a), default=None)
                now = self.world.state['now']
                if actor is not None and self.reviews[actor] <= now:
                    decisions += 1
                    yield self._decide(actor)
                    # Recompute ALL deadlines after EVERY submitted/waiting decision.
                    continue
                if advances >= self.boundary_budget:
                    break
                times = [end]
                if actor is not None: times.append(self.reviews[actor])
                delivery = self.world.next_delivery()
                if delivery is not None and delivery > now: times.append(delivery)
                times.extend(at for at in self.world._extra_boundaries() if now < at <= end)
                target = min(times)
                if target <= now: raise RuntimeError('v55 scheduler made no progress')
                event_start = len(self.world.state['events'])
                self.world.advance(target-now); advances += 1
                if self.world.state['now'] != target: raise RuntimeError('v55 authority clock mismatch')
                self._wake_events(self.world.state['events'][event_start:], advance=True)
        finally:
            self.last_run = dict(decisions=decisions, advances=advances, end=end,
                                 reached=self.world.state['now'],
                                 boundary_budget_exhausted=advances >= self.boundary_budget and
                                 decisions < turns and self.world.state['now'] < end)

    def checkpoint(self):
        identity, source = getattr(self.scorer, 'identity', None), getattr(self.scorer, 'source', None)
        if not all(isinstance(v, str) and v for v in (identity, source)):
            raise ValueError('v55 saves require explicit model identity and source')
        # Avoid dump()->JSON copying/sorting the full history before replacing it.
        saved = dict(schema=WORLD_SCHEMA, world=deepcopy(self.world.state), player=self.player,
                     situational=self.situational, continuity=self.continuity,
                     retry_guard=self.retry_guard, routes=self.routes,
                     scheduler={k: deepcopy(getattr(self, k)) for k in SCHEDULER},
                     memory={a: dict(recent=deepcopy(list(m._recent)), blocked=deepcopy(m._busy))
                             for a, m in self.memory.items()},
                     pursuits={a: dict(previous=deepcopy(p.previous), event_cursor=p._event_cursor,
                                       notice_cursor=p._notice_cursor, stock=deepcopy(p._stock))
                               for a, p in self.pursuits.items()})
        return dict(schema=SCHEMA, runtime=saved, model=identity, source=source, execution_driver=binding(),
                    minds={a: m.dump() for a, m in self.minds.items()}, new_interactions=self.new_interactions,
                    boundary_budget=self.boundary_budget)

    @classmethod
    def restore(cls, saved, scorer):
        from .social_v55 import SocialWorld
        if (not isinstance(saved, dict) or saved.get('schema') != SCHEMA
                or not isinstance(saved.get('model'), str) or not saved['model']
                or saved.get('model') != getattr(scorer, 'identity', None)
                or not isinstance(saved.get('source'), str) or not saved['source']
                or saved.get('source') != getattr(scorer, 'source', None)
                or saved.get('execution_driver') != binding()):
            raise ValueError('mind55 schema/model/source identity')
        try:
            data = deepcopy(saved['runtime'])
            if data.get('schema') != WORLD_SCHEMA: raise ValueError('mind55 world schema')
            for flag in ('situational', 'continuity', 'retry_guard', 'routes'):
                if type(data[flag]) is not bool: raise ValueError('mind55 runtime flags')
            if not data['continuity'] or not data['routes'] or type(saved['new_interactions']) is not bool:
                raise ValueError('mind55 runtime flags')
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
                raise ValueError('mind55 scheduler')
            for key in SCHEDULER: setattr(result, key, scheduler[key])
            for actor, memory in result.memory.items():
                record = data['memory'][actor]
                if not isinstance(record['recent'], list) or len(record['recent']) > 12 or not isinstance(record['blocked'], dict):
                    raise ValueError('mind55 memory')
                memory._recent = deque(record['recent'], maxlen=12); memory._busy = record['blocked']
            for actor, plan in result.pursuits.items():
                record = data['pursuits'][actor]; plan.previous = record['previous']
                plan._event_cursor = record['event_cursor']; plan._notice_cursor = record['notice_cursor']; plan._stock = record['stock']
            if set(saved['minds']) != set(result.minds): raise ValueError('mind55 population')
            result.minds = {a: Mind.load(s) for a, s in saved['minds'].items()}
            if any(a != m.state['actor'] for a, m in result.minds.items()): raise ValueError('mind55 ownership')
            return result
        except (KeyError, TypeError, AttributeError, IndexError) as error:
            raise ValueError('mind55 checkpoint fields: ' + str(error)) from error
