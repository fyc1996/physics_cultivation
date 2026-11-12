"""Policy rows executed against the native society transaction and clock."""
from copy import deepcopy
from types import SimpleNamespace

import pytest

from prototype.npc_policy import teaching_v63 as teaching
from prototype.npc_policy.mind_v5 import digest
from prototype.shared_world.social_v55 import SocialWorld


STUDENT, TEACHER, OTHER = 'actor.0', 'actor.1', 'actor.2'
RECIPE = 'proc.binder'


class Session:
    def __init__(self):
        self.world = SocialWorld.fixture(count=8, seed=31)
        self.minds = {a: SimpleNamespace(state={'episodes': []}) for a in (STUDENT, TEACHER, OTHER)}
        self.serial = 0

    def submit(self, actor, action, *, reason=None):
        self.serial += 1
        at = self.view(actor)['at']
        receipt = self.world.command(f'teaching-test.{self.serial}', actor, action['verb'], **action['terms'])
        assert receipt['accepted'] == (reason is None), receipt
        if reason is not None:
            assert receipt['reason'] == reason
        self.minds[actor].state['episodes'].append(dict(at=at, action=action, **receipt))
        return receipt['reference']

    def view(self, actor):
        return self.world.observe(actor)

    def rows(self, actor, verb=None):
        result = teaching.candidates(self.view(actor), self.minds[actor])
        return [r for r in result if verb is None or r['action']['verb'] == verb]

    def plan(self, actor, row):
        return teaching.assess(self.view(actor), self.minds[actor], row)

    def offer(self, actor=STUDENT, fee=4, ttl=600, seconds=1800):
        return dict(verb='society_propose', terms=dict(to=TEACHER if actor == STUDENT else STUDENT,
                    kind='teaching', ttl=ttl, terms=dict(teacher=TEACHER, recipe=RECIPE,
                                                         fee=fee, seconds=seconds)))

    def accept(self, key, actor=TEACHER, version=1):
        self.submit(actor, dict(verb='society_respond', terms=dict(proposal=key, version=version,
                                                                  decision='accept')))
        return next(g['id'] for g in self.view(actor)['society']['agreements'] if g['proposal'] == key)


def command(verb, **terms):
    return dict(verb=verb, terms=terms)


def test_open_duplicate_and_prior_native_rejection_are_excluded_until_closure():
    s = Session()
    s.submit(TEACHER, command('inform', to=STUDENT, topic='skills'))
    first = s.offer(fee=2, ttl=20)
    proposal = s.submit(STUDENT, first)
    retry = s.offer(fee=2, ttl=123)
    s.submit(STUDENT, retry, reason='duplicate_society_proposal')
    view, mind = s.view(STUDENT), s.minds[STUDENT]
    assert {digest(first), digest(retry)} <= teaching.exclusions(view, mind)
    assert all(r['action']['terms']['terms'] != first['terms']['terms']
               for r in s.rows(STUDENT, 'society_propose'))
    duplicate = s.plan(STUDENT, {'action': retry})
    assert duplicate['feasibility'] == 'blocked' and proposal in duplicate['evidence']
    unrelated = {'action': command('inform', to=TEACHER, topic='money')}
    assert s.plan(STUDENT, unrelated) is None
    assert digest(unrelated['action']) not in teaching.exclusions(view, mind)
    s.submit(STUDENT, command('society_withdraw', proposal=proposal, version=1))
    assert digest(retry) not in teaching.exclusions(s.view(STUDENT), mind)
    s.submit(STUDENT, retry)
    s.world.validate()


def test_rejected_counter_reopens_when_the_parallel_quote_expires():
    s = Session()
    blocking = s.submit(STUDENT, s.offer(fee=2, ttl=60))
    pending = s.submit(STUDENT, s.offer(fee=4))
    counter = command('society_respond', proposal=pending, version=1, decision='counter',
                      terms=s.offer(fee=2)['terms']['terms'])
    s.submit(TEACHER, counter, reason='duplicate_society_proposal')
    view, mind = s.view(TEACHER), s.minds[TEACHER]
    assert digest(counter) in teaching.exclusions(view, mind)
    assert blocking in s.plan(TEACHER, {'action': counter})['evidence']
    assert counter not in [r['action'] for r in s.rows(TEACHER)]
    s.world.advance(60)
    assert digest(counter) not in teaching.exclusions(s.view(TEACHER), mind)
    row = next(r for r in s.rows(TEACHER) if r['action'] == counter)
    child = s.submit(TEACHER, row['action'])
    s.accept(child, actor=STUDENT, version=2)
    s.world.validate()


