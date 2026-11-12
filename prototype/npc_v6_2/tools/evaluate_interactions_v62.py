"""Run and compare bounded, autonomous v6.1 and v6.2 scenes."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
import os
from pathlib import Path
from time import perf_counter

# Standalone campaign workers already parallelize at the world level.
# Limit their BLAS threads before importing any numerical dependencies.
if __name__ == '__main__':
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    os.environ.setdefault('OMP_NUM_THREADS', '1')

from prototype.npc_policy.course_v55 import personal_endviews
from prototype.npc_policy.mind_v5 import digest
from prototype.shared_world import affairs_v60
from prototype.shared_world.tools.evaluate_cultivation_v57 import DAY, VARIANTS, decision_record, write_json


SEEDS = (197031, 197057, 197083)
SCHEDULE_REJECTIONS = frozenset({
    'actor_busy', 'teacher_busy', 'life_work_active', 'contest_not_ready',
    'journey_pause_in_progress', 'workstation_full', 'environment_full',
})
PLAN_SCHEDULE_REASONS = frozenset({
    'already_committed_time', 'scheduled_after_commitments',
    'journey_deadline', 'journey_resumption_pending', 'lesson_readiness_pending',
    'own_work_release_unknown', 'own_work_release_or_location_unknown',
})
JOURNEY_COMMITMENTS = ('journey_propose', 'journey_respond.accept', 'journey_respond.counter')


def fixture(world, count, seed, variant):
    return world.fixture(count=count, seed=seed, variant=variant, rooms=max(2, count//4),
                         practice_source=True, notice_delay=300, redistribute=True)


def save(runtime, path, driver):
    snapshot = runtime.checkpoint()
    if snapshot['execution_driver'] != driver:
        raise ValueError('execution source changed before checkpoint publication')
    pending = path.with_suffix('.pending')
    with gzip.open(pending, 'xt', encoding='utf-8') as stream:
        json.dump(snapshot, stream, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    pending.replace(path)


def read_save(path):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        return json.load(stream)


def open_trace(path, mode='r'):
    if path.suffix == '.gz':
        return gzip.open(path, mode+'t', compresslevel=3, encoding='utf-8')
    return path.open(mode, encoding='utf-8')


def strip_timings(value):
    if isinstance(value, dict):
        return {key: strip_timings(item) for key, item in value.items()
                if key not in ('model_ms', 'profile_ms', 'timing_ms')}
    if isinstance(value, list):
        return [strip_timings(item) for item in value]
    return value


def pending_at_cut(runtime, views):
    pending = {(row['kind'], row['id']): row for view in views.values()
               for row in affairs_v60.snapshot(view).values() if not affairs_v60.terminal(row)}
    work = {actor: view['active_work'] for actor, view in views.items() if view.get('active_work')}
    now = runtime.world.state['now']
    return dict(affairs=Counter(kind for kind, _ in pending), active_work_by_actor=work,
                overdue_affairs=Counter(row['kind'] for row in pending.values()
                                        if row['deadline'] is not None and row['deadline'] <= now),
                next_review_at=min(runtime.reviews.values(), default=None))


def run(runtime, args, driver, stream):
    world = runtime.world
    first_at = world.state['now']
    first_event = len(world.state['events'])
    started = perf_counter()
    actors, advanced, decisions, checkpoints = set(), set(), 0, []
    profiling = Counter()
    stop = 'horizon'
    while (remaining := args.seconds - (world.state['now'] - first_at)) > 0:
        now = world.state['now']
        if decisions >= args.decisions:
            stop = 'decision_cap'
            break
        if perf_counter() - started >= args.wall_seconds:
            stop = 'wall_budget'
            break
        for row in runtime.iter_run(1, remaining):
            if 'action' not in row:
                continue
            decisions += 1
            actors.add(row['actor'])
            changes = row['observed_goal_changes']
            if any(change['after'] > change['before'] for change in changes):
                advanced.add(row['actor'])
            profiling.update(row.get('profile_ms', {}))
            brief = decision_record(row)
            brief.update(source=row['source'], goal_id=row['goal_id'], changes=changes,
                         goal_accounting=row['goal_accounting'], affair_changes=row.get('affair_changes', ()),
                         review_at=row.get('scheduled_review_at'))
            compared = row['mind_decision'].get('plans_compared')
            if args.policy == 'v62':
                if not isinstance(compared, list) or not compared:
                    raise ValueError('v6.2 decision missing recorded plan comparisons')
                chosen = [plan for plan in compared if plan['selected']]
                if len(chosen) != 1 or (chosen[0]['action'], chosen[0]['goal_id']) != (row['action'], row['goal_id']):
                    raise ValueError('recorded plan selection differs from executed candidate')
                brief['plans_compared'] = compared
            stream.write(json.dumps(brief, ensure_ascii=False, allow_nan=False) + '\n')
            if args.count == 500 and decisions % args.checkpoint_every == 0:
                stream.flush()
                save(runtime, args.output/'latest.json.gz', driver)
                progress = dict(decisions=decisions, actors=len(actors), at=world.state['now'],
                                wall_seconds=perf_counter()-started)
                checkpoints.append(progress)
                print(dict(progress, checkpoint=str(args.output/'latest.json.gz')), flush=True)
        if not runtime.last_run['decisions'] and world.state['now'] == now:
            stop = 'no_progress'
            break
    wall = perf_counter() - started
    views = personal_endviews(runtime)
    for actor, view in views.items():
        if any(change['after'] > change['before'] for change in runtime.observe_goals(actor, view)):
            advanced.add(actor)
    world.validate()
    elapsed = world.state['now'] - first_at
    return dict(first_at=first_at, last_at=world.state['now'], elapsed_seconds=elapsed,
                horizon=args.seconds, full_horizon=elapsed == args.seconds, stop=stop,
                decisions=decisions, actors=len(actors), advanced_actors=sorted(advanced),
                profiling_ms=profiling, wall_seconds=wall, total_wall_seconds=perf_counter()-started,
                events=Counter(e['kind'] for e in world.state['events'][first_event:]),
                event_start=first_event, pending_at_cut=pending_at_cut(runtime, views),
                checkpoints=checkpoints, driver=driver, model=runtime.scorer.identity,
                source=runtime.scorer.source, seed=args.seed, variant=args.variant, count=args.count,
                idle_review_seconds=runtime.idle_review_seconds,
                continued_from=str(args.continue_from) if args.continue_from else None,
                parent_model=getattr(getattr(runtime.scorer, 'parent', None), 'identity', None))


def world_events(saved):
    while 'world' not in saved:
        saved = saved['runtime']
    return saved['world']['events']


def closure(event, contributions):
    kind, result = event['kind'], event.get('result') or {}
    if not isinstance(result, dict):
        result = {}
    if kind.endswith('JourneyContributed'):
        parties = contributions[event['case']]
        before = len(parties)
        parties.add(event['actor'])
        return 'journey.completed' if before == 1 and len(parties) == 2 else None
    if kind.endswith('JourneyResponded') and result.get('decision') in ('decline', 'withdraw'):
        return 'journey.' + result['decision']
    for suffix, label in (
        ('JourneyExpired', 'journey.expired'), ('JourneyExited', 'journey.exited'),
        ('JourneyWithdrawn', 'journey.withdrawn'), ('NewsAnswered', 'news.answered'),
        ('NewsDeclined', 'news.declined'),
    ):
        if kind.endswith(suffix):
            return label
    if kind == 'LifeContestResolved' and result.get('status') in ('completed', 'interrupted'):
        return 'contest.' + result['status']
    if kind == 'LifeAction' and event.get('verb') in ('life_decline_contest', 'life_retreat_contest'):
        return 'contest.' + event['verb'].split('_')[1]
    if 'outcome' in event and kind.endswith(('Ended', 'Resolved', 'Settled')):
        return kind + '.' + str(event['outcome'])
    return None


def journey_commitment(row):
    verb, terms = row['action']['verb'], row['action']['terms']
    name = verb if verb != 'journey_respond' else verb + '.' + terms['decision']
    if name not in JOURNEY_COMMITMENTS or not (row.get('receipt') or {}).get('accepted'):
        return None
    case = terms.get('proposal') or row['receipt'].get('reference')
    ttl = terms.get('ttl')
    deadline, basis = None, None
    if type(ttl) is int and ttl > 0 and name != 'journey_respond.accept':
        deadline, basis = row['at'] + ttl, 'accepted_ttl'
    if deadline is None:
        for change in row.get('affair_changes', ()):
            for side in ('after', 'before'):
                item = change.get(side) or {}
                if (item.get('id') == case and item.get('basis', {}).get('subject') == 'journey'
                        and type(item.get('deadline')) is int and item['deadline'] > row['at']):
                    deadline, basis = item['deadline'], 'journey_affair_' + side
                    break
            if deadline is not None:
                break
    work = row.get('work_before')
    due = work.get('due') if work else None
    comparable = deadline is not None and (not work or type(due) is int)
    return dict(kind=name, case=case, version=terms.get('version'), deadline=deadline, deadline_basis=basis,
                work_id=work.get('id') if work else None, work_due=due, work_recorded=bool(work),
                comparable=comparable, incompatible=(bool(work and due >= deadline) if comparable else None))


def journal_evidence(events, start, until):
    # Include pre-segment events as link targets for in-flight work or inquiries.
    ordered = sorted(((index, event) for index, event in enumerate(events)
                      if until is None or event['at'] < until),
                     key=lambda item: (item[1]['at'], item[1]['sequence']))
    payments, inquiries = {}, {}
    teaching, verifications = [], []
    learned = 0
    for position, (index, event) in enumerate(ordered):
        kind = event['kind']
        if kind == 'Traded' and event.get('society_settlement') and event['money'] > 0:
            payments[event['society_settlement']] = event
        if kind == 'SocialInquiry':
            inquiries[event.get('id') or f"social-event.{event['sequence']}"] = event
        if index < start:
            continue
        if kind == 'SocietySkillLearned':
            learned += 1
            payment = payments.get(event['agreement'])
            if payment and (payment['actor'], payment['other']) == (event['actor'], event['other']):
                teaching.append(dict(agreement=event['agreement'], student=event['actor'], teacher=event['other'],
                                     learned_at=event['at'], learned_sequence=event['sequence'],
                                     tuition=payment['money'], paid_at=payment['at'],
                                     payment_sequence=payment['sequence']))
        if kind == 'SocialRuleVerified':
            verifications.append((position, event))

    followups = []
    for position, verified in verifications:
        result = verified['result']
        actor, subject, topic = verified['actor'], result['subject'], result['topic']
        refs = {result.get(key) for key in ('id', 'claim', 'proof', 'source_proof')} - {None}
        response = continuation = None
        for _, event in ordered[position+1:]:
            kind = event['kind']
            participants = (event.get('actor'), event.get('other'))
            payload = event.get('result')
            payload = payload if isinstance(payload, dict) else {}
            link = None
            if kind in ('SocialInformed', 'SocialRefused') and participants == (subject, actor):
                inquiry = inquiries.get(event.get('inquiry'), {})
                if (inquiry.get('actor'), inquiry.get('other'), inquiry.get('topic')) == (actor, subject, topic):
                    link = 'recorded_inquiry_reply'
            elif kind == 'SocialInquiry' and participants == (actor, subject) and event.get('topic') == topic:
                link = 'subsequent_same_subject_topic_inquiry'
            elif kind == 'SocialRuleDisclosed' and event['actor'] == actor and payload.get('source_proof') in refs:
                link = 'linked_evidence_disclosure'
            if link:
                record = dict(kind=kind, at=event['at'], sequence=event['sequence'], basis=link)
                if link == 'recorded_inquiry_reply':
                    response = response or record
                else:
                    continuation = continuation or record
            if response and continuation:
                break
        followups.append(dict(verification=result['id'], actor=actor, subject=subject, topic=topic,
                              at=verified['at'], sequence=verified['sequence'], outcome=result['outcome'],
                              response=response, continuation=continuation))
    return (
        dict(skill_learned=learned, paid_completed=len(teaching),
             tuition_total=sum(row['tuition'] for row in teaching), payments=teaching),
        dict(verified=len(followups), with_response=sum(bool(row['response']) for row in followups),
             with_continuation=sum(bool(row['continuation']) for row in followups),
             with_response_or_continuation=sum(bool(row['response'] or row['continuation']) for row in followups),
             records=followups),
    )


def timeline(trace_path, events, report, *, output=None, until=None):
    """Use actual journal closures and participant-observed closures as separate measures."""
    contributions, points = defaultdict(set), defaultdict(lambda: {'decisions': [], 'events': []})
    actual, actions, accepted, rejected, conflicts = (Counter() for _ in range(5))
    observed, families, selected_families, plan_constraints = (Counter() for _ in range(4))
    commits = {name: dict(accepted=0, comparable=0, with_active_work=0, incompatible=0,
                          unknown=0) for name in JOURNEY_COMMITMENTS}
    positive_changes, positive_delta, net_delta = Counter(), Counter(), Counter()
    progress_actors, progress_goals = set(), set()
    seen_observed, actors = set(), set()
    start = report.get('event_start', len(events) - sum(report['events'].values()))
    if not 0 <= start <= len(events) or Counter(e['kind'] for e in events[start:]) != report['events']:
        raise ValueError('journal does not match reported segment')
    for index, event in enumerate(events):
        if index < start:
            closure(event, contributions)
        elif until is None or event['at'] < until:
            label = closure(event, contributions)
            if label:
                actual[label] += 1
            if output is not None:
                points[event['at']]['events'].append(dict(event, closure=label))
    count = 0
    with open_trace(trace_path) as stream:
        for line in stream:
            row = json.loads(line)
            count += 1
            if until is not None and row['at'] >= until:
                continue
            actors.add(row['actor'])
            verb = row['action']['verb']
            actions[verb] += 1
            receipt = row.get('receipt')
            if receipt and receipt['accepted']:
                accepted[verb] += 1
            elif receipt:
                reason = receipt['reason']
                rejected[reason] += 1
                if reason in SCHEDULE_REJECTIONS:
                    conflicts[reason] += 1
            commitment = journey_commitment(row)
            if commitment is not None:
                bucket = commits[commitment['kind']]
                bucket['accepted'] += 1
                bucket['comparable'] += commitment['comparable']
                bucket['with_active_work'] += commitment['work_recorded']
                bucket['incompatible'] += commitment['incompatible'] is True
                bucket['unknown'] += not commitment['comparable']
            for change in row.get('changes', ()):
                if until is not None and change['at'] >= until:
                    continue
                objective = change['objective']
                delta = change['after'] - change['before']
                net_delta[objective] += delta
                if delta > 0:
                    positive_changes[objective] += 1
                    positive_delta[objective] += delta
                    progress_actors.add(row['actor'])
                    progress_goals.add((row['actor'], change['goal']))
            closed = []
            for change in row.get('affair_changes', ()):
                after, before = change['after'], change.get('before')
                key = (after['kind'], after['id'], after['state'])
                if (affairs_v60.terminal(after) and (before is None or before['state'] != after['state'])
                        and key not in seen_observed):
                    seen_observed.add(key)
                    label = after['kind'] + '.' + after['state']
                    observed[label] += 1
                    closed.append(dict(id=after['id'], closure=label))
            for plan in row.get('plans_compared', ()):
                families[plan['family']] += 1
                if plan.get('reason') in PLAN_SCHEDULE_REASONS:
                    plan_constraints[plan['reason']] += 1
                if plan['selected']:
                    selected_families[plan['family']] += 1
            if output is not None:
                points[row['at']]['decisions'].append(dict(actor=row['actor'], action=row['action'],
                    receipt=receipt, schedule_conflict=bool(receipt and not receipt['accepted']
                                                            and receipt['reason'] in SCHEDULE_REJECTIONS),
                    journey_commitment=commitment, goal_changes=row.get('changes', ()), observed_closures=closed))
    if count != report['decisions']:
        raise ValueError('trace decision count does not match report')
    if output is not None:
        for at, point in sorted(points.items()):
            output.write(json.dumps(dict(at=at, **point), ensure_ascii=False, allow_nan=False) + '\n')
    teaching, verification = journal_evidence(events, start, until)
    return dict(decisions=sum(actions.values()), actors=len(actors), actions=actions,
                accepted=accepted, rejected=rejected, schedule_conflicts=conflicts,
                accepted_journey_commitments=commits, paid_teaching=teaching, evidence_verification=verification,
                goal_progress=dict(actors=len(progress_actors), distinct_goals=len(progress_goals),
                                   positive_changes_by_objective=positive_changes,
                                   positive_delta_by_objective=positive_delta, net_delta_by_objective=net_delta),
                journal_closures=actual, observed_affair_closures=observed,
                compared_plan_families=families, selected_plan_families=selected_families,
                compared_plan_schedule_constraints=plan_constraints)


def read_report(path):
    return json.loads((path/'report.json').read_text(encoding='utf-8'))


def audit(path, report, *, output=None, until=None):
    saved = read_save(path/'final.json.gz')
    if saved['model'] != report['model'] or saved['execution_driver'] != report['driver']:
        raise ValueError('report and checkpoint have different sources')
    trace = path / report.get('trace_file', 'trace.jsonl')
    return timeline(trace, world_events(saved), report, output=output, until=until)


def compare(paths):
    reports = [read_report(path) for path in paths]
    first = reports[0]
    for key in ('variant', 'seed', 'count', 'horizon', 'first_at', 'idle_review_seconds'):
        if any(report[key] != first[key] for report in reports[1:]):
            raise ValueError(f'comparison requires identical {key}')
    if any(report.get('continued_from') for report in reports):
        raise ValueError('comparison requires independent starts')
    sources = ('TRAINED_RELATIONAL_BRAIN_V61', 'WARM_STARTED_PLAN_BRAIN_V62', 'TRAINED_PLAN_BRAIN_V62')
    if tuple(report['source'] for report in reports) != sources:
        raise ValueError('compare requires v6.1 trained, v6.2 warm and v6.2 trained, in that order')
    if any(report['parent_model'] != first['model'] for report in reports[1:]):
        raise ValueError('both v6.2 scorers must inherit the exact baseline model')
    if reports[1]['driver'] != reports[2]['driver']:
        raise ValueError('both v6.2 scorers must use the same execution driver')
    until = min(report['last_at'] for report in reports)
    return dict(seed=first['seed'], variant=first['variant'], count=first['count'],
                horizon=first['horizon'], common_elapsed_seconds=until-first['first_at'],
                common_end_inclusive=False,
                models={name: dict(run=str(path), source=report['source'], model=report['model'],
                                  elapsed_seconds=report['elapsed_seconds'], stop=report['stop'],
                                  wall_seconds=report['wall_seconds'], pending_at_actual_cut=report['pending_at_cut'],
                                  counts=audit(path, report, until=until))
                        for name, path, report in zip(('v61', 'warm', 'trained'), paths, reports)})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy', choices=('v61', 'v62'), default='v62')
    parser.add_argument('--model', type=Path)
    parser.add_argument('--weights', type=Path)
    parser.add_argument('--warm-start', type=Path, help='explicit parent weight manifest')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--continue-from', type=Path)
    mode.add_argument('--resume', type=Path, help='digest a bounded continuation in this process')
    mode.add_argument('--summarize', type=Path, help='audit an existing v6.1 or v6.2 run without loading a model')
    mode.add_argument('--compare', type=Path, nargs=3, metavar=('V61_RUN', 'WARM_RUN', 'TRAINED_RUN'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--variant', choices=VARIANTS, default='market')
    parser.add_argument('--seed', type=int, default=SEEDS[0])
    parser.add_argument('--count', type=int, default=8)
    parser.add_argument('--seconds', type=int, default=43200)
    parser.add_argument('--decisions', type=int, default=150000)
    parser.add_argument('--wall-seconds', type=float, default=3600)
    parser.add_argument('--idle-review-seconds', type=int, default=900)
    parser.add_argument('--checkpoint-every', type=int, default=1000, help='decision interval for 500 NPC runs')
    args = parser.parse_args(argv)
    if args.compare:
        write_json(args.output, compare(args.compare))
        return
    if args.summarize:
        report = read_report(args.summarize)
        args.output.mkdir(parents=True, exist_ok=False)
        with (args.output/'timeline.jsonl').open('x', encoding='utf-8') as stream:
            counts = audit(args.summarize, report, output=stream)
        write_json(args.output/'report.json', dict(report, measured=counts, run=str(args.summarize)))
        return
    if args.model is None:
        parser.error('--model is required for simulation and continuation')
    if not (2 <= args.count <= 500 and 1 <= args.seconds <= 365*DAY and args.decisions > 0
            and 0 < args.wall_seconds <= 3600 and args.checkpoint_every > 0):
        parser.error('invalid simulation bounds')

    import torch
    if args.policy == 'v61':
        from prototype.npc_policy.checkpoint_v61 import load
        from prototype.shared_world.cultivation_runtime_v61 import MindRuntime, SocialWorld, binding
    else:
        from prototype.npc_policy.checkpoint_v62 import load
        from prototype.shared_world.cultivation_runtime_v62 import MindRuntime, SocialWorld, binding

    torch.set_num_threads(1)
    if __name__ == '__main__':
        torch.set_num_interop_threads(1)
    driver = binding()
    scorer = load(args.model, args.weights, warm_start=args.warm_start)
    if args.resume or args.continue_from:
        runtime = MindRuntime.restore(read_save(args.resume or args.continue_from), scorer)
        if runtime.player is not None:
            raise ValueError('evaluation requires a world without a player')
        if args.resume:
            rows = strip_timings(list(runtime.iter_run(min(args.decisions, 1000), args.seconds)))
            saved = runtime.checkpoint()
            write_json(args.output, dict(trace=digest(rows), final=digest(saved), decisions=len(rows),
                                        model=scorer.identity, driver=driver['sha256'],
                                        last_at=runtime.world.state['now']))
            return
        state = runtime.world.state
        if (len(runtime.minds), state['seed'], state['cultivation_v57']['variant'], runtime.idle_review_seconds) != (
                args.count, args.seed, args.variant, args.idle_review_seconds):
            raise ValueError('checkpoint fixture or idle review cadence differs')
    else:
        runtime = MindRuntime(fixture(SocialWorld, args.count, args.seed, args.variant), scorer,
                              idle_review_seconds=args.idle_review_seconds)

    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output/'trace.jsonl').open('x', encoding='utf-8') as stream:
        report = run(runtime, args, driver, stream)
    if binding() != driver:
        raise ValueError('execution source changed during the run')
    save(runtime, args.output/'final.json.gz', driver)
    with (args.output/'timeline.jsonl').open('x', encoding='utf-8') as stream:
        report['measured'] = timeline(args.output/'trace.jsonl', runtime.world.state['events'],
                                      report, output=stream)
    pending_report = args.output/'report.pending'
    write_json(pending_report, report)
    pending_report.replace(args.output/'report.json')
    print({key: report[key] for key in ('variant', 'elapsed_seconds', 'decisions', 'actors', 'stop')})


if __name__ == '__main__':
    main()
