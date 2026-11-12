"""Compare trained v6.2 with inherited v6.3 on matched native worlds."""

import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from importlib import import_module
import json
import os
from pathlib import Path
from time import perf_counter

if __name__ == '__main__':
    # Set these before importing the numerical dependencies in the v6.2 helpers.
    for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
        os.environ[variable] = '1'

from prototype.npc_policy.mind_v5 import digest
from prototype.shared_world.cultivation_world_v57 import RECIPE
from prototype.shared_world.mind_runtime_v55 import current_work
from prototype.shared_world.social_v55 import TEACH_SECONDS
from . import evaluate_interactions_v62 as v62
from .collect_experience_v59 import Commands
from .collect_experience_v61 import _find


ROOT = Path(__file__).resolve().parents[3]
CHECKPOINTS = ROOT / 'prototype/npc_policy/checkpoints'
MODEL = CHECKPOINTS / 'mind-v55-20261122-r1/width64-seed619/model.manifest.json'
WEIGHTS = CHECKPOINTS / 'npc-v62-calendar-144/manifest.json'
V63_RUNTIME = 'prototype.shared_world.cultivation_runtime_v63'
CASES = {
    'known-teacher': (197101, 'market'),
    'accepted-market': (197107, 'market'),
    'accepted-workshops': (197111, 'workshops'),
    'evidence-loan': (197103, 'herb_valley'),
    'open': (197113, 'herb_valley'),
}
A, B, C = 'actor.0', 'actor.1', 'actor.2'
DUPLICATE_REASONS = {'duplicate_society_proposal', 'duplicate_social_proposal',
                     'unchanged_counter', 'already_verified'}


def streamed_digest(value):
    """Hash canonical JSON without allocating a complete serialized copy."""
    encoder = json.JSONEncoder(sort_keys=True, separators=(',', ':'))
    hasher = sha256()
    buffer = bytearray()
    for fragment in encoder.iterencode(value):
        buffer.extend(fragment.encode('utf-8'))
        if len(buffer) >= 65536:
            hasher.update(buffer)
            buffer.clear()
    hasher.update(buffer)
    return hasher.hexdigest()


def prepare(world, case):
    """Use only native commands before the autonomous measurement boundary."""
    commands = Commands(world, f'v63.prehistory.{case}')
    refs = {}
    if case == 'known-teacher' or case.startswith('accepted-'):
        destination = {'accepted-market': 'fields', 'accepted-workshops': 'guild'}.get(case, 'valley')
        commands.move(A, destination)
        commands.move(B, 'valley')
        report = commands.submit(B, 'inform', to=A, topic='skills')
        known = _find(world.observe(A), 'interactions', 'evidence', id=report)
        if (RECIPE not in known['value']['recipes']
                or RECIPE in world.observe(A)['society']['skills']):
            raise ValueError('prehistory must give the student a real, learnable skill lead')
        refs.update(student=A, teacher=B, recipe=RECIPE, skill_report=known)
        if case.startswith('accepted-'):
            terms = dict(teacher=B, recipe=RECIPE, seconds=TEACH_SECONDS[RECIPE], fee=2)
            proposal = commands.accept(B, A, 'teaching', terms, channel='society')
            offer = _find(world.observe(A), 'society', 'proposals', id=proposal)
            agreement = _find(world.observe(A), 'society', 'agreements', id=offer['agreement'])
            if (agreement['status'] != 'accepted' or agreement['ready'] or agreement['tuition']
                    or world.observe(A)['self']['money'] < terms['fee']):
                raise ValueError('diagnostic requires a funded but unstarted paid lesson')
            refs.update(proposal=proposal, agreement=agreement['id'], terms=terms)
        refs['locations'] = {actor: world.observe(actor)['society']['location'] for actor in (A, B)}
    elif case == 'evidence-loan':
        amount = 12
        proposal = commands.submit(A, 'social_propose', to=B, kind='borrow', ttl=7200,
                                   terms=dict(amount=amount, duration=1800))
        cash = world.observe(A)['self']['money']
        claim = commands.submit(A, 'claim', to=B, topic='money', value=cash + amount)
        proof = commands.submit(A, 'inform', to=C, topic='money')
        if any(item['id'] == proof for item in world.observe(B)['interactions']['evidence']):
            raise ValueError('money snapshot was visible before disclosure')
        world.advance(1)
        disclosure = commands.submit(A, 'social_disclose', to=B, proof=proof)
        view = world.observe(B)
        statement = _find(view, 'interactions', 'evidence', id=claim)
        disclosed = _find(view, 'social_rules', 'disclosures', id=disclosure)
        offer = _find(view, 'interactions', 'proposals', id=proposal)
        fields = ('subject', 'topic', 'at', 'to')
        if (any(statement[key] != disclosed[key] for key in fields)
                or statement['value'] == disclosed['value'] or disclosed['source_proof'] != proof
                or offer['status'] != 'open' or view['social_rules']['verifications']):
            raise ValueError('prehistory must contain an open loan and a comparable, unverified conflict')
        refs.update(borrower=A, lender=B, proposal=proposal, claim=statement, disclosure=disclosed)
    world.validate()
    return dict(references=refs, commands=commands.rows, world_sha256=digest(world.state),
                first_at=world.state['now'], event_start=len(world.state['events']))


