"""Expose research to player and data collection over the frozen policy parent."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from prototype.npc_policy.mind_v5 import digest
from . import cultivation_runtime_v64_commitments as parent
from . import research_v64 as research


SCHEMA = 'mind-runtime/0.6.4-research'
load = parent.load


class SocialWorld(research.ResearchWorldMixin, parent.SocialWorld):
    pass


def binding():
    sources = dict(parent.binding()['sources'])
    root = Path(__file__).resolve().parents[2]
    for path in ('prototype/shared_world/cultivation_runtime_v64_research.py',
                 'prototype/shared_world/research_v64.py'):
        sources[path] = sha256((root / path).read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.6.4-research', sha256=digest(sources), sources=sources)


def options(context, mind, *, new_interactions=True):
    rows, audit = parent.options(context, mind, new_interactions=new_interactions)
    return ([*research.options(context['observation']), *rows] if new_interactions else rows), audit


class MindRuntime(parent.MindRuntime):
    def _context(self, view):
        context = super()._context(view)
        for layer in ('observation', 'personal_view'):
            context[layer]['research_v64'] = deepcopy(view['research_v64'])
        return context

    def _wake_events(self, events, *, advance=False):
        super()._wake_events(events, advance=advance)
        for event in events:
            if event['kind'] == research.EVENT and event['verb'] in (research.PROPOSE, research.REPLY):
                self._wake(event['other'], deepcopy(event))

    def submit_player(self, verb, **terms):
        if verb not in research.VERBS:
            return super().submit_player(verb, **terms)
        if self.player is None or not self.new_interactions:
            raise ValueError('player action unavailable')
        view = self.world.observe(self.player)
        action = dict(verb=verb, terms=terms)
        if not any(row['action'] == action for row in research.options(view)):
            raise ValueError('action is not in personal decision space')
        return self._submit(view, action)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('invalid research checkpoint binding')
        runtime = super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
        runtime.world = SocialWorld(runtime.world.state, runtime.world.native)
        runtime.world.validate()
        return runtime
