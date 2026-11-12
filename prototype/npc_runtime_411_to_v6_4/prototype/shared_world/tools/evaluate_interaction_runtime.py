"""Measure the interaction driver with an existing v55 checkpoint on CPU."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from time import perf_counter

from prototype.npc_policy.model_v55 import Scorer
from prototype.shared_world.interaction_runtime import MindRuntime, ROUTINE_MESSAGES, binding
from prototype.shared_world.interaction_world import SocialWorld
from prototype.shared_world.tools.evaluate_mind_v55 import physical, run_world


def fixture(count, seed):
    return SocialWorld.fixture(count=count, seed=seed, rooms=max(2, count//4),
                               practice_source=True, notice_delay=300, redistribute=True)


def replay(output):
    """Verify recorded commands and measure message arrival to next review."""
    output = Path(output)
    result = json.loads((output/'report.json').read_text(encoding='utf-8'))
    if result['driver'] != binding():
        raise ValueError('replay requires the recorded execution driver')
    world = fixture(result['population'], result['seed'])
    end = world.state['now']+result['elapsed_seconds']
    pending = defaultdict(list)
    delays = []
    decisions = commands = 0
    with (output/'trace.jsonl').open(encoding='utf-8') as trace:
        for line in trace:
            row = json.loads(line)
            at = row['at']
            if not world.state['now'] <= at <= end:
                raise ValueError('trace clock outside measured interval')
            if at > world.state['now']:
                world.advance(at-world.state['now'])
            actor = row['actor']
            delays.extend(at-arrived for arrived in pending.pop(actor, ()))
            decisions += 1
            if row['receipt'] is None:
                continue
            action = row['action']
            terms = dict(action['terms'])
            if action['verb'] in ('grant_access', 'post_reading'):
                terms['expires'] = at+terms.pop('ttl')
            event_start = len(world.state['events'])
            actual = world.command(row['receipt']['command_id'], actor, action['verb'], **terms)
            if actual != row['receipt']:
                raise ValueError(f'command replay mismatch at decision {decisions}')
            commands += 1
            for event in world.state['events'][event_start:]:
                if event['kind'] in ROUTINE_MESSAGES and event['other'] != actor:
                    pending[event['other']].append(event['at'])
    if end > world.state['now']:
        world.advance(end-world.state['now'])
    world.validate()
    if decisions != result['decisions'] or physical(world) != result['physical']:
        raise ValueError('replayed authority summary differs from measured run')
    delays.sort()
    count = len(delays)
    summary = dict(decisions=decisions, command_receipts_matched=commands,
                   full_validation=True, physical_summary_matched=True,
                   routine_message_review_sim_seconds=dict(count=count,
                       p50=delays[(count-1)*50//100] if delays else None,
                       p95=delays[(count-1)*95//100] if delays else None,
                       max=delays[-1] if delays else None,
                       awaiting_review=sum(map(len, pending.values()))))
    (output/'replay.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--count', type=int, default=500)
    parser.add_argument('--seed', type=int, default=98000)
    parser.add_argument('--seconds', type=int, default=8*86400)
    parser.add_argument('--wall-seconds', type=float, default=600)
    parser.add_argument('--decisions', type=int, default=10_000_000)
    args = parser.parse_args()

    started = perf_counter()
    scorer = Scorer(args.model, device='cpu')
    world = fixture(args.count, args.seed)
    runtime = MindRuntime(world, scorer)
    driver = binding()
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output/'trace.jsonl').open('w', encoding='utf-8') as trace:
        result, _, _ = run_world(world, scorer, decisions=args.decisions, seconds=args.seconds,
                                 wall_seconds=args.wall_seconds, trace=trace, forecast_limit=0,
                                 runtime=runtime)
    if binding() != driver:
        raise RuntimeError('interaction driver sources changed during measurement')
    result.update(seed=args.seed, population=args.count, model=scorer.identity,
                  model_source=scorer.source, driver=driver, command_wall_seconds=perf_counter()-started)
    path = args.output/'report.json'
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    print(json.dumps({key: result[key] for key in ('decisions', 'unique_actors', 'elapsed_seconds',
                                                  'wall_seconds', 'stop', 'full_horizon')}))


if __name__ == '__main__':
    main()