def plan_refs(value):
    """Read structured evidence values. Free-text reasons cannot link a case."""
    if isinstance(value, str):
        return {value}
    if isinstance(value, dict):
        return plan_refs(list(value.values()))
    if isinstance(value, (list, tuple)):
        return {ref for item in value for ref in plan_refs(item)}
    return set()


def loan_outcomes(refs, events, state, trace):
    """Require the verified pair, the case, and an accepted, journaled action."""
    from prototype.npc_policy.goals_v60 import action_refs

    root = refs['proposal']
    proposals = state['social_v54']['proposals']
    linked = {root}
    for proposal in proposals.values():
        if proposal['parent'] in linked or proposal['terms'].get('obligation') in linked:
            linked.add(proposal['id'])
        if proposal['id'] in linked and proposal.get('obligation'):
            linked.add(proposal['obligation'])
    verified = [event for event in events if event['kind'] == 'SocialRuleVerified'
                and event['actor'] == refs['lender']
                and (event['result']['claim'], event['result']['proof']) ==
                (refs['claim']['id'], refs['disclosure']['id'])]
    native_commands = {}
    for event in events:
        if event.get('command_id'):
            native_commands.setdefault(event['command_id'], []).append(event)
    followups, replies = [], []
    inquiries = set()
    with v62.open_trace(trace) as stream:
        for row in map(json.loads, stream):
            receipt = row.get('receipt') or {}
            if not receipt.get('accepted'):
                continue
            command_events = [event for event in native_commands.get(receipt.get('command_id'), ())
                              if event['actor'] == row['actor'] and event['at'] == row['at']]
            if not command_events:
                continue
            action = row['action']
            if row['actor'] == refs['borrower']:
                for event in command_events:
                    if (event['kind'] in ('SocialInformed', 'SocialRefused')
                            and event.get('inquiry') in inquiries and event.get('other') == refs['lender']):
                        replies.append(dict(inquiry=event['inquiry'], action=action, receipt=receipt, event=event))
            if row['actor'] != refs['lender'] or action['verb'] == 'social_verify':
                continue
            chosen = next(plan for plan in row['plans_compared'] if plan['selected'])
            account = row['goal_accounting']
            evidence = (plan_refs(chosen.get('evidence')) | plan_refs(chosen.get('plan_evidence'))
                        | plan_refs(account.get('plan_evidence'))
                        | plan_refs(account.get('condition', {}).get('references')))
            direct = linked & (action_refs(action) | {receipt.get('reference')})
            for check in verified:
                later = [event for event in command_events if event['sequence'] > check['sequence']]
                uses_check = check['result']['id'] in evidence
                inquiry = next((event for event in later if event['kind'] == 'SocialInquiry'
                                and event.get('other') == refs['borrower'] and event.get('topic') == 'money'), None)
                case_refs = direct or (linked & evidence if uses_check and inquiry else set())
                if later and case_refs:
                    if inquiry:
                        inquiries.add(receipt['reference'])
                    followups.append(dict(verification=check['result']['id'], at=row['at'],
                                          action=action, receipt=receipt, case_refs=sorted(case_refs),
                                          direct_case_action=bool(direct), plan_cites_verification=uses_check,
                                          event_sequences=[event['sequence'] for event in later]))
    return dict(verifications=verified, post_verification_actions=followups, inquiry_replies=replies,
                evidence_backed_actions=sum(row['plan_cites_verification'] for row in followups),
                final_proposal=proposals[root],
                final_obligations=[row for key, row in state['social_v54']['obligations'].items()
                                   if key in linked])


