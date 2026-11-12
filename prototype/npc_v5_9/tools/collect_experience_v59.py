"""Collect independent, controlled outcome pairs with the v59 runtime and v57 loss format."""
import argparse
from collections import Counter
from dataclasses import dataclass
import gzip
import hashlib
import json
from math import tanh
from pathlib import Path

import numpy as np

from prototype.npc_policy.course_v55 import semantic
from prototype.npc_policy.experience_v57 import Recorder, _encode_trace, _outcomes, _step_logits, matched_preference, training_loss
from prototype.npc_policy.mind_v5 import digest
from prototype.shared_world.cultivation_world_v57 import HERB, RECIPE, SCROLL, VARIANTS
from .evaluate_cultivation_v57 import experience_source, write_json


SCHEMA = 'npc-outcome-comparisons/0.5.9'
SCENARIOS = ('wait_travel', 'wait_study', 'verify_poor', 'verify_good', 'exit_teacher',
             'exit_student', 'exit_coop_initiator', 'exit_coop_recipient')
SOCIAL_SCENARIOS = ('verify_loan_shortfall', 'verify_loan_funded')
LEARNER, MAKER = 'actor.0', 'actor.1'


class Uncollected(ValueError):
    """The declared opportunity could not be collected through the authority."""


@dataclass(frozen=True)
class Choice:
    verb: str
    terms: dict
    target: str = 'self'
    control: str = 'replan'

    @property
    def route(self):
        decision = self.terms.get('decision')
        return f'{self.verb}/{decision}' if decision else self.verb

    def matches(self, action):
        return action['verb'] == self.verb and (self.verb == 'wait' or action['terms'] == self.terms)


@dataclass(frozen=True)
class Opportunity:
    family: str
    condition: str
    roles: dict
    focal_role: str
    references: dict
    seconds: int
    branches: dict


class Commands:
    """Log scripted setup and continuations separately from model-runtime decisions."""

    def __init__(self, world, scope):
        self.world = world
        self.scope = scope
        self.rows = []

    def attempt(self, actor, verb, **terms):
        cid = f'stage5.{self.scope}.{len(self.rows)+1}'
        receipt = self.world.command(cid, actor, verb, **terms)
        self.rows.append(dict(actor=actor, at=self.world.state['now'], action=dict(verb=verb, terms=terms),
                              receipt=receipt))
        return receipt

    def submit(self, actor, verb, **terms):
        receipt = self.attempt(actor, verb, **terms)
        if not receipt['accepted']:
            raise Uncollected(f'{self.scope} {verb}: {receipt["reason"]}')
        return receipt['reference']

    def move(self, actor, place):
        location = self.world.observe(actor)['society']['location']
        if location != place:
            stops = ('valley', place) if 'valley' not in (location, place) else (place,)
            for stop in stops:
                self.submit(actor, 'travel', place=stop)
                self.world.advance(300)

    def accept(self, author, to, kind, terms, *, channel='social'):
        proposal = self.submit(author, channel+'_propose', to=to, kind=kind, terms=terms, ttl=3600)
        self.submit(to, channel+'_respond', proposal=proposal, version=1, decision='accept')
        return proposal

    def lot(self, actor, item, minimum=1):
        for lot in self.world.observe(actor)['inventory']:
            if lot['item'] == item and lot['quantity'] >= minimum:
                return lot['id']
        raise Uncollected(f'{actor}: no {item} lot with {minimum} units')


def _find(view, scope, store, ref):
    return next((row for row in view.get(scope, {}).get(store, ()) if row['id'] == ref), {})


