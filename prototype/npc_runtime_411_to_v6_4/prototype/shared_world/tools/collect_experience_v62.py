"""Collect native paired interventions and bounded autonomous v6.2 experience."""

import argparse
from collections import Counter
from copy import deepcopy
import gzip
import hashlib
import json
from math import isfinite
from pathlib import Path

from prototype.npc_policy.experience_v57 import FAILURE, SUCCESS, Recorder, _reports_rows
from prototype.npc_policy.mind_v5 import digest
from prototype.shared_world.cultivation_world_v57 import RECIPE, VARIANTS
from prototype.shared_world.interaction_world_v61 import EVENTS as JOURNEY_EVENTS
from prototype.shared_world.social_v55 import TEACH_SECONDS
from prototype.shared_world.world_v61 import SocialWorld
from .collect_experience_v59 import Commands
from .collect_experience_v61 import _find, _fixture, _response
from .evaluate_cultivation_v57 import experience_source, write_json


SCHEMA = 'npc-outcome-experience/0.6.2'
SPLIT_COUNTS = {'train': 6, 'dev': 3, 'holdout': 3}
FAMILIES = ('journey', 'teaching', 'evidence')
REGIMES = ('fertile', 'conflict')
LABELS = ('response', 'completion', 'duration', 'cost')
DAY = 86400
MONEY_SCALE = 40
A, B, C = 'actor.0', 'actor.1', 'actor.2'


def collection_grid(seed_start, *, subset=False):
    """Assign independent seed roots and keep both branches of a case together."""
    if seed_start < 0:
        raise ValueError('seed start must be nonnegative')
    seed = seed_start
    result = {}
    for split, replicates in SPLIT_COUNTS.items():
        cases = result[split] = []
        for design in range(replicates):
            for family in FAMILIES:
                for regime in REGIMES:
                    if not subset or design == 0:
                        cases.append(dict(family=family, seed=seed, design=design, regime=regime,
                                          variant=VARIANTS[design % len(VARIANTS)], count=4))
                    seed += 1
        for variant in VARIANTS:
            for design in range(3):
                if not subset or design == 0:
                    cases.append(dict(family='natural', seed=seed, design=design,
                                      variant=variant, count=4))
                seed += 1
    return result


def _labels(response=None, completion=None, seconds=None, money=None):
    return dict(response=response, completion=completion,
                duration=None if seconds is None else min(1., seconds / DAY),
                cost=None if money is None else min(1., max(0., money) / MONEY_SCALE))


def _money(events, actor, refs):
    """Gross coin debits recorded by the authority for the linked operation."""
    return sum(e['money'] for e in events if e['kind'] == 'Traded' and e['actor'] == actor
               and refs.intersection(e.get(key) for key in
                                     ('command_id', 'society_settlement', 'social_settlement')))


def _event_refs(event):
    fields = ('proposal', 'agreement', 'case', 'obligation', 'inquiry', 'work', 'payment_reference',
              'society_settlement', 'social_settlement')
    return {event.get(key) for key in fields} - {None}


