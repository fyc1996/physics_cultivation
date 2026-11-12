"""Record personal experience and build an offline objective for the v56/v57 brain.

K is the actor's observation. Actual receipts and linked results are labels.
Episode IDs identify independent resets/checkpoints. Pass a shared episode_id
for related trajectories, including continuations and intervention siblings.
Pass trajectory_domain to preserve the harness's data-collection domain.
"""
from collections import Counter, defaultdict
from itertools import combinations
from math import isfinite, tanh

from .mind_v5 import TRAITS, VALUES, digest

SCHEMA = 'npc-experience/0.5.7'
PREFERENCES = TRAITS + VALUES
DAY = 86400
PROPOSE = {'society_propose', 'social_propose'}
RESPOND = {'society_respond', 'social_respond', 'society_withdraw', 'withdraw_proposal'}
SUCCESS = {'completed', 'settled', 'released', 'executed', 'answered'}
FAILURE = {'rejected', 'declined', 'expired', 'withdrawn', 'cancelled', 'failed', 'death',
           'interrupted', 'refused', 'target_lost', 'mana_exhausted', 'realm_changed', 'sample_unavailable'}
TERMINAL = SUCCESS | FAILURE | {'superseded'}
INSTANT = {'buy', 'sell', 'organization_join', 'organization_contribute', 'organization_leave',
           'inform', 'claim', 'refuse', 'thanks', 'apology', 'end_contact', 'remind'}
SOLO = {'travel', 'gather', 'cultivate', 'read_label', 'self_study', 'start_with_lots', 'recover',
        'cultivation_study', 'cultivation_identify'}
REF_FIELDS = ('proposal', 'agreement', 'obligation', 'work', 'attempt', 'inquiry', 'wound')
WORK_STARTS = {'SocietyWorkStarted', 'SocietyJobStarted', 'SocialWorkStarted', 'SupplyWorkStarted',
               'ReadLabelStarted', 'ReadingStarted', 'PracticeStarted', 'PreparationStarted',
               'SettlingStarted', 'RecoveryStarted', 'CultivationJobStarted'}
WORK_ENDS = {'SocietyWorkEnded', 'SocietyJobEnded', 'SupplyWorkEnded', 'ReadLabelEnded',
             'ReadingEnded', 'PracticeEnded', 'PreparationEnded', 'AttemptEnded', 'SocialWorkFailed',
             'CultivationJobEnded'}


def _number(value):
    return type(value) in (int, float) and isfinite(value)


def _id(value):
    return value if isinstance(value, str) and value else None


def _forced(row):
    return ((row.get('intervention') or {}).get('forced') is True
            or row.get('source') == 'CONTROLLED_INTERVENTION_V57')


