"""Regression cases for the post-v55 interaction rules and event driver."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import unittest
from unittest.mock import patch

from prototype.shared_world.social_v55 import SocialWorld as LegacyWorld
from prototype.shared_world.tests.test_social_v55 import Social55Tests as LegacyCases

A, B, C = 'actor.0', 'actor.1', 'actor.2'


class InteractionRuntimeTests(unittest.TestCase):
    def setUp(self):
        from prototype.shared_world.interaction_world import SocialWorld
        self.world = SocialWorld.fixture(count=8, seed=31)
        self.serial = 0

    def cmd(self, actor, verb, **terms):
        self.serial += 1
        return self.world.command(str(self.serial), actor, verb, **terms)

    def ok(self, actor, verb, **terms):
        result = self.cmd(actor, verb, **terms)
        self.assertTrue(result['accepted'], result)
        return result['reference']

    def lesson(self, teacher=A, fee=24):
        return self.ok(A, 'society_propose', to=B, kind='teaching', ttl=3600,
                       terms=dict(teacher=teacher, recipe='proc.binder', seconds=1800, fee=fee))

    def test_unqualified_teaching_claim_can_be_received_and_accepted(self):
        p = self.lesson()
        self.assertNotIn('proc.binder', self.world.observe(A)['society']['skills'])
        self.assertEqual([p], [row['id'] for row in self.world.observe(B)['society']['proposals']])
        self.assertEqual([], self.world.observe(C)['society']['proposals'])
        self.ok(B, 'society_respond', proposal=p, version=1, decision='accept')
        agreement = self.world.observe(B)['society']['agreements'][0]['id']
        money = self.world.state['actors'][B]['money']
        self.ok(B, 'society_work', agreement=agreement)
        result = self.cmd(A, 'society_work', agreement=agreement)
        self.assertEqual('work_requirements_unmet', result['reason'])
        self.assertEqual(money, self.world.state['actors'][B]['money'])
        self.assertEqual([B], self.world.state['social_v55']['agreements'][agreement]['ready'])
        self.world.validate()

    def test_unknown_lot_is_a_claim_until_execution(self):
        materials = {role: [dict(lot=role+'.claimed', quantity=3)]
                     for role in ('initiator', 'recipient')}
        p = self.ok(A, 'society_propose', to=B, kind='cooperation', ttl=60,
                    terms=dict(recipe='compost', seconds=600, initiator_units=2, materials=materials))
        self.ok(B, 'society_respond', proposal=p, version=1, decision='accept')
        self.world.validate()

    def test_legacy_offer_can_name_unverified_property(self):
        p = self.ok(A, 'social_propose', to=B, kind='barter', ttl=60,
                    terms=dict(give=[dict(lot='uncertain.a', quantity=1)],
                               take=[dict(lot='uncertain.b', quantity=1)]))
        before = deepcopy(self.world.state['lots'])
        receipt = self.cmd(B, 'social_respond', proposal=p, version=1, decision='accept')
        self.assertEqual('settlement_requirements_unmet', receipt['reason'])
        self.assertEqual(before, self.world.state['lots'])
        self.assertEqual('open', self.world.state['social_v54']['proposals'][p]['status'])
        self.world.validate()

    def test_hidden_skill_change_leaves_proposal_and_first_readiness_equal(self):
        from prototype.shared_world.interaction_world import SocialWorld
        left = self.world
        right = SocialWorld.fixture(count=8, seed=31)
        attempts = []
        personal = []
        for world, student in ((left, 'actor.3'), (right, C)):
            self.world = world
            self.serial = 0
            p = self.ok(B, 'society_propose', to=student, kind='teaching', ttl=3600,
                        terms=dict(teacher=B, recipe='proc.binder', seconds=1800, fee=0))
            self.ok(student, 'society_respond', proposal=p, version=1, decision='accept')
            g = self.world.state['social_v55']['proposals'][p]['agreement']
            self.ok(B, 'society_work', agreement=g)
            self.ok(student, 'society_work', agreement=g)
            world.advance(1800)
            personal.append(world.observe(A))
            p = self.cmd(A, 'society_propose', to=C, kind='teaching', ttl=3600,
                         terms=dict(teacher=C, recipe='proc.binder', seconds=1800, fee=0))
            a = self.cmd(C, 'society_respond', proposal=p['reference'], version=1, decision='accept')
            g = self.world.state['social_v55']['proposals'][p['reference']]['agreement']
            ready = self.cmd(A, 'society_work', agreement=g)
            attempts.append((p, a, ready))
        self.assertEqual(personal[0], personal[1])
        self.assertEqual(attempts[0], attempts[1])
        self.assertTrue(all(r['accepted'] for r in attempts[0]))

    def test_budget_is_not_a_consent_gate(self):
        from prototype.npc_policy.choices_interaction import options
        self.lesson()
        view = self.world.observe(B)
        mind = type('Mind', (), {'state': {'personal_goals': [
            dict(objective='learning.skill', status='active', budget=dict(money=1, seconds=1))]}})()
        rows = options(dict(observation=view), mind)
        self.assertIn('accept', [r['action']['terms'].get('decision') for r in rows])

    def test_local_command_parity_and_failed_validation_roll_back(self):
        base = LegacyWorld.fixture(count=8, seed=31)
        for i, (verb, terms) in enumerate((
            ('inquire', dict(to=B, topic='skills')),
            ('inform', dict(to=B, topic='money')),
            ('claim', dict(to=B, topic='money', value=7)),
            ('travel', dict(place='fields')),
        )):
            key = f'parity.{i}'
            receipt = self.world.command(key, A, verb, **terms)
            self.assertEqual(base.command(key, A, verb, **terms), receipt)
            self.assertEqual(receipt, self.world.command(key, A, verb, **terms))
            self.assertEqual(base.state, self.world.state)
        before = deepcopy(self.world.state)
        with patch.object(self.world, '_validate_delta', side_effect=ValueError('injected')):
            with self.assertRaisesRegex(ValueError, 'injected'):
                self.cmd(A, 'claim', to=B, topic='money', value=8)
        self.assertEqual(before, self.world.state)
        self.world.validate()

    def test_concurrent_retry_appends_only_one_message(self):
        start = len(self.world.state['events'])

        def submit(_):
            return self.world.command('same-message', A, 'inform', to=B, topic='skills')

        with ThreadPoolExecutor(max_workers=4) as pool:
            receipts = list(pool.map(submit, range(8)))
        self.assertTrue(receipts[0]['accepted'])
        self.assertTrue(all(r == receipts[0] for r in receipts))
        self.assertEqual(1, len(self.world.state['events'])-start)
        self.world.validate()

    def test_peer_messages_wake_once_and_keep_each_message(self):
        from prototype.shared_world.interaction_runtime import MindRuntime
        from prototype.npc_policy.policy_v55 import Teacher
        runtime = MindRuntime(self.world, Teacher(), player=None)
        now = self.world.state['now']
        for a in runtime.reviews:
            runtime.reviews[a] = now+100
        runtime.last_review[B] = now-100
        for topic in ('money', 'skills'):
            runtime._submit(self.world.observe(A), dict(verb='inform', terms=dict(to=B, topic=topic)))
        self.assertEqual(now+100, runtime.reviews[A])
        self.assertEqual(now, runtime.reviews[B])
        self.assertEqual(['money', 'skills'], [s['topic'] for s in runtime.pending_stimuli[B]])
        runtime._wake_events(self.world.state['events'][-2:])
        self.assertEqual(2, len(runtime.pending_stimuli[B]))
        runtime.last_review[B] = now
        runtime.reviews[B] = now+100
        runtime._submit(self.world.observe(A), dict(verb='inform', terms=dict(to=B, topic='work')))
        self.assertEqual(now+60, runtime.reviews[B])
        runtime._submit(self.world.observe(A), dict(verb='society_propose', terms=dict(
            to=B, kind='teaching', ttl=1800,
            terms=dict(teacher=A, recipe='proc.binder', seconds=1800, fee=0))))
        self.assertEqual(now+1, runtime.reviews[B])

    def test_restore_keeps_distinct_pending_messages_and_work(self):
        from prototype.shared_world.interaction_runtime import MindRuntime
        from prototype.npc_policy.policy_v55 import Teacher
        from prototype.shared_world.tests.test_runtime_v55 import strip_timings
        scorer = Teacher()
        scorer.identity = 'interaction-runtime-test'
        runtime = MindRuntime(self.world, scorer)
        runtime._submit(self.world.observe(B), dict(verb='travel', terms=dict(place='fields')))
        runtime._submit(self.world.observe(A), dict(verb='inform', terms=dict(to=B, topic='skills')))
        result = MindRuntime.restore(runtime.checkpoint(), scorer)
        self.assertEqual(runtime.checkpoint(), result.checkpoint())
        self.assertTrue(result.world.observe(B)['society']['jobs'])
        # Both branches have the same observation count before replay.
        runtime.world.observe(B)
        self.assertEqual(strip_timings(list(runtime.iter_run(10, 360))),
                         strip_timings(list(result.iter_run(10, 360))))
        self.assertEqual(runtime.checkpoint(), result.checkpoint())

    def test_review_after_peer_delivery_can_keep_work_until_completion(self):
        from prototype.npc_policy.policy_interaction import options
        from prototype.npc_policy.policy_v55 import Teacher
        from prototype.shared_world.interaction_runtime import MindRuntime
        p = self.lesson(teacher=B, fee=0)
        self.ok(B, 'society_respond', proposal=p, version=1, decision='accept')
        g = self.world.state['social_v55']['proposals'][p]['agreement']
        self.ok(A, 'society_work', agreement=g)
        self.ok(B, 'society_work', agreement=g)
        runtime = MindRuntime(self.world, Teacher())
        runtime._submit(self.world.observe(B), dict(verb='inform', terms=dict(to=A, topic='money')))

        def continue_work(context, mind, scorer, **kwargs):
            candidates, _ = options(context, mind)
            verbs = {r['action']['verb'] for r in candidates}
            self.assertIn('society_exit', verbs)
            self.assertTrue(verbs.isdisjoint({'travel', 'gather', 'society_work'}))
            return next(r for r in candidates if r['action']['verb'] == 'wait'), []

        with patch('prototype.shared_world.interaction_runtime.choose', side_effect=continue_work):
            row = runtime._decide(A)
        self.assertEqual(['SocialInformed'], [event['kind'] for event in row['stimuli']])
        self.assertEqual(row['work_before'], row['work_after'])
        self.world.advance(1800)
        self.assertIn('proc.binder', self.world.observe(A)['society']['skills'])


# Reuse verified physical, consent and durability scenarios on the new world.
class InteractionPhysicalTests(LegacyCases):
    def setUp(self):
        from prototype.shared_world.interaction_world import SocialWorld
        self.w = SocialWorld.fixture(count=8, seed=31)
        self.serial = 0

    def test_organization_custodian_cannot_spend_or_disclose_sealed_stock(self):
        self.ok(A, 'travel', place='guild')
        self.w.advance(300)
        self.ok(A, 'organization_join', organization='valley_guild')
        self.ok(A, 'organization_contribute', organization='valley_guild',
                lot=self.lot(A, 'res.medium_g1'), quantity=1)
        key = next(iter(self.w.state['social_v55']['escrow']))
        custodian = self.w.state['lots'][key]['owner']
        self.assertFalse(any(l['id'] == key for l in self.w.observe(custodian)['inventory']))
        self.assertFalse(self.cmd(custodian, 'sell', lot=key, quantity=1, price=1)['accepted'])
        p = self.ok(custodian, 'social_propose', to=C, kind='gift', ttl=60,
                    terms=dict(lot=key, quantity=1))
        self.assertFalse(self.cmd(C, 'social_respond', proposal=p, version=1, decision='accept')['accepted'])
        self.assertEqual(custodian, self.w.state['lots'][key]['owner'])
        native_lot = self.lot(custodian, 'res.medium_g1')
        self.assertFalse(self.cmd(custodian, 'start_with_lots', inputs=[
            dict(lot=key, quantity=1), dict(lot=native_lot, quantity=3)])['accepted'])
        self.ok(custodian, 'inform', to=C, topic='inventory')
        evidence = self.w.observe(C)['interactions']['evidence'][-1]
        self.assertFalse(any(r['id'] == key for r in evidence['value']))


del LegacyCases  # unittest should collect the subclass only.