def test_paid_counter_converges_between_real_quotes_and_preserves_other_replies():
    s = Session()
    first = s.submit(STUDENT, s.offer(fee=2))
    quote = dict(s.offer()['terms']['terms'], fee=8)
    counter = s.submit(TEACHER, command('society_respond', proposal=first, version=1,
                                        decision='counter', terms=quote))
    rows = [r for r in s.rows(STUDENT, 'society_respond') if r['action']['terms']['proposal'] == counter]
    assert {r['action']['terms']['decision'] for r in rows} == {'accept', 'counter', 'decline'}
    counters = [r for r in rows if r['action']['terms']['decision'] == 'counter']
    assert all(r['action']['terms']['terms'] != quote for r in counters)
    assert all(r['action']['terms']['terms'] != s.offer(fee=2)['terms']['terms'] for r in counters)
    middle = next(r for r in counters if r['action']['terms']['terms']['fee'] == 5
                  and r['action']['terms']['terms']['seconds'] == 1800)
    same_fee = next(r for r in counters if r['action']['terms']['terms']['fee'] == 2)
    plan = s.plan(STUDENT, middle)
    assert plan['selection_adjustment'] > s.plan(STUDENT, same_fee)['selection_adjustment']
    assert plan['deadline_kind'] == 'offer_expiry'
    assert plan['tradeoffs']['tuition_delta'] == -5
    assert {first, counter} <= set(plan['evidence'])
    revised = s.submit(STUDENT, middle['action'])
    s.accept(revised, version=3)
    s.world.validate()


def test_busy_student_keeps_communication_without_blocking_teachers_own_return():
    s = Session()
    s.submit(STUDENT, command('travel', place='fields'))
    s.submit(TEACHER, command('travel', place='guild'))
    s.world.advance(300)
    proposal = s.submit(TEACHER, s.offer(actor=TEACHER))
    s.submit(STUDENT, command('gather', source='rice_fields', quantity=1))
    accept = next(r for r in s.rows(STUDENT, 'society_respond') if r['route'] == 'accept')
    assert s.plan(STUDENT, accept)['first_action_at'] == s.view(STUDENT)['at']
    agreement = s.accept(proposal, STUDENT)
    assert not s.rows(STUDENT, 'travel')
    s.submit(STUDENT, command('travel', place='valley'), reason='actor_busy')
    travel, = s.rows(TEACHER, 'travel')
    assert travel['evidence_refs'] == [agreement]
    s.submit(TEACHER, travel['action'])
    s.world.advance(300)
    travel, = s.rows(STUDENT, 'travel')
    s.submit(STUDENT, travel['action'])
    s.world.validate()


def test_both_roles_travel_then_consent_and_native_clock_settles_paid_lesson():
    s = Session()
    s.submit(STUDENT, command('travel', place='fields'))
    s.submit(TEACHER, command('travel', place='guild'))
    s.world.advance(300)
    agreement = s.accept(s.submit(STUDENT, s.offer()))
    balances = {a: s.view(a)['self']['money'] for a in (STUDENT, TEACHER)}
    for actor, objective in ((STUDENT, 'learning.skill'), (TEACHER, 'resources.money')):
        row, = s.rows(actor, 'travel')
        assert (row['objective'], row['evidence_refs'][0]) == (objective, agreement)
        assert row['action'] == command('travel', place='valley')
        assert not s.rows(actor, 'society_work')
        plan = s.plan(actor, row)
        assert plan['family'] == 'teaching'
        assert plan['steps'][0] == row['action']
        assert plan['selection_adjustment'] > 0
        assert s.plan(actor, dict(row, evidence_refs=[])) is None
        s.submit(actor, row['action'])
        assert not s.rows(actor, 'travel')
    s.world.advance(300)
    for actor, other in ((STUDENT, TEACHER), (TEACHER, STUDENT)):
        s.submit(other, command('inform', to=actor, topic='skills'))
        work, = s.rows(actor, 'society_work')
        plan = s.plan(actor, work)
        assert plan['steps'][0] == command('society_work', agreement=agreement)
        assert plan['tradeoffs']['peer_ready'] is (actor == TEACHER)
        s.submit(actor, work['action'])
        assert not s.rows(actor, 'society_work')
        wait = dict(work, action=command('wait', seconds=300))
        retained = s.plan(actor, wait)
        assert retained['tradeoffs']['preserves_agreed_outcome']
        assert agreement in retained['evidence']
        assert retained['selection_adjustment'] > 0
    s.world.advance(1799)
    assert RECIPE not in s.view(STUDENT)['society']['skills']
    s.world.advance(1)
    student, teacher = s.view(STUDENT), s.view(TEACHER)
    done, = student['society']['agreements']
    assert done['status'] == 'completed' and done['tuition'] == 4
    assert done['contributions'] == {STUDENT: 1800, TEACHER: 1800}
    assert (student['self']['money'], teacher['self']['money']) == (balances[STUDENT] - 4, balances[TEACHER] + 4)
    assert RECIPE in student['society']['skills']
    assert not s.rows(STUDENT, 'society_work') and not s.rows(TEACHER, 'travel')
    assert teaching.candidates(s.view(OTHER), s.minds[OTHER]) == []
    s.world.validate()