def _copy(value):
    """Snapshot JSON data, including numeric arrays from capture mode."""
    if isinstance(value, dict):
        return {k: _copy(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_copy(v) for v in value]
    if hasattr(value, 'tolist'):
        return _copy(value.tolist())
    if type(value) is float and not isfinite(value):
        return None
    return value


def _check_view(view, actor, at=None):
    if not isinstance(view, dict) or view.get('actor', view.get('self', {}).get('id')) != actor:
        raise ValueError('personal view actor mismatch')
    clock = view.get('at')
    if type(clock) is not int or (at is not None and clock != at):
        raise ValueError('personal view time mismatch')
    if view.get('self', {}).get('id', actor) != actor:
        raise ValueError('personal self identity mismatch')


def _role(row):
    verb = row['action']['verb']
    terms = row['action'].get('terms', {})
    if verb in PROPOSE or (verb in RESPOND and terms.get('decision') == 'counter'):
        return 'proposer' if verb in PROPOSE else 'counterproposer'
    if verb in RESPOND:
        return 'responder'
    if verb == 'wait':
        return 'waiting'
    if any(k in terms for k in ('agreement', 'obligation')) or verb == 'service_work':
        return 'fulfiller'
    return 'actor'


def _label(start, limit, *, value=None, at=None, applicable=True, evidence=None, success=None):
    return dict(value=value, mask=value is not None, applicable=applicable,
                censored=applicable and value is None, at=at, elapsed=(limit if at is None else at)-start,
                time_exact=at is not None and (evidence is None or evidence['time_exact']),
                evidence=evidence, success=success)


def _event_status(event):
    kind = event.get('kind')
    if kind in ('SocietyResponded', 'SocialResponded'):
        return {'accept': 'accepted', 'decline': 'declined', 'withdraw': 'withdrawn'}.get(event.get('decision'))
    if kind in ('SocietyExpired', 'SocialExpired'):
        return 'expired'
    if kind == 'SocialWithdrawn':
        return 'withdrawn'
    if kind in ('SocietyProposed', 'SocialProposed'):
        return 'open'
    if kind == 'SocietyReady' or (kind == 'SocietyJobStarted' and event.get('job', {}).get('agreement')
                                  and event['job'].get('due') is None):
        return 'ready'
    if kind == 'SocialRepaid':
        return 'paid'
    if kind in WORK_STARTS:
        return 'working'
    if kind in WORK_ENDS:
        return event.get('outcome')
    if kind in ('SocialServiceCancelled', 'ServiceCancelled'):
        return 'cancelled'
    if kind in ('FoundationStable', 'SocialWorkCompleted'):
        return 'completed'
    if kind == 'SocialOverdue':
        return 'overdue'
    if kind == 'SocialInformed' and event.get('inquiry'):
        return 'answered'
    if kind == 'SocialRefused' and event.get('inquiry'):
        return 'refused'
    return None


class _Evidence:
    """Index dated, actor-addressed facts by actual references and observation order."""

    def __init__(self):
        self.by_ref = defaultdict(dict)
        self.agreement_jobs = defaultdict(dict)
        self.seen_events = set()

    def add(self, actor, ref, status, at, point, source, *, time_exact=True, **detail):
        if _id(ref) is None or _id(status) is None or type(at) is not int:
            return
        identity = (status, source, at if time_exact else None, tuple(sorted(detail.items())))
        self.by_ref[actor, ref].setdefault(identity, dict(
            reference=ref, value=status, at=at, point=point, source=source, time_exact=time_exact, **detail))

    def event(self, actor, event, point, limit):
        at = event.get('at')
        if type(at) is not int or at > limit:
            return
        seq = event.get('sequence')
        key = (actor, seq)
        if seq is not None and key in self.seen_events:
            return
        status = _event_status(event)
        if status is None:
            return
        if event.get('kind') == 'SocietyJobStarted':
            self.job(event.get('job', {}), point, at)
        # Some projectors strip command IDs. Keep a later richer copy if available.
        if seq is not None and event.get('command_id'):
            self.seen_events.add(key)
        for field in REF_FIELDS:
            if _id(event.get(field)):
                self.add(actor, event[field], status, at, point, 'event',
                         kind=event.get('kind'), command_id=_id(event.get('command_id')),
                         sequence=seq, by=_id(event.get('actor')), work=_id(event.get('work')))

    def job(self, job, point, at):
        agreement, work = _id(job.get('agreement')), _id(job.get('id'))
        if agreement and work:
            self.agreement_jobs[agreement].setdefault(
                work, dict(id=work, actor=_id(job.get('actor')), point=point,
                           at=job['started'] if type(job.get('started')) is int else at))

    def observe(self, actor, k, point):
        if k is None:
            return
        clock = k['at']
        for scope in (k, k.get('society', {}), k.get('interactions', {})):
            for event in scope.get('events', ()):
                if actor in (event.get('actor'), event.get('other')):
                    for participant in {_id(event.get('actor')), _id(event.get('other'))} - {None}:
                        self.event(participant, event, point, clock)
        society, social = k.get('society', {}), k.get('interactions', {})
        for job in society.get('jobs', ()):
            self.job(job, point, clock)
        for proposal in (*society.get('proposals', ()), *social.get('proposals', ())):
            ref, status = proposal.get('id'), proposal.get('status')
            stamp = proposal.get('expires') if status == 'expired' else proposal.get('responded_at')
            links = {name: _id(proposal.get(name)) for name in ('agreement', 'obligation', 'parent')}
            for participant in {actor, _id(proposal.get('author')), _id(proposal.get('to'))} - {None}:
                self.projection(participant, ref, status, stamp, clock, point, 'proposal',
                                kind=_id(proposal.get('kind')),
                                by=_id(proposal.get('to')) if status in ('accepted', 'declined') else None,
                                command_id=_id(proposal.get('response_command')), **links)
                if links['parent']:
                    self.projection(participant, links['parent'], 'superseded', proposal.get('created'),
                                    clock, point, 'proposal', child=_id(ref), by=_id(proposal.get('author')))
        for contracts, source in ((society.get('agreements', ()), 'agreement'),
                                  (social.get('obligations', ()), 'obligation')):
            for contract in contracts:
                ref, status = contract.get('id'), contract.get('status')
                parent = _id(contract.get('proposal'))
                stamp = contract.get('ended')
                if status == 'completed' and stamp is None:
                    stamp = contract.get('completed_at')
                participants = {actor, _id(contract.get('creditor')), _id(contract.get('debtor')),
                                *(_id(p) for p in contract.get('roles', {}).values())} - {None}
                for participant in participants:
                    if parent:
                        self.projection(participant, parent, 'accepted', contract.get('created'), clock,
                                        point, 'contract_link', **{source: _id(ref)})
                    self.projection(participant, ref, status, stamp, clock, point, source,
                                    work=_id(contract.get('work')))
                    if type(contract.get('started')) is int:
                        self.projection(participant, ref, 'working', contract['started'], clock, point, source)
        for item in k.get('experience_outcomes', ()):
            # Generic personal facts may carry the same receipt reference.
            self.projection(actor, item.get('id'), item.get('status'), item.get('at'), clock, point, 'outcome')

    def projection(self, actor, ref, status, stamp, clock, point, source, **detail):
        exact = type(stamp) is int and stamp <= clock
        self.add(actor, ref, status, stamp if exact else clock, point, source, time_exact=exact, **detail)

    def facts(self, row, reference):
        return [fact for fact in self.by_ref.get((row['actor'], reference), {}).values()
                if fact['point'] > 2*row['index'] and fact['at'] >= row['at']]


def _first(facts, values):
    candidates = (fact for fact in facts if fact['value'] in values)
    return min(candidates, key=lambda f: (not f['time_exact'], f['at'], f['point'],
                                         f['source'] != 'event'), default=None)


def _linked(facts, field):
    return next((fact[field] for fact in facts if fact.get(field)), None)


def _labels(row, ledger, at):
    action, receipt, post = row['action'], row['receipt'] or {}, row['post_k']
    verb, terms = action['verb'], action.get('terms', {})
    now = row['at']
    accepted = receipt.get('accepted')
    immediate = 'waiting' if verb == 'wait' else (
        'accepted' if accepted is True else 'rejected' if accepted is False else None)
    receipt_at = post['at'] if post is not None else now
    wait = verb == 'wait'
    labels = dict(immediate=_label(now, receipt_at, value=immediate, at=receipt_at if immediate else None),
                  stage=_label(now, at, applicable=not wait and accepted is not False),
                  final=_label(now, at, applicable=not wait))
    links = dict(command_id=_id(receipt.get('command_id')), reference=None, proposal_id=None,
                 parent_proposal_id=None, counterproposal_id=None, response_command_id=None,
                 response_event_sequence=None, response_actor=None, agreement_id=None,
                 obligation_id=None, work_id=None, work_ids=[], work_started_at=None)
    if wait or type(accepted) is not bool:
        return labels, links
    if accepted is False:
        labels['final'] = _label(now, receipt_at, value='rejected', at=receipt_at, success=False)
        return labels, links

    ref = links['reference'] = _id(receipt.get('reference'))
    proposal = verb in PROPOSE or verb in RESPOND
    agreement = _id(terms.get('agreement')) if _id(terms.get('agreement')) == ref else None
    obligation = _id(terms.get('obligation')) if _id(terms.get('obligation')) == ref else None
    facts = ledger.facts(row, ref)
    stage = final = None
    if proposal:
        links['proposal_id'] = ref
        links['parent_proposal_id'] = (_linked(facts, 'parent')
                                       or (_id(terms.get('proposal')) if terms.get('decision') == 'counter' else None))
        stage = _first(facts, {'accepted', 'declined', 'withdrawn', 'expired', 'superseded'})
        links['counterproposal_id'] = _linked([f for f in facts if f['value'] == 'superseded'], 'child')
        if stage:
            responses = [f for f in facts if f['value'] == stage['value']]
            if stage['value'] == 'superseded':
                responses += [f for f in ledger.facts(row, links['counterproposal_id']) if f['value'] == 'open']
            links['response_command_id'] = _linked(responses, 'command_id')
            links['response_event_sequence'] = _linked(responses, 'sequence')
            links['response_actor'] = _linked(responses, 'by') if stage['value'] != 'expired' else None
            if stage['value'] == 'accepted':
                agreement, obligation = _linked(responses, 'agreement'), _linked(responses, 'obligation')
                if not (agreement or obligation) and any(f.get('kind') in {
                        'gift', 'permission', 'resource_use', 'extend_deadline'} for f in responses):
                    final = dict(stage, value='executed')
            else:
                final = stage
    if agreement or obligation:
        links['agreement_id'], links['obligation_id'] = agreement, obligation
        work_facts = ledger.facts(row, agreement or obligation)
        started = _first(work_facts, {'working'})
        links['work_started_at'] = started['at'] if started and started['time_exact'] else None
        if not proposal:
            stage = _first(work_facts, {'working', 'overdue', 'ready', 'paid'})
        links['work_id'] = _linked(work_facts, 'work')
        jobs = sorted(j['id'] for j in ledger.agreement_jobs.get(agreement, {}).values()
                      if j['at'] >= now and j['point'] > 2*row['index'])
        if agreement and verb == 'society_work':
            own_work = (row['work_after'] or {}).get('id')
            if own_work in jobs:
                links['work_id'] = own_work
        links['work_ids'] = sorted(set(jobs) | ({links['work_id']} if links['work_id'] else set()))
        final = _first(work_facts + (ledger.facts(row, links['work_id']) if obligation else []), TERMINAL)
        if verb in ('repay', 'remind') and (final is None or final['point'] != 2*row['index']+1):
            final = None
            labels['final'] = _label(now, receipt_at, value='executed', at=receipt_at, success=True)
    elif not proposal:
        work = row.get('work_after') or {}
        if any(f['value'] == 'working' for f in facts) or ref and work.get('id') == ref:
            links['work_id'] = ref
        if verb in SOLO or any(f.get('kind') in WORK_ENDS for f in facts):
            links['work_id'] = ref
        stage = _first(facts, {'working', 'answered', 'refused'})
        if stage and stage['value'] == 'working' and stage['time_exact']:
            links['work_started_at'] = stage['at']
        if links['work_id']:
            links['work_ids'].append(links['work_id'])
        final = _first(facts, TERMINAL)
        if final is None and verb in INSTANT:
            labels['stage'] = _label(now, receipt_at, applicable=False)
            labels['final'] = _label(now, receipt_at, value='executed', at=receipt_at, success=True)
    for name, fact in (('stage', stage), ('final', final)):
        if fact is not None:
            value = fact['value']
            success = None
            intentional = terms.get('decision') in ('decline', 'withdraw') or verb in (
                'cancel', 'society_exit', 'cancel_service', 'withdraw_proposal', 'society_withdraw')
            if name == 'final':
                if value in SUCCESS:
                    success = True
                elif value in FAILURE and not intentional:
                    success = False
            labels[name] = _label(now, at, value=value, at=fact['at'], evidence=dict(fact), success=success)
    return labels, links


def _delta(prior, current, scale):
    if _number(prior) and _number(current):
        return (current-prior) / scale
    return None


def _asset(view):
    cash = view.get('self', {}).get('money')
    obligations = view.get('interactions', {}).get('obligations')
    if not _number(cash):
        return None, None
    if not isinstance(obligations, list):
        return cash, 'cash'
    net = cash
    for item in obligations:
        if item.get('kind') in ('service', 'help') and item.get('completed_at') is None:
            continue
        status = item.get('status')
        if status in ('cancelled', 'failed', 'released', 'settled'):
            continue
        if status not in ('active', 'overdue', 'accepted', 'working', 'completed'):
            return None, None
        amount = item.get('remaining')
        if not _number(amount):
            return None, None
        if item.get('debtor') == view.get('actor', view.get('self', {}).get('id')):
            net -= amount
        elif item.get('creditor') == view.get('actor', view.get('self', {}).get('id')):
            net += amount
    return net, 'cash_and_obligations'


def _membership(k):
    organizations = k.get('society', {}).get('organizations')
    if isinstance(organizations, list) and all(type(o.get('member')) is bool for o in organizations):
        return sum(o['member'] for o in organizations)
    return None


def _progress(k):
    own = k.get('self', {})
    cultivation = k.get('cultivation', {})
    skills = k.get('society', {}).get('skills')
    knowledge = cultivation.get('knowledge')
    return {'control': (own.get('control'), 100), 'skills': (len(skills) if isinstance(skills, list) else None, 1),
            'foundation': ({'realm.qi.layer_13': 0, 'realm.foundation.early': 1}.get(own.get('stage')), 1),
            'theory': (k.get('continuation', {}).get('theory_seconds'), 576000),
            'practice': (k.get('practice', {}).get('progress_seconds'), 1728000),
            'cultivation_knowledge': (len(knowledge) if isinstance(knowledge, list) else None, 1),
            'cultivation_progress': (cultivation.get('progress'), 100),
            'cultivation_realm': (cultivation.get('realm_rank'), 1)}


def _commitments(k):
    # The v56 own agreement/obligation projections retain closed rows.
    actor = k.get('actor', k.get('self', {}).get('id'))
    obligations = k.get('interactions', {}).get('obligations')
    agreements = k.get('society', {}).get('agreements')
    if not isinstance(obligations, list) or not isinstance(agreements, list):
        return None
    return sum(o.get('debtor') == actor and o.get('status') in {'active', 'overdue', 'accepted', 'working', 'completed'}
               for o in obligations) + sum(g.get('status') in {'accepted', 'waiting', 'working'} for g in agreements)


def _inventory(k):
    stock = k.get('inventory')
    if not isinstance(stock, list):
        return None
    result = Counter()
    for lot in stock:
        item, quantity = _id(lot.get('item')), lot.get('quantity')
        if item is None or not _number(quantity):
            return None
        result[item] += quantity
    return result


def _overdue(k, actor, role):
    obligations = k.get('interactions', {}).get('obligations')
    if not isinstance(obligations, list):
        return None
    return {_id(o.get('id')) for o in obligations if o.get(role) == actor and o.get('status') == 'overdue'}


def _outcomes(before, after, persona, *, elapsed, row, labels, links):
    """Signed, bounded observations. Basis identifies the evidence used for each dimension."""
    vector = dict.fromkeys(PREFERENCES)
    basis = dict.fromkeys(PREFERENCES)

    def put(key, delta, evidence):
        if delta is not None:
            vector[key], basis[key] = tanh(delta), evidence

    if after is not None:
        own, later = before.get('self', {}), after.get('self', {})
        start_assets, start_basis = _asset(before)
        end_assets, end_basis = _asset(after)
        asset_delta = _delta(start_assets, end_assets, 40) if start_basis == end_basis else None
        old_stock, new_stock = _inventory(before), _inventory(after)
        stock_delta = None
        if old_stock is not None and new_stock is not None:
            stock_delta = sum((new_stock[item]-old_stock[item])/max(4., old_stock[item], new_stock[item])
                              for item in sorted(old_stock.keys() | new_stock.keys()))
        if asset_delta is not None or stock_delta is not None:
            put('wealth', (asset_delta or 0.) + .5*(stock_delta or 0.),
                [start_basis if asset_delta is not None else None, 'inventory' if stock_delta is not None else None])
        effort = []
        progress_after = _progress(after)
        for key, (baseline, scale) in _progress(before).items():
            observed = _delta(baseline, progress_after[key][0], scale)
            if observed is not None:
                effort.append((key, observed))
        if effort:
            put('cultivation', sum(v for _, v in effort), [k for k, _ in effort])
        risk = []
        if type(own.get('alive')) is bool and type(later.get('alive')) is bool:
            risk.append(('alive', float(later['alive'])-own['alive']))
        for name in ('backlash_present', 'injured'):
            if type(before.get(name)) is bool and type(after.get(name)) is bool:
                risk.append((name, float(before[name])-after[name]))
        health = _delta(own.get('health'), later.get('health'), 100)
        if health is not None:
            risk.append(('health', health))
        if risk:
            put('survival', sum(v for _, v in risk), [k for k, _ in risk])
        downside = None if not risk and vector['wealth'] is None else sum(min(0., v) for _, v in risk)
        if downside is not None:
            put('caution', downside + min(0., vector['wealth'] or 0.),
                [basis['survival'], basis['wealth']])
        put('autonomy', _delta(_commitments(after), _commitments(before), 1), 'binding_commitments')
        put('reputation', _delta(own.get('reputation'), later.get('reputation'), 100), 'personal_reputation')
        put('affiliation', _delta(_membership(before), _membership(after), 1), 'own_memberships')
        for key, role in (('integrity', 'debtor'), ('resentment', 'creditor')):
            prior, current = _overdue(before, row['actor'], role), _overdue(after, row['actor'], role)
            if prior is not None and current is not None:
                put(key, -len(current-prior), 'new_overdue_obligations')
        old_assays, new_assays = (k.get('cultivation', {}).get('assays') for k in (before, after))
        if isinstance(old_assays, dict) and isinstance(new_assays, dict):
            put('suspicion', .25*sum(old_assays.get(lot) != assay for lot, assay in new_assays.items()),
                'observed_assays')

    put('patience', -elapsed/DAY, 'elapsed_seconds')
    stage, final = labels.get('stage', {}), labels.get('final', {})
    value = final.get('value')
    if row['role'] in ('proposer', 'counterproposer') and stage.get('value') in ('accepted', 'declined', 'superseded'):
        put('sociability', .25, 'independent_response')
    if row['action']['verb'] == 'inquire':
        if value in ('answered', 'refused'):
            put('suspicion', float(value == 'answered'), 'verified_reply')
    if row['action']['verb'] in SOLO and value in ({'completed'} | (FAILURE-{'rejected'})):
        put('assertiveness', 1. if value == 'completed' else -1., 'self_directed_work')
    if links.get('obligation_id') and value == 'settled':
        own_debt = any(o.get('id') == links['obligation_id'] and o.get('debtor') == row['actor']
                       for k in (before, after or {}) for o in k.get('interactions', {}).get('obligations', ()))
        if own_debt:
            put('integrity', 1., 'own_settled_obligation')
    if (links.get('agreement_id') or links.get('obligation_id')) and value in (
            'completed', 'settled', 'failed', 'cancelled', 'death'):
        put('reciprocity', float(value in ('completed', 'settled')), 'fulfilled_joint_commitment')

    weighted = {key: value * persona[key] if value is not None and persona[key] is not None else None
                for key, value in vector.items()}
    return dict(vector=vector, basis=basis, weighted=weighted,
                mask={key: value is not None for key, value in vector.items()},
                weighted_mask={key: value is not None for key, value in weighted.items()})


def _persona(mind):
    preferences = {}
    for container, names in (('traits', TRAITS), ('values', VALUES)):
        for key in names:
            value = mind.get(container, {}).get(key)
            if _number(value) and 0 <= value <= 100:
                preferences[key] = (1.5-value/100 if key == 'patience' else .5+value/100)
            else:
                preferences[key] = None
    return preferences


class Recorder:
    """Record raw runtime rows in simulation order within one trajectory.

    `after` is the immediate personal view (or row['personal_after']). The row's
    v56 context observation is the pre-action K. End views are optional per actor
    and may be older than the cutoff. finish() is a repeatable snapshot. It does
    not fill next K with an end view or promote a budget cut to a terminal result.
    """

    def __init__(self, trajectory_id: str, *, episode_id=None, trajectory_domain=None):
        if not _id(trajectory_id) or any(v is not None and not _id(v)
                                         for v in (episode_id, trajectory_domain)):
            raise ValueError('trajectory identity, episode and domain must be nonempty strings')
        self.trajectory_id = trajectory_id
        self.episode_id = episode_id
        self.trajectory_domain = trajectory_domain
        self._rows = []
        self._last = {}
        self._next = {}

    def record(self, row, after=None):
        actor, now = row['actor'], row['at']
        k = row['context']['observation']
        if not _id(actor) or type(now) is not int:
            raise ValueError('record requires an actor and integer simulation time')
        if self._rows and now < self._rows[-1]['at']:
            raise ValueError('decisions must be recorded in simulation order')
        _check_view(k, actor, now)
        if after is None:
            after = row.get('personal_after')
        if after is not None:
            _check_view(after, actor, now)
        if not _id(row['action'].get('verb')):
            raise ValueError('record requires an executed decision verb')
        intervention = row.get('intervention')
        if intervention is not None and not isinstance(intervention, dict):
            raise ValueError('intervention must be a mapping')
        decision = row.get('mind_decision', {})
        context = row['context']
        record = _copy(dict(index=len(self._rows), actor=actor, at=now, pre_k=k, post_k=after,
                            mind=context.get('mind'), brain=context.get('brain'), action=row['action'],
                            trace=decision.get('trace', row.get('trace', [])), receipt=row.get('receipt'),
                            work_before=row.get('work_before'), work_after=row.get('work_after'),
                            personal_plan=row.get('personal_plan'), world_events=row.get('world_events', []),
                            source=row.get('source'), intervention=intervention, role=_role(row),
                            domain=row.get('domain') or row['action'].get('terms', {}).get('kind')
                            or row['action']['verb']))
        if actor in self._last:
            self._next[self._last[actor]] = record['index']
        self._last[actor] = record['index']
        self._rows.append(record)

    def finish(self, endviews: dict, *, at: int, reason: str):
        if type(at) is not int or not _id(reason) or (self._rows and at < self._rows[-1]['at']):
            raise ValueError('finish requires a simulation cutoff and reason')
        count = len(self._rows)
        final_views = {}
        for actor, view in endviews.items():
            _check_view(view, actor)
            latest = self._rows[self._last[actor]]['at'] if actor in self._last else view['at']
            if not latest <= view['at'] <= at:
                raise ValueError('end view outside the recorded interval')
            final_views[actor] = _copy(view)

        ledger = _Evidence()
        pair_ids = set()
        forced = False
        for row in self._rows:
            actor, point = row['actor'], 2*row['index']
            ledger.observe(actor, row['pre_k'], point)
            for event in row['world_events']:
                for party in set(event.get(k) for k in ('actor', 'other')) - {None}:
                    ledger.event(party, event, point+1, row['at'])
            ledger.observe(actor, row['post_k'], point+1)
            intervention = row['intervention'] or {}
            if _forced(row):
                forced = True
                if _id(intervention.get('pair_id')):
                    pair_ids.add(intervention['pair_id'])
        for actor, view in final_views.items():
            ledger.observe(actor, view, 2*count)
        episode = self.episode_id
        if episode is None:
            episode = 'intervention:' + next(iter(pair_ids)) if len(pair_ids) == 1 else self.trajectory_id
        trajectory_domain = self.trajectory_domain or ('controlled' if forced else 'unspecified')
        groups = {}
        for row in self._rows:
            index, actor, now = row['index'], row['actor'], row['at']
            later = self._next.get(index)
            next_k = self._rows[later]['pre_k'] if later is not None else None
            endpoint = next_k if later is not None else final_views.get(actor)
            point = 2*later if later is not None else 2*count
            labels, links = _labels(row, ledger, at)
            labels['next'] = _label(now, at, value='observed' if next_k is not None else None,
                                    at=next_k['at'] if next_k is not None else None)
            persona = _persona(row['mind'] or {})
            final = labels['final']
            fact = final.get('evidence')
            # A later same-actor decision bounds state deltas. Linked factual
            # completion may still be observed after that bound.
            label_end = row['post_k']
            if final['mask'] and fact is not None and endpoint is not None and fact['point'] <= point:
                label_end = endpoint
            elapsed = final['elapsed'] if final['mask'] else 0
            short = _outcomes(row['pre_k'], row['post_k'], persona, elapsed=0, row=row,
                              labels={}, links={})
            outcomes = _outcomes(row['pre_k'], label_end, persona, elapsed=elapsed,
                                 row=row, labels=labels, links=links)
            values = [v for k, v in outcomes['weighted'].items() if k != 'patience' and v is not None]
            actual = final['mask'] and row['role'] != 'waiting' and (label_end is not None or fact is not None)
            observed_return = sum(values) + (outcomes['weighted']['patience'] or 0.) if actual and values else None
            comparison = None
            if actual and endpoint is not None and (fact is None or fact['point'] <= point):
                comparison = dict(at=endpoint['at'], outcomes=_outcomes(
                    row['pre_k'], endpoint, persona, elapsed=endpoint['at']-now,
                    row=row, labels=labels, links=links))
            reported = dict(row, next_k=next_k, next_index=later, end_k=final_views.get(actor) if later is None else None,
                            labels=labels, links=links, persona=persona, immediate_outcomes=short,
                            outcomes=outcomes, return_mask=observed_return is not None, return_at=(
                                label_end['at'] if label_end is not None else None),
                            comparison=comparison, k_digest=digest(row['pre_k']),
                            trajectory_id=self.trajectory_id, episode_id=episode, trajectory_domain=trajectory_domain,
                            provenance='forced_intervention' if _forced(row) else 'runtime_decision')
            reported['return'] = observed_return
            group = groups.setdefault(row['domain'], dict(
                trajectory_id=self.trajectory_id, episode_id=episode, trajectory_domain=trajectory_domain,
                domain=row['domain'], rows=[]))
            group['rows'].append(reported)
        result = dict(schema=SCHEMA, trajectory_id=self.trajectory_id, episode_id=episode,
                      trajectory_domain=trajectory_domain, at=at, reason=reason, groups=list(groups.values()))
        result['coverage'] = coverage(result)
        return _copy(result)


def _reports_rows(reports):
    if isinstance(reports, dict):
        reports = [reports]
    seen = set()
    for report in reports:
        for group in report['groups']:
            for row in group['rows']:
                identity = row['trajectory_id'], row['index']
                if identity not in seen:
                    seen.add(identity)
                    yield row


def coverage(reports):
    """Summarize independent episodes overall and by collection domain, domain and role."""
    rows = list(_reports_rows(reports))

    def counts(data):
        result = Counter(rows=len(data))
        for horizon in ('immediate', 'stage', 'final', 'next'):
            result[horizon+'_observed'] = sum(row['labels'][horizon]['mask'] for row in data)
            result[horizon+'_censored'] = sum(row['labels'][horizon]['censored'] for row in data)
            result[horizon+'_episodes'] = len({row['episode_id'] for row in data if row['labels'][horizon]['mask']})
        result.update(independent_episodes=len({r['episode_id'] for r in data}),
                      trajectories=len({r['trajectory_id'] for r in data}),
                      return_rows=sum(r['return_mask'] for r in data),
                      positive_return_episodes=len({r['episode_id'] for r in data if (r['return'] or 0.) > 0}),
                      negative_return_episodes=len({r['episode_id'] for r in data if (r['return'] or 0.) < 0}),
                      forced_rows=sum(r['provenance'] == 'forced_intervention' for r in data))
        return dict(result)

    domains = defaultdict(list)
    for row in rows:
        domains[row['trajectory_domain'], row['domain'], row['role']].append(row)
    return dict(counts(rows), by_domain=[
        dict(trajectory_domain=trajectory, domain=domain, role=role, **counts(group))
        for (trajectory, domain, role), group in sorted(domains.items())])


def matched_preference(left, right):
    """Return the left-minus-right utility of an actual controlled pair, or None.

    Both branches need the same explicitly paired checkpoint, exact K, persona
    and observation time. Compare only dimensions measured on the same basis
    in both branches. The output is a realized branch comparison.
    """
    li, ri = left['intervention'] or {}, right['intervention'] or {}
    if not (li.get('forced') is True and ri.get('forced') is True and _id(li.get('pair_id'))
            and li['pair_id'] == ri.get('pair_id') and li.get('branch') is not None
            and ri.get('branch') is not None and li['branch'] != ri['branch']
            and left['trajectory_id'] != right['trajectory_id'] and left['episode_id'] == right['episode_id']
            and left['trajectory_domain'] == right['trajectory_domain']
            and left['pre_k'] == right['pre_k'] and left['actor'] == right['actor']
            and left['persona'] == right['persona'] and left['action'] != right['action']):
        return None
    a, b = left['comparison'], right['comparison']
    if a is None or b is None or a['at'] != b['at']:
        return None
    a, b = a['outcomes'], b['outcomes']
    delta = sum(a['weighted'][key]-b['weighted'][key] for key in PREFERENCES
                if a['weighted_mask'][key] and b['weighted_mask'][key] and a['basis'][key] == b['basis'][key])
    return delta if abs(delta) > 1e-9 else None


def _encode_trace(row, parameter):
    import torch
    from .brain_features_v56 import GOAL_CONTEXT_WIDTH, HIDDEN, OPTION_WIDTH, SELF_WIDTH, TOKEN_WIDTH

    trace = row['trace']
    if not trace or trace[0].get('stage') != 'personal_goal':
        return None

    def tensor(data, shape):
        result = torch.as_tensor(data, dtype=parameter.dtype, device='cpu')
        if shape[0] == 0 and result.shape == (0,):
            result = result.reshape(shape)
        if result.shape != shape or not torch.isfinite(result).all().item():
            raise ValueError('invalid trace tensor')
        return result.to(parameter.device)

    root = trace[0]
    try:
        captured = root['features']
        sizes = dict(self_state=(SELF_WIDTH,), entities=(len(captured['entities']), TOKEN_WIDTH),
                     recurrent=(HIDDEN,), goals=(len(captured['goals']), 32),
                     plans=(len(captured['goals']), GOAL_CONTEXT_WIDTH))
        data = {key: tensor(captured[key], size) for key, size in sizes.items()}
        steps = []
        for choice in trace:
            stage = choice['stage']
            if stage not in ('personal_goal', 'control', 'route', 'target', 'terms'):
                continue
            features = None if stage == 'personal_goal' else choice['features']
            size = sizes['goals'][0] if features is None and stage == 'personal_goal' else len(features)
            index = choice['selected']
            if type(index) is not int or not 0 <= index < size:
                return None
            options = None if stage == 'personal_goal' else tensor(features, (size, OPTION_WIDTH))
            steps.append((choice, options, size, index))
    except (KeyError, TypeError, ValueError, RuntimeError, OverflowError):
        return None
    return data, steps


def _step_logits(model, latent, data, step):
    choice, options, _, _ = step
    if choice['stage'] == 'personal_goal':
        return model.goal_logits(latent, data['goals'], data['plans'])
    return model.logits(choice['stage'], latent, options)


def _pair_step(left, right):
    """Find the first genuine choice divergence with identical candidate order."""
    if left[0][0]['features'] != right[0][0]['features']:
        return None
    for a, b in zip(left, right):
        x, _, n, i = a
        y, _, _, j = b
        if any(x.get(key) != y.get(key) for key in ('stage', 'field', 'options', 'choices', 'features')):
            return None
        if i != j and n > 1:
            return a, i, j
    return None


def training_loss(model, reports):
    """Return (loss, metrics) for the v56/v57 model and captured reports.

    On a valid controlled pair use the logit difference at the first differing
    choice. Otherwise only runtime decisions with nonzero observed mature
    returns contribute. Positive returns use chosen log probability and
    negative returns use the log probability of the other options. The scalar
    weights are bounded. Average decisions within episode before balancing
    collection domain, decision domain, role and return sign.
    """
    import torch
    from torch.nn.functional import softplus

    parameter = next(p for p in model.parameters() if p.requires_grad)
    observations = list(_reports_rows(reports))
    totals = defaultdict(lambda: defaultdict(list))
    forced_pairs = defaultdict(list)
    usable = set()
    pair_count = 0
    for row in observations:
        forced = row['provenance'] == 'forced_intervention'
        signal = row['return']
        if forced and row['comparison'] is not None:
            pair_id = _id((row['intervention'] or {}).get('pair_id'))
            encoded = _encode_trace(row, parameter) if pair_id else None
            if encoded is not None:
                forced_pairs[row['episode_id'], pair_id].append((row, encoded))
        if forced or signal is None or abs(signal) <= 1e-9:
            continue
        encoded = _encode_trace(row, parameter)
        if encoded is None:
            continue
        data, steps = encoded
        eligible = [step for step in steps if step[2] > 1]
        if not eligible:
            continue
        latent = model.condition(data)
        losses = []
        for step in eligible:
            logits = _step_logits(model, latent, data, step)
            chosen = step[3]
            wanted = logits[chosen] if signal > 0 else torch.logsumexp(
                torch.cat((logits[:chosen], logits[chosen+1:])), dim=0)
            losses.append(torch.logsumexp(logits, dim=0)-wanted)
        stratum = row['trajectory_domain'], row['domain'], row['role'], 'positive' if signal > 0 else 'negative'
        totals[stratum][row['episode_id']].append(tanh(abs(signal))*torch.stack(losses).mean())
        usable.add((row['trajectory_id'], row['index']))
    for pairs in forced_pairs.values():
        for (left, (data, left_steps)), (right, (_, right_steps)) in combinations(pairs, 2):
            signal = matched_preference(left, right)
            if signal is None:
                continue
            comparison = _pair_step(left_steps, right_steps)
            if comparison is None:
                continue
            step, i, j = comparison
            logits = _step_logits(model, model.condition(data), data, step)
            margin = (logits[i]-logits[j]) * (1. if signal > 0 else -1.)
            stratum = left['trajectory_domain'], 'paired', tuple(sorted((left['role'], right['role']))), 'relative'
            totals[stratum][left['episode_id']].append(tanh(abs(signal))*softplus(-margin))
            usable.update((row['trajectory_id'], row['index']) for row in (left, right))
            pair_count += 1
    strata = [torch.stack([torch.stack(items).mean() for items in episodes.values()]).mean()
              for episodes in totals.values()]
    loss = torch.stack(strata).mean() if strata else parameter.flatten()[0]*0.
    return loss, dict(rows=len(observations), usable_rows=len(usable), pairs=pair_count,
                      strata=len(strata), independent_episodes=len({k for episodes in totals.values() for k in episodes}))