def _prepare(world, commands, scenario, design):
    roles = dict(explorer=LEARNER)
    if scenario == 'wait_travel':
        place = world.observe(LEARNER)['society']['location']
        destination = 'valley' if place != 'valley' else ('fields', 'guild')[design % 2]
        return Opportunity('waiting', 'travel', roles, 'explorer', dict(place=destination), 300,
                           dict(wait=Choice('wait', {}), travel=Choice('travel', dict(place=destination), destination)))
    if scenario == 'wait_study':
        commands.move(LEARNER, 'guild')
        return Opportunity('waiting', 'learn', dict(student=LEARNER), 'student', dict(scroll=SCROLL), 600,
                           dict(wait=Choice('wait', {}), study=Choice('cultivation_study', dict(scroll=SCROLL), SCROLL)))
    if scenario in SOCIAL_SCENARIOS:
        return _prepare_loan(world, commands, scenario, design)
    if scenario in ('verify_poor', 'verify_good'):
        source = 'dew.dry_slope' if scenario == 'verify_poor' else 'dew.spring_bank'
        commands.move(MAKER, 'guild')
        commands.submit(MAKER, 'cultivation_study', scroll=SCROLL)
        world.advance(600)
        commands.move(MAKER, 'fields')
        for _ in range(5):
            commands.submit(MAKER, 'gather', source=source, quantity=10)
            world.advance(300)
        sample = commands.lot(MAKER, HERB)
        commands.move(MAKER, 'valley')
        commands.move(LEARNER, 'valley')
        fee = 3 + design % 3
        proposal = commands.accept(LEARNER, MAKER, 'service',
                                   dict(recipe=RECIPE, heat='controlled', fee=fee, duration=86400))
        order = next(row for row in world.observe(MAKER)['interactions']['obligations']
                     if row['proposal'] == proposal)
        work = Choice('service_work', dict(obligation=order['id']), order['id'])
        return Opportunity('verification', source, dict(worker=MAKER, customer=LEARNER), 'worker',
                           dict(proposal=proposal, obligation=order['id'], lot=sample, source=source),
                           120+14410, dict(verify=Choice('cultivation_identify', dict(lot=sample), sample), proceed=work))

    commands.move(LEARNER, 'valley')
    coop = scenario.startswith('exit_coop_')
    if coop:
        roles = dict(initiator=LEARNER, recipient=MAKER)
        focal = scenario.removeprefix('exit_coop_')
        for item, quantity in (('res.rice', 2), ('res.clean_water', 1)):
            commands.accept(MAKER, LEARNER, 'gift', dict(lot=commands.lot(MAKER, item, 2*quantity), quantity=quantity))
        baskets = {role: [dict(lot=commands.lot(actor, item, amount), quantity=amount)
                          for item, amount in (('res.rice', 2), ('res.clean_water', 1))]
                   for role, actor in roles.items()}
        terms = dict(recipe='compost', seconds=600, materials=baskets, initiator_units=1+design % 3)
        kind = 'cooperation'
    else:
        roles = dict(teacher=MAKER, student=LEARNER)
        focal = scenario.removeprefix('exit_')
        recipe, seconds = ('proc.binder', 1800) if design % 2 else (RECIPE, 3600)
        terms = dict(teacher=MAKER, recipe=recipe, seconds=seconds, fee=3+design % 3)
        kind = 'teaching'
    proposal = commands.accept(LEARNER, MAKER, kind, terms, channel='society')
    agreement = next(row['id'] for row in world.observe(LEARNER)['society']['agreements']
                     if row['proposal'] == proposal)
    for actor in (LEARNER, MAKER):
        commands.submit(actor, 'society_work', agreement=agreement)
    remaining = 120 + 30*(design % 4)
    world.advance(terms['seconds']-remaining)
    peer = next(actor for role, actor in roles.items() if role != focal)
    return Opportunity('commitment', kind, roles, focal, dict(proposal=proposal, agreement=agreement), remaining,
                       dict(honor=Choice('wait', {}), exit=Choice('society_exit', dict(agreement=agreement), peer, 'interrupt')))


