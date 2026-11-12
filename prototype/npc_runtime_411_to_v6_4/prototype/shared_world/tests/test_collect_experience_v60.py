"""Checks on authority-backed trajectories and the unchanged trainer input."""
import unittest

import torch

from prototype.npc_policy.brain_v59 import Scorer
from prototype.npc_policy.experience_v57 import _reports_rows, training_loss
from prototype.shared_world.cultivation_runtime_v59 import MindRuntime
from prototype.shared_world.social_world_v59 import SocialWorld
from prototype.shared_world.tools.collect_experience_v60 import audit, collect_case, split_cases


MODEL = 'prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json'


class CollectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(torch.set_num_threads, torch.get_num_threads())
        torch.set_num_threads(1)
        cls.scorer = Scorer(MODEL, device='cpu')

    def case(self, scenario, limit=None):
        case, reports = collect_case(self.scorer, runtime_cls=MindRuntime, world_cls=SocialWorld,
                                     seed=60000, variant='market', count=4, scenario=scenario,
                                     max_seconds=limit)
        self.assertEqual([], case['failures'])
        self.assertEqual(case['branches'][0]['fork_k'], case['branches'][1]['fork_k'])
        self.assertTrue(all(row['provenance'] == 'forced_intervention' for row in _reports_rows(reports)))
        return case, reports

    def test_teaching_response_work_and_exit_observe_different_skill_results(self):
        case, reports = self.case('teaching')
        trained, exited = case['branches']
        self.assertEqual(['completed', 'cancelled'], [b['outcome']['status'] for b in case['branches']])
        self.assertIn(case['references']['recipe'], trained['end_k']['student']['society']['skills'])
        self.assertNotIn(case['references']['recipe'], exited['end_k']['student']['society']['skills'])
        self.assertEqual({'society_respond', 'society_work', 'society_exit'},
                         {r['action']['verb'] for r in _reports_rows(reports)})
        self.assertGreater(trained['outcome']['evidence_at'], trained['fork_at'])
        self.assertEqual(1, training_loss(self.scorer.model, reports)[1]['pairs'])

    def test_compensation_followthrough_uses_same_counterparty_after_a_delay(self):
        case, reports = self.case('mediation')
        repaired, declined = case['branches']
        ref = case['references']['obligation']
        for branch, terminal, judgment in ((repaired, 'settled', 'accept'), (declined, 'overdue', 'decline')):
            later = branch['judgment']
            self.assertEqual(case['roles']['debtor'], later['about'])
            self.assertGreater(later['at'], branch['fork_at'])
            self.assertEqual({'accept', 'decline'}, set(later['available']))
            self.assertEqual(judgment, later['action']['terms']['decision'])
            debt = next(o for o in branch['end_k']['creditor']['interactions']['obligations'] if o['id'] == ref)
            self.assertEqual(terminal, debt['status'])
        self.assertEqual('settled', repaired['judgment']['outcome']['status'])
        self.assertEqual('declined', declined['judgment']['outcome']['status'])
        self.assertEqual(1, training_loss(self.scorer.model, reports)[1]['pairs'])

    def test_cutoffs_remove_controlled_pair_supervision(self):
        for scenario in ('teaching', 'mediation'):
            with self.subTest(scenario=scenario):
                case, reports = self.case(scenario, limit=1)
                self.assertTrue(any(b['outcome']['censored'] for b in case['branches']))
                self.assertFalse(case['comparison_mask'])
                self.assertTrue(all(row['comparison'] is None for row in _reports_rows(reports)))
                self.assertEqual(0, training_loss(self.scorer.model, reports)[1]['usable_rows'])

    def test_audit_rejects_seed_overlap_even_with_distinct_labels(self):
        cases = split_cases(60000, 2, include_natural=True)
        all_seeds = [c['seed'] for split in cases.values() for c in split]
        self.assertEqual(len(all_seeds), len(set(all_seeds)))
        train_case, reports = self.case('teaching')
        dev_case, dev_reports = self.case('mediation')
        with self.assertRaisesRegex(ValueError, 'seed'):
            audit({'train': ([train_case], reports), 'dev': ([dev_case], dev_reports)})


if __name__ == '__main__':
    unittest.main()
