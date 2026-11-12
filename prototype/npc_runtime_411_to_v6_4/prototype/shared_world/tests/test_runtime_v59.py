"""Regression of the real runtime entry, personal facts and checkpoint binding."""
from copy import deepcopy
import unittest

from prototype.npc_policy.brain_v59 import Scorer
from prototype.shared_world.cultivation_runtime_v59 import MindRuntime
from prototype.shared_world.tests.test_runtime_v55 import strip_timings
from prototype.shared_world.tools.evaluate_interactions_v59 import fixture

MANIFEST = 'prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json'


class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scorer = Scorer(MANIFEST)

    def test_default_entry_and_cross_snapshot_replay(self):
        runtime = MindRuntime(fixture(8, 98114, 'herb_valley'), self.scorer, capture_experience=True)
        initial = list(runtime.iter_run(8, 600))
        self.assertEqual(len(initial), 8)
        for row in initial:
            self.assertIn('social_rules', row['context']['observation'])
            self.assertIn('social_rules', row['personal_after'])
            self.assertEqual(row['goal_id'], row['goal_accounting']['goal'])
            self.assertIn('features', row['mind_decision']['trace'][0])
        saved = runtime.checkpoint()
        other = MindRuntime.restore(saved, self.scorer)
        self.assertEqual(other.checkpoint(), saved)
        self.assertEqual(strip_timings(list(runtime.iter_run(6, 600))),
                         strip_timings(list(other.iter_run(6, 600))))

    def test_hidden_change_and_private_facts(self):
        from prototype.npc_policy.policy_v59 import choose
        from prototype.npc_policy.mind_v55 import Mind
        from prototype.shared_world.tools.evaluate_interactions_v59 import private_pair
        left, right, actor = private_pair(self.scorer, 'market', 98113)
        contexts = [runtime.context(actor) for runtime in (left, right)]
        parts = []
        for runtime, context in zip((left, right), contexts):
            mind = Mind.load(runtime.minds[actor].dump())
            mind.observe(context)
            brain = deepcopy(runtime.brains[actor])
            selected, trace, _ = choose(context, mind, brain, self.scorer, parked={})
            parts.append((context['observation'], selected['action'], trace[0]['scores']))
        self.assertEqual(*parts)