class Branch:
    def __init__(self, world, group, name, family, regime, encoder, setup_evidence):
        self.world = world
        self.commands = Commands(world, f'v62.{name}')
        self.row = dict(group=group, episode=f'{group}/{name}', family=family, forced=True,
                        provenance='forced_intervention', branch=name, regime=regime)
        self.encoder = encoder
        self.anchor = None
        self.start = len(world.state['events'])
        self.fork_world_sha256 = digest(world.state)
        self.evidence = dict(setup_evidence)

    def decide(self, actor, verb, **terms):
        action = dict(verb=verb, terms=terms)
        if self.encoder is None:
            before = dict(context=None, features=None, observation_sha256=digest(self.world.observe(actor)))
        else:
            before = self.encoder(self.world, actor, action)
        self.commands.submit(actor, verb, **terms)
        self.anchor = self.commands.rows[-1]
        self.row.update(before, **self.anchor)

    def finish(self, terminal, refs, response_kind, terminal_kind, status_times):
        end = self.world.state['now']
        actor, at = self.anchor['actor'], self.anchor['at']
        events = self.world.state['events'][self.start:]
        linked = [e for e in events if _event_refs(e) & refs and e['at'] >= at]
        response = next((e for e in linked if e['kind'] in response_kind and e['actor'] != actor), None)
        decision = (response.get('decision') or response.get('result', {}).get('decision')
                    or {'SocialInformed': 'accept', 'SocialRefused': 'decline'}.get(response['kind'])
                    if response else None)
        status = terminal['status']
        completed, terminal_at = status_times.get(status, (None, None))
        if terminal_at is not None and not any(e['kind'] == terminal_kind and
                                               e['at'] == terminal_at for e in linked):
            raise ValueError(f'{self.row["episode"]}: terminal state has no native event')
        spent = None if terminal_at is None else _money(linked, actor, refs)
        elapsed = None if terminal_at is None else terminal_at - at
        self.row['labels'] = _labels({'accept': 1., 'decline': 0.}.get(decision), completed, elapsed, spent)
        self.world.validate()
        manifest = dict(episode=self.row['episode'], forced=True, fork_world_sha256=self.fork_world_sha256,
                        world_sha256=digest(self.world.state), commands=self.commands.rows,
                        anchor_command_id=self.anchor['receipt']['command_id'],
                        observed_until=end, terminal=terminal, evidence=self.evidence,
                        label_evidence=dict(events=linked, terminal_at=terminal_at,
                                            response=response, money_spent=spent, elapsed_seconds=elapsed),
                        events=events, events_sha256=digest(events), row_sha256=digest(self.row))
        return manifest, self.row


def _journey(branch, fertile, design, limit):
    world, commands = branch.world, branch.commands
    branch.decide(A, 'journey_propose', to=B, quantity=10, ttl=3600)
    proposal = branch.anchor['receipt']['reference']
    accepts = fertile or branch.row['regime'] == 'fertile' and design % 2 == 1
    end = world.state['now'] + min(750, limit)
    world.advance(1 + min(design, limit - 1))
    commands.submit(B, 'journey_respond', **_response(proposal, 'accept' if accepts else 'decline'))
    if accepts:
        for actor in (A, B):
            commands.submit(actor, 'travel', place='fields')
        if world.state['now'] + 300 <= end:
            world.advance(300)
            for actor in (A, B):
                commands.submit(actor, 'journey_check_in', agreement=proposal)
            jobs = {actor: commands.submit(actor, 'gather', source=source, quantity=10)
                    for actor, source in ((A, 'dew.spring_bank'), (B, 'dew.dry_slope'))}
            if world.state['now'] + 300 <= end:
                world.advance(300)
                commands.submit(A, 'journey_contribute', agreement=proposal, work=jobs[A])
                if fertile:
                    commands.submit(B, 'journey_contribute', agreement=proposal, work=jobs[B])
                else:
                    commands.submit(B, 'journey_exit', agreement=proposal)
    if end > world.state['now']:
        world.advance(end - world.state['now'])
    case = _find(world.observe(A), 'interaction_v60', 'agreements', id=proposal)
    kinds = {'completed': 'journey_contribute', 'cancelled': 'journey_exit', 'declined': 'journey_respond'}
    return branch.finish(case, {proposal}, {JOURNEY_EVENTS['journey_respond']},
                         JOURNEY_EVENTS[kinds[case['status']]] if case['status'] in kinds else None,
                         {status: (float(status == 'completed'), case['closed_at']) for status in kinds})


