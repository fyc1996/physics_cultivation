"""Teach by native agreements with negotiable appointments and personal evidence."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from prototype.npc_policy.mind_v5 import digest
from . import cultivation_runtime_v64_field_stewardship as parent
from . import lesson_appointments_v64 as lessons


SCHEMA = 'mind-runtime/0.6.4-lesson-appointments'
load = parent.load


class SocialWorld(lessons.LessonAppointmentsWorldMixin, parent.SocialWorld):
    pass


def binding():
    sources = dict(parent.binding()['sources'])
    root = Path(__file__).resolve().parents[2]
    for path in ('prototype/shared_world/cultivation_runtime_v64_lesson_appointments.py',
                 'prototype/shared_world/lesson_appointments_v64.py'):
        sources[path] = sha256((root / path).read_bytes()).hexdigest()
    return dict(schema='npc-event-driver/0.6.4-lesson-appointments', sha256=digest(sources), sources=sources)


def options(context, mind, *, new_interactions=True):
    rows, audit = parent.options(context, mind, new_interactions=new_interactions)
    if new_interactions:
        view = context['observation']
        blocked = {slot['agreement'] for slot in view['lesson_appointments_v64']['slots']
                   if slot['status'] == 'booked' and not lessons.opens_work(slot, view['at'])}
        rows = [row for row in rows if row['action']['verb'] != 'society_work'
                or row['action']['terms'].get('agreement') not in blocked]
        rows = [*lessons.options(view), *rows]
    return rows, audit


class MindRuntime(parent.MindRuntime):
    def _context(self, view):
        context = super()._context(view)
        for layer in ('observation', 'personal_view'):
            context[layer]['lesson_appointments_v64'] = deepcopy(view['lesson_appointments_v64'])
        return context

    def _wake_events(self, events, *, advance=False):
        super()._wake_events(events, advance=advance)
        for event in events:
            if event['kind'] in lessons.EVENTS:
                for actor in event['audience']:
                    if event['kind'] == lessons.WINDOW_EVENT or actor != event['actor']:
                        self._wake(actor, deepcopy(event))

    def submit_player(self, verb, **terms):
        if self.player is not None and self.new_interactions and (verb in lessons.TERMS or verb == 'society_work'):
            view = self.world.observe(self.player)
            action = dict(verb=verb, terms=terms)
            if any(row['action'] == action for row in lessons.options(view)):
                return self._submit(view, action)
        return super().submit_player(verb, **terms)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('invalid lesson appointment checkpoint binding')
        runtime = super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
        runtime.world = SocialWorld(runtime.world.state, runtime.world.native)
        runtime.world.validate()
        return runtime
