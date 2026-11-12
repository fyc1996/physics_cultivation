"""End-to-end checks from personal cognition to observations and checkpoint replay."""
import json
import unittest
from io import StringIO

from prototype.npc_policy.brain_v57 import Scorer
from prototype.shared_world.cultivation_runtime_v57 import MindRuntime
from prototype.shared_world.cultivation_world_v57 import DEFAULT_VARIANT
from prototype.shared_world.tests.test_runtime_v55 import strip_timings
from prototype.shared_world.tools.evaluate_cultivation_v57 import contrast, fixture, run


class CultivationPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scorer = Scorer('prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json')

    def runtime(self, **kwargs):
        return MindRuntime(fixture(8, 98100, DEFAULT_VARIANT), self.scorer, **kwargs)

    def test_open_world_has_no_assigned_goals_or_starting_agreements(self):
        runtime = self.runtime()
        self.assertFalse(any(m.state['personal_goals'] for m in runtime.minds.values()))
        self.assertFalse(runtime.world.state['social_v55']['agreements'])
        self.assertFalse(runtime.world.state['social_v55']['jobs'])
        with StringIO() as trace:
            measured, _ = run(runtime, seconds=86400, decisions=17, wall_seconds=20, stream=trace)
            rows = [json.loads(line) for line in trace.getvalue().splitlines()]
        self.assertEqual('decision_cap', measured['stop'])
        self.assertLess(measured['elapsed_seconds'], measured['options']['simulated_seconds'])
        self.assertEqual(17, len(rows))
        self.assertTrue(all(row['request'] and row['objective'] for row in rows))

    def test_captured_model_tensors_and_exact_checkpoint_continuation(self):
        runtime = self.runtime(capture_experience=True)
        row = next(runtime.iter_run(1, 120))
        self.assertEqual(row['actor'], row['personal_after']['actor'])
        goal, control, *_ = row['mind_decision']['trace']
        self.assertIn('recurrent', goal['features'])
        self.assertEqual(len(control['choices']), len(control['features']))
        runtime.capture_experience = False
        saved = json.loads(json.dumps(runtime.checkpoint()))
        resumed = MindRuntime.restore(saved, self.scorer)
        self.assertEqual(saved, resumed.checkpoint())
        self.assertEqual(strip_timings(list(runtime.iter_run(6, 120))),
                         strip_timings(list(resumed.iter_run(6, 120))))

    def test_hidden_gift_and_personally_delivered_evidence(self):
        result = contrast(self.scorer, DEFAULT_VARIANT, 98100)
        self.assertTrue(result['hidden_transfer_preserved_knowledge'])
        self.assertTrue(result['hidden_transfer_preserved_decision'])
        self.assertTrue(result['delivered_changed_knowledge'])
        self.assertTrue(result['delivered_changed_goal_scores'])
        self.assertEqual(14, len(result['personality']))