def _teaching(branch, fertile, design, limit):
    world, commands = branch.world, branch.commands
    recipe = (RECIPE, 'proc.binder')[design % 2]
    duration_factor = 1 + design // 2 % 2
    terms = dict(teacher=B, recipe=recipe, seconds=TEACH_SECONDS[recipe] * duration_factor, fee=2)
    branch.decide(A, 'society_propose', to=B, kind='teaching', ttl=DAY * duration_factor, terms=terms)
    proposal = branch.anchor['receipt']['reference']
    accepts = fertile or branch.row['regime'] == 'fertile' and design % 2 == 1
    end = world.state['now'] + min(terms['seconds'] + 240, limit)
    world.advance(1 + min(design, limit - 1))
    commands.submit(B, 'society_respond', **_response(proposal, 'accept' if accepts else 'decline'))
    linked = {proposal}
    kinds = {'declined': 'SocietyResponded', 'completed': 'SocietyWorkEnded', 'cancelled': 'SocietyWorkEnded'}
    terminal = _find(world.observe(A), 'society', 'proposals', id=proposal)
    stamp = terminal['responded_at']
    if accepts:
        agreement = terminal['agreement']
        linked.add(agreement)
        commands.submit(B, 'society_work', agreement=agreement)
        delay = 60 + 30 * (design % 3)
        if world.state['now'] + delay <= end:
            world.advance(delay)
            commands.submit(A, 'society_work' if fertile else 'society_exit', agreement=agreement)
    if end > world.state['now']:
        world.advance(end - world.state['now'])
    if accepts:
        view = world.observe(A)
        terminal = _find(view, 'society', 'agreements', id=agreement)
        stamp = terminal['ended']
        if terminal['status'] == 'completed' and recipe not in view['society']['skills']:
            raise ValueError('completed teaching did not teach the student')
    return branch.finish(terminal, linked, {'SocietyResponded'}, kinds.get(terminal['status']),
                         {status: (float(status == 'completed'), stamp) for status in kinds})


def _prepare_evidence(world, commands, regime, design):
    cash = world.observe(A)['self']['money']
    amount = 3 + design % 3
    claim = commands.submit(A, 'claim', to=B, topic='money',
                            value=cash if regime == 'fertile' else cash + amount)
    proof = commands.submit(A, 'inform', to=C, topic='money')
    if any(e['id'] == proof for e in world.observe(B)['interactions']['evidence']):
        raise ValueError('private snapshot reached the verifier before disclosure')
    world.advance(1)
    disclosure = commands.submit(A, 'social_disclose', to=B, proof=proof)
    received = world.observe(B)
    statement = _find(received, 'interactions', 'evidence', id=claim)
    snapshot = _find(received, 'social_rules', 'disclosures', id=disclosure)
    if (statement['subject'], statement['topic'], statement['at'], statement['to']) != (
            snapshot['subject'], snapshot['topic'], snapshot['at'], snapshot['to']):
        raise ValueError('claim and snapshot are not comparable')
    return dict(claim=statement, snapshot=snapshot)


def _evidence(branch, fertile, design, limit):
    world, commands = branch.world, branch.commands
    branch.decide(B, 'inquire', to=A, topic='money')
    inquiry = branch.anchor['receipt']['reference']
    end = world.state['now'] + min(660, limit)
    world.advance(1)
    check = commands.submit(B, 'social_verify', claim=branch.evidence['claim']['id'],
                            proof=branch.evidence['snapshot']['id'])
    verification = _find(world.observe(B), 'social_rules', 'verifications', id=check)
    branch.evidence['verification'] = verification
    answer_at = world.state['now']
    if fertile:
        commands.submit(A, 'inform', to=B, topic='money', inquiry=inquiry)
    else:
        commands.submit(A, 'refuse', to=B, inquiry=inquiry)
    delay = 180 + 30 * (design % 3)
    if world.state['now'] + delay <= end:
        amount = 3 + design % 3
        proposal = commands.submit(A, 'social_propose', to=B, kind='borrow', ttl=900,
                                   terms=dict(amount=amount, duration=600))
        commands.submit(B, 'social_respond', **_response(proposal, 'accept' if fertile else 'decline'))
        if fertile:
            obligation = _find(world.observe(B), 'interactions', 'obligations', proposal=proposal)['id']
            world.advance(delay)
            commands.submit(A, 'repay', obligation=obligation, amount=amount)
            followup = _find(world.observe(B), 'interactions', 'obligations', id=obligation)
        else:
            followup = _find(world.observe(B), 'interactions', 'proposals', id=proposal)
        branch.evidence['followup'] = followup
    if world.state['now'] < end:
        world.advance(end - world.state['now'])
    events = world.observe(B)['interactions']['events']
    replies = {'SocialInformed': 'answered', 'SocialRefused': 'refused'}
    reply = next(e for e in events if e.get('inquiry') == inquiry and e['kind'] in replies)
    terminal = dict(id=inquiry, status=replies[reply['kind']], reply=reply)
    return branch.finish(terminal, {inquiry}, replies, reply['kind'],
                         {'refused': (0., answer_at), 'answered': (1., answer_at)})