def _prepare_loan(world, commands, scenario, design):
    borrower, lender, beneficiary = LEARNER, MAKER, 'actor.3'
    principal = 12 + design % 3
    funded = scenario == 'verify_loan_funded'
    if funded:
        commands.accept(beneficiary, borrower, 'gift', dict(amount=principal))
    cash = world.observe(borrower)['self']['money']
    claim = commands.submit(borrower, 'claim', to=lender, topic='money', value=cash if funded else cash+principal)
    world.advance(1)
    proof = commands.submit(borrower, 'inform', to=beneficiary, topic='money')
    if any(e['id'] == proof for e in world.observe(lender)['interactions']['evidence']):
        raise ValueError('private proof was visible before disclosure')
    disclosure = commands.submit(borrower, 'social_disclose', to=lender, proof=proof)
    duration = 600 + 60*design
    proposal = commands.submit(borrower, 'social_propose', to=lender, kind='borrow', ttl=3600,
                               terms=dict(amount=principal, duration=duration))
    roles = dict(lender=lender, borrower=borrower, beneficiary=beneficiary)
    refs = dict(proposal=proposal, claim=claim, proof=proof, disclosure=disclosure)
    verify = Choice('social_verify', dict(claim=claim, proof=disclosure), claim)
    proceed = Choice('social_respond', dict(proposal=proposal, version=1, decision='accept'), borrower)
    return Opportunity('social_verification', scenario, roles, 'lender', refs, duration+60,
                       dict(verify=verify, proceed=proceed))


class Intervention:
    """Redirect selected indices while retaining every original network score for audit."""

    source = 'CONTROLLED_INTERVENTION_V59'

    def __init__(self, scorer, indices):
        self.scorer = scorer
        self.indices = indices
        self.calls = []

    def __getattr__(self, key):
        return getattr(self.scorer, key)

    def stage(self, stage, latent, features):
        raw = np.asarray(self.scorer.stage(stage, latent, features))
        self.calls.append((stage, raw.tolist()))
        if stage not in self.indices:
            return raw
        index = self.indices[stage]
        scores = raw.copy()
        if index != int(raw.argmax()):
            scores[index] = np.nextafter(scores.max(), scores.dtype.type(np.inf))
        return scores


def _trace(row):
    return {step['stage']: step for step in row['mind_decision']['trace'] if step['stage'] != 'terms'}


def _decision(factory, scorer, actor, choice):
    """Find the explicit route using the candidates emitted by the runtime itself."""
    indices = {}

    def decide():
        intervention = Intervention(scorer, indices)
        runtime = factory(intervention)
        return runtime, runtime._decide(actor), intervention.calls

    runtime, row, calls = decide()
    for stage, label in (('control', choice.control), ('route', choice.route), ('target', choice.target)):
        step = _trace(row).get(stage)
        if step is None:
            raise Uncollected(f'{choice.verb}: runtime emitted no {stage} choices')
        labels = step['choices']
        if label not in labels:
            if stage == 'target' and choice.matches(row['action']):
                continue
            raise Uncollected(f'{choice.verb}: {label} unavailable at {stage} ({labels})')
        index = labels.index(label)
        indices[stage] = index
        if index != step['selected']:
            runtime, row, calls = decide()
    if not choice.matches(row['action']):
        raise Uncollected(f'{choice.verb}: selected unexpected terms {row["action"]}')
    _, replay, replay_calls = decide()
    if semantic(row) != semantic(replay) or calls != replay_calls:
        raise ValueError('same snapshot and intervention did not replay the exact runtime trace')
    return runtime, row, calls, indices


def _check_scores(scorer, row, originals):
    """Recompute every captured head from the exact tensors consumed by the loss."""
    import torch

    encoded = _encode_trace(row, next(scorer.model.parameters()))
    if encoded is None:
        raise ValueError('runtime trace incompatible with v57 loss')
    data, steps = encoded
    trace = [(row['trace'][0]['stage'], row['trace'][0]['scores']), *originals]
    if len(steps) != len(trace):
        raise ValueError('runtime trace omitted a head call')
    with torch.no_grad():
        latent = scorer.model.condition(data)
        for step, (stage, values) in zip(steps, trace):
            actual = _step_logits(scorer.model, latent, data, step).cpu().tolist()
            if step[0]['stage'] != stage or actual != values:
                raise ValueError(f'{stage} network scores differ from captured tensors')


