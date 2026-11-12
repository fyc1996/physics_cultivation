"""Personal decisions with conditional consent and peer event handoff.

No hidden authority state is used to construct policy inputs. Commands, including
new society verbs, go straight to the versioned world authority for validation.
"""
from collections import deque
from copy import deepcopy
import hashlib
from pathlib import Path
from time import perf_counter

from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.mind_v55 import Mind
from prototype.npc_policy.policy_interaction import choose, options
from .g1_execution import integer
from .open_autonomy import SOCIAL_EVENTS
from .mind_runtime_v55 import MindRuntime as FrozenRuntime, binding as frozen_binding, current_work
from .open_checkpoint import SCHEMA as WORLD_SCHEMA, SCHEDULER

SCHEMA = 'mind-runtime/interaction-1'
REVIEW_SECONDS = 60
ROUTINE_MESSAGES = {'OpenMessage', 'SocialInquiry', 'SocialInformed', 'SocialClaimed',
                    'SocialRefused', 'SocialThanks', 'SocialApology'}
NOTICE_EVENTS = {'copy_available', 'reading_offer', 'reading_offer_closed',
                 'sale_offer', 'access_offer', 'access_closed'}


def binding():
    """Executable sources only: independent of reports, tests and output paths."""
    root = Path(__file__).resolve().parents[2]
    names = ('prototype/shared_world/interaction_runtime.py',
             'prototype/shared_world/interaction_world.py',
             'prototype/npc_policy/policy_interaction.py',
             'prototype/npc_policy/choices_interaction.py')
    sources = dict(frozen_binding()['sources'])
    sources.update({name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in names})
    return dict(schema='npc-event-driver/interaction-1', sha256=digest(sources), sources=sources)


class MindRuntime(FrozenRuntime):
    def _submit(self, view, action):
        self._sender = view['actor']
        try:
            return super()._submit(view, action)
        finally:
            self._sender = None

    def _wake_events(self, events, *, advance=False):
        # The issuer already receives the authoritative receipt and after-view.
        # Keep all distinct peer events, with one pending review per actor.
        for event in events:
            kind = event['kind']
            if kind in SOCIAL_EVENTS or kind.startswith(('Social', 'Society', 'Interaction',
                                                         'Agreement', 'Obligation', 'Service')):
                recipients = (event.get('other'), event.get('actor')) if advance else (event.get('other'),)
                if kind in ('SocietyReady', 'SocietyWorkStarted', 'SocietyWorkEnded', 'ServiceCancelled'):
                    recipients = (event.get('other'), event.get('actor'))
                for actor in dict.fromkeys(recipients):
                    if actor != getattr(self, '_sender', None) and actor in self.reviews:
                        pending = self.pending_stimuli[actor]
                        if not any(row.get('sequence') == event['sequence'] for row in pending):
                            if kind in ROUTINE_MESSAGES:
                                pending.append(deepcopy(event))
                                earliest = max(self.world.state['now'], self.last_review[actor]+REVIEW_SECONDS)
                                self.reviews[actor] = min(self.reviews[actor], earliest)
                            else:
                                self._wake(actor, deepcopy(event))
            elif advance:
                for actor in dict.fromkeys((event.get('actor'), event.get('other'))):
                    if actor is not None:
                        self._wake(actor)

    def _wake_deliveries(self):
        state = self.world.state
        channel = state['responsive']
        position = (state['now'], len(channel['notices']))
        if getattr(self, '_delivery_position', None) == position:
            return
        for actor in self.reviews:
            for delivery in channel['inboxes'][actor]:
                row = channel['notices'][delivery['notice']]
                if delivery['received_at'] is None or row['order'] <= self.notice_order[actor]:
                    continue
                self.notice_order[actor] = row['order']
                if row['payload']['kind'] in NOTICE_EVENTS:
                    self._wake(actor, dict(kind=row['payload']['kind'], at=delivery['received_at'],
                                           other=actor, notice=delivery['notice']))
        self._delivery_position = position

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

    def checkpoint(self):
        self.world.validate()
        saved = super().checkpoint()
        saved.update(schema=SCHEMA, execution_driver=binding())
        return saved

    @classmethod
    def restore(cls, saved, scorer):
        from .interaction_world import SocialWorld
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