def teaching_outcomes(state, events, refs):
    society = state['social_v55']
    agreements = {key: value for key, value in society['agreements'].items()
                  if value['kind'] == 'teaching'}
    records = {key: dict(final=row, payments=[], skill_events=[], milestones=[])
               for key, row in agreements.items()}
    for event in events:
        key = event.get('society_settlement') or event.get('agreement')
        if key not in records:
            continue
        record = records[key]
        if event['kind'] == 'Traded':
            record['payments'].append(event)
        elif event['kind'] == 'SocietySkillLearned':
            record['skill_events'].append(event)
        elif event['kind'] in ('SocietyReady', 'SocietyWorkStarted', 'SocietyWorkEnded'):
            record['milestones'].append(event)
    for record in records.values():
        terms = record['final']['terms']
        student = next(actor for actor in record['final']['roles'].values()
                       if actor != terms['teacher'])
        record['skill_present_at_cut'] = terms['recipe'] in state['actors'][student]['supply_recipes']
    return dict(agreements=records, diagnostic_agreement=refs.get('agreement'),
                tuition_transferred=sum(event['money'] for row in records.values() for event in row['payments']),
                focal_skill_at_cut=(refs['recipe'] in state['actors'][refs['student']]['supply_recipes']
                                    if 'student' in refs else None))


def advance(runtime, end, remaining_decisions, *, stream=None, replay=False, duplicates=None):
    """Stream the inherited scheduler without injecting actions or updating goals at cuts."""
    decisions = rows = 0
    trace = sha256() if replay else None
    while runtime.world.state['now'] < end and decisions < remaining_decisions:
        at = runtime.world.state['now']
        for row in runtime.iter_run(1, end - at):
            decisions += 1
            if trace is not None:
                trace.update(bytes.fromhex(streamed_digest(v62.strip_timings(row))))
            if 'action' not in row:
                continue
            rows += 1
            if stream is None:
                continue
            plan = row['mind_decision'].get('plans_compared', ())
            chosen = [item for item in plan if item['selected']]
            if len(chosen) != 1 or (chosen[0]['action'], chosen[0]['goal_id']) != (row['action'], row['goal_id']):
                raise ValueError('selected plan does not match the runtime action and goal')
            brief = v62.decision_record(row)
            brief.update(source=row['source'], goal_id=row['goal_id'], changes=row['observed_goal_changes'],
                         goal_accounting=row['goal_accounting'], affair_changes=row.get('affair_changes', ()),
                         review_at=row.get('scheduled_review_at'), plans_compared=plan)
            stream.write(json.dumps(brief, ensure_ascii=False, allow_nan=False) + '\n')
            receipt = row.get('receipt') or {}
            if receipt.get('reason') in DUPLICATE_REASONS and not receipt['accepted']:
                key = json.dumps(dict(actor=row['actor'], action=row['action'], reason=receipt['reason']),
                                 sort_keys=True)
                item = duplicates.setdefault(key, dict(actor=row['actor'], action=row['action'],
                                                       reason=receipt['reason'], attempts=[]))
                item['attempts'].append(dict(at=row['at'], receipt=receipt))
        if runtime.last_run['decisions'] == 0 and runtime.world.state['now'] == at:
            raise ValueError('scheduler made no progress before the simulated horizon')
    return dict(decisions=decisions, action_rows=rows, last_at=runtime.world.state['now'],
                trace_sha256=trace.hexdigest() if trace is not None else None)


def pending_at_cut(runtime):
    # Native observation publishes actor knowledge. Observe only an isolated copy.
    world = type(runtime.world)(deepcopy(runtime.world.state), runtime.world.native)
    views = {actor: world.observe(actor) for actor in runtime.minds}
    for view in views.values():
        view['active_work'] = current_work(view)
    return v62.pending_at_cut(runtime, views)