def _contract(view, refs):
    if 'agreement' in refs:
        return _find(view, 'society', 'agreements', refs['agreement'])
    if 'obligation' in refs:
        return _find(view, 'interactions', 'obligations', refs['obligation'])
    if 'disclosure' in refs:
        return next((row for row in view['interactions']['obligations'] if row['proposal'] == refs['proposal']), {})
    return {}


def _continue(runtime, opportunities, branch, commands, end):
    world, refs, roles = runtime.world, opportunities.references, opportunities.roles
    if opportunities.family == 'social_verification':
        _continue_loan(world, opportunities, branch, commands, end)
    if opportunities.family == 'verification' and branch == 'verify':
        world.advance(min(120, end-world.state['now']))
        assay = world.observe(roles['worker'])['cultivation']['assays'].get(refs['lot'])
        if assay and assay['qualified']:
            commands.submit(roles['worker'], 'service_work', obligation=refs['obligation'])
        elif assay:
            commands.submit(roles['worker'], 'cancel_service', obligation=refs['obligation'])
    if world.state['now'] < end:
        world.advance(end-world.state['now'])
    if opportunities.family == 'verification':
        order = _contract(world.observe(roles['customer']), refs)
        if order.get('status') == 'completed':
            commands.submit(roles['customer'], 'repay', obligation=order['id'], amount=order['remaining'])


def _continue_loan(world, opportunity, branch, commands, end):
    roles, refs = opportunity.roles, opportunity.references
    lender, borrower = roles['lender'], roles['borrower']
    if branch == 'verify':
        matches = [check for check in world.observe(lender)['social_rules']['verifications']
                   if (check['claim'], check['proof']) == (refs['claim'], refs['disclosure'])]
        if len(matches) != 1:
            raise Uncollected('verification result unavailable')
        if end-world.state['now'] < 60:
            return
        world.advance(60)
        decision = 'accept' if matches[0]['outcome'] == 'matches_snapshot' else 'decline'
        commands.submit(lender, 'social_respond', proposal=refs['proposal'], version=1, decision=decision)
        if decision == 'decline':
            return
    obligation = _contract(world.observe(borrower), refs)
    if not obligation:
        raise Uncollected('accepted loan had no obligation')
    # Both branches disburse a funded loan for the same promised remittance.
    # Repayment must come from the borrower's remaining cash.
    principal = obligation['remaining']
    commands.accept(borrower, roles['beneficiary'], 'gift', dict(amount=principal))
    if end >= obligation['due']-1:
        world.advance(obligation['due']-1-world.state['now'])
        receipt = commands.attempt(borrower, 'repay', obligation=obligation['id'], amount=principal)
        if not receipt['accepted'] and receipt['reason'] != 'insufficient_money':
            raise Uncollected(f'loan repayment: {receipt["reason"]}')


