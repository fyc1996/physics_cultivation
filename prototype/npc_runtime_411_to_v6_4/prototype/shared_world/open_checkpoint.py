"""Versioned checkpoints taken only at completed open-world decision boundaries."""

import json
from collections import deque
from copy import deepcopy

from .open_autonomy import OpenRuntime
from .open_social import OpenWorld


SCHEMA = 'open-world-checkpoint/1'
SCHEDULER = ('reviews', 'goals', 'last_review', 'pending_stimuli', 'notice_order', 'preferences', 'counter')


def snapshot(runtime):
    return dict(schema=SCHEMA, world=json.loads(runtime.world.dump()),
                player=runtime.player, situational=runtime.situational, continuity=runtime.continuity,
                retry_guard=runtime.retry_guard, routes=runtime.routes,
                scheduler={key: deepcopy(getattr(runtime, key)) for key in SCHEDULER},
                memory={actor: dict(recent=deepcopy(list(memory._recent)), blocked=deepcopy(memory._busy))
                        for actor, memory in runtime.memory.items()},
                pursuits={actor: dict(previous=deepcopy(plan.previous), event_cursor=plan._event_cursor,
                                      notice_cursor=plan._notice_cursor, stock=deepcopy(plan._stock))
                          for actor, plan in runtime.pursuits.items()})


def restore(save, planner, *, instrument=False):
    if not isinstance(save, dict) or save.get('schema') != SCHEMA:
        raise ValueError('unsupported open-world checkpoint')
    data = deepcopy(save)
    world = OpenWorld(data['world'])
    runtime = OpenRuntime(world, planner, player=data['player'], planning=bool(data['pursuits']),
                          situational=data['situational'], continuity=data['continuity'], instrument=instrument,
                          retry_guard=data.get('retry_guard', False), routes=data.get('routes', False))
    scheduler = data['scheduler']
    active = set(runtime.reviews)
    if (set(scheduler) != set(SCHEDULER) or not set(scheduler['reviews']) <= active
            or any(set(scheduler[key]) != set(getattr(runtime, key)) for key in
                   ('goals', 'last_review', 'notice_order', 'pending_stimuli', 'preferences'))
            or set(data['memory']) != set(runtime.memory) or set(data['pursuits']) != set(runtime.pursuits)
            or type(scheduler['counter']) is not int or scheduler['counter'] < runtime.counter
            or any(type(at) is not int for at in scheduler['reviews'].values())):
        raise ValueError('invalid controller checkpoint')
    for key in SCHEDULER:
        setattr(runtime, key, scheduler[key])
    for actor, memory in runtime.memory.items():
        saved = data['memory'][actor]
        memory._recent = deque(saved['recent'], maxlen=12)
        memory._busy = saved['blocked']
    for actor, plan in runtime.pursuits.items():
        saved = data['pursuits'][actor]
        plan.previous, plan._event_cursor = saved['previous'], saved['event_cursor']
        plan._notice_cursor, plan._stock = saved['notice_cursor'], saved['stock']
    return runtime