def test_private_remote_movement_cannot_be_inferred_and_work_rejection_is_scoped():
    s = Session()
    agreement = s.accept(s.submit(STUDENT, s.offer()))
    work, = s.rows(TEACHER, 'society_work')
    s.submit(STUDENT, command('travel', place='fields'))
    s.world.advance(300)
    plan = s.plan(TEACHER, work)
    assert plan['feasibility'] == 'conditional' and plan['reason'] == 'partner_location_unknown'
    s.submit(TEACHER, work['action'], reason='participants_not_at_workplace')
    assert not s.rows(TEACHER, 'society_work')
    assert not s.rows(TEACHER, 'travel')
    assert s.plan(TEACHER, {'action': command('travel', place='guild')}) is None
    s.submit(STUDENT, command('inform', to=TEACHER, topic='skills'))
    assert not s.rows(TEACHER, 'society_work')
    travel, = s.rows(STUDENT, 'travel')
    s.submit(STUDENT, travel['action'])
    s.world.advance(300)
    s.submit(STUDENT, command('inform', to=TEACHER, topic='skills'))
    work, = s.rows(TEACHER, 'society_work')
    s.submit(TEACHER, work['action'])
    assert s.view(STUDENT)['society']['agreements'][0]['ready'] == [TEACHER]
    assert agreement in work['evidence_refs']
    s.world.validate()


@pytest.mark.parametrize('amount', [0, 8])
def test_own_funds_gate_work_but_leave_accept_decline_and_exit(amount):
    s = Session()
    proposal = s.submit(TEACHER, s.offer(actor=TEACHER, fee=8))
    replies = s.rows(STUDENT, 'society_respond')
    assert {'accept', 'counter', 'decline'} == {r['action']['terms']['decision'] for r in replies}
    accept = next(r for r in replies if r['action']['terms']['decision'] == 'accept')
    assert s.plan(STUDENT, accept)['tradeoffs']['cash_shortfall'] == 1
    agreement = s.accept(proposal, actor=STUDENT)
    s.submit(TEACHER, command('society_work', agreement=agreement))
    if amount:
        grant = s.submit(TEACHER, command('social_propose', to=STUDENT, kind='gift', ttl=60,
                                          terms={'amount': amount}))
        s.submit(STUDENT, command('social_respond', proposal=grant, version=1, decision='accept'))
        work, = s.rows(STUDENT, 'society_work')
        s.submit(STUDENT, work['action'])
    else:
        assert not s.rows(STUDENT, 'society_work')
        s.submit(STUDENT, command('society_work', agreement=agreement), reason='tuition_unfunded')
        exit_row, = s.rows(STUDENT, 'society_exit')
        s.submit(STUDENT, exit_row['action'])
    s.world.validate()


def test_views_and_memory_are_read_only_and_travel_needs_a_native_opportunity():
    s = Session()
    s.submit(STUDENT, command('travel', place='fields'))
    s.world.advance(300)
    s.accept(s.submit(STUDENT, s.offer()))
    row, = s.rows(STUDENT, 'travel')
    view, mind = s.view(STUDENT), s.minds[STUDENT]
    view['society']['opportunities'] = []
    before = deepcopy((view, mind.state))
    assert s.plan(STUDENT, row)['feasibility'] != 'blocked'
    assert teaching.assess(view, mind, row)['feasibility'] == 'blocked'
    assert all(r['action']['verb'] != 'travel' for r in teaching.candidates(view, mind))
    assert (view, mind.state) == before


def test_exit_accounts_for_foregone_outcome_during_actual_travel():
    s = Session()
    s.submit(STUDENT, command('travel', place='fields'))
    s.world.advance(300)
    agreement = s.accept(s.submit(STUDENT, s.offer()))
    travel, = s.rows(STUDENT, 'travel')
    s.submit(STUDENT, travel['action'])
    row, = s.rows(STUDENT, 'society_exit')
    plan = s.plan(STUDENT, row)
    assert plan['feasibility'] != 'blocked'
    assert plan['tradeoffs']['forgoes_agreed_outcome']
    assert plan['selection_adjustment'] < 0
    s.submit(STUDENT, row['action'])
    assert next(g for g in s.view(STUDENT)['society']['agreements']
                if g['id'] == agreement)['status'] == 'cancelled'


def test_unfinished_lesson_is_a_cost_of_an_additional_commitment():
    s = Session()
    action = s.offer(fee=8, seconds=3600)
    action['terms']['terms']['recipe'] = 'proc.medium1'
    row = dict(action=action, objective='learning.skill', route='society_propose', target=TEACHER)
    before = s.plan(STUDENT, row)
    agreement = s.accept(s.submit(STUDENT, s.offer()))
    after = s.plan(STUDENT, row)
    assert agreement in after['tradeoffs']['unfinished_lessons']
    assert agreement in after['evidence']
    assert after['selection_adjustment'] < before['selection_adjustment']
