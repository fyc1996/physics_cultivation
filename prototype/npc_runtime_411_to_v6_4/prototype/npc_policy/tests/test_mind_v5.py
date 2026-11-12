import copy
import unittest

import numpy as np

from prototype.npc_policy.mind_v5 import Mind, message
from prototype.npc_policy.policy_v5 import DecisionSpace, encode, WIDTH
from prototype.shared_world.mind_runtime import MindRuntime
from prototype.shared_world.open_sandbox import sandbox


class MindArchitectureTests(unittest.TestCase):
    def test_state_roundtrip_and_individual_isolation(self):
        first = Mind.create('actor.0', 88)
        second = Mind.create('actor.1', 89)
        restored = Mind.load(first.dump())
        self.assertEqual(first.dump(), restored.dump())
        restored.state['values']['wealth'] = 0
        self.assertNotEqual(first.dump(), restored.dump())
        self.assertNotEqual(first.state['traits'], second.state['traits'])

    def test_claim_is_not_verified_and_duplicate_delivery_is_idempotent(self):
        runtime = MindRuntime(sandbox(72011, 'scarce'), None)
        world = runtime.world
        world.command('speech', 'actor.0', 'say', to='actor.1', text=message('inform', 'stock', value=8))
        context = runtime.context('actor.1')
        mind = runtime.minds['actor.1']
        mind.observe(context)
        once = mind.dump()
        mind.observe(context)
        self.assertEqual(mind.dump(), once)
        self.assertEqual(mind.state['evidence'][-1]['status'], 'claimed')

    def test_hidden_counterparty_stock_does_not_change_request(self):
        runtime = MindRuntime(sandbox(72012, 'scarce'), None)
        before = runtime.context('actor.0')
        own = {row['id'] for row in before['observation']['inventory']}
        lot = next(row for key, row in runtime.world.state['lots'].items() if key not in own)
        lot['quantity'] += 1
        after = runtime.context('actor.0')
        self.assertEqual(before, after)

    def test_stages_are_bounded_and_personality_is_encoded(self):
        runtime = MindRuntime(sandbox(72013, 'scarce'), None)
        context = runtime.context('actor.0')
        mind = runtime.minds['actor.0']
        space = DecisionSpace(context, mind)
        options = space.options(())
        self.assertGreater(len(options), 1)
        values = encode(context, mind, options)
        self.assertEqual(values.shape, (len(options), WIDTH))
        alternative = Mind.load(mind.dump())
        alternative.state['traits']['caution'] = 100 - mind.state['traits']['caution']
        self.assertFalse(np.array_equal(values, encode(context, alternative, options)))

    def test_busy_npc_can_communicate_without_cancelling_work(self):
        runtime = MindRuntime(sandbox(72014, 'ready'), None)
        world = runtime.world
        lot = world.observe('actor.0')['inventory'][0]['id']
        self.assertTrue(world.command('read', 'actor.0', 'read_label', lot=lot)['accepted'])
        context = runtime.context('actor.0')
        work = copy.deepcopy(context['observation']['active_work'])
        space = DecisionSpace(context, runtime.minds['actor.0'])
        goals = space.options(())
        communication = []
        for goal in goals:
            routes = space.options((goal['key'],))
            communication += [route for route in routes if route['key'] == 'ask']
        self.assertTrue(communication)
        world.command('speech', 'actor.0', 'say', to='actor.1', text=message('ask', 'learning'))
        self.assertEqual(work, runtime.context('actor.0')['observation']['active_work'])

    def test_snapshot_preserves_minds_and_scheduler(self):
        runtime = MindRuntime(sandbox(72015, 'mixed'), None)
        saved = runtime.checkpoint()
        restored = MindRuntime.restore(saved, None)
        self.assertEqual(saved, restored.checkpoint())

    def test_continuation_matches_decisions_and_world(self):
        runtime = MindRuntime(sandbox(72016, 'scarce'), None)
        runtime.run(8, 86400)
        restored = MindRuntime.restore(runtime.checkpoint(), None)
        left, right = runtime.run(8, 86400), restored.run(8, 86400)
        for row in left + right:
            row.pop('model_ms', None)
        self.assertEqual(left, right)
        self.assertEqual(runtime.checkpoint(), restored.checkpoint())

    def test_invalid_scores_do_not_fall_back_to_teacher(self):
        class Invalid:
            source = 'invalid_test_model'

            def score(self, values):
                return np.full(len(values), np.nan)

        runtime = MindRuntime(sandbox(72017, 'ready'), Invalid())
        before = len(runtime.world.state['receipts'])
        with self.assertRaises(ValueError):
            runtime.run(1, 86400)
        self.assertEqual(before, len(runtime.world.state['receipts']))

    def test_inherited_weights_preserve_511_before_new_training(self):
        import torch
        from prototype.npc_policy.model_v5 import inherit
        from prototype.npc_policy.unified_backend_v4 import Scorer

        parent = Scorer('prototype/npc_policy/checkpoints/unified-access-v1/64x32-seed511.manifest.json')
        original = torch.randn(32, 148)
        extended = torch.cat([original, torch.zeros(32, WIDTH - 148)], dim=1)
        for hidden in ([64, 32], [128, 64]):
            model, metadata = inherit(hidden, 611)
            torch.testing.assert_close(parent.model(original), model(extended), atol=1e-6, rtol=1e-5)
            self.assertIn('parent_checkpoint_sha256', metadata)


if __name__ == '__main__':
    unittest.main()