def run_arm(module, scorer, initial, setup, path, args):
    world = module.SocialWorld(deepcopy(initial.state), initial.native)
    runtime = module.MindRuntime(world, scorer, player=None,
                                 idle_review_seconds=args.idle_review_seconds)
    if digest(runtime.world.state) != setup['world_sha256']:
        raise ValueError('runtime changed the matched initial world state')
    path.mkdir()
    driver = module.binding()
    v62.save(runtime, path / 'initial.json.gz', driver)
    start, index = setup['first_at'], setup['event_start']
    cut, end = start + args.seconds // 2, start + args.seconds
    mid = path / 'midpoint.json.gz'
    trace = path / ('trace.jsonl.gz' if getattr(args, 'compress_trace', False) else 'trace.jsonl')
    duplicates = {}
    continuation = dict(checked=False)
    started = perf_counter()
    with v62.open_trace(trace, 'x') as stream:
        first = advance(runtime, cut, args.decisions, stream=stream, duplicates=duplicates)
        tail = dict(action_rows=0)
        if first['last_at'] == cut:
            v62.save(runtime, mid, driver)
            midpoint_hash = streamed_digest(runtime.checkpoint())
            midpoint_pending = pending_at_cut(runtime)
            tail = advance(runtime, end, args.decisions - first['decisions'],
                           stream=stream, replay=True, duplicates=duplicates)
            continuation = dict(checked=True, at=cut, pending=midpoint_pending, live=tail)
    world = runtime.world
    world.validate()
    state = world.state
    last = state['now']
    post = state['events'][index:]
    report = dict(schema='interaction-validation/0.6.3', source=scorer.source, model=scorer.identity,
                  driver=driver, initial_world_sha256=setup['world_sha256'], first_at=start,
                  last_at=last, elapsed_seconds=last-start, horizon=args.seconds, full_horizon=last == end,
                  stop='horizon' if last == end else 'decision_cap', decisions=first['action_rows']+tail['action_rows'],
                  wall_seconds=perf_counter()-started, event_start=index, events=Counter(e['kind'] for e in post),
                  trace_file=trace.name,
                  pending_at_cut=pending_at_cut(runtime))
    v62.save(runtime, path / 'final.json.gz', driver)
    final_hash = streamed_digest(runtime.checkpoint())
    with (path / 'timeline.jsonl').open('x', encoding='utf-8') as stream:
        report['measured'] = v62.timeline(trace, state['events'], report, output=stream)
    refs = setup['references']
    report['teaching'] = teaching_outcomes(state, post, refs)
    if 'claim' in refs:
        report['loan_evidence'] = loan_outcomes(refs, post, state, trace)
    report['duplicate_rejections'] = dict(count=sum(len(item['attempts']) for item in duplicates.values()),
                                          distinct_requests=len(duplicates), records=list(duplicates.values()))
    del runtime, world, state, post
    if continuation['checked']:
        restored = module.MindRuntime.restore(v62.read_save(mid), scorer)
        initial_equal = streamed_digest(restored.checkpoint()) == midpoint_hash
        observed = advance(restored, end, args.decisions - first['decisions'], replay=True)
        restored.world.validate()
        restored_hash = streamed_digest(restored.checkpoint())
        continuation.update(round_trip_equal=initial_equal, restored=observed, trace_equal=observed == tail,
                            live_final_sha256=final_hash, restored_final_sha256=restored_hash,
                            final_equal=restored_hash == final_hash)
        continuation['equal'] = initial_equal and observed == tail and restored_hash == final_hash
    report['continuation'] = continuation
    if module.binding() != driver:
        raise ValueError('execution source changed during validation')
    v62.write_json(path / 'report.json', report)
    return report


