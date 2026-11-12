"""Station shelter authority and player candidates over existing weights."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from prototype.npc_policy.mind_v5 import digest
from . import cultivation_runtime_v64_stations as parent
from . import station_shelter_v64 as shelter


SCHEMA = 'mind-runtime/0.6.4-station-shelter'
load = parent.load


class SocialWorld(shelter.StationShelterWorldMixin, parent.SocialWorld):
    pass


def binding():
    sources = dict(parent.binding()['sources'])
    root = Path(__file__).resolve().parents[2]
    for path in ('prototype/shared_world/cultivation_runtime_v64_station_shelter.py',
                 'prototype/shared_world/station_shelter_v64.py'):
        sources[path] = sha256((root / path).read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.6.4-station-shelter', sha256=digest(sources), sources=sources)


def options(context, mind, *, new_interactions=True):
    rows, audit = parent.options(context, mind, new_interactions=new_interactions)
    if new_interactions:
        rows = [*shelter.options(context['observation']), *rows]
    return rows, audit


class MindRuntime(parent.MindRuntime):
    def _context(self, view):
        context = super()._context(view)
        for layer in ('observation', 'personal_view'):
            context[layer]['station_shelter_v64'] = deepcopy(view['station_shelter_v64'])
        return context

    def _wake_events(self, events, *, advance=False):
        super()._wake_events(events, advance=advance)
        for event in events:
            if event['kind'] == shelter.EVENT:
                for actor in event['audience']:
                    if actor != event['actor']:
                        self._wake(actor, deepcopy(event))

    def submit_player(self, verb, **terms):
        if self.player is not None and self.new_interactions and (verb in shelter.TERMS or verb == 'travel'):
            view = self.world.observe(self.player)
            action = dict(verb=verb, terms=terms)
            if any(row['action'] == action for row in shelter.options(view)):
                return self._submit(view, action)
        return super().submit_player(verb, **terms)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('invalid station shelter checkpoint binding')
        runtime = super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
        runtime.world = SocialWorld(runtime.world.state, runtime.world.native)
        runtime.world.validate()
        return runtime
