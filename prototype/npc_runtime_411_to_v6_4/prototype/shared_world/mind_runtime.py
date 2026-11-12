"""Local neural mind controller over the existing world authority and scheduler."""

from copy import deepcopy
from time import perf_counter
import random

from prototype.npc_policy.mind_v5 import Mind, digest
from prototype.npc_policy.policy_v5 import choose, teacher
from .open_autonomy import OpenRuntime
from .open_checkpoint import snapshot, restore
from .open_work import current_work


class Teacher:
    source = 'ENGINEERING_MIND_TEACHER_V5'

    def score(self, values):
        return teacher(values)


class MindRuntime(OpenRuntime):
    def __init__(self, world, scorer, *, player=None, planning=True, situational=False, continuity=True,
                 instrument=True, retry_guard=True, routes=True):
        super().__init__(world, scorer, player=player, planning=planning, situational=situational,
                         continuity=True, instrument=instrument, retry_guard=retry_guard, routes=True)
        rng = random.Random(world.state['seed'] + 500005)
        self.minds = {actor: Mind.create(actor, rng.randrange(2**31)) for actor in sorted(world.state['actors'])}
        self.scorer = scorer if scorer is not None else Teacher()

    def _context(self, view):
        context = super()._context(view)
        context['personal_view'] = deepcopy(view)
        context['personal_view']['version'] = self.minds[view['actor']].state['revision']
        context['mind'] = self.minds[view['actor']].dump()
        return context

    def _decide(self, actor):
        view = self.world.observe(actor)
        if not view['self']['alive']:
            del self.reviews[actor]
            return dict(actor=actor, at=view['at'], status='inactive')
        now = view['at']
        self.last_review[actor] = now
        self.reviews[actor] = now + 60
        context = self._context(view)
        mind = self.minds[actor]
        mind.observe(context)
        context['mind'] = mind.dump()
        started = perf_counter()
        selected, trace = choose(context, mind, self.scorer, collect=getattr(self, 'collect', None))
        elapsed = (perf_counter() - started) * 1000
        action = selected['action']
        self.goals[actor] = selected['goal']
        row = dict(actor=actor, at=now, source=self.scorer.source, context=context,
                   goal=selected['goal'], action=deepcopy(action), model_ms=round(elapsed, 3),
                   work_before=current_work(view), stimuli=self.pending_stimuli[actor],
                   mind_decision=dict(schema='mind-decision/0.5', request=digest(context),
                                      selected=selected['key'], route=selected['route'], trace=trace,
                                      model=getattr(self.scorer, 'identity', None)))
        self.pending_stimuli[actor] = []
        receipt = None
        if action['verb'] == 'wait':
            self.reviews[actor] = now + action['terms']['seconds']
            row['status'] = 'waiting'
        else:
            receipt = self._submit(view, action)
            row.update(status='submitted', receipt=receipt)
            after = self.world.observe(actor)
            work = current_work(after)
            if receipt['accepted'] and work and work['due'] is not None and work['due'] > now:
                self.reviews[actor] = work['due']
        mind.record(context, selected, receipt)
        return self._finish(view, row)

    def checkpoint(self):
        return dict(schema='mind-runtime/0.5', runtime=snapshot(self),
                    model=getattr(self.scorer, 'identity', None),
                    minds={actor: mind.dump() for actor, mind in self.minds.items()})

    @classmethod
    def restore(cls, saved, scorer):
        if not isinstance(saved, dict) or saved.get('schema') != 'mind-runtime/0.5':
            raise ValueError('mind runtime schema')
        if saved.get('model') != getattr(scorer, 'identity', None):
            raise ValueError('mind checkpoint model mismatch')
        base = restore(saved['runtime'], scorer, instrument=True)
        runtime = cls(base.world, scorer, player=base.player)
        for key, value in vars(base).items():
            setattr(runtime, key, value)
        if set(saved['minds']) != set(runtime.minds):
            raise ValueError('mind checkpoint population')
        runtime.minds = {actor: Mind.load(state) for actor, state in saved['minds'].items()}
        if any(mind.state['actor'] != actor for actor, mind in runtime.minds.items()):
            raise ValueError('mind checkpoint ownership')
        return runtime
