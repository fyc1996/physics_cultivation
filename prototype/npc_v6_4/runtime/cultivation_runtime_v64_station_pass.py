"""Expose station sponsorship in the existing world and observer."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from prototype.npc_policy.mind_v5 import digest
from . import cultivation_runtime_v64_assisted_recovery as parent
from . import station_pass_v64 as station_pass


SCHEMA = 'mind-runtime/0.6.4-station-pass'
load = parent.load


class SocialWorld(station_pass.StationPassWorldMixin, parent.SocialWorld):
    pass


def binding():
    sources = dict(parent.binding()['sources'])
    root = Path(__file__).resolve().parents[2]
    for source in (Path(__file__), Path(station_pass.__file__)):
        sources[source.resolve().relative_to(root).as_posix()] = sha256(source.read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.6.4-station-pass', sha256=digest(sources), sources=sources)


def options(context, mind, *, new_interactions=True):
    rows, audit = parent.options(context, mind, new_interactions=new_interactions)
    if new_interactions:
        distinct = {row['key']: row for row in rows}
        distinct.update({row['key']: row for row in station_pass.options(context['observation'])})
        rows = list(distinct.values())
    return rows, audit


class MindRuntime(parent.MindRuntime):
    def _context(self, view):
        context = super()._context(view)
        for key in ('observation', 'personal_view'):
            context[key]['station_pass_v64'] = deepcopy(view['station_pass_v64'])
        return context

    def _decide(self, actor):
        decision = super()._decide(actor)
        if self.new_interactions and 'context' in decision:
            rows = station_pass.options(decision['context']['observation'])
            if rows:
                decision['station_pass_options'] = rows
        return decision

    def _wake_events(self, events, *, advance=False):
        super()._wake_events(events, advance=advance)
        for event in events:
            if event['kind'] == station_pass.EVENT:
                note = {k: v for k, v in event.items() if k != 'command_id'}
                for actor in note['audience']:
                    if actor != note['actor']:
                        self._wake(actor, deepcopy(note))
            elif event['kind'] == station_pass.fields.EVENT and event['verb'] == station_pass.fields.ANSWER:
                outcomes = self.world._station_passes(event['sequence']).outcomes
                for note in outcomes:
                    if note['sequence'] == event['sequence']:
                        for actor in note['audience']:
                            if actor != note['actor']:
                                self._wake(actor, deepcopy(note))

    def submit_player(self, verb, **terms):
        if verb not in station_pass.TERMS:
            return super().submit_player(verb, **terms)
        if self.player is None or not self.new_interactions:
            raise ValueError('player action unavailable')
        view = self.world.observe(self.player)
        action = dict(verb=verb, terms=terms)
        if not any(row['action'] == action for row in station_pass.options(view)):
            raise ValueError('action is not in personal decision space')
        return self._submit(view, action)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('invalid station pass checkpoint binding')
        runtime = super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
        runtime.world = SocialWorld(runtime.world.state, runtime.world.native)
        runtime.world.validate()
        return runtime
