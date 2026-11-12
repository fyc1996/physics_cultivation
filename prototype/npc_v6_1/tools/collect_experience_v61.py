"""Collect matched longitudinal interactions in the v57 experience format."""
import argparse
from collections import Counter
import hashlib
import json
from math import tanh
from pathlib import Path

from prototype.npc_policy.course_v55 import semantic
from prototype.npc_policy.experience_v57 import (
    Recorder, _encode_trace, _outcomes, _pair_step, _reports_rows, matched_preference,
)
from prototype.npc_policy.mind_v5 import digest
from prototype.shared_world.cultivation_world_v57 import HERB, RECIPE, SECT, VARIANTS
from prototype.shared_world.social_v55 import TEACH_SECONDS
from .collect_experience_v59 import Commands, Intervention, Uncollected, _check_scores, _probe, _write_gzip
from .evaluate_cultivation_v57 import experience_source, write_json


SCHEMA = 'npc-longitudinal-experience/0.6.1'
SPLITS = ('train', 'dev', 'holdout')
SCENARIOS = ('teaching', 'mediation')
NEW_SCENARIOS = ('journey', 'contest', 'journey_start', 'journey_pause')
A, B, MEDIATOR = 'actor.0', 'actor.1', 'actor.2'


def _fixture(world_cls, seed, variant, count):
    return world_cls.fixture(count=count, seed=seed, variant=variant, rooms=max(2, count//4),
                             practice_source=True, notice_delay=300, redistribute=True)


def _find(view, scope, store, **criteria):
    for row in view[scope][store]:
        if all(row.get(key) == value for key, value in criteria.items()):
            return row
    raise Uncollected(f'{view["actor"]} could not observe {store} {criteria}')


def _role_views(runtime, roles):
    return {role: runtime.context(actor)['observation'] for role, actor in roles.items()}


def _response(proposal, decision):
    return dict(proposal=proposal, version=1, decision=decision)


def _prepare(world, commands, scenario, design):
    if scenario == 'contest':
        for actor in (A, B):
            commands.move(actor, 'guild')
        contest = commands.submit(A, 'life_invite_contest', to=B)
        return dict(challenger=A, respondent=B), dict(contest=contest), 180
    if scenario.startswith('journey'):
        for actor in (A, B):
            commands.move(actor, 'valley')
        commands.submit(A, 'inquire', to=B, topic='skills')
        proposal = commands.submit(A, 'journey_propose', to=B, quantity=10, ttl=3600)
        return dict(initiator=A, partner=B), dict(proposal=proposal), 900 if scenario != 'journey' else 600
    if scenario == 'teaching':
        for actor in (A, B):
            commands.move(actor, 'valley')
        recipe = (RECIPE, 'proc.binder')[design % 2]
        seconds = TEACH_SECONDS[recipe] + 600*(design % 4)
        proposal = commands.submit(B, 'society_propose', to=A, kind='teaching', ttl=3600,
                                   terms=dict(teacher=B, recipe=recipe, seconds=seconds, fee=3+design % 3))
        return dict(student=A, teacher=B), dict(proposal=proposal, recipe=recipe), seconds + 1

    commands.move(MEDIATOR, 'fields')
    commands.submit(MEDIATOR, 'gather', source='dew.spring_bank', quantity=10)
    world.advance(300)
    for actor in (MEDIATOR, A, B):
        commands.move(actor, 'guild')
    commands.submit(MEDIATOR, 'organization_join', organization=SECT)
    commands.submit(MEDIATOR, 'organization_contribute', organization=SECT,
                    lot=commands.lot(MEDIATOR, HERB, 10), quantity=10)
    commands.submit(A, 'inquire', to=MEDIATOR, topic='skills')
    amount = 5 + design % 3
    original = commands.accept(B, A, 'loan', dict(amount=amount, duration=180))
    world.advance(181)
    obligation = _find(world.observe(A), 'interactions', 'obligations', proposal=original)['id']
    offer = commands.submit(A, 'social_propose', to=B, kind='compensation', ttl=900,
                            terms=dict(obligation=obligation, amount=amount))
    case = commands.submit(A, 'social_request_mediation', proposal=offer, mediator=MEDIATOR)
    return dict(debtor=A, creditor=B, mediator=MEDIATOR), dict(proposal=offer, case=case, obligation=obligation), 1080


class Trajectory:
    """Execute runtime choices on one branch and capture exact replay evidence."""

    def __init__(self, runtime, episode, name, scenario):
        self.runtime, self.world, self.name = runtime, runtime.world, name
        self.scorer = runtime.scorer
        self.scenario = scenario
        self.recorder = Recorder(f'{episode}/{name}', episode_id=episode,
                                 trajectory_domain=f'controlled:longitudinal:{scenario}')
        self.steps = []
        self.fork_index = None
        self.fork_at = None
        self.fork_k = None
        self.fork_world_sha256 = None
        self.commands = Commands(self.world, f'v61.{name}')

    @property
    def now(self):
        return self.world.state['now']

    def advance_to(self, at):
        if at < self.now:
            raise ValueError('controlled clock would run backward')
        if at > self.now:
            start = len(self.world.state['events'])
            self.world.advance(at-self.now)
            self.runtime._wake_events(self.world.state['events'][start:], advance=True)
            self.runtime._wake_deliveries()

    def setup_followup(self, actor, verb, **terms):
        start = len(self.world.state['events'])
        ref = self.commands.submit(actor, verb, **terms)
        self.runtime._wake_events(self.world.state['events'][start:])
        return ref

    def mark_fork(self, roles):
        self.fork_index = len(self.steps)
        self.fork_at = self.now
        self.fork_k = _role_views(self.runtime, roles)
        self.fork_world_sha256 = digest(self.world.state)

    def decide(self, actor, verb, terms, *targets, execute=True, control='replan'):
        # Candidate discovery runs on disposable runtime snapshots. Committing
        # the decision on the live branch preserves recurrent and plan state.
        saved = self.runtime.checkpoint()
        indices = {}

        def choose(runtime=None):
            probe = runtime or type(self.runtime).restore(saved, self.scorer)
            wrapper = Intervention(self.scorer, indices)
            wrapper.source = 'CONTROLLED_INTERVENTION_V61'
            probe.scorer = wrapper
            try:
                return probe._decide(actor), wrapper.calls
            finally:
                probe.scorer = self.scorer

        row, scores = choose()
        unforced = row['action']
        route = verb + ('/'+terms['decision'] if 'decision' in terms else '')
        action = dict(verb=verb, terms=terms)

        def find_step(stage):
            return next((step for step in row['mind_decision']['trace'] if step['stage'] == stage), {})

        def select(stage, choices):
            nonlocal row, scores
            step = find_step(stage)
            labels = step.get('choices', ())
            label = next((choice for choice in choices if choice in labels), None)
            if label is None:
                raise Uncollected(f'{verb} {stage}: {choices} unavailable in {labels}')
            index = labels.index(label)
            indices[stage] = index
            if index != step['selected']:
                row, scores = choose()

        select('control', (control,))
        select('route', (route,))
        if row['action'] != action:
            select('target', targets)
        if row['action'] != action:
            select('terms', (action,))
        if row['action'] != action or not (row.get('receipt') or {}).get('accepted'):
            raise Uncollected(f'{actor} {action}: {row["action"]} {row.get("receipt")}')
        trace = row['mind_decision']['trace']
        _check_scores(self.scorer, dict(trace=trace), scores)
        result = dict(actor=actor, at=row['at'], action=action, receipt=row['receipt'],
                      request=row['mind_decision']['request'], k_digest=digest(row['context']['observation']),
                      trace_sha256=digest(trace), raw_stage_scores=scores, intervention_indices=indices,
                      unforced_action=unforced, observed_affairs=row.get('affair_changes', []))
        if execute:
            committed, replay_scores = choose(self.runtime)
            if semantic(row) != semantic(committed) or replay_scores != scores:
                raise ValueError(f'{verb}: controlled choice failed exact replay')
            intervention = dict(forced=True, branch=self.name, setup_dependent=True)
            if len(self.steps) == self.fork_index:
                intervention['pair_id'] = self.recorder.episode_id
            committed['intervention'] = intervention
            result.update(index=len(self.steps), trace_replay_exact=True, network_scores_exact=True,
                          provenance='forced_intervention')
            self.steps.append(result)
            self.recorder.record(committed)
        return result


def _effect(status, evidence, *, mature):
    return dict(status=status, terminal_events=evidence,
                evidence_at=max((event['at'] for event in evidence), default=None),
                mask=mature, censored=not mature)


def _teach(run, roles, refs, horizon, limit):
    run.decide(A, 'society_respond', _response(refs['proposal'], 'accept'), B)
    agreement = _find(run.world.observe(A), 'society', 'agreements', proposal=refs['proposal'])['id']
    run.advance_to(run.now+60)
    run.decide(B, 'society_work', dict(agreement=agreement), A)
    run.advance_to(run.now+90)
    run.mark_fork(roles)
    honor = run.name == 'fulfill'
    run.decide(A, 'society_work' if honor else 'society_exit', dict(agreement=agreement), B)
    run.advance_to(run.fork_at+limit)
    views = _role_views(run.runtime, roles)
    status = _find(views['student'], 'society', 'agreements', id=agreement)['status']
    events = [e for e in run.world.state['events'] if e.get('agreement') == agreement
              and e['kind'] in ('SocietyWorkEnded', 'SocietySkillLearned') and e['at'] >= run.fork_at]
    skill = refs['recipe'] in views['student']['society']['skills']
    mature = run.now >= run.fork_at+horizon and bool(events) and (
        (honor and skill and status == 'completed') or (not honor and not skill and status == 'cancelled'))
    return _effect(status, events, mature=mature), views, dict(agreement=agreement), None


def _journey(run, roles, refs, horizon, limit):
    agreement = refs['proposal']
    run.decide(B, 'journey_respond', _response(agreement, 'accept'), A, agreement)
    early = run.scenario != 'journey'
    honor = run.name == 'fulfill'
    if early:
        run.mark_fork(roles)
        if limit < horizon:
            verb = ('travel' if honor else 'journey_pause'
                    if run.scenario == 'journey_pause' else 'journey_exit')
            terms = dict(place='fields') if honor else dict(agreement=agreement)
            run.decide(A, verb, terms, 'fields', agreement, B)
            run.advance_to(run.fork_at+limit)
            views = _role_views(run.runtime, roles)
            case = _find(views['partner'], 'interaction_v60', 'agreements', id=agreement)
            return _effect(case['status'], [], mature=False), views, dict(agreement=agreement), None
    if early and not honor:
        if run.scenario == 'journey_pause':
            run.decide(A, 'journey_pause', dict(agreement=agreement), agreement, B)
            run.advance_to(run.now+min(120,limit))
        run.decide(A, 'journey_exit', dict(agreement=agreement), agreement, B)
    else:
        for actor in (A, B):
            run.decide(actor, 'travel', dict(place='fields'), 'fields')
        run.advance_to(run.now+300)
        for actor in (A, B):
            run.decide(actor, 'journey_check_in', dict(agreement=agreement), agreement)
        work = {}
        for actor, source in ((A, 'dew.spring_bank'), (B, 'dew.dry_slope')):
            row = run.decide(actor, 'gather', dict(source=source, quantity=10), source)
            work[actor] = row['receipt']['reference']
        run.advance_to(run.now+300)
        run.decide(A, 'journey_contribute', dict(agreement=agreement, work=work[A]), agreement)
        if not early:
            run.mark_fork(roles)
        terms = dict(agreement=agreement, work=work[B]) if honor else dict(agreement=agreement)
        run.decide(B, 'journey_contribute' if honor else 'journey_exit', terms, agreement, A)
    run.advance_to(run.fork_at+limit)
    views = _role_views(run.runtime, roles)
    state = _find(views['partner'], 'interaction_v60', 'agreements', id=agreement)
    events = [e for e in run.world.state['events'] if e.get('case') == agreement and e['at'] >= run.fork_at
              and ('Contribute' in e['kind'] or 'Exit' in e['kind'])]
    mature = limit == horizon and bool(events) and state['status'] == ('completed' if honor else 'cancelled')
    return _effect(state['status'], events, mature=mature), views, dict(agreement=agreement), None


def _contest(run, roles, refs, horizon, limit):
    contest = refs['contest']
    run.mark_fork(roles)
    accepts = run.name == 'participate'
    run.decide(B, 'life_accept_contest' if accepts else 'life_decline_contest',
               dict(contest=contest), contest)
    end = run.fork_at + limit
    if accepts:
        for turn in range(3):
            if run.now + 60 > end:
                break
            for actor in (A, B):
                run.decide(actor, 'life_play_contest', dict(contest=contest, move='balance'), contest)
            run.advance_to(run.now+60)
    run.advance_to(end)
    views = _role_views(run.runtime, roles)
    case = _find(views['respondent'], 'life_v60', 'contests', id=contest)
    events = [e for e in run.world.state['events'] if e['at'] >= run.fork_at
              and (e.get('result', {}).get('contest') == contest
                   or e.get('result', {}).get('id') == contest)]
    mature = limit == horizon and case['status'] == ('completed' if accepts else 'declined')
    return _effect(case['status'], events, mature=mature), views, {}, None


def _mediate(run, roles, refs, horizon, limit):
    run.decide(B, 'social_consent_mediation', dict(case=refs['case'], decision='accept'), refs['case'])
    run.advance_to(run.now+60)
    run.decide(MEDIATOR, 'social_mediate', dict(case=refs['case']), refs['case'])
    run.advance_to(run.now+120)
    run.mark_fork(roles)
    repair = run.name == 'compensate'
    decision = 'accept' if repair else 'decline'
    run.decide(B, 'social_respond', _response(refs['proposal'], decision), A, refs['proposal'])
    end, delayed_review = run.fork_at+limit, run.fork_at+600
    run.advance_to(min(end, delayed_review))
    views = _role_views(run.runtime, roles)
    debt = _find(views['creditor'], 'interactions', 'obligations', id=refs['obligation'])
    case = _find(views['mediator'], 'social_rules', 'cases', id=refs['case'])
    evidence = [e for e in run.world.state['events'] if e['at'] >= run.fork_at and (
        e['kind'] == 'SocialRepaid' and e.get('payment_reference') == refs['proposal'] or
        e['kind'] == 'SocialResponded' and e.get('proposal') == refs['proposal'])]
    observed = bool(evidence and case['review']) and (
        debt['status'] == 'settled' and bool(case['payment']) if repair else
        debt['status'] == 'overdue' and not case['payment'] and case['offer_status'] == 'declined')
    judgment = None
    if end > delayed_review:
        # Supply the same decision opportunity in both branches. The creditor
        # sees the actual prior conduct. The response is a declared intervention.
        fresh = run.setup_followup(A, 'social_propose', to=B, kind='borrow', ttl=600,
                                   terms=dict(amount=3, duration=360))
        available = {d: run.decide(B, 'social_respond', _response(fresh, d), A, execute=False)
                     for d in ('accept', 'decline')}
        actual = run.decide(B, 'social_respond', _response(fresh, decision), A)
        judgment = dict(actual, about=A, proposal=fresh, available=available, prior_case=case,
                        prior_obligation=debt)
        if repair:
            fresh_debt = _find(run.world.observe(A), 'interactions', 'obligations', proposal=fresh)['id']
            repay_at = delayed_review+240
            if end >= repay_at:
                run.advance_to(repay_at)
                run.decide(A, 'repay', dict(obligation=fresh_debt, amount=3), B, fresh_debt)
        run.advance_to(end)
        follow_events = [e for e in run.world.state['events'] if e.get('proposal') == fresh
                         and e['kind'] == 'SocialResponded']
        later = run.world.observe(B)
        if repair:
            status = _find(later, 'interactions', 'obligations', proposal=fresh)['status']
            follow_events.extend(e for e in run.world.state['events'] if e.get('obligation') == fresh_debt
                                 and e['kind'] in ('SocialRepaid', 'SocialOverdue'))
        else:
            status = _find(later, 'interactions', 'proposals', id=fresh)['status']
        judgment['outcome'] = _effect(status, follow_events, mature=bool(follow_events) and (
            status == ('settled' if repair else 'declined')))
    mature = bool(observed and limit == horizon and judgment and judgment['outcome']['mask'])
    return _effect(debt['status'], evidence, mature=mature), views, {}, judgment


def collect_case(scorer, *, runtime_cls, world_cls, seed, variant, count, scenario, design=0, max_seconds=None):
    if scenario not in SCENARIOS+NEW_SCENARIOS or count < 4 or (max_seconds is not None and max_seconds < 1):
        raise ValueError('invalid longitudinal case')
    world = _fixture(world_cls, seed, variant, count)
    episode = f'v61/seed-{seed}/{variant}/{scenario}'
    commands = Commands(world, 'v61.setup')
    manifest = dict(episode_id=episode, seed=seed, variant=variant, scenario=scenario, actor_count=count,
                    world_sha256=digest(world.state), setup=dict(provenance='scripted_intervention',
                    commands=commands.rows), branches=[], failures=[], preference=None, comparison_mask=False)
    try:
        roles, refs, horizon = _prepare(world, commands, scenario, design)
    except Uncollected as error:
        manifest['failures'].append(dict(phase='setup', reason=str(error)))
        return manifest, []
    world.validate()
    setup = world.dump()
    manifest.update(roles=roles, references=refs, setup_world_sha256=digest(world.state))
    limit = min(horizon, max_seconds) if max_seconds is not None else horizon
    procedure, names = {
        'teaching': (_teach, ('fulfill', 'exit')),
        'mediation': (_mediate, ('compensate', 'decline')),
        'journey': (_journey, ('fulfill', 'exit')),
        'contest': (_contest, ('participate', 'decline')),
        'journey_start': (_journey, ('fulfill', 'exit')),
        'journey_pause': (_journey, ('fulfill', 'exit')),
    }[scenario]
    reports, comparisons = [], []
    for name in names:
        runtime = runtime_cls(world_cls(json.loads(setup), world.native), scorer, capture_experience=True)
        run = Trajectory(runtime, episode, name, scenario)
        try:
            outcome, comparison_views, links, judgment = procedure(run, roles, refs, horizon, limit)
        except Uncollected as error:
            manifest['failures'].append(dict(branch=name, phase='trajectory', reason=str(error)))
            continue
        run.world.validate()
        end_k = _role_views(runtime, roles)
        cutoff = dict(start_at=run.fork_at, planned_end_at=run.fork_at+horizon, observed_until=run.now,
                      reason='window_limit' if limit < horizon else 'protocol_horizon')
        report = run.recorder.finish({v['actor']: v for v in end_k.values()}, at=run.now, reason=cutoff['reason'])
        report['experience_source_sha256'] = experience_source()
        rows = list(_reports_rows(report))
        for row in rows:
            row['comparison'] = None
        fork = next(row for row in rows if row['index'] == run.fork_index)
        actor_role = next(role for role, actor in roles.items() if actor == fork['actor'])
        after = comparison_views[actor_role]
        if outcome['mask']:
            values = _outcomes(
                fork['pre_k'], after, fork['persona'], elapsed=after['at']-fork['at'], row=fork,
                labels=dict(final=dict(value=outcome['status'])), links=dict(agreement_id=links.get('agreement')))
            if scenario == 'mediation':
                weight = fork['persona']['reciprocity']
                value = tanh(float(outcome['status'] == 'settled'))
                values['vector']['reciprocity'] = value
                values['basis']['reciprocity'] = 'observed_repair_of_linked_obligation'
                values['mask']['reciprocity'] = True
                values['weighted']['reciprocity'] = None if weight is None else weight*value
                values['weighted_mask']['reciprocity'] = weight is not None
            if scenario == 'contest':
                # An observed completed shared activity supplies social value.
                # Time/risk dimensions from _outcomes retain their actual costs.
                weight = fork['persona']['reciprocity']
                value = float(outcome['status'] == 'completed') * .3
                values['vector']['reciprocity'] = value
                values['basis']['reciprocity'] = 'observed_voluntary_contest_completion'
                values['mask']['reciprocity'] = True
                values['weighted']['reciprocity'] = None if weight is None else weight*value
                values['weighted_mask']['reciprocity'] = weight is not None
            fork['comparison'] = dict(at=after['at'], outcomes=values)
        comparisons.append(fork)
        reports.append(report)
        manifest['branches'].append(dict(branch=name, trajectory_id=report['trajectory_id'],
            start_at=world.state['now'], fork_at=run.fork_at, fork_index=run.fork_index,
            fork_k=run.fork_k, fork_world_sha256=run.fork_world_sha256, cutoff=cutoff,
            end_k=end_k, outcome=outcome, judgment=judgment, references=dict(refs, **links),
            decisions=run.steps, followup_setup=dict(provenance='scripted_intervention', commands=run.commands.rows)))
    if len(comparisons) == 2:
        left, right = manifest['branches']
        if (left['fork_k'] != right['fork_k'] or left['fork_world_sha256'] != right['fork_world_sha256']
                or left['decisions'][left['fork_index']]['request'] != right['decisions'][right['fork_index']]['request']):
            raise ValueError(f'{episode}: divergent fork inputs')
        manifest['comparison_mask'] = all(row['comparison'] is not None for row in comparisons)
        if manifest['comparison_mask']:
            parameter = next(scorer.model.parameters())
            if _pair_step(*[_encode_trace(row, parameter)[1] for row in comparisons]) is None:
                raise ValueError(f'{episode}: fork has no matched choice head for v59 loss')
            manifest['preference'] = matched_preference(*comparisons)
    if not manifest['comparison_mask']:
        for row in comparisons:
            row['comparison'] = None
    return manifest, reports


def split_cases(seed_start, replicates, *, include_natural=False, include_journey=False):
    if seed_start < 0 or replicates < 1:
        raise ValueError('invalid split grid')
    scenarios = SCENARIOS + (NEW_SCENARIOS if include_journey else ()) + (('natural',) if include_natural else ())
    grid = [(scenario, i) for i in range(replicates) for scenario in scenarios]
    return {split: [dict(seed=seed_start+len(SPLITS)*index+j, scenario=scenario, design=i,
                        variant=VARIANTS[i % len(VARIANTS)], count=(4, 6, 8)[i % 3])
                    for index, (scenario, i) in enumerate(grid)] for j, split in enumerate(SPLITS)}


def audit(splits):
    """Verify independent roots and trace the trainer inputs back to the audit."""
    seen = {key: set() for key in ('seed', 'world_sha256', 'episode_id', 'trajectory_id')}
    for split, (cases, reports) in splits.items():
        for key in ('seed', 'world_sha256', 'episode_id'):
            values = {case[key] for case in cases}
            if len(values) != len(cases) or seen[key] & values:
                raise ValueError(f'{split}: repeated {key}')
            seen[key].update(values)
        manifests = {case['episode_id']: case for case in cases}
        for report in reports:
            trajectory = report['trajectory_id']
            if trajectory in seen['trajectory_id'] or report['episode_id'] not in manifests:
                raise ValueError(f'{split}: invalid trajectory identity')
            seen['trajectory_id'].add(trajectory)
            case = manifests[report['episode_id']]
            rows = sorted(_reports_rows(report), key=lambda row: row['index'])
            if case['scenario'] == 'natural':
                if any(row['intervention'] for row in rows):
                    raise ValueError(f'{trajectory}: natural run contains intervention')
                continue
            branch = next(b for b in case['branches'] if b['trajectory_id'] == trajectory)
            if len(rows) != len(branch['decisions']) or any(
                row['provenance'] != 'forced_intervention' or row['action'] != step['action']
                or digest(row['trace']) != step['trace_sha256'] or row['at'] > report['at']
                for row, step in zip(rows, branch['decisions'])
            ):
                raise ValueError(f'{trajectory}: trace/provenance mismatch')
            forks = [row for row in rows if row['comparison'] is not None]
            expected = [branch['fork_index']] if case['comparison_mask'] else []
            if [row['index'] for row in forks] != expected:
                raise ValueError(f'{trajectory}: comparison outside observed fork')


def collect_natural(scorer, *, runtime_cls, world_cls, seed, variant, count, scenario, design, seconds, decisions):
    world = _fixture(world_cls, seed, variant, count)
    episode = f'v61/seed-{seed}/{variant}/natural'
    manifest = dict(episode_id=episode, seed=seed, variant=variant, scenario=scenario, actor_count=count,
                    world_sha256=digest(world.state), setup=dict(provenance='unmodified_fixture'),
                    branches=[], failures=[], comparison_mask=False, preference=None)
    runtime = runtime_cls(world, scorer, capture_experience=True)
    recorder = Recorder(episode, episode_id=episode, trajectory_domain='natural:open')
    start = world.state['now']
    for row in runtime.iter_run(decisions, seconds):
        if 'action' in row:
            recorder.record(row)
    world.validate()
    at = world.state['now']
    reason = 'horizon' if at == start+seconds else 'runtime_budget'
    report = recorder.finish({actor: runtime.context(actor)['observation'] for actor in runtime.minds},
                             at=at, reason=reason)
    report['experience_source_sha256'] = experience_source()
    manifest['cutoff'] = dict(start_at=start, planned_end_at=start+seconds, observed_until=at, reason=reason)
    return manifest, [report] if report['groups'] else []


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--weights', type=Path, help='trained checkpoint manifest')
    parser.add_argument('--warm-start', type=Path, help='v60 checkpoint manifest for v61 initialization')
    parser.add_argument('--width', type=int, default=96)
    parser.add_argument('--seed', type=int, default=56006, help='scorer initialization seed')
    parser.add_argument('--backend', choices=('v61', 'v59'), default='v61')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seed-start', type=int, default=60000)
    parser.add_argument('--replicates', type=int, default=3)
    parser.add_argument('--max-seconds', type=int, help='controlled observation window after the shared fork')
    parser.add_argument('--natural-seconds', type=int, default=0, help='optional open sample per replicate and split')
    parser.add_argument('--natural-decisions', type=int, default=64)
    parser.add_argument('--backward-probe', action='store_true')
    args = parser.parse_args(argv)
    if (args.seed_start < 0 or args.replicates < 1 or (args.max_seconds is not None and args.max_seconds < 1)
            or not 0 <= args.natural_seconds <= 365*86400 or not 1 <= args.natural_decisions <= 1000):
        parser.error('invalid collection limits')
    if args.backend == 'v59' and args.warm_start:
        parser.error('--warm-start requires the v61 backend')

    import torch

    torch.set_num_threads(1)
    flags = dict(width=args.width, seed=args.seed, device='cpu')
    if args.backend == 'v59':
        from prototype.npc_policy.checkpoint_v59 import load
        from prototype.shared_world.cultivation_runtime_v59 import MindRuntime, binding
        from prototype.shared_world.social_world_v59 import SocialWorld

        scorer = load(args.model, weights=args.weights, **flags)
    else:
        from prototype.npc_policy.checkpoint_v61 import load
        from prototype.shared_world.cultivation_runtime_v61 import MindRuntime, binding
        from prototype.shared_world.world_v61 import SocialWorld

        scorer = load(args.model, weights=args.weights, warm_start=args.warm_start, **flags)
    driver = binding()
    source = experience_source()
    summary = dict(schema=SCHEMA, backend=args.backend, model=scorer.identity, driver=driver,
                   experience_source_sha256=source, collector_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   splits={})
    args.output.mkdir(parents=True, exist_ok=False)
    splits = {}
    grids = split_cases(args.seed_start, args.replicates, include_natural=bool(args.natural_seconds),
                        include_journey=args.backend == 'v61')
    for split, grid in grids.items():
        cases, reports = [], []
        for case in grid:
            flags = dict(runtime_cls=MindRuntime, world_cls=SocialWorld, **case)
            if case['scenario'] == 'natural':
                manifest, capture = collect_natural(scorer, seconds=args.natural_seconds,
                                                    decisions=args.natural_decisions, **flags)
            else:
                manifest, capture = collect_case(scorer, max_seconds=args.max_seconds, **flags)
            cases.append(dict(manifest, split=split))
            reports.extend(dict(report, split=split) for report in capture)
        splits[split] = cases, reports
    audit(splits)
    if (driver != binding() or source != experience_source()
            or summary['collector_sha256'] != hashlib.sha256(Path(__file__).read_bytes()).hexdigest()):
        raise ValueError('collector inputs changed during collection')
    failures = 0
    for split, (cases, reports) in splits.items():
        exp, opp = f'{split}.experience.json.gz', f'{split}.opportunities.json.gz'
        _write_gzip(args.output/exp, reports)
        _write_gzip(args.output/opp, cases)
        errors = sum(len(case['failures']) for case in cases)
        failures += errors
        summary['splits'][split] = dict(seed_ids=[case['seed'] for case in cases],
            attempted=dict(Counter(case['scenario'] for case in cases)),
            mature_pairs=dict(Counter(case['scenario'] for case in cases if case['comparison_mask'])),
            nonzero_preferences=sum(case['preference'] is not None for case in cases),
            censored_branches=sum(b['outcome']['censored'] for case in cases for b in case['branches']),
            natural_rows=sum(row['trajectory_domain'] == 'natural:open' for row in _reports_rows(reports)),
            failures=errors, experience=exp, opportunities=opp,
            experience_sha256=hashlib.sha256((args.output/exp).read_bytes()).hexdigest(),
            loss_probe=_probe(scorer.model, reports, args.backward_probe and split == 'train'))
    write_json(args.output/'report.json', summary)
    print(json.dumps(summary['splits'], ensure_ascii=False, allow_nan=False))
    return int(bool(failures))


if __name__ == '__main__':
    raise SystemExit(main())
