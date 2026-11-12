import json
import unittest

import torch

from prototype.shared_world.cultivation_runtime_v64_expansion import MindRuntime, SocialWorld, load, options
from prototype.shared_world.tools.evaluate_interactions_v63 import MODEL


class ExpansionRuntimeTests(unittest.TestCase):
    def test_shared_player_menu_relay_and_checkpoint(self):
        torch.set_num_threads(1)
        scorer = load(MODEL)
        world = SocialWorld.fixture(count=4, seed=71, plants=0)
        a, b, c, d = (f'actor.{i}' for i in range(4))
        original = world.command('expansion.claim', a, 'claim', to=b, topic='money', value=99)
        self.assertTrue(original['accepted'])
        runtime = MindRuntime(world, scorer, player=b)
        context = runtime.context(b)
        runtime.minds[b].observe(context)
        choices, _ = options(context, runtime.minds[b])
        choice = next(row['action'] for row in choices if row['action'] == dict(
            verb='social_relay', terms=dict(to=c, evidence=original['reference'], attribution='source')))
        receipt = runtime.submit_player(choice['verb'], **choice['terms'])
        self.assertTrue(receipt['accepted'], receipt)
        self.assertEqual([], world.observe(d)['private_information']['events'])
        saved = runtime.checkpoint()
        clone = MindRuntime.restore(json.loads(json.dumps(saved)), scorer)
        self.assertEqual(saved, clone.checkpoint())
        self.assertEqual(receipt['reference'],
                         clone.world.observe(c)['private_information']['events'][0]['result']['id'])
