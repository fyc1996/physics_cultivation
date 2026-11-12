import json
import unittest

from prototype.npc_policy.checkpoint_v61 import load
from prototype.shared_world.cultivation_runtime_v61 import MindRuntime, SocialWorld
from prototype.shared_world.tests.test_runtime_v55 import strip_timings
from prototype.shared_world.tests import test_social_world_v59 as v59

MANIFEST = 'prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json'


class RuntimeTests(unittest.TestCase):
    def test_private_world_sequence_is_not_personal_information(self):
        from prototype.shared_world.tools.evaluate_interactions_v61 import private_pair, probe
        left, right, actor = private_pair(self.scorer, 'market', 98113)
        self.assertEqual(probe(left, actor), probe(right, actor))

    @classmethod
    def setUpClass(cls):
        cls.scorer = load(MANIFEST)

    def test_mediator_visibility_wakeup_and_actual_compensation(self):
        A, B, M, X = v59.A, v59.B, v59.M, v59.X
        scenario = v59.SocialRulesTests()
        scenario.world = SocialWorld.fixture(count=4, seed=59)
        scenario.serial = 0
        _, offer, case, herb = scenario.prepare_mediation(amount=2)
        scenario.ok(M, 'organization_contribute', organization='valley_guild', lot=herb, quantity=10)
        runtime = MindRuntime(scenario.world, self.scorer, player=B)
        self.assertNotIn(case, runtime.context(M)['observation']['affairs'])
        decision = runtime.submit_player('social_consent_mediation', case=case, decision='accept')
        self.assertTrue(decision['accepted'], decision)
        self.assertTrue(any(e['kind'] == 'SocialRuleMediationConsent' for e in runtime.pending_stimuli[M]))
        self.assertNotIn(case, runtime.context(X)['observation']['affairs'])
        self.assertEqual(runtime.context(M)['observation']['affairs'][case]['state'], 'awaiting_review')
        observed = runtime._submit(runtime.world.observe(M), dict(verb='social_mediate', terms=dict(case=case)))
        self.assertTrue(observed['accepted'], observed)
        self.assertEqual(runtime.context(M)['observation']['affairs'][case]['state'], 'awaiting_payment')
        paid = runtime.submit_player('social_respond', proposal=offer, version=1, decision='accept')
        self.assertTrue(paid['accepted'], paid)
        stub = runtime.context(A)['observation']['affairs'][case]
        self.assertEqual(stub['state'], 'payment_observed')
        self.assertEqual(stub['basis']['remaining'], 3)

    def test_checkpoint_preserves_actual_scheduled_choices(self):
        runtime = MindRuntime(SocialWorld.fixture(count=6, seed=68115), self.scorer, capture_experience=True)
        first = list(runtime.iter_run(16, 900))
        self.assertEqual(len(first), 16)
        self.assertTrue(all(row['goal_accounting']['goal'] == row['goal_id'] for row in first))
        self.assertTrue(all('affairs' in row['personal_after'] for row in first))
        saved = json.loads(json.dumps(runtime.checkpoint()))
        restored = MindRuntime.restore(saved, self.scorer)
        self.assertEqual(saved, restored.checkpoint())
        self.assertEqual(strip_timings(list(runtime.iter_run(8, 900))),
                         strip_timings(list(restored.iter_run(8, 900))))
