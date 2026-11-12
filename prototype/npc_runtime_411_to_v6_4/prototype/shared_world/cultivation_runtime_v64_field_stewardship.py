"""Field stewardship runtime and player candidates over existing weights."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from prototype.npc_policy.mind_v5 import digest
from . import cultivation_runtime_v64_station_shelter as parent
from . import field_stewardship_v64 as fields


SCHEMA = 'mind-runtime/0.6.4-field-stewardship'
load = parent.load
LEGACY_SOURCES = {
    'prototype/shared_world/field_stewardship_v64.py':
        '5f1ffc7353fb089835c83e93558ba7f11c85ed2f97f1c1800d5813047648f18e',
    'prototype/shared_world/cultivation_runtime_v64_field_stewardship.py':
        '2571e80ccdf46876ba718089d04d4efb6c1ffce9546fe1a8522ee0e8192a68ed',
}
DISTRICT_V1_SOURCES = {
    'prototype/shared_world/field_stewardship_v64.py':
        'da75df1bd0f2fe4e66de0361201b285a5e51371fb4cc89125a0b921468a0334e',
    'prototype/shared_world/cultivation_runtime_v64_field_stewardship.py':
        '7a6d1736f44fc3a81ed54b3d211d537ac2b57e7b16edab5d2b4dbdb6abde767d',
}
TRANSFER_V1_SOURCES = {
    'prototype/shared_world/field_stewardship_v64.py':
        '03659510417c15802c4ead45beb2eba19001ee295fcafb48b7aac5038bef2597',
    'prototype/shared_world/cultivation_runtime_v64_field_stewardship.py':
        '1e417a8fca479d43d8d9503fea747ca3b62efd8f69c5544770f83b1be3c4e337',
}


class SocialWorld(fields.FieldStewardshipWorldMixin, parent.SocialWorld):
    pass


def binding():
    sources = dict(parent.binding()['sources'])
    root = Path(__file__).resolve().parents[2]
    for path in ('prototype/shared_world/cultivation_runtime_v64_field_stewardship.py',
                 'prototype/shared_world/field_stewardship_v64.py'):
        sources[path] = sha256((root / path).read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.6.4-field-stewardship', sha256=digest(sources), sources=sources)


def _legacy_binding(current, historical_sources=LEGACY_SOURCES):
    sources = dict(current['sources'], **historical_sources)
    return dict(current, sha256=digest(sources), sources=sources)


def options(context, mind, *, new_interactions=True):
    rows, audit = parent.options(context, mind, new_interactions=new_interactions)
    if new_interactions:
        view = context['observation']
        blocked = {district for district, access in view['field_stewardship_v64']['district_access'].items()
                   if not access['allowed']}
        if blocked:
            rows = [row for row in rows if fields.action_district(row['action']['verb'], row['action']['terms']) not in blocked]
        rows = [*fields.options(view), *rows]
    return rows, audit


class MindRuntime(parent.MindRuntime):
    def _context(self, view):
        context = super()._context(view)
        for layer in ('observation', 'personal_view'):
            context[layer]['field_stewardship_v64'] = deepcopy(view['field_stewardship_v64'])
        return context

    def _wake_events(self, events, *, advance=False):
        super()._wake_events(events, advance=advance)
        for event in events:
            if event['kind'] == fields.EVENT:
                for actor in event['audience']:
                    if actor != event['actor']:
                        self._wake(actor, deepcopy(event))

    def submit_player(self, verb, **terms):
        if self.player is not None and self.new_interactions and verb in fields.TERMS:
            view = self.world.observe(self.player)
            action = dict(verb=verb, terms=terms)
            if any(row['action'] == action for row in fields.options(view)):
                return self._submit(view, action)
        return super().submit_player(verb, **terms)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        current = binding()
        accepted = (current, *(_legacy_binding(current, source_set) for source_set in
                              (LEGACY_SOURCES, DISTRICT_V1_SOURCES, TRANSFER_V1_SOURCES)))
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') not in accepted:
            raise ValueError('invalid field stewardship checkpoint binding')
        runtime = super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
        runtime.world = SocialWorld(runtime.world.state, runtime.world.native)
        runtime.world.validate()
        return runtime
