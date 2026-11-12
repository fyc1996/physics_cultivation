import unittest
import torch
from prototype.npc_policy.checkpoint_v61 import load
from prototype.shared_world.cultivation_runtime_v61 import MindRuntime, SocialWorld
from prototype.shared_world.tools.collect_experience_v61 import collect_case


class FollowThroughExperiences(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        cls.scorer = load(
            'prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json',
            warm_start='prototype/npc_policy/checkpoints/npc-v60-follow-through-20261124-low-lr/manifest.json')

    def collect(self, scenario, limit=None):
        return collect_case(self.scorer, runtime_cls=MindRuntime, world_cls=SocialWorld,
                            seed=73000, variant='market', count=4, scenario=scenario, max_seconds=limit)

    def test_early_commitment_pairs_have_shared_inputs_and_real_terminal_results(self):
        for scenario in ('journey_start', 'journey_pause'):
            case, reports = self.collect(scenario)
            self.assertFalse(case['failures'])
            self.assertTrue(case['comparison_mask'])
            self.assertIsNotNone(case['preference'])
            self.assertEqual(len(reports), 2)
            good, bad = case['branches']
            self.assertEqual(good['fork_k'], bad['fork_k'])
            self.assertEqual(good['fork_world_sha256'], bad['fork_world_sha256'])
            self.assertEqual(good['outcome']['status'], 'completed')
            self.assertEqual(bad['outcome']['status'], 'cancelled')

    def test_short_window_keeps_outcomes_censored(self):
        case, reports = self.collect('journey_pause', 60)
        self.assertFalse(case['failures'])
        self.assertFalse(case['comparison_mask'])
        self.assertIsNone(case['preference'])
        self.assertTrue(all(branch['outcome']['censored'] for branch in case['branches']))