def _outcome(opp, branch, record, before, after, events):
    refs = opp.references
    contract = _contract(after, refs)
    linked = set(refs.values()) | {value for key, value in record['links'].items()
                                 if key in ('reference', 'command_id', 'work_id') and value}
    linked.add(contract.get('work'))
    linked.add(contract.get('id'))
    result_events = [event for event in events if (event.get('outcome') is not None or event['kind'] in (
        'SocialServiceCancelled', 'SocialWorkCompleted', 'SocialWorkFailed', 'SocialRepaid', 'SocialOverdue')) and any(
        event.get(key) in linked-{None} for key in ('command_id', 'work', 'obligation', 'agreement', 'proposal'))]
    status, observed = None, None
    if opp.family == 'waiting':
        if 'scroll' in refs:
            observed = refs['scroll'] in after['cultivation']['knowledge']
        else:
            observed = after['society']['location'] == refs['place']
        if branch == 'wait' and after['at']-before['at'] >= opp.seconds:
            status = 'observed_wait'
        elif branch != 'wait' and record['labels']['final']['mask'] and result_events:
            status = record['labels']['final']['value']
    elif opp.family == 'commitment':
        if contract.get('status') in ('completed', 'cancelled', 'failed', 'death') and result_events:
            status = contract['status']
    elif opp.family == 'social_verification':
        proposal = _find(after, 'interactions', 'proposals', refs['proposal'])
        if branch == 'verify' and proposal.get('status') == 'declined' and not proposal.get('obligation'):
            status = 'declined_without_disbursement'
        elif contract.get('status') in ('settled', 'overdue') and result_events:
            status = contract['status']
    else:
        assay = after['cultivation']['assays'].get(refs['lot'])
        if branch == 'verify' and assay and not assay['qualified'] and contract.get('status') == 'cancelled':
            status = 'assay_disqualified'
        elif contract.get('status') in ('completed', 'settled', 'failed') and result_events:
            status = contract['status']
    return dict(status=status, mask=status is not None, censored=status is None, observed_progress=observed,
                references=sorted(linked-{None}), terminal_events=result_events)


def _comparison(opp, row, outcome):
    before, after = row['pre_k'], row['end_k']
    labels = row['labels']
    links = row['links']
    if opp.family == 'commitment':
        labels = dict(final=dict(value=outcome['status']))
        links = dict(agreement_id=opp.references['agreement'])
    values = _outcomes(before, after, row['persona'], elapsed=after['at']-before['at'],
                       row=row, labels=labels, links=links)
    if opp.family == 'verification':
        # The comparison cutoff stays equal. Preparation delays still count when
        # the same commissioned output was actually produced by both routes.
        service = next((event for event in outcome['terminal_events']
                        if event.get('work') == _contract(after, opp.references).get('work')
                        and event.get('work')), None)
        if service:
            elapsed = service['at']-before['at']
            weight = row['persona']['patience']
            value = tanh(-elapsed/86400)
            values['vector']['patience'] = value
            values['weighted']['patience'] = value * weight if weight is not None else None
            values['basis']['patience'] = 'elapsed_to_linked_service_result'
    if opp.family == 'waiting' and 'place' in opp.references:
        key = 'assertiveness'
        value = float(outcome['observed_progress'])
        weight = row['persona'][key]
        values['vector'][key], values['mask'][key] = value, True
        values['basis'][key] = 'observed_arrival_at_comparison_destination'
        values['weighted'][key] = value * weight if weight is not None else None
        values['weighted_mask'][key] = weight is not None
    return dict(at=after['at'], outcomes=values)


