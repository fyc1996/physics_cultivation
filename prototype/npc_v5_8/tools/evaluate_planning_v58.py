"""Audit historical choices and evaluate the new controller without training."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
from time import perf_counter

import torch

from prototype.npc_policy.brain_v57 import Scorer
from prototype.npc_policy.planning_v58 import focus, progress
from prototype.npc_policy.policy_v57 import choose as previous_choose
from prototype.npc_policy.policy_v58 import choose
from prototype.npc_policy.mind_v55 import Mind
from prototype.shared_world.cultivation_runtime_v58 import MindRuntime, binding
from prototype.shared_world.tools.evaluate_cultivation_v57 import (
    DAY, VARIANTS, decision_record, fixture, personal_endviews, write_json,
)


def audit(paths, scorer):
    result = {}
    for path in paths:
        with gzip.open(path, 'rt', encoding='utf-8') as stream:
            report = json.load(stream)
        rows = sorted((row for group in report['groups'] for row in group['rows']),
                      key=lambda row: row['index'])
        selections, mismatches, first, ends = Counter(), Counter(), {}, {}
        inherited_agreement = 0
        for row in rows:
            trace = row['trace']
            final = trace[-1]
            choice = focus(trace, final['options'][final['selected']])
            objective = choice['objective']
            selections[objective] += 1
            if objective != choice['action_label']:
                mismatches[objective+' → '+choice['action_label']] += 1
            key = row['actor'], objective
            first.setdefault(key, row['pre_k'])
            ends[key] = row['end_k']
            features = torch.tensor(trace[0]['features']['goals'], dtype=torch.float32)
            with torch.no_grad():
                inherited = scorer.model.inherited.score_goals(features)
            inherited_agreement += trace[0]['options'][int(inherited.argmax())]['id'] == choice['goal']
        deltas = {actor+' / '+goal: progress(goal, first[actor, goal], last)
                  for (actor, goal), last in ends.items()}
        result[report['trajectory_id']] = dict(rows=len(rows), selections=selections, mismatches=mismatches,
                                               inherited_top_matches=inherited_agreement, changes=deltas)
    return result


def ablate(runtime, decisions):
    counts = {name: Counter() for name in ('v57', 'filtered', 'parallel', 'equal_prior', 'both')}
    examples = []
    compared = 0
    for _ in range(decisions):
        for row in runtime.iter_run(1, DAY):
            if 'action' not in row or not any(p['phase'] in ('evidence', 'respond', 'result')
                                             for p in row['personal_plan']['before']):
                continue
            compared += 1
            context = row['context']
            brain = context['brain']
            mind = Mind.load(context['mind'])
            choices = {'v57': previous_choose(context, mind, brain, runtime.scorer)}
            modes = dict(filtered=(False, False), parallel=(True, False),
                         equal_prior=(False, True), both=(True, True))
            for name, (parallel, neutral) in modes.items():
                choices[name] = choose(context, mind, brain, runtime.scorer, parked=context['parked_plans'],
                                       parallel=parallel, neutral_control=neutral)
            snapshot = {}
            for name, (chosen, trace, _) in choices.items():
                counts[name][chosen['action']['verb']] += 1
                snapshot[name] = dict(action=chosen['action'], control=chosen['control'],
                                      routes=next((s['choices'] for s in trace if s['stage'] == 'route'), []))
            if len(examples) < 12:
                examples.append(dict(actor=row['actor'], at=row['at'], choices=snapshot,
                                     pending=row['personal_plan']['before']))
    return dict(compared=compared, actions=counts, examples=examples)


def run(runtime, seconds, decisions, wall_seconds, stream):
    start = runtime.world.state['now']
    started = perf_counter()
    source = binding()
    event_start = len(runtime.world.state['events'])
    actions, accepted, rejected, goals, wait_routes = (Counter() for _ in range(5))
    changed, advanced, actors, waiting_while_active = set(), set(), set(), set()
    preserved = 0
    count = 0
    while count < decisions and runtime.world.state['now']-start < seconds:
        if perf_counter()-started >= wall_seconds:
            break
        now = runtime.world.state['now']
        rows = runtime.iter_run(1, seconds-(now-start))
        for row in rows:
            if 'action' not in row:
                continue
            count += 1
            actor, verb = row['actor'], row['action']['verb']
            actors.add(actor)
            actions[verb] += 1
            goals[row['objective']] += 1
            if verb == 'wait':
                size = next((s['options'] for s in row['mind_decision']['stages'] if s['stage']=='route'), 0)
                wait_routes[size] += 1
            elif row['receipt']['accepted']:
                accepted[verb] += 1
                before, after = [set(p['reference'] for p in row['personal_plan'][side]
                                     if p['phase'] in ('respond', 'evidence', 'result'))
                                 for side in ('before', 'after')]
                preserved += bool(before & after)
                if row['work_before'] and row['work_before'] == row['work_after']:
                    waiting_while_active.add(actor)
            else:
                rejected[row['receipt']['reason']] += 1
            for change in row['observed_goal_changes']:
                changed.add(actor)
                if change['after'] > change['before']:
                    advanced.add(actor)
            brief = decision_record(row)
            brief.update(goal_accounting=row['goal_accounting'], changes=row['observed_goal_changes'])
            stream.write(json.dumps(brief, ensure_ascii=False, allow_nan=False)+'\n')
        if runtime.last_run['decisions'] == 0 and runtime.world.state['now'] == now:
            break
    elapsed = runtime.world.state['now']-start
    loop_wall = perf_counter()-started
    final = personal_endviews(runtime)
    final_changes = {actor: changes for actor, view in final.items()
                     if (changes := runtime.observe_goals(actor, view))}
    for actor, changes in final_changes.items():
        changed.add(actor)
        if any(change['after'] > change['before'] for change in changes):
            advanced.add(actor)
    runtime.world.validate()
    if source != binding():
        raise ValueError('execution source changed')
    events = runtime.world.state['events'][event_start:]
    return dict(elapsed_seconds=elapsed, horizon=seconds, full_horizon=elapsed == seconds,
                wall_seconds=loop_wall, total_wall_seconds=perf_counter()-started,
                decisions=count, actors=len(actors), actions=actions, goals=goals,
                accepted=accepted, rejected=rejected, wait_route_sizes=wait_routes,
                changed_actors=sorted(changed), advanced_actors=sorted(advanced),
                actions_preserving_pending=preserved, actors_acting_during_work=sorted(waiting_while_active),
                events=Counter(e['kind'] for e in events),
                completed=Counter(e['kind'] for e in events if e.get('outcome') == 'completed'),
                final_changes=final_changes, model=runtime.scorer.identity, driver=source)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--audit', type=Path, nargs='+')
    parser.add_argument('--ablate', action='store_true')
    parser.add_argument('--filtered', action='store_true')
    parser.add_argument('--equal-prior', action='store_true')
    parser.add_argument('--variant', choices=VARIANTS, default='market')
    parser.add_argument('--seed', type=int, default=98111)
    parser.add_argument('--count', type=int, default=8)
    parser.add_argument('--seconds', type=int, default=DAY)
    parser.add_argument('--decisions', type=int, default=15000)
    parser.add_argument('--wall-seconds', type=float, default=180)
    args = parser.parse_args(argv)
    if not (2 <= args.count <= 500 and args.seconds > 0 and args.decisions > 0 and args.wall_seconds > 0):
        parser.error('invalid simulation bounds')
    scorer = Scorer(args.model)
    if args.audit:
        write_json(args.output, audit(args.audit, scorer))
        return
    runtime = MindRuntime(fixture(args.count, args.seed, args.variant), scorer,
                          parallel=not args.filtered, neutral_control=args.equal_prior)
    if args.ablate:
        write_json(args.output, ablate(runtime, args.decisions))
        return
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output/'trace.jsonl').open('x', encoding='utf-8') as out:
        report = run(runtime, args.seconds, args.decisions, args.wall_seconds, out)
    report.update(seed=args.seed, variant=args.variant, parallel=runtime.parallel,
                  neutral_control=runtime.neutral_control)
    write_json(args.output/'report.json', report)
    with gzip.open(args.output/'final.json.gz', 'xt', encoding='utf-8') as out:
        json.dump(runtime.checkpoint(), out, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    print({key: report[key] for key in ('variant', 'elapsed_seconds', 'decisions', 'advanced_actors',
                                        'actions_preserving_pending', 'wall_seconds')})


if __name__ == '__main__':
    main()