def collect_pair(*, family, seed, variant, count, design, regime='fertile', max_seconds=None, encoder=None):
    """Fork a validated native world and execute both declared interventions."""
    protocols = {'journey': _journey, 'teaching': _teaching, 'evidence': _evidence}
    if (family not in protocols or regime not in REGIMES or count < 4
            or (max_seconds is not None and max_seconds < 1)):
        raise ValueError('invalid controlled case')
    world = _fixture(SocialWorld, seed, variant, count)
    group = f'v62/{family}/{regime}/{variant}/seed-{seed}'
    initial = digest(world.state)
    commands = Commands(world, 'v62.setup')
    for actor in (A, B, C) if family == 'evidence' else (A, B):
        commands.move(actor, 'valley')
    initiator, counterpart = (B, A) if family == 'evidence' else (A, B)
    inquiry = commands.submit(initiator, 'inquire', to=counterpart, topic='work')
    if regime == 'fertile':
        commands.submit(counterpart, 'inform', to=initiator, topic='work', inquiry=inquiry)
    else:
        commands.submit(counterpart, 'refuse', to=initiator, inquiry=inquiry)
    if family in ('teaching', 'journey'):
        commands.submit(B, 'inform', to=A, topic='skills')
    proof = _prepare_evidence(world, commands, regime, design) if family == 'evidence' else {}
    world.validate()
    fork = deepcopy(world.state)
    case = dict(group=group, seed=seed, variant=variant, family=family, regime=regime, design=design, count=count,
                roles=dict(initiator=initiator, counterpart=counterpart),
                world_sha256=initial, fork_world_sha256=digest(fork), setup=commands.rows,
                setup_references=dict(prior_inquiry=inquiry), branches=[])
    rows = []
    for name in ('fulfill', 'disrupt'):
        branch = Branch(SocialWorld(deepcopy(fork), world.native), group, name, family, regime, encoder, proof)
        manifest, row = protocols[family](branch, name == 'fulfill', design, max_seconds or DAY)
        case['branches'].append(manifest)
        rows.append(row)
    return case, rows


def controlled_encoder(scorer):
    from prototype.npc_policy.deliberation_v62 import describe
    from prototype.npc_policy.policy_v62 import encode_action, encode_context, options
    from prototype.shared_world.cultivation_runtime_v62 import MindRuntime

    def encode(world, actor, action):
        runtime = MindRuntime(world, scorer, capture_experience=True)
        context = runtime.context(actor)
        view = context['observation']
        mind, brain = runtime.minds[actor], runtime.brains[actor]
        mind.observe(context)
        context['mind'] = mind.dump()
        offered, _ = options(context, mind)
        purposes = [g for g in mind.state['personal_goals'] if g['status'] not in ('abandoned', 'completed')]
        purposes = purposes or mind.state['personal_goals']
        row = next((row for row in offered if row['action'] == action), None)
        in_menu = row is not None
        if row is None:
            objective = {'journey_propose': 'cooperation.produce', 'society_propose': 'learning.skill',
                         'inquire': 'relationships.exchange'}[action['verb']]
            row = dict(action=action, objective=objective, route=action['verb'],
                       target=action['terms']['to'])
        assessment = describe(view, mind, row)
        return dict(context=encode_context(view, mind, brain, purposes), candidate_in_menu=in_menu,
                    features=encode_action(view, mind, brain, row, assessment),
                    observation_sha256=digest(view), assessment_sha256=digest(assessment))

    return encode


