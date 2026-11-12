"""Controlled comparisons use real decisions, elapsed work and independent roots."""
import unittest

import torch

from prototype.npc_policy.brain_v57 import Scorer
from prototype.npc_policy.experience_v57 import matched_preference, training_loss
from prototype.shared_world.cultivation_runtime_v58 import MindRuntime
from prototype.shared_world.cultivation_world_v57 import SocialWorld
from prototype.shared_world.tools.collect_experience_v59 import collect_case, split_cases


class CollectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        threads = torch.get_num_threads()
        cls.addClassCleanup(torch.set_num_threads, threads)
        torch.set_num_threads(1)
        cls.scorer = Scorer('prototype/npc_policy/checkpoints/mind-v55-20261122-r1/'
                            'width64-seed619/model.manifest.json')

    def case(self, scenario, limit=None):
        manifest, reports = collect_case(
            self.scorer, runtime_cls=MindRuntime, world_cls=SocialWorld, seed=59001,
            variant='workshops', count=4, scenario=scenario, max_seconds=limit)
        rows = [report['groups'][0]['rows'][0] for report in reports]
        self.assertEqual(rows[0]['pre_k'], rows[1]['pre_k'])
        self.assertEqual(rows[0]['episode_id'], rows[1]['episode_id'])
        self.assertNotEqual(rows[0]['trajectory_id'], rows[1]['trajectory_id'])
        self.assertEqual(manifest['actor_count'], 4)
        self.assertTrue(all(b['trace_replay_exact'] for b in manifest['branches']))
        return manifest, reports, rows

    def test_wait_can_be_compared_without_fabricating_a_receipt_or_terminal_label(self):
        manifest, reports, (wait, study) = self.case('wait_study')
        self.assertEqual(wait['action']['verb'], 'wait')
        self.assertIsNone(wait['receipt'])
        self.assertFalse(wait['labels']['final']['applicable'])
        self.assertEqual(study['labels']['final']['value'], 'completed')
        self.assertTrue(manifest['comparison_mask'])
        self.assertLess(matched_preference(wait, study), 0)
        _, metrics = training_loss(self.scorer.model, reports)
        self.assertEqual(metrics['pairs'], 1)

    def test_verification_compares_real_failed_production_to_preserved_inputs(self):
        manifest, _, _ = self.case('verify_poor')
        verify, proceed = manifest['branches']
        self.assertEqual(verify['outcome']['status'], 'assay_disqualified')
        self.assertEqual(proceed['outcome']['status'], 'failed')
        self.assertEqual(len(verify['roles']), 2)
        self.assertEqual(len(proceed['roles']), 2)
        self.assertEqual(verify['roles']['worker']['end_k']['interactions']['obligations'][0]['status'],
                         'cancelled')
        self.assertEqual(proceed['roles']['customer']['end_k']['interactions']['obligations'][0]['status'],
                         'failed')
        self.assertTrue(manifest['comparison_mask'])

    def test_cutoff_censors_honor_even_when_exit_matured(self):
        manifest, _, rows = self.case('exit_coop_initiator', limit=1)
        honor, exit_ = manifest['branches']
        self.assertTrue(honor['outcome']['censored'])
        self.assertEqual(exit_['outcome']['status'], 'cancelled')
        self.assertFalse(manifest['comparison_mask'])
        self.assertIsNone(matched_preference(*rows))

    def test_split_seeds_are_disjoint_and_conditions_are_matched(self):
        splits = split_cases(59000, 2)
        seeds = {name: {case['seed'] for case in cases} for name, cases in splits.items()}
        self.assertEqual(sum(map(len, seeds.values())), len(set.union(*seeds.values())))
        self.assertEqual(len({frozenset(case['scenario'] for case in cases) for cases in splits.values()}), 1)

    def test_selectively_disclosed_proof_affects_real_lending_outcome(self):
        from prototype.npc_policy.brain_v59 import Scorer as V59Scorer
        from prototype.shared_world.cultivation_runtime_v59 import MindRuntime as V59Runtime
        from prototype.shared_world.social_world_v59 import SocialWorld as V59World

        scorer = V59Scorer('prototype/npc_policy/checkpoints/mind-v55-20261122-r1/'
                           'width64-seed619/model.manifest.json')
        case, reports = collect_case(scorer, runtime_cls=V59Runtime, world_cls=V59World,
                                     seed=59002, variant='market', count=4, scenario='verify_loan_shortfall')
        self.assertEqual([], case['failures'])
        verify, proceed = case['branches']
        self.assertEqual('declined_without_disbursement', verify['outcome']['status'])
        self.assertEqual('overdue', proceed['outcome']['status'])
        self.assertEqual([], verify['roles']['beneficiary']['pre_k']['social_rules']['disclosures'])
        lender = verify['roles']['lender']
        self.assertEqual(case['references']['disclosure'], lender['pre_k']['social_rules']['disclosures'][0]['id'])
        self.assertEqual('differs_from_snapshot', lender['end_k']['social_rules']['verifications'][0]['outcome'])
        self.assertGreater(case['preference'], 0)
        self.assertEqual(1, training_loss(scorer.model, reports)[1]['pairs'])
