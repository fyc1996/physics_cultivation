import unittest

from prototype.npc_policy.policy_v63 import candidate_order, rebind_selection


def plan(action, score, goal='goal.a', feasibility='feasible'):
    verb, terms = action
    return dict(action=dict(verb=verb, terms=terms), goal_id=goal, score=score,
                feasibility=feasibility, first_action_at=100,
                steps=[dict(verb=verb, terms=terms)], evidence=[], prediction={})


class FollowThroughChoiceTests(unittest.TestCase):
    def test_known_blocked_quote_never_wins(self):
        quote = plan(('society_respond', {'decision': 'counter'}), 2., feasibility='blocked')
        alternative = plan(('wait', {'seconds': 300}), .1)
        order = candidate_order([quote, alternative], now=100)
        self.assertEqual(order, [1])

    def test_selected_native_action_and_trace_stay_consistent(self):
        row = dict(plan(('travel', {'place': 'valley'}), 1.), route='travel', key='route-a',
                   goal='learning', objective='learning.skill', target='valley', domain='cooperation')
        row['evidence'] = ['society-agreement.1']
        goal = {'id': 'goal.a', 'objective': 'learning.skill', 'desired_state': {'target': 1}}
        selected, trace = rebind_selection([row], 0, [goal], [1.], baseline=None)
        self.assertEqual(selected['action'], trace[-1]['options'][0]['action'])
        self.assertEqual(['society-agreement.1'], selected['accounting']['condition']['references'])
        self.assertTrue(selected['plans_compared'][0]['selected'])
        self.assertEqual(selected['goal_id'], trace[0]['selected_goal'])


if __name__ == '__main__':
    unittest.main()