def _natural_labels(record, facts, end_view, tail):
    """Use the native continuation and v57 personal fact ledger for executed actions."""
    actor, at, action = record['actor'], record['at'], record['action']
    verb, terms = action['verb'], action['terms']
    receipt = record.get('receipt')
    if receipt is None:
        return _labels(), {}
    if not receipt['accepted']:
        return _labels(completion=0., seconds=0, money=0), dict(rejected=True)

    labels, links = facts['labels'], facts['links']
    stage, final = labels['stage'], labels['final']
    status = final['value']
    terminal_at = final['at'] if final['time_exact'] else None
    response = None
    initial_events = record['world_events']
    refs = {links[k] for k in ('reference', 'proposal_id', 'agreement_id', 'obligation_id', 'work_id')
            if links[k]}
    events = [e for e in tail if _event_refs(e) & refs]
    if (verb in ('society_propose', 'social_propose') and links['response_actor']
            and links['response_actor'] != actor):
        response = {'accepted': 1., 'declined': 0.}.get(stage['value'])
    if verb == 'inquire' and stage['value'] in ('answered', 'refused'):
        response = float(stage['value'] == 'answered')
    if verb == 'journey_propose' or verb.startswith('journey_'):
        case_ref = terms.get('proposal') or terms.get('agreement') or receipt['reference']
        refs.add(case_ref)
        events = [e for e in tail if e.get('case') == case_ref]
        case = next((r for r in end_view['interaction_v60']['agreements'] if r['id'] == case_ref), {})
        if verb == 'journey_propose':
            reply = next((e for e in events if e['kind'] == JOURNEY_EVENTS['journey_respond']
                          and e['actor'] != actor), None)
            response = {'accept': 1., 'decline': 0.}.get(reply['result']['decision']) if reply else None
        status, terminal_at = case.get('status'), case.get('closed_at')
    if verb in ('social_verify', 'social_disclose'):
        kind = {'social_verify': 'SocialRuleVerified', 'social_disclose': 'SocialRuleDisclosed'}[verb]
        applied = next((e for e in initial_events if e['kind'] == kind
                        and e.get('result', {}).get('id') == receipt['reference']), None)
        if applied:
            status, terminal_at = 'executed', applied['at']
            events.append(applied)
    if verb in ('society_respond', 'social_respond') and terms.get('decision') == 'decline':
        declined = next((e for e in initial_events if e['kind'] in ('SocietyResponded', 'SocialResponded')
                         and e.get('proposal') == terms['proposal'] and e['decision'] == 'decline'), None)
        if declined:
            status, terminal_at = 'declined', declined['at']

    completion = 1. if status in SUCCESS else 0. if status in FAILURE else None
    if completion is None:
        terminal_at = None
    seconds = None if terminal_at is None else terminal_at - at
    before, after = facts['pre_k'], facts['post_k']
    spent = None
    if terminal_at is not None and after is not None:
        immediate = max(0, before['self']['money'] - after['self']['money'])
        immediate_sequences = {e['sequence'] for e in initial_events}
        delayed = [e for e in events if e['at'] <= terminal_at and e['sequence'] not in immediate_sequences]
        spent = immediate + _money(delayed, actor, refs)
    return _labels(response, completion, seconds, spent), dict(
        status=status, terminal_at=terminal_at, money_spent=spent, elapsed_seconds=seconds,
        facts=labels, links=links, events=events, immediate_events=initial_events)


def collect_natural(scorer, *, seed, variant, count, seconds, decisions):
    from prototype.shared_world.cultivation_runtime_v62 import MindRuntime

    world = _fixture(SocialWorld, seed, variant, count)
    episode = f'v62/natural/{variant}/seed-{seed}'
    root_hash = digest(world.state)
    runtime = MindRuntime(world, scorer, capture_experience=True)
    recorder = Recorder(episode, episode_id=episode, trajectory_domain='natural:open')
    records = []
    start = world.state['now']
    for row in runtime.iter_run(decisions, seconds):
        if 'action' not in row:
            continue
        if row.get('intervention'):
            raise ValueError(f'{episode}: autonomous run contains an intervention')
        recorder.record(row)
        records.append(row)
    world.validate()
    at = world.state['now']
    cutoff = 'horizon' if at == start + seconds else 'runtime_budget'
    views = {actor: runtime.context(actor)['observation'] for actor in runtime.minds}
    report = recorder.finish(views, at=at, reason=cutoff)
    facts = sorted(_reports_rows(report), key=lambda item: item['index'])
    if len(facts) != len(records):
        raise ValueError(f'{episode}: decision and fact counts differ')
    events = world.state['events']
    positions = {e['sequence']: i for i, e in enumerate(events)}
    rows, audited = [], []
    for i, (record, observed) in enumerate(zip(records, facts)):
        decision = record['mind_decision']
        selected, = (item for item in decision['plans_compared'] if item['selected'])
        if selected['action'] != record['action']:
            raise ValueError(f'{episode}: captured features do not describe executed action')
        immediate = record['world_events']
        tail = events[positions[immediate[0]['sequence']]:] if immediate else ()
        labels, evidence = _natural_labels(record, observed, views[record['actor']], tail)
        row = dict(context=record['plan_inputs'], features=selected['features'], labels=labels,
                   group=None, episode=episode, family=selected['family'], forced=False,
                   provenance='runtime_decision', index=i, actor=record['actor'], at=record['at'],
                   action=record['action'], receipt=record.get('receipt'), source=record['source'],
                   observation_sha256=observed['k_digest'])
        rows.append(row)
        audited.append(dict(index=i, request_sha256=decision['request'],
                            row_sha256=digest(row), label_evidence=evidence))
    if not rows:
        raise ValueError(f'{episode}: no autonomous decisions captured')
    return dict(episode=episode, family='natural', seed=seed, variant=variant, count=count,
                forced=False, world_sha256=root_hash, final_world_sha256=digest(world.state),
                events_sha256=digest(events), cutoff=cutoff, start_at=start, observed_until=at,
                planned_end_at=start + seconds, decisions=audited), rows


