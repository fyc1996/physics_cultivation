import json
import unittest

import torch

from prototype.shared_world.cultivation_runtime_v63 import MindRuntime, SocialWorld, load
from prototype.shared_world.tests.test_runtime_v55 import strip_timings
from prototype.shared_world.tools.collect_experience_v59 import Commands


MANIFEST = 'prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json'


class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        cls.scorer = load(MANIFEST)

    def world(self):
        return SocialWorld.fixture(count=6, seed=68230, variant='market', rooms=2,
                                   practice_source=True, notice_delay=300, redistribute=True)

    def test_private_claim_does_not_change_bystander_comparison(self):
        left, right = (MindRuntime(self.world(), self.scorer) for _ in range(2))
        Commands(right.world, 'v63.hidden').submit('actor.1', 'claim', to='actor.2', topic='money', value=20)
        a, b = (runtime._decide('actor.0') for runtime in (left, right))
        self.assertEqual(a['action'], b['action'])
        self.assertEqual(a['mind_decision']['plans_compared'], b['mind_decision']['plans_compared'])

    def test_source_bound_restore_preserves_next_decisions(self):
        runtime = MindRuntime(self.world(), self.scorer, capture_experience=True)
        rows = list(runtime.iter_run(12, 1800))
        self.assertEqual(len(rows), 12)
        row = rows[-1]
        self.assertEqual(row['mind_decision']['schema'], 'mind-decision/0.6.3')
        self.assertEqual(len([p for p in row['mind_decision']['plans_compared'] if p['selected']]), 1)
        self.assertIn('plan_inputs', row)
        saved = json.loads(json.dumps(runtime.checkpoint()))
        restored = MindRuntime.restore(saved, self.scorer)
        self.assertEqual(saved, restored.checkpoint())
        self.assertEqual(strip_timings(list(runtime.iter_run(8, 1800))),
                         strip_timings(list(restored.iter_run(8, 1800))))


if __name__ == '__main__':
    unittest.main()
