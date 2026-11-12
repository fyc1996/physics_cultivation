"""Collect natural experience and measure time, causal progress and replay without training."""
import argparse
from collections import Counter
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path
from time import perf_counter

from prototype.npc_policy.brain_v57 import Scorer
from prototype.npc_policy.course_v55 import personal_endviews, semantic
from prototype.npc_policy.goals_v55 import KINDS, amount
from prototype.npc_policy.mind_v5 import TRAITS, VALUES, digest
from prototype.npc_policy.mind_v55 import Mind
from prototype.npc_policy.policy_v57 import choose
from prototype.shared_world.cultivation_runtime_v57 import MindRuntime, SocialWorld, binding
from prototype.shared_world.cultivation_world_v57 import DEFAULT_VARIANT, VARIANTS
from prototype.shared_world.tools.evaluate_mind_v55 import physical

DAY = 86400


def experience_source():
    from prototype.npc_policy import experience_v57
    return hashlib.sha256(Path(experience_v57.__file__).read_bytes()).hexdigest()


def fixture(count, seed, variant):
    return SocialWorld.fixture(count=count, seed=seed, variant=variant, rooms=max(2, count//4),
                               practice_source=True, notice_delay=300, redistribute=True)


def write_json(path, value):
    with path.open('x', encoding='utf-8') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write('\n')


def decision_record(row):
    decision = row['mind_decision']
    return dict(actor=row['actor'], at=row['at'], objective=row['objective'], action=row['action'],
                receipt=row.get('receipt'), control=decision['control'], stages=decision['stages'],
                request=decision['request'], plan=row['personal_plan'], outcome=row['observable_outcome'],
                stimuli=row['stimuli'], world_events=row['world_events'],
                work_before=row['work_before'], work_after=row['work_after'])


def fixed_progress(initial, final, selected):
    result = Counter()
    for actor, objectives in selected.items():
        for goal in sorted(objectives):
            if goal in KINDS:
                delta = amount(goal, final[actor])-amount(goal, initial[actor])
                if delta:
                    result[goal] += delta
    return dict(result)


def run(runtime, *, seconds, decisions, wall_seconds, stream, recorder=None):
    world = runtime.world
    source = binding()
    started = perf_counter()
    initial = personal_endviews(runtime)
    start = world.state['now']
    base_events = len(world.state['events'])
    before = physical(world)
    actions, stages, rejections, profiles = Counter(), Counter(), Counter(), Counter()
    origins = Counter()
    selected = {}
    args = dict(decisions=decisions, simulated_seconds=seconds, wall_seconds=wall_seconds)
    count = 0
    reached_all = None
    stop = 'horizon'
    while world.state['now']-start < seconds and count < decisions:
        if perf_counter()-started >= wall_seconds:
            stop = 'wall_budget'
            break
        now = world.state['now']
        for row in runtime.iter_run(1, seconds-(now-start)):
            if 'action' not in row:
                continue
            count += 1
            selected.setdefault(row['actor'], set()).add(row['objective'])
            actions[row['action']['verb']] += 1
            stages.update(s['stage'] for s in row['mind_decision']['stages'])
            profiles.update(row['profile_ms'])
            if any(s['stage'] == 'terms' and s.get('field') == 'variant' for s in row['mind_decision']['stages']):
                origins[row['action']['terms'].get('kind', row['action']['verb'])] += 1
            if row.get('receipt') and not row['receipt']['accepted']:
                rejections[row['receipt']['reason']] += 1
            stream.write(json.dumps(decision_record(row), ensure_ascii=False, allow_nan=False)+'\n')
            if recorder is not None:
                recorder.record(row, row['personal_after'])
            if reached_all is None and len(selected) == len(runtime.minds):
                reached_all = dict(decisions=count, wall_seconds=perf_counter()-started,
                                   simulated_seconds=world.state['now']-start)
        if runtime.last_run['decisions'] == 0 and world.state['now'] == now:
            stop = 'no_progress'
            break
    if world.state['now']-start < seconds and count >= decisions:
        stop = 'decision_cap'
    loop_wall = perf_counter()-started
    end = world.state['now']
    final = personal_endviews(runtime)
    world.validate()
    if source != binding():
        raise ValueError('execution sources changed during observation')
    after = physical(world)
    events = world.state['events'][base_events:]
    started_agreements = {e.get('agreement') for e in events if e['kind'] == 'SocietyWorkStarted'}
    completed = Counter(e['kind'] for e in events if e.get('outcome') == 'completed'
                        and (e['kind'] != 'SocietyWorkEnded' or e.get('agreement') in started_agreements))
    dataset = recorder.finish(final, at=end, reason=stop) if recorder else None
    report = dict(driver=source, model=runtime.scorer.identity, options=args, population=len(runtime.minds),
                  actors=len(selected), first_all=reached_all, decisions=count, stop=stop,
                  elapsed_seconds=end-start, full_horizon=end-start == seconds, loop_wall_seconds=loop_wall,
                  total_wall_seconds=perf_counter()-started, actions=dict(actions), rejections=dict(rejections),
                  stages=dict(stages), composed=dict(origins), profiles_ms=dict(profiles),
                  fixed_goal_progress=fixed_progress(initial, final, selected),
                  physical_before=before, physical_after=after,
                  event_counts=dict(Counter(e['kind'] for e in events)), completed=dict(completed))
    return report, dataset


def _probe(runtime, actor, overrides=None, observed_context=None):
    mind = Mind.load(runtime.minds[actor].dump())
    for key, value in (overrides or {}).items():
        mind.state['traits' if key in TRAITS else 'values'][key] = value
    context = deepcopy(observed_context) if observed_context is not None else runtime.context(actor)
    mind.observe(context)
    brain = deepcopy(runtime.brains[actor])
    row, trace, _ = choose(context, mind, brain, runtime.scorer)
    return context['observation'], dict(action=row['action'], objective=row['objective'],
                    scores=trace[0]['scores'], control=row['control'])


def contrast(scorer, variant, seed):
    """Legal transactions change hidden truth, then a real message changes K."""
    left = MindRuntime(fixture(8, seed, variant), scorer)
    right = MindRuntime(fixture(8, seed, variant), scorer)
    a, b, c = 'actor.0', 'actor.1', 'actor.3'

    def accept(runtime, cid, who, **params):
        receipt = runtime.world.command(cid, who, **params)
        if not receipt['accepted']:
            raise ValueError(f'contrast setup failed: {receipt["reason"]}')
        return receipt['reference']

    p = accept(right, 'probe.gift', c, verb='social_propose', to=b, kind='gift', ttl=DAY,
               terms=dict(amount=2))
    accept(right, 'probe.accept', b, verb='social_respond', proposal=p, version=1, decision='accept')
    k0, d0 = _probe(left, a)
    k1, d1 = _probe(right, a)
    accept(right, 'probe.deliver', b, verb='inform', to=a, topic='money')
    k2, d2 = _probe(right, a)
    received = [e for e in k2['interactions']['evidence'] if
                (e['subject'], e['to'], e['topic'], e['source']) == (b, a, 'money', 'verified_personal_snapshot')]

    public = MindRuntime(fixture(8, seed, variant), scorer)
    p = accept(public, 'probe.lesson', b, verb='society_propose', to=a, kind='teaching', ttl=DAY,
               terms=dict(teacher=b, recipe='proc.binder', seconds=1800, fee=4))
    accept(public, 'probe.loan', c, verb='social_propose', to=a, kind='loan', ttl=DAY,
           terms=dict(amount=12, duration=DAY))
    same_view = public.context(a)
    pairs = {}
    for dimension in TRAITS+VALUES:
        _, low = _probe(public, a, {dimension: 10}, same_view)
        _, high = _probe(public, a, {dimension: 90}, same_view)
        pairs[dimension] = dict(low=low, high=high, action_changed=low['action'] != high['action'],
                                goal_changed=low['objective'] != high['objective'])
    return dict(seed=seed, variant=variant, hidden_transfer_preserved_knowledge=k0 == k1,
                hidden_transfer_preserved_decision=d0 == d1,
                delivered_changed_knowledge=bool(received) and k1['interactions']['evidence'] != k2['interactions']['evidence'],
                delivered_changed_goal_scores=d1['scores'] != d2['scores'],
                delivered_changed_action=d1['action'] != d2['action'], offer=p, personality=pairs)


def continue_saved(path, scorer, decisions, seconds):
    with gzip.open(path, 'rt', encoding='utf-8') as handle:
        saved = json.load(handle)
    runtime = MindRuntime.restore(saved, scorer)
    rows = [decision_record(row) for row in runtime.iter_run(decisions, seconds) if 'action' in row]
    final = runtime.checkpoint()
    return dict(decisions=len(rows), trace_sha256=digest(semantic(rows)), final_sha256=digest(final))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--variant', default=DEFAULT_VARIANT, choices=VARIANTS)
    parser.add_argument('--seed', type=int, default=98100)
    parser.add_argument('--count', type=int, default=8)
    parser.add_argument('--seconds', type=int, default=DAY)
    parser.add_argument('--wall-seconds', type=float, default=60)
    parser.add_argument('--decisions', type=int, default=256)
    parser.add_argument('--split', choices=('train', 'dev', 'holdout'), default='holdout')
    parser.add_argument('--experience', action='store_true')
    parser.add_argument('--contrast', action='store_true')
    parser.add_argument('--resume', type=Path)
    args = parser.parse_args(argv)
    if not (2 <= args.count <= 500 and 1 <= args.seconds <= 365*DAY and
            1 <= args.decisions <= 10_000_000 and 0 < args.wall_seconds <= 3600
            and (not args.resume or args.decisions <= 1000)):
        parser.error('invalid observation limits')
    scorer = Scorer(args.model)
    if args.contrast:
        report = contrast(scorer, args.variant, args.seed)
        write_json(args.output, report)
    elif args.resume:
        report = continue_saved(args.resume, scorer, args.decisions, args.seconds)
        write_json(args.output, report)
    else:
        recorder = None
        label_source = None
        if args.experience:
            from prototype.npc_policy.experience_v57 import Recorder
            label_source = experience_source()
            recorder = Recorder(f'{args.split}-{args.seed}-{args.variant}',
                                episode_id=f'open/{args.seed}/{args.variant}',
                                trajectory_domain='open:'+args.variant)
        world = fixture(args.count, args.seed, args.variant)
        runtime = MindRuntime(world, scorer, capture_experience=args.experience)
        args.output.mkdir(parents=True, exist_ok=False)
        with (args.output/'trace.jsonl').open('x', encoding='utf-8') as stream:
            report, data = run(runtime, seconds=args.seconds, decisions=args.decisions,
                               wall_seconds=args.wall_seconds, stream=stream, recorder=recorder)
        report.update(seed=args.seed, variant=args.variant, split=args.split)
        with gzip.open(args.output/'final.json.gz', 'xt', encoding='utf-8') as stream:
            json.dump(runtime.checkpoint(), stream, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        if data is not None:
            if experience_source() != label_source:
                raise ValueError('label source changed during collection')
            data['experience_source_sha256'] = label_source
            report['experience_source_sha256'] = label_source
            with gzip.open(args.output/'experience.json.gz', 'xt', encoding='utf-8') as stream:
                json.dump(data, stream, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        write_json(args.output/'report.json', report)
        report = {k: report[k] for k in ('seed', 'variant', 'actors', 'decisions', 'elapsed_seconds',
                  'loop_wall_seconds', 'stop', 'completed')}
    print(json.dumps(report, ensure_ascii=False, allow_nan=False))


if __name__ == '__main__':
    main()