def _audit(splits, *, physical):
    seeds, roots, episodes = set(), set(), set()
    for split, (cases, rows) in splits.items():
        by_episode = {}
        for row in rows:
            by_episode.setdefault(row['episode'], []).append(row)
            if not physical:
                vector = row['features']
                if (len(vector) != 32 or not all(isfinite(x) for x in vector)
                        or not row['context'] or not all(isinstance(x, list) for x in row['context'].values())):
                    raise ValueError(f'{split}: invalid policy input')
            labels = row['labels']
            if (tuple(labels) != LABELS or any(x is not None and not 0 <= x <= 1 for x in labels.values())):
                raise ValueError(f'{split}: invalid outcome labels')
        for case in cases:
            seed, root = case['seed'], case['world_sha256']
            if seed in seeds or root in roots:
                raise ValueError(f'{split}: repeated world root')
            seeds.add(seed)
            roots.add(root)
            group = case.get('group')
            if group:
                branches = case['branches']
                if len(branches) != 2 or any(b['fork_world_sha256'] != case['fork_world_sha256'] for b in branches):
                    raise ValueError(f'{group}: mismatched fork')
                scored = [by_episode[b['episode']][0] for b in branches]
                if any(row['actor'] != case['roles']['initiator'] for row in scored):
                    raise ValueError(f'{group}: candidate was captured from the responder')
                for key in ('context', 'features', 'action', 'observation_sha256'):
                    if scored[0][key] != scored[1][key]:
                        raise ValueError(f'{group}: paired anchors differ in {key}')
            else:
                branches = [case]
            for branch in branches:
                episode = branch['episode']
                expected = ([branch['row_sha256']] if group else
                            [step['row_sha256'] for step in branch['decisions']])
                actual = by_episode.pop(episode)
                if (episode in episodes or expected != [digest(row) for row in actual]
                        or any(row['group'] != group or row['forced'] != bool(group) for row in actual)):
                    raise ValueError(f'{episode}: inconsistent outcome provenance')
                episodes.add(episode)
        if by_episode:
            raise ValueError(f'{split}: rows lack case provenance')


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_collection(output, splits, *, source, physical=False):
    """Write three sidecar-audited split envelopes after checking isolation."""
    _audit(splits, physical=physical)
    output.mkdir(parents=True, exist_ok=False)
    driver = source.get('driver', {}).get('sha256')
    summary = dict(schema=SCHEMA, source=source, driver=driver, physical_only=physical,
                   normalization=dict(duration_unit_seconds=DAY, cost_unit_coins=MONEY_SCALE,
                                      cap=1, unknown=None),
                   splits={})
    for split, (cases, rows) in splits.items():
        path = output / f'{split}.json.gz'
        data = dict(schema=SCHEMA, split=split, driver=driver, rows=rows)
        with path.open('xb') as stream, gzip.GzipFile(fileobj=stream, filename='', mode='wb', mtime=0) as zipped:
            for chunk in json.JSONEncoder(ensure_ascii=False, allow_nan=False,
                                          separators=(',', ':')).iterencode(data):
                zipped.write(chunk.encode('utf-8'))
        counts = Counter(case['family'] for case in cases)
        forced = [row for row in rows if row['forced']]
        summary['splits'][split] = dict(file=path.name, sha256=_hash(path), rows=len(rows),
            controlled_pairs=sum(counts[f] for f in FAMILIES), forced_rows=len(forced),
            controlled_regimes={f: dict(Counter(c['regime'] for c in cases if c['family'] == f))
                                for f in FAMILIES},
            natural_worlds=counts['natural'], natural_rows=len(rows) - len(forced),
            censored={label: sum(row['labels'][label] is None for row in rows) for label in LABELS},
            cases=cases)
    write_json(output / 'report.json', summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--model', type=Path, help='inherited v55 model manifest')
    parser.add_argument('--weights', type=Path, help='optional v62 weights manifest')
    parser.add_argument('--warm-start', type=Path, help='optional v61 checkpoint manifest')
    parser.add_argument('--seed-start', type=int, default=76200)
    parser.add_argument('--natural-seconds', type=int, default=7200)
    parser.add_argument('--natural-decisions', type=int, default=64)
    parser.add_argument('--subset', action='store_true', help='one design per family/regime and natural variant in each split')
    parser.add_argument('--physical-only', action='store_true', help='collect native interventions before v62 is importable')
    args = parser.parse_args(argv)
    if (args.seed_start < 0 or not 1 <= args.natural_seconds <= 365 * DAY
            or not 1 <= args.natural_decisions <= 1000):
        parser.error('invalid collection bounds')
    if not args.physical_only and args.model is None:
        parser.error('--model is required for v62 collection')
    if args.output.exists():
        parser.error('output directory already exists')
    if args.physical_only:
        from prototype.shared_world.cultivation_runtime_v61 import binding
        scorer = encoder = None
        manifests = {}
    else:
        import torch
        from prototype.npc_policy.checkpoint_v62 import PARENT, load
        from prototype.shared_world.cultivation_runtime_v62 import binding

        torch.set_num_threads(1)
        scorer = load(args.model, args.weights, warm_start=args.warm_start)
        encoder = controlled_encoder(scorer)
        parents = [args.model, args.warm_start or PARENT, args.weights]
        if args.weights and args.warm_start is None:
            parents[1] = Path(json.loads(args.weights.read_text(encoding='utf-8'))['warm_start'])
        manifests = {str(path): _hash(path) for path in parents if path is not None}
    native = Path(__file__).resolve().parents[1] / 'build_g1math'
    native_files = {path: _hash(path) for path in (native / 'manifest.json', native / 'growth_math.dll')}
    source = dict(driver=binding(), collector_sha256=_hash(Path(__file__)),
                  experience_source_sha256=experience_source(), manifests=manifests,
                  native_files={path.name: sha for path, sha in native_files.items()},
                  model=getattr(scorer, 'identity', None), policy_source=getattr(scorer, 'source', None))
    splits = {}
    for split, grid in collection_grid(args.seed_start, subset=args.subset).items():
        cases, rows = [], []
        for entry in grid:
            if entry['family'] == 'natural':
                if args.physical_only:
                    continue
                case, collected = collect_natural(scorer, seed=entry['seed'], count=entry['count'],
                    variant=entry['variant'], seconds=args.natural_seconds, decisions=args.natural_decisions)
            else:
                case, collected = collect_pair(**entry, encoder=encoder)
            cases.append(case)
            rows.extend(collected)
        splits[split] = cases, rows
        print(f'{split} captured {len(cases)} worlds and {len(rows)} rows', flush=True)
    if (source['driver'] != binding() or source['collector_sha256'] != _hash(Path(__file__))
            or source['experience_source_sha256'] != experience_source()
            or any(_hash(path) != sha for path, sha in native_files.items())
            or any(_hash(Path(path)) != sha for path, sha in manifests.items())):
        raise ValueError('collection source changed during the run')
    write_collection(args.output, splits, source=source, physical=args.physical_only)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