def collect_case(scorer, *, runtime_cls, world_cls, seed, variant, count, scenario, design=0, max_seconds=None):
    if scenario not in SCENARIOS+SOCIAL_SCENARIOS or count < 4 or (max_seconds is not None and max_seconds < 1):
        raise ValueError('invalid stage 5 case')
    world = world_cls.fixture(count=count, seed=seed, variant=variant, rooms=max(2, count//4),
                              practice_source=True, notice_delay=300, redistribute=True)
    setup = Commands(world, 'setup')
    episode = f'v59/seed-{seed}/{variant}/{scenario}'
    manifest = dict(episode_id=episode, seed=seed, variant=variant, scenario=scenario, actor_count=count,
                    setup=setup.rows, branches=[], failures=[], comparison_mask=False, preference=None)
    try:
        opp = _prepare(world, setup, scenario, design)
    except Uncollected as error:
        manifest['failures'].append(dict(phase='setup', reason=str(error)))
        return manifest, []
    world.validate()
    snapshot = world.dump()
    manifest['world_sha256'] = hashlib.sha256(snapshot.encode('utf-8')).hexdigest()

    def factory(branch_scorer):
        return runtime_cls(world_cls(json.loads(snapshot), world.native), branch_scorer, capture_experience=True)

    start = world.state['now']
    end = start+min(opp.seconds, max_seconds if max_seconds is not None else opp.seconds)
    actor = opp.roles[opp.focal_role]
    manifest.update(family=opp.family, condition=opp.condition, roles=opp.roles, focal_role=opp.focal_role,
                    references=opp.references, start_at=start, cutoff_at=end, planned_seconds=opp.seconds)
    root = factory(scorer)
    peer_views = {party: root.context(party)['observation'] for party in opp.roles.values() if party != actor}
    reports, records, requests = [], [], []
    for branch, choice in opp.branches.items():
        try:
            runtime, row, scores, indices = _decision(factory, scorer, actor, choice)
        except Uncollected as error:
            manifest['failures'].append(dict(branch=branch, phase='choice', reason=str(error)))
            continue
        trajectory = f'{episode}/{branch}'
        row['intervention'] = dict(forced=True, pair_id=episode, branch=branch)
        recorder = Recorder(trajectory, episode_id=episode, trajectory_domain='controlled:'+opp.family)
        recorder.record(row, row['personal_after'])
        before = dict(peer_views)
        before[actor] = row['context']['observation']
        begin = len(world.state['events'])
        followup = Commands(runtime.world, branch)
        rejected = row.get('receipt', {}).get('accepted') is False
        if rejected:
            manifest['failures'].append(dict(branch=branch, phase='decision', reason=row['receipt']['reason']))
        try:
            if not rejected:
                _continue(runtime, opp, branch, followup, end)
        except Uncollected as error:
            rejected = True
            manifest['failures'].append(dict(branch=branch, phase='continuation', reason=str(error)))
        if runtime.world.state['now'] < end:
            runtime.world.advance(end-runtime.world.state['now'])
        runtime.world.validate()
        after = {party: runtime.context(party)['observation'] for party in opp.roles.values()}
        report = recorder.finish(after, at=end, reason='comparison_cutoff')
        record = report['groups'][0]['rows'][0]
        _check_scores(scorer, record, scores)
        outcome = _outcome(opp, branch, record, before[actor], after[actor], runtime.world.state['events'][begin:])
        if rejected:
            outcome.update(mask=False, censored=True)
        record['comparison'] = _comparison(opp, record, outcome) if outcome['mask'] else None
        report['experience_source_sha256'] = experience_source()
        reports.append(report)
        records.append(record)
        requests.append(row['mind_decision']['request'])
        manifest['branches'].append(dict(
            branch=branch, trajectory_id=trajectory, request=requests[-1], k_digest=record['k_digest'],
            action=record['action'], receipt=record['receipt'], outcome=outcome, followup=followup.rows,
            roles={role: dict(actor=party, references=opp.references, pre_k=before[party], end_k=after[party])
                   for role, party in opp.roles.items()}, trace_sha256=digest(record['trace']),
            trace_replay_exact=True, network_scores_exact=True, scheduled_review_at=row.get('scheduled_review_at'),
            raw_stage_scores=scores, intervention_indices=indices))
    if len(records) == 2:
        a, b = records
        if requests[0] != requests[1] or a['pre_k'] != b['pre_k'] or a['trace'][0] != b['trace'][0]:
            raise ValueError(f'{episode}: branch decision inputs differ')
        for role in opp.roles:
            if manifest['branches'][0]['roles'][role]['pre_k'] != manifest['branches'][1]['roles'][role]['pre_k']:
                raise ValueError(f'{episode}: role {role} starting view differs')
        manifest['comparison_mask'] = all(record['comparison'] is not None for record in records)
        manifest['preference'] = matched_preference(a, b)
    return manifest, reports


def split_cases(seed_start, replicates, *, include_social=False):
    """Every split sees the same case and world-variant grid on independent seeds."""
    if replicates < 1 or seed_start < 0:
        raise ValueError('invalid split grid')
    scenarios = SCENARIOS+SOCIAL_SCENARIOS if include_social else SCENARIOS
    cases = [(scenario, VARIANTS[i % len(VARIANTS)], (4, 6, 8)[i % 3], i)
             for i in range(replicates) for scenario in scenarios]
    return {split: [dict(scenario=scenario, variant=variant, count=count, design=design,
                         seed=seed_start+3*i+j)
                    for i, (scenario, variant, count, design) in enumerate(cases)]
            for j, split in enumerate(('train', 'dev', 'holdout'))}


def _write_gzip(path, value):
    with gzip.open(path, 'xt', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def _probe(model, reports, backward):
    import torch

    before = {key: value.detach().clone() for key, value in model.state_dict().items()}
    with torch.set_grad_enabled(backward):
        loss, metrics = training_loss(model, reports)
    if not torch.isfinite(loss).item():
        raise ValueError('nonfinite v57 loss')
    if backward:
        params = [p for p in model.parameters() if p.requires_grad]
        gradients = torch.autograd.grad(loss, params, allow_unused=True)
        if any(g is not None and not torch.isfinite(g).all().item() for g in gradients):
            raise ValueError('nonfinite v57 gradients')
        metrics['nonzero_gradient_tensors'] = sum(g is not None and bool(g.count_nonzero().item()) for g in gradients)
    if any(not torch.equal(value, model.state_dict()[key]) for key, value in before.items()):
        raise ValueError('loss probe changed state tensors')
    return dict(metrics, loss=float(loss.detach()), weights_equal=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seed-start', type=int, default=59000)
    parser.add_argument('--replicates', type=int, default=3)
    parser.add_argument('--max-seconds', type=int)
    parser.add_argument('--core-only', action='store_true')
    parser.add_argument('--backward-probe', action='store_true')
    args = parser.parse_args(argv)
    if not (args.seed_start >= 0 and args.replicates >= 1 and (args.max_seconds is None or args.max_seconds >= 1)):
        parser.error('invalid collection limits')

    import torch
    from prototype.npc_policy.brain_v59 import Scorer
    from prototype.shared_world.cultivation_runtime_v59 import MindRuntime, binding
    from prototype.shared_world.social_world_v59 import SocialWorld

    torch.set_num_threads(1)
    scorer = Scorer(args.model)
    args.output.mkdir(parents=True, exist_ok=False)
    summary = dict(schema=SCHEMA, model=scorer.identity, driver=binding(), experience_source_sha256=experience_source(), splits={})
    failures = 0
    for split, cases in split_cases(args.seed_start, args.replicates, include_social=not args.core_only).items():
        manifests, reports = [], []
        for case in cases:
            manifest, rows = collect_case(scorer, runtime_cls=MindRuntime, world_cls=SocialWorld,
                                          max_seconds=args.max_seconds, **case)
            manifests.append(dict(manifest, split=split))
            reports.extend(dict(row, split=split) for row in rows)
        experience_file = f'{split}.experience.json.gz'
        opportunities_file = f'{split}.opportunities.json.gz'
        _write_gzip(args.output/experience_file, reports)
        _write_gzip(args.output/opportunities_file, manifests)
        errors = sum(len(case['failures']) for case in manifests)
        failures += errors
        summary['splits'][split] = dict(seed_ids=[case['seed'] for case in cases], attempted_cases=len(cases),
            actor_counts=dict(Counter(case['actor_count'] for case in manifests)),
            mature_pairs=sum(case['comparison_mask'] for case in manifests),
            nonzero_preferences=sum(case['preference'] is not None for case in manifests),
            exact_trace_replays=sum(b['trace_replay_exact'] for case in manifests for b in case['branches']),
            branch_outcomes=dict(Counter(b['outcome']['status'] or 'censored'
                                         for case in manifests for b in case['branches'])),
            failures=errors, experience=experience_file, opportunities=opportunities_file,
            loss_probe=_probe(scorer.model, reports, args.backward_probe and split == 'train'))
    write_json(args.output/'report.json', summary)
    print(json.dumps(summary['splits'], ensure_ascii=False, allow_nan=False))
    return int(bool(failures))


if __name__ == '__main__':
    raise SystemExit(main())
