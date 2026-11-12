"""Rank actual aid options against an inherited decision."""
import unittest

import torch

from prototype.npc_policy import policy_v64_aid as policy
from prototype.shared_world.cultivation_runtime_v64 import load
from prototype.shared_world.cultivation_runtime_v64_aid import MindRuntime, SocialWorld
from prototype.shared_world.observer.play_v64_aid import prepare_aid_demo
from prototype.shared_world.tools.evaluate_interactions_v63 import MODEL


class AidDecisionTests(unittest.TestCase):
    def test_ranked_choices_settle_and_resume_through_the_native_runtime(self):
        torch.set_num_threads(1)
        scorer = load(MODEL)
        model = policy.AidRanker()
        with torch.no_grad():
            for parameter in model.parameters():
                parameter.zero_()
            model.value.bias.fill_(1.)
        scorer.aid_model = model.eval()
        world = SocialWorld.fixture(count=4, seed=60, plants=0)
        prepare_aid_demo(world)
        runtime = MindRuntime(world, scorer)
        a, c = 'actor.0', 'actor.2'
        before = world.observe(c)['self']['money']
        self.assertEqual('org_aid_request', runtime._decide(c)['action']['verb'])
        self.assertEqual('org_aid_offer', runtime._decide(a)['action']['verb'])
        saved = runtime.checkpoint()
        restored = MindRuntime.restore(saved, scorer)
        self.assertEqual(saved, restored.checkpoint())
        self.assertEqual(runtime._decide(c)['action'], restored._decide(c)['action'])
        self.assertEqual(saved['schema'], restored.checkpoint()['schema'])
        self.assertGreater(world.observe(c)['self']['money'], before)
        self.assertEqual('paid', restored.world.observe(c)['organization_aid_v64']['requests'][0]['status'])
