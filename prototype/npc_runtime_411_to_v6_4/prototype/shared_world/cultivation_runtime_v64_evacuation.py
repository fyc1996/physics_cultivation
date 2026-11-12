"""Expose evacuation options over the frozen research and interaction policies."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from prototype.npc_policy.mind_v5 import digest
from . import cultivation_runtime_v64_research as parent
from . import evacuation_v64 as evacuation


SCHEMA = 'mind-runtime/0.6.4-evacuation'
load = parent.load


class SocialWorld(evacuation.EvacuationWorldMixin, parent.SocialWorld):
    pass


def binding():
    sources = dict(parent.binding()['sources'])
    root = Path(__file__).resolve().parents[2]
    for path in ('prototype/shared_world/cultivation_runtime_v64_evacuation.py',
                 'prototype/shared_world/evacuation_v64.py'):
        sources[path] = sha256((root / path).read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.6.4-evacuation', sha256=digest(sources), sources=sources)


def options(context, mind, *, new_interactions=True):
    rows, audit = parent.options(context, mind, new_interactions=new_interactions)
    if new_interactions:
        rows = [*evacuation.options(context['observation']), *rows]
    return rows, audit


class MindRuntime(parent.MindRuntime):
    def _context(self, view):
        context = super()._context(view)
        for layer in ('observation', 'personal_view'):
            context[layer]['evacuation_v64'] = deepcopy(view['evacuation_v64'])
        return context

    def _wake_events(self, events, *, advance=False):
        super()._wake_events(events, advance=advance)
        for event in events:
            if event['kind'] == evacuation.EVENT:
                self._wake(event['other'], deepcopy(event))

    def submit_player(self, verb, **terms):
        if self.player is not None and self.new_interactions and verb in evacuation.VERBS | {'travel', 'social_propose', 'recover'}:
            view = self.world.observe(self.player)
            action = dict(verb=verb, terms=terms)
            if any(row['action'] == action for row in evacuation.options(view)):
                return self._submit(view, action)
        return super().submit_player(verb, **terms)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('invalid evacuation checkpoint binding')
        runtime = super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
        runtime.world = SocialWorld(runtime.world.state, runtime.world.native)
        runtime.world.validate()
        return runtime
