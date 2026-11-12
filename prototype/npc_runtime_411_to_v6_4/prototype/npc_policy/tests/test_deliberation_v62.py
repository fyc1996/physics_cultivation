import unittest
from copy import deepcopy

from prototype.npc_policy import deliberation_v62 as plans
from prototype.npc_policy.mind_v61 import Mind
from prototype.shared_world.world_v61 import SocialWorld, options as world_options


A, B, C = 'actor.0', 'actor.1', 'actor.2'


def candidates(rows, verb, **terms):
    return [row for row in rows if row['action']['verb'] == verb
            and all(row['action']['terms'].get(key) == value for key, value in terms.items())]


class DomainPlanTests(unittest.TestCase):
    def setUp(self):
        self.world = SocialWorld.fixture(count=5, seed=61, variant='workshops')
        self.sequence = 0

    def command(self, actor, verb, **terms):
        self.sequence += 1
        receipt = self.world.command(f'v62-test.{self.sequence}', actor, verb, **terms)
        self.assertTrue(receipt['accepted'], receipt)
        return receipt['reference']

    def project(self, actor, rows=None):
        view = self.world.observe(actor)
        mind = Mind.create(actor, 62)
        return view, mind, plans.expand(view, mind, world_options(view) if rows is None else rows)

    def test_busy_journey_acceptance_and_bounded_native_counter(self):
        key = self.command(A, 'journey_propose', to=B, quantity=3, ttl=800)
        view = self.world.observe(B)
        mind = Mind.create(B, 62)
        rows = world_options(view)
        now = view['at']
        view['active_work'] = dict(id='own.long.job', kind='make', due=now + 3400)
        cancel = dict(key='original', action=dict(verb='cancel', terms={}),
                      route='cancel', target='self', domain='self', objective='resources.materials')
        rows.append(cancel)
        before = deepcopy((view, rows, mind.state))
        expanded = plans.expand(view, mind, rows)
        self.assertEqual(before, (view, rows, mind.state))
        self.assertEqual(expanded, plans.expand(view, mind, expanded))
        accept, = candidates(expanded, 'journey_respond', proposal=key, decision='accept')
        blocked = plans.describe(view, mind, accept)
        self.assertEqual(('journey', 'blocked', now + 3400, now + 4000, now + 800),
                         tuple(blocked[k] for k in ('family', 'feasibility', 'earliest_start',
                                                    'expected_finish', 'deadline')))
        self.assertEqual('journey_completion', blocked['deadline_kind'])
        ordinary_counter, = [row for row in candidates(expanded, 'journey_respond', decision='counter')
                             if 'ttl' not in row['action']['terms']]
        self.assertEqual(now + 800, plans.describe(view, mind, ordinary_counter)['deadline'])
        self.assertEqual([cancel], candidates(expanded, 'cancel'))
        self.assertEqual(1, len(plans.describe(view, mind, cancel)['steps']))
        ttl_counters = [row for row in candidates(expanded, 'journey_respond', decision='counter')
                        if 'ttl' in row['action']['terms']]
        self.assertIn(len(ttl_counters), (1, 2))
        for counter in ttl_counters:
            plan = plans.describe(view, mind, counter)
            self.assertEqual('conditional', plan['feasibility'])
            self.assertLess(plan['expected_finish'], plan['deadline'])
            self.assertIn(key, plan['evidence'])
        self.command(B, 'journey_respond', **ttl_counters[0]['action']['terms'])

    def test_journey_strict_deadline_and_unknown_partner(self):
        key = self.command(A, 'journey_propose', to=B, quantity=3, ttl=600)
        view, mind, rows = self.project(B)
        accept, = candidates(rows, 'journey_respond', decision='accept')
        plan = plans.describe(view, mind, accept)
        self.assertEqual(plan['deadline'], plan['expected_finish'])
        self.assertEqual('blocked', plan['feasibility'])
        # Even a genuinely occupied counterpart supplies no timing to this view.
        self.command(A, 'travel', place='guild')
        updated, _, _ = self.project(B)
        self.assertEqual(plan, plans.describe(updated, mind, accept))
        self.assertIn(key, plan['evidence'])
        self.assertLessEqual(len(plan['steps']), 3)

    def test_native_journey_travel_and_gather_keep_existing_bindings(self):
        for actor in (A, B):
            self.command(actor, 'travel', place='fields')
        self.world.advance(300)
        key = self.command(A, 'journey_propose', to=B, destination='fields',
                           source='rice_fields', quantity=2, ttl=1000)
        self.command(B, 'journey_respond', proposal=key, decision='accept', version=1)
        for actor in (A, B):
            self.command(actor, 'journey_check_in', agreement=key)
        view, mind, rows = self.project(B)
        gather, = candidates(rows, 'gather', source='rice_fields', quantity=2)
        bound = dict(gather, objective='resources.materials', goal_id='my-goal', key='bound')
        expanded = plans.expand(view, mind, [bound])
        actual, = candidates(expanded, 'gather', source='rice_fields', quantity=2)
        self.assertEqual(('resources.materials', 'my-goal', 'bound'),
                         (actual['objective'], actual['goal_id'], actual['key']))
        plan = plans.describe(view, mind, actual)
        self.assertEqual('journey', plan['family'])
        self.assertEqual(view['at'] + 300, plan['expected_finish'])
        self.assertIn(key, plan['evidence'])
        unrelated = dict(actual, action=dict(verb='gather', terms=dict(source='rice_fields', quantity=1)))
        self.assertEqual('other', plans.describe(view, mind, unrelated)['family'])

    def test_paid_teaching_proposal_expiry_is_a_response_deadline(self):
        key = self.command(B, 'society_propose', to=A, kind='teaching', ttl=60,
                           terms=dict(teacher=B, recipe='proc.binder', seconds=3600, fee=2))
        view, mind, rows = self.project(A, [])
        now = view['at']
        accept, = candidates(rows, 'society_respond', proposal=key, decision='accept')
        day_job = dict(id='long', kind='practice', due=now + 86400)
        view['active_work'] = day_job
        plan = plans.describe(view, mind, accept)
        self.assertEqual(('teaching', now + 60, 'offer_expiry', now + 86400, now + 90000, 'conditional'),
                         tuple(plan[k] for k in ('family', 'deadline', 'deadline_kind',
                                                 'earliest_start', 'expected_finish', 'feasibility')))
        counters = candidates(rows, 'society_respond', proposal=key, decision='counter')
        self.assertTrue(any(row['action']['terms']['terms']['seconds'] == 1800 for row in counters))
        for counter in counters:
            self.assertEqual(now + 60, plans.describe(view, mind, counter)['deadline'])
        self.command(A, 'society_respond', proposal=key, version=1, decision='accept')
        agreement = self.world.observe(B)['society']['agreements'][0]['id']
        self.command(B, 'society_work', agreement=agreement)
        view, mind, rows = self.project(A, [])
        work, = candidates(rows, 'society_work', agreement=agreement)
        plan = plans.describe(view, mind, work)
        self.assertEqual(('feasible', view['at'], view['at'] + 3600, None),
                         tuple(plan[k] for k in ('feasibility', 'earliest_start', 'expected_finish', 'deadline')))
        self.command(A, 'society_work', agreement=agreement)
        view, mind, rows = self.project(A, [])
        exit_row, = candidates(rows, 'society_exit', agreement=agreement)
        self.assertEqual('teaching', plans.describe(view, mind, exit_row)['family'])
        working = plans.describe(view, mind, work)
        self.assertEqual(('job_completion', view['at'] + 3600),
                         (working['deadline_kind'], working['deadline']))

    def test_known_teaching_composition_is_paid_and_bounded(self):
        self.command(B, 'inform', to=A, topic='skills')
        view, mind, rows = self.project(A, [])
        offers = candidates(rows, 'society_propose', to=B, kind='teaching')
        self.assertTrue(1 <= len(offers) <= 6)
        paid = next(row for row in offers if row['action']['terms']['terms']['fee'] > 0)
        plan = plans.describe(view, mind, paid)
        self.assertEqual('offer_expiry', plan['deadline_kind'])
        self.assertEqual('conditional', plan['feasibility'])
        self.assertTrue(plan['evidence'])
        self.command(A, 'society_propose', **paid['action']['terms'])

    def test_own_teacher_can_offer_or_counter_low_middle_and_high_paid_terms(self):
        lesson = dict(teacher=B, recipe='proc.binder', seconds=1800, fee=0)
        self.command(A, 'inquire', to=B, topic='skills')
        view, mind, rows = self.project(B, [])
        offers = [row for row in candidates(rows, 'society_propose', to=A, kind='teaching')
                  if row['action']['terms']['terms']['recipe'] == lesson['recipe']]
        self.assertTrue({2, 8, 32} <= {row['action']['terms']['terms']['fee'] for row in offers})
        self.assertTrue(all(row['objective'] == 'resources.money' for row in offers))

        proposal = self.command(A, 'society_propose', to=B, kind='teaching', ttl=60, terms=lesson)
        view = self.world.observe(B)
        accept = dict(key='existing-key', goal_id='existing-goal', objective='learning.skill',
                      domain='cooperation', route='accept', target=A,
                      action=dict(verb='society_respond', terms=dict(proposal=proposal, version=1,
                                                                   decision='accept')))
        rows = plans.expand(view, mind, [accept])
        self.assertEqual(('resources.money', 'existing-key', 'existing-goal'),
                         (rows[0]['objective'], rows[0]['key'], rows[0]['goal_id']))
        self.assertEqual('learning.skill', accept['objective'])
        counters = candidates(rows, 'society_respond', proposal=proposal, decision='counter')
        self.assertTrue({2, 8, 32} <= {row['action']['terms']['terms']['fee'] for row in counters})
        self.assertTrue(all(row['objective'] == 'resources.money' for row in counters))
        middle = next(row for row in counters if row['action']['terms']['terms']['fee'] == 8)
        self.assertEqual(view['at'] + 60, plans.describe(view, mind, middle)['deadline'])
        self.command(B, 'society_respond', **middle['action']['terms'])

    def test_money_inquiry_claim_truthful_refusal_and_private_verification(self):
        inquiry = self.command(B, 'inquire', to=A, topic='money')
        view, mind, rows = self.project(A, [])
        for verb in ('inform', 'refuse'):
            row, = candidates(rows, verb, inquiry=inquiry)
            plan = plans.describe(view, mind, row)
            self.assertEqual('evidence', plan['family'])
            self.assertIn(inquiry, plan['evidence'])
            if verb == 'inform':
                self.command(A, verb, **row['action']['terms'])
        claim_row = next(row for row in candidates(rows, 'claim', to=B, topic='money')
                         if row['action']['terms']['value'] != view['self']['money'])
        claim = self.command(A, 'claim', **claim_row['action']['terms'])
        view, mind, rows = self.project(B, [])
        verify, = candidates(rows, 'social_verify', claim=claim)
        proof = verify['action']['terms']['proof']
        self.assertEqual({claim, proof}, set(plans.describe(view, mind, verify)['evidence']))
        self.assertFalse(candidates(self.project(C, [])[2], 'social_verify'))
        self.command(B, 'social_verify', **verify['action']['terms'])
        self.assertFalse(candidates(self.project(B, [])[2], 'social_verify', claim=claim))

    def test_two_leg_journey_and_own_travel_already_underway(self):
        self.command(A, 'travel', place='guild')
        self.world.advance(300)
        key = self.command(B, 'journey_propose', to=A, quantity=1, ttl=1200)
        view, mind, rows = self.project(A, [])
        accept, = candidates(rows, 'journey_respond', proposal=key, decision='accept')
        now = view['at']
        plan = plans.describe(view, mind, accept)
        self.assertEqual(now + 900, plan['expected_finish'])
        self.assertEqual(['valley', 'fields'], plan['steps'][1]['places'])
        self.assertEqual('conditional', plan['feasibility'])
        self.command(A, 'travel', place='valley')
        view, mind, _ = self.project(A, [])
        plan = plans.describe(view, mind, accept)
        self.assertEqual(now + 300, plan['earliest_start'])
        self.assertEqual(['fields'], plan['steps'][1]['places'])
        self.assertEqual(now + 900, plan['expected_finish'])

    def test_completed_baskets_can_be_contributed_immediately_before_deadline(self):
        for actor in (A, B):
            self.command(actor, 'travel', place='fields')
        self.world.advance(300)
        journey = self.command(A, 'journey_propose', to=B, source='rice_fields',
                               quantity=2, ttl=500)
        self.command(B, 'journey_respond', proposal=journey, version=1, decision='accept')
        for actor in (A, B):
            self.command(actor, 'journey_check_in', agreement=journey)
        for actor in (A, B):
            self.command(actor, 'gather', source='rice_fields', quantity=2)
        self.world.advance(499)
        for actor in (A, B):
            view, mind, rows = self.project(actor, [])
            row, = candidates(rows, 'journey_contribute', agreement=journey)
            plan = plans.describe(view, mind, row)
            self.assertEqual(view['at'], plan['expected_finish'])
            self.assertGreater(plan['deadline'], plan['expected_finish'])
            self.assertIn(row['action']['terms']['work'], plan['evidence'])
            self.command(actor, 'journey_contribute', **row['action']['terms'])

    def test_fixed_source_counter_uses_observed_stock_and_new_term_version(self):
        for actor in (A, B):
            self.command(actor, 'travel', place='fields')
        self.world.advance(300)
        self.command(A, 'gather', source='rice_fields', quantity=10)
        self.world.advance(300)
        journey = self.command(A, 'journey_propose', to=B, source='rice_fields',
                               quantity=8, ttl=1800)
        view, mind, rows = self.project(B, [])
        counter, = [row for row in candidates(rows, 'journey_respond', proposal=journey,
                                               decision='counter', quantity=5)
                    if 'ttl' in row['action']['terms'] and
                    row['action']['terms'].get('source', 'rice_fields') == 'rice_fields']
        self.assertEqual('conditional', plans.describe(view, mind, counter)['feasibility'])
        self.command(B, 'journey_respond', **counter['action']['terms'])
        revised = self.world.observe(A)['interaction_v60']['agreements'][0]
        self.assertEqual(2, revised['version'])
        self.assertEqual(view['at'] + counter['action']['terms']['ttl'], revised['due'])

    def test_waiting_teaching_occupies_only_the_ready_actor(self):
        p = self.command(B, 'society_propose', to=A, kind='teaching', ttl=600,
                         terms=dict(teacher=B, recipe='proc.binder', seconds=1800, fee=2))
        self.command(A, 'society_respond', proposal=p, version=1, decision='accept')
        agreement = self.world.observe(B)['society']['agreements'][0]['id']
        self.command(B, 'society_work', agreement=agreement)
        for actor in (A, B):
            journey = self.command(C, 'journey_propose', to=actor, quantity=1, ttl=1500)
            view, mind, rows = self.project(actor, [])
            accept, = candidates(rows, 'journey_respond', proposal=journey, decision='accept')
            plan = plans.describe(view, mind, accept)
            if actor == B:
                self.assertIsNone(plan['earliest_start'])
                self.assertIsNone(plan['expected_finish'])
                self.assertEqual('own_work_release_unknown', plan['reason'])
            else:
                self.assertEqual(view['at'], plan['earliest_start'])
                self.assertEqual(view['at'] + 600, plan['expected_finish'])

    def test_private_disclosure_and_mediation_follow_authorized_menu(self):
        self.command(B, 'inquire', to=A, topic='money')
        self.command(A, 'claim', to=B, topic='money', value=99)
        proof = self.command(A, 'inform', to=C, topic='money')
        view, mind, rows = self.project(A, [])
        disclose, = candidates(rows, 'social_disclose', to=B, proof=proof)
        self.assertEqual([proof], plans.describe(view, mind, disclose)['evidence'])
        self.assertFalse(candidates(self.project(C, [])[2], 'social_disclose', proof=proof))
        self.command(A, 'social_disclose', **disclose['action']['terms'])

        self.command(A, 'travel', place='guild')
        self.command(B, 'travel', place='guild')
        self.command(C, 'travel', place='fields')
        self.world.advance(300)
        self.command(C, 'gather', source='dew.spring_bank', quantity=10)
        self.world.advance(300)
        herb = next(lot['id'] for lot in self.world.observe(C)['inventory'] if lot['item'] == 'res.dew_herb')
        self.command(C, 'travel', place='valley')
        self.world.advance(300)
        self.command(C, 'travel', place='guild')
        self.world.advance(300)
        self.command(C, 'organization_join', organization='valley_guild')
        self.command(C, 'organization_contribute', organization='valley_guild', lot=herb, quantity=10)
        self.command(A, 'inquire', to=C, topic='skills')
        loan = self.command(B, 'social_propose', to=A, kind='loan', ttl=60,
                            terms=dict(amount=5, duration=10))
        self.command(A, 'social_respond', proposal=loan, version=1, decision='accept')
        view, mind, rows = self.project(A, [])
        repair, = candidates(rows, 'social_propose', kind='compensation')
        debt = repair['action']['terms']['terms']['obligation']
        self.assertEqual([debt], plans.describe(view, mind, repair)['evidence'])
        offer = self.command(A, 'social_propose', **repair['action']['terms'])
        view, mind, rows = self.project(A, [])
        request, = candidates(rows, 'social_request_mediation', proposal=offer, mediator=C)
        plan = plans.describe(view, mind, request)
        self.assertEqual({debt, offer}, set(plan['evidence']))
        self.assertEqual('conditional', plan['feasibility'])
        case = self.command(A, 'social_request_mediation', **request['action']['terms'])
        self.assertFalse(candidates(self.project(C, [])[2], 'social_mediate', case=case))
        view, mind, rows = self.project(B, [])
        consent, = candidates(rows, 'social_consent_mediation', case=case, decision='accept')
        self.assertEqual({case, debt, offer}, set(plans.describe(view, mind, consent)['evidence']))
        self.command(B, 'social_consent_mediation', **consent['action']['terms'])
        view, mind, rows = self.project(C, [])
        review, = candidates(rows, 'social_mediate', case=case)
        plan = plans.describe(view, mind, review)
        self.assertEqual({case, debt, offer}, set(plan['evidence']))
        self.assertEqual('feasible', plan['feasibility'])
        self.command(C, 'social_mediate', **review['action']['terms'])
        self.command(B, 'social_respond', proposal=offer, version=1, decision='accept')
        verdict = self.world.observe(C)['social_rules']['cases'][0]
        self.assertEqual('compensated', verdict['payment']['outcome'])


if __name__ == '__main__':
    unittest.main()