def comparison(baseline, candidate):
    for key in ('initial_world_sha256', 'first_at', 'horizon'):
        if baseline[key] != candidate[key]:
            raise ValueError(f'matched runs differ in {key}')
    if not baseline['full_horizon'] or not candidate['full_horizon']:
        return dict(comparable=False, reason='incomplete_simulated_horizon')

    def measures(report):
        measured = report['measured']
        return dict(paid_lessons=measured['paid_teaching']['paid_completed'],
                    tuition_transferred=report['teaching']['tuition_transferred'],
                    learned_skills=measured['paid_teaching']['skill_learned'],
                    loan_verifications=len(report.get('loan_evidence', {}).get('verifications', ())),
                    linked_loan_actions=len(report.get('loan_evidence', {}).get('post_verification_actions', ())),
                    evidence_backed_loan_actions=report.get('loan_evidence', {}).get('evidence_backed_actions', 0),
                    duplicate_rejections=report['duplicate_rejections']['count'],
                    actors_with_goal_progress=measured['goal_progress']['actors'],
                    goals_with_progress=measured['goal_progress']['distinct_goals'])

    a, b = measures(baseline), measures(candidate)
    return dict(comparable=True, v62=a, v63=b, v63_minus_v62={key: b[key]-a[key] for key in a})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline-only', action='store_true', help='run without importing the v6.3 runtime')
    parser.add_argument('--baseline-run', action='append', type=Path, default=[],
                        help='reuse a completed matched v6.2 case from an earlier run directory')
    parser.add_argument('--case', action='append', choices=CASES, help='repeat to select cases (default: all)')
    parser.add_argument('--output', type=Path, required=True, help='new directory, e.g. logs/evaluate-v63')
    parser.add_argument('--model', type=Path, default=MODEL, help='base v5.5 model manifest')
    parser.add_argument('--weights', type=Path, default=WEIGHTS, help='trained v6.2 weight manifest')
    parser.add_argument('--seed', type=int, help='override the fixed seed for each selected case')
    parser.add_argument('--count', type=int, default=4)
    parser.add_argument('--seconds', type=int, default=5400, help='fixed simulated span per arm')
    parser.add_argument('--decisions', type=int, default=15000, help='safety cap per arm; capped runs are incomplete')
    parser.add_argument('--idle-review-seconds', type=int, default=900)
    args = parser.parse_args(argv)
    if (not 4 <= args.count <= 32 or not 2 <= args.seconds <= 365*v62.DAY or args.decisions < 1
            or not 300 <= args.idle_review_seconds <= 3600 or (args.seed is not None and args.seed < 0)):
        parser.error('invalid validation bounds')
    if args.output.exists():
        parser.error('--output must be a new directory')
    if not args.baseline_only:
        try:
            candidate = import_module(V63_RUNTIME)
        except ModuleNotFoundError as error:
            if error.name != V63_RUNTIME:
                raise
            parser.error('v6.3 runtime is unavailable; use --baseline-only')

    import torch
    from prototype.npc_policy.checkpoint_v62 import TRAINED, load
    from prototype.shared_world import cultivation_runtime_v62 as baseline

    torch.set_num_threads(1)
    if __name__ == '__main__':
        torch.set_num_interop_threads(1)
    scorer = load(args.model, args.weights)
    if scorer.source != TRAINED:
        raise ValueError('baseline requires trained v6.2 weights')
    baseline_identity = scorer.identity
    args.output.mkdir(parents=True, exist_ok=False)
    cases = {}
    for name in dict.fromkeys(args.case or CASES):
        seed, variant = CASES[name]
        if args.seed is not None:
            seed = args.seed
        world = v62.fixture(baseline.SocialWorld, args.count, seed, variant)
        setup = dict(prepare(world, name), variant=variant, seed=seed, count=args.count)
        path = args.output / name
        path.mkdir()
        v62.write_json(path / 'prehistory.json', setup)
        cases[name] = (world, setup)
    results = {}
    for name, (world, setup) in cases.items():
        path = args.output / name / 'v62'
        print(f'{name} v62', flush=True)
        prior = next((root / name / 'v62' / 'report.json' for root in args.baseline_run
                      if (root / name / 'v62' / 'report.json').is_file()), None)
        if prior:
            report = json.loads(prior.read_text(encoding='utf-8'))
            if (report['model'] != scorer.identity or report['driver'] != baseline.binding()
                    or report['initial_world_sha256'] != setup['world_sha256']
                    or report['first_at'] != setup['first_at'] or report['horizon'] != args.seconds
                    or not report['full_horizon'] or not report['continuation'].get('equal')):
                raise ValueError('reused baseline does not match the current comparison')
            results[name] = dict(v62=dict(report, reused_from=str(prior)))
        else:
            results[name] = dict(v62=run_arm(baseline, scorer, world, setup, path, args))
    del scorer
    if not args.baseline_only:
        scorer = candidate.load(args.model, args.weights)
        if scorer.identity == baseline_identity or candidate.binding() == baseline.binding():
            raise ValueError('v6.3 must have its own model and execution identities')
        if scorer.parent_v62 != baseline_identity:
            raise ValueError('v6.3 scorer inherited a different v6.2 checkpoint')
        for name, (world, setup) in cases.items():
            path = args.output / name / 'v63'
            print(f'{name} v63', flush=True)
            results[name]['v63'] = run_arm(candidate, scorer, world, setup, path, args)
            results[name]['comparison'] = comparison(results[name]['v62'], results[name]['v63'])
    verified = all(report['full_horizon'] and report['continuation'].get('equal')
                   for result in results.values() for arm, report in result.items() if arm != 'comparison')
    report_path = args.output / 'report.json'
    v62.write_json(report_path, dict(baseline_only=args.baseline_only, full_spans_and_exact_replay=verified,
                                    model_manifest=str(args.model), weight_manifest=str(args.weights),
                                    cases=results))
    print(report_path)
    return 0 if verified else 1


if __name__ == '__main__':
    raise SystemExit(main())
