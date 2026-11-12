"""Shadow-audit recorded attempts without changing their historical worlds."""

import argparse
from collections import Counter
from copy import deepcopy
import gzip
import json
from pathlib import Path

from ..open_decision_memory import BUSY_REASONS, DecisionMemory, copy_target
from ..open_autonomy import OpenRuntime
from ..g1_execution import TARGET
from ..open_social import OpenWorld


def audit(rows):
    counts = Counter()
    memories = {}
    for row in rows:
        if row['op'] != 'decision' or not row['receipt'] or not row['selected']['action']:
            continue
        action, receipt, view = row['selected']['action'], row['receipt'], row['view']
        if not copy_target(view, action):
            continue
        actor = row['actor']
        if actor not in memories:
            memories[actor] = DecisionMemory(actor)
        memory = memories[actor]
        counts['attempts'] += 1
        kind = ('accepted' if receipt['accepted'] else 'copy_busy'
                if receipt['reason'] in BUSY_REASONS else 'other_rejection')
        counts[kind] += 1
        if memory.deferred(view, action):
            counts['would_defer_' + kind] += 1
        else:
            memory.record(view, action, receipt)
    return dict(counts)


class UngatedMemory(DecisionMemory):
    def deferred(self, view, action):
        return None


def compare_contention(count):
    owner = 'actor.0'
    initial = OpenWorld.fixture(count=count, seed=211, rooms=2, owner=owner, notice_delay=1)
    readers = set(initial.state['actors']) - {owner}
    for person in initial.state['actors'].values():
        person.update(stage=TARGET, control=0, chapter_learned=False, source_control=80, progress=0,
                      mana_capacity=initial.rules.stages[TARGET]['mana_capacity'],
                      life_limit_s=initial.rules.life['realm.foundation'])
    initial.validate()
    license_receipt = initial.command('license', owner, 'grant_access', copy='copy.foundation.1',
                                      price=0, expires=initial.state['now'] + 10000)
    if not license_receipt['accepted']:
        raise RuntimeError('invalid contention fixture')

    def planner(context):
        if context['actor'] not in readers or context['observation']['continuation']['theory_seconds'] >= 600:
            return dict(goal='wait', action=dict(verb='wait', terms=dict(seconds=600)))
        return dict(goal='learn', action=dict(verb='use_access',
                                              terms=dict(access=license_receipt['reference'], seconds=600)))

    for gate in (False, True):
        world = OpenWorld(deepcopy(initial.state), initial.native)
        runtime = OpenRuntime(world, planner)
        if not gate:
            runtime.memory = {actor: UngatedMemory(actor) for actor in runtime.memory}
        rows = runtime.run(1000, 5400)
        theory = world.state['continuation']['theory']
        yield dict(mode='controlled_live_world', actors=count, gate=gate,
                   rejections=sum(row.get('receipt', {}).get('reason') == 'copy_unavailable' for row in rows),
                   deferrals=sum(row['status'] == 'deferred' for row in rows),
                   learners_finished=sum(theory[actor] >= 600 for actor in readers),
                   theory_seconds=sum(theory.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('traces', type=Path, nargs='*')
    parser.add_argument('--live', action='store_true', help='run controlled 4- and 8-actor contention comparisons')
    args = parser.parse_args()
    if not args.traces and not args.live:
        parser.error('provide historical traces, --live, or both')
    for trace in args.traces:
        with gzip.open(trace, 'rt', encoding='utf-8') as stream:
            print(json.dumps(dict(mode='shadow_not_resimulation', trace=str(trace),
                                  counts=audit(json.loads(line) for line in stream))))
    if args.live:
        for count in (4, 8):
            for result in compare_contention(count):
                print(json.dumps(result))


if __name__ == '__main__':
    main()
