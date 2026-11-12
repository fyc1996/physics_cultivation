"""Bounded CPU measurement of the initialized v5.6 NPC controller."""
import argparse
from collections import Counter
import json
from pathlib import Path
from time import perf_counter

from prototype.npc_policy.brain_v56 import Scorer
from prototype.shared_world.brain_runtime_v56 import MindRuntime, SocialWorld, binding


def measure(scorer, *, count, seed, decisions, seconds, wall_seconds, trace):
    world = SocialWorld.fixture(count=count, seed=seed, rooms=max(2, count//4),
                                practice_source=True, notice_delay=300, redistribute=True)
    runtime = MindRuntime(world, scorer)
    clock = perf_counter()
    driver = binding()
    start = world.state['now']
    actors = set()
    actions, controls, stages, timings = Counter(), Counter(), Counter(), Counter()
    first_all = None
    records = 0
    while records < decisions and world.state['now']-start < seconds and perf_counter()-clock < wall_seconds:
        before = world.state['now']
        for row in runtime.iter_run(1, seconds-(before-start)):
            if 'action' not in row:
                continue
            records += 1
            actors.add(row['actor'])
            actions[row['action']['verb']] += 1
            controls[row['mind_decision']['control']] += 1
            stages.update(s['stage'] for s in row['mind_decision']['stages'])
            timings.update(row['profile_ms'])
            plan = row['personal_plan']
            trace.write(json.dumps(dict(actor=row['actor'], at=row['at']-start, action=row['action'],
                receipt=row.get('receipt'), stages=row['mind_decision']['stages'], plan=plan),
                ensure_ascii=False, allow_nan=False)+'\n')
            if first_all is None and len(actors) == count:
                first_all = dict(decisions=records, wall_seconds=perf_counter()-clock, elapsed_seconds=row['at']-start)
        if world.state['now'] == before and runtime.last_run['decisions'] == 0:
            break
    elapsed = world.state['now']-start
    ended = perf_counter()
    world.validate()
    if binding() != driver:
        raise ValueError('brain execution sources changed during measurement')
    parameters = sum(p.numel() for p in scorer.model.parameters())
    trainable = sum(p.numel() for p in scorer.model.parameters() if p.requires_grad)
    return dict(model=scorer.identity, model_metadata=scorer.metadata, driver=driver, seed=seed,
                population=count, unique_actors=len(actors), first_all=first_all, decisions=records,
                elapsed_seconds=elapsed, requested_seconds=seconds, full_horizon=elapsed == seconds,
                decision_limit=decisions, wall_budget_seconds=wall_seconds, wall_seconds=ended-clock,
                actions=dict(actions), controls=dict(controls), stages=dict(stages), profile_ms_total=dict(timings),
                parameters=parameters, new_trainable_parameters=trainable,
                autonomous_completed_agreements=sum(g['status'] == 'completed'
                    for g in world.state['social_v55']['agreements'].values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--width', type=int, default=96)
    parser.add_argument('--count', type=int, default=500)
    parser.add_argument('--seed', type=int, default=98000)
    parser.add_argument('--decisions', type=int, default=500)
    parser.add_argument('--seconds', type=int, default=86400)
    parser.add_argument('--wall-seconds', type=float, default=120)
    args = parser.parse_args()
    if not (2 <= args.count <= 500 and 1 <= args.decisions and 1 <= args.seconds <= 365*86400
            and 0 < args.wall_seconds <= 3600):
        parser.error('invalid measurement limits')
    scorer = Scorer(args.model, width=args.width)
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output/'trace.jsonl').open('w', encoding='utf-8') as trace:
        report = measure(scorer, count=args.count, seed=args.seed, decisions=args.decisions,
                         seconds=args.seconds, wall_seconds=args.wall_seconds, trace=trace)
    (args.output/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({key: report[key] for key in ('unique_actors', 'first_all', 'decisions', 'elapsed_seconds',
                                                  'wall_seconds', 'parameters', 'new_trainable_parameters')}))


if __name__ == '__main__':
    main()
