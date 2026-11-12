import unittest

from prototype.shared_world.tools.open_retry_gate import evaluate


def adjudication(seed, episode, outcome='miss'):
    return dict(seed=seed, episode=episode, actor='actor.0', outcome=outcome, reviewer='reviewer',
                own_goal='learn enough to choose a method', visible_evidence='received and verified independently',
                actual_result='no progress through the review window',
                alternatives=[dict(action=dict(verb='say', terms={'to': 'actor.1'}), evidence='seen',
                                   result_ref='replay-a:confirmed', advances_goal=True),
                              dict(action=dict(verb='read_label', terms={'lot': 'own.2'}), evidence='seen',
                                   result_ref='replay-b:confirmed', advances_goal=True)])


class OpenTrainingGateTests(unittest.TestCase):
    def test_counts_independent_holdout_worlds_and_reviewed_episodes_only(self):
        records = [adjudication(16921, 'same-loop'), adjudication(16921, 'same-loop'), adjudication(18583, 'second')]
        report = evaluate(records)
        self.assertFalse(report['eligible_for_targeted_data'])
        self.assertEqual({16921: 1, 18583: 1}, report['misses'])
        records.extend([adjudication(16921, 'other'), adjudication(18583, 'other')])
        self.assertTrue(evaluate(records)['eligible_for_targeted_data'])
        self.assertFalse(evaluate(records)['training_started'])

    def test_no_route_is_not_a_policy_miss_and_draft_packets_are_not_labels(self):
        report = evaluate([adjudication(16921, 'example', 'no_route'),
                           dict(seed=18583, episode='draft', outcome='miss')])
        self.assertEqual({}, report['misses'])
        self.assertFalse(report['eligible_for_targeted_data'])
