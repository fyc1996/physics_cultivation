"""Expose assisted recovery over the source-bound v6.4 world."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from prototype.npc_policy.mind_v5 import digest
from . import assisted_recovery_v64 as care
from . import cultivation_runtime_v64_lesson_appointments as parent


SCHEMA = 'mind-runtime/0.6.4-assisted-recovery'
load = parent.load


class SocialWorld(care.AssistedRecoveryWorldMixin, parent.SocialWorld):
    pass


def binding():
    sources = dict(parent.binding()['sources'])
    root = Path(__file__).resolve().parents[2]
    for source in (Path(__file__), Path(care.__file__)):
        sources[source.resolve().relative_to(root).as_posix()] = sha256(source.read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.6.4-assisted-recovery', sha256=digest(sources), sources=sources)


def options(context, mind, *, new_interactions=True):
    rows, audit = parent.options(context, mind, new_interactions=new_interactions)
    if new_interactions:
        view = context['observation']
        if any(row['patient'] == view['actor'] and row['status'] == 'active'
               for row in view['assisted_recovery_v64']['cases']):
            rows = [row for row in rows if row['action']['verb'] != 'pause_recovery']
        distinct = {row['key']: row for row in rows}
        distinct.update({row['key']: row for row in care.options(view)})
        rows = list(distinct.values())
    return rows, audit


class MindRuntime(parent.MindRuntime):
    def _context(self, view):
        context = super()._context(view)
        layer = view['assisted_recovery_v64']
        support = next((row for row in layer['cases'] if row['helper'] == view['actor']
                        and row['status'] == 'active'), None)
        for key in ('observation', 'personal_view'):
            context[key]['assisted_recovery_v64'] = deepcopy(layer)
            if support:
                context[key]['active_work'] = dict(id=support['id'], kind='assisted_recovery',
                                                   started=support['started'], due=support['due'])
        return context

    def _decide(self, actor):
        decision = super()._decide(actor)
        if self.new_interactions and 'context' in decision:
            rows = care.options(decision['context']['observation'])
            if rows:
                decision['assisted_recovery_options'] = rows
        return decision

    def _wake_events(self, events, *, advance=False):
        super()._wake_events(events, advance=advance)
        for event in events:
            if event['kind'] == care.EVENT:
                self._wake(event['other'], deepcopy(event))
            elif event['kind'] in ('RecoveryPaused', 'RecoveryCompleted', 'Died'):
                book = self.world._care(event['sequence'])
                if book.milestones and book.milestones[-1]['sequence'] == event['sequence']:
                    note = book.milestones[-1]
                    self._wake(note['other'], deepcopy(note))

    def submit_player(self, verb, **terms):
        if verb not in care.TERMS:
            return super().submit_player(verb, **terms)
        if self.player is None or not self.new_interactions:
            raise ValueError('player action unavailable')
        view = self.world.observe(self.player)
        action = dict(verb=verb, terms=terms)
        if not any(row['action'] == action for row in care.options(view)):
            raise ValueError('action is not in personal decision space')
        return self._submit(view, action)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('invalid assisted recovery checkpoint binding')
        runtime = super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
        runtime.world = SocialWorld(runtime.world.state, runtime.world.native)
        runtime.world.validate()
        return runtime
