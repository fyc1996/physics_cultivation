"""Add station outposts over existing world and model checkpoints."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from prototype.npc_policy.mind_v5 import digest
from . import cultivation_runtime_v64_station_pass as parent
from . import field_stewardship_v64 as fields
from . import outposts_v64 as posts


SCHEMA = 'mind-runtime/0.6.4-outposts'
load = parent.load


class SocialWorld(posts.OutpostWorldMixin, parent.SocialWorld):
    pass


def binding():
    sources = dict(parent.binding()['sources'])
    root = Path(__file__).resolve().parents[2]
    for source in (Path(__file__), Path(posts.__file__)):
        sources[source.resolve().relative_to(root).as_posix()] = sha256(source.read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.6.4-outposts', sha256=digest(sources), sources=sources)


def options(context, mind, *, new_interactions=True):
    rows, audit = parent.options(context, mind, new_interactions=new_interactions)
    if new_interactions:
        view = context['observation']
        blocked = {k for k, row in view['field_stewardship_v64']['district_access'].items() if not row['allowed']}
        distinct = {row['key']: row for row in rows}
        for row in posts.options(view):
            if fields.action_district(**row['action']) not in blocked:
                distinct[row['key']] = row
        rows = list(distinct.values())
    return rows, audit


class MindRuntime(parent.MindRuntime):
    def _context(self, view):
        context = super()._context(view)
        for key in ('observation', 'personal_view'):
            context[key]['outposts_v64'] = deepcopy(view['outposts_v64'])
        return context

    def _decide(self, actor):
        decision = super()._decide(actor)
        if self.new_interactions and 'context' in decision:
            rows = posts.options(decision['context']['observation'])
            if rows:
                decision['outpost_options'] = rows
        return decision

    def _wake_events(self, events, *, advance=False):
        super()._wake_events(events, advance=advance)
        for event in events:
            if event['kind'] == posts.EVENT:
                stimulus = {k: v for k, v in event.items() if k != 'command_id'}
                for actor in event['audience']:
                    if actor != event['actor']:
                        self._wake(actor, deepcopy(stimulus))

    def submit_player(self, verb, **terms):
        if verb not in posts.TERMS:
            return super().submit_player(verb, **terms)
        if self.player is None or not self.new_interactions:
            raise ValueError('player action unavailable')
        view = self.world.observe(self.player)
        action = dict(verb=verb, terms=terms)
        if not any(row['action'] == action for row in posts.options(view)):
            raise ValueError('action is not in personal decision space')
        return self._submit(view, action)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('invalid outpost checkpoint binding')
        runtime = super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
        runtime.world = SocialWorld(runtime.world.state, runtime.world.native)
        runtime.world.validate()
        return runtime
