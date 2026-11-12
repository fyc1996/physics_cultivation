import unittest

import torch

from prototype.npc_policy.brain_v62 import OutcomeModel
from prototype.npc_policy.policy_v62 import calendar_plan, candidate_features, shortlist


class PlanEvaluationTests(unittest.TestCase):
    def test_new_heads_are_finite_and_trainable(self):
        model = OutcomeModel(96)
        plans = torch.zeros((3, 32))
        predictions = model(torch.zeros(96), plans)
        self.assertEqual(predictions.shape, (3, 4))
        self.assertTrue(torch.isfinite(predictions).all())
        predictions.sum().backward()
        self.assertTrue(all(p.grad is not None for p in model.parameters()))

    def test_shortlist_keeps_wait_and_the_only_urgent_choice(self):
        rows = [dict(action=dict(verb='gather', terms={'n': i}), goal_id='produce',
                     rank=i, protected=False) for i in range(19)]
        rows.extend((dict(action=dict(verb='journey_respond', terms={}),
                          goal_id='produce', rank=-20, protected=True),
                     dict(action=dict(verb='wait', terms={}),
                          goal_id='produce', rank=-100, protected=True)))
        selected = shortlist(rows)
        self.assertLessEqual(len(selected), 12)
        self.assertIn('wait', [row['action']['verb'] for row in selected])
        self.assertIn('journey_respond', [row['action']['verb'] for row in selected])

    def test_finish_time_and_unknown_finish_encode_differently(self):
        view = {'at': 100, 'actor': 'self', 'self': {'money': 20}}
        mind = type('Mind', (), {'state': {'traits': {}, 'values': {}, 'relation_facets': {}}})()
        row = dict(action={'verb': 'wait', 'terms': {}}, target='self')
        base = {'family': 'other', 'feasibility': 'conditional', 'steps': [], 'deadline': 800}
        known = candidate_features(view, mind, row, dict(base, expected_finish=300))
        unknown = candidate_features(view, mind, row, base)
        self.assertEqual(len(known), 32)
        self.assertNotEqual(known, unknown)

    def test_prior_accepted_work_cannot_be_double_booked(self):
        journey = dict(id='older', status='accepted', parties=['a','b'],
                       destination='fields', due=1400, contributions={})
        view = {'actor': 'a', 'at': 100, 'society': {'location': 'valley'},
                'interaction_v60': {'agreements': [journey]}}
        row = {'action': {'verb': 'journey_propose', 'terms': {'to': 'c', 'ttl': 900}}}
        plan = dict(family='journey', feasibility='conditional', reason=None,
                    deadline=1000, deadline_kind='journey_completion', earliest_start=100,
                    expected_finish=700, first_action_at=100, evidence=[])
        revised = calendar_plan(view, row, plan)
        self.assertEqual(1300, revised['expected_finish'])
        self.assertEqual('already_committed_time', revised['reason'])
        self.assertEqual('blocked', revised['feasibility'])
        self.assertEqual(['older'], revised['evidence'])
        self.assertEqual([], plan['evidence'])


if __name__ == '__main__':
    unittest.main()
