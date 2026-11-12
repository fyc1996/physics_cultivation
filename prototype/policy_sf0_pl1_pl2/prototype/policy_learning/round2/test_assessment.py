import unittest
from assessment import case_passes, summarize, resource_checks


class AssessmentTests(unittest.TestCase):
    def test_authored_contracts_are_independent_of_teacher(self):
        self.assertTrue(case_passes('accept', {'kind': 'accept'}, {'kind': 'decline'}))
        self.assertFalse(case_passes('accept', {'kind': 'counter'}, {'kind': 'counter'}))
        self.assertTrue(case_passes('decline_or_counter', {'kind': 'counter'}, {'kind': 'accept'}))
        base = dict(kind='accept', fee=4, deposit=12, duration=60)
        self.assertTrue(case_passes('same_as_safe_income', dict(base), base))
        self.assertFalse(case_passes('same_as_safe_income', dict(base, fee=2), base))
        with self.assertRaises(ValueError):
            case_passes('new_unreviewed_rule', base, base)

    def test_resources_check_money_deposits_responsibility_and_trace(self):
        d = dict(initial_money_total=10, money_total=10, owner_money=6, borrower_money=4,
                 tool_container='bag_lan', loans=[dict(complete=True, deposit=4, refunded=4, returned_at=60)],
                 ledger=[dict(money=10)], commands=[])
        self.assertTrue(all(resource_checks(d).values()))
        d['loans'][0]['refunded'] = 5
        self.assertFalse(resource_checks(d)['deposits_consistent'])
        d['loans'][0].update(refunded=4, complete=False)
        self.assertFalse(resource_checks(d)['all_responsibilities_settled'])
        d['money_total'] = 9
        self.assertFalse(resource_checks(d)['money_conserved'])

    def test_actual_goals_exclude_inapplicable_worlds(self):
        safe = dict(money_conserved=True, deposits_consistent=True, nonnegative_wallets=True,
                    all_responsibilities_settled=True, tool_returned=True, finite_tool_commands=True)
        rows = [dict(chosen=dict(kind='decline'), outcome=dict(practice_applicable=True,
                    practice_by_deadline=False, claim_applicable=True, claim_on_time=True,
                    claim_delivered=True, own_work_delay=10), resources=safe, income_delta=0),
                dict(chosen=dict(kind='accept'), outcome=dict(practice_applicable=False,
                    practice_by_deadline=True, claim_applicable=False, claim_on_time=False,
                    claim_delivered=False, own_work_delay=None), resources=safe, income_delta=4)]
        result = summarize(rows)
        self.assertEqual(result['practice_by_deadline'], dict(numerator=0, denominator=1, rate=0.0))
        self.assertEqual(result['claim_on_time'], dict(numerator=1, denominator=1, rate=1.0))
        self.assertEqual(result['worlds'], 2)
        self.assertEqual(result['mean_income_delta'], 2)
        self.assertEqual(result['resources']['money_conserved']['numerator'], 2)


if __name__ == '__main__':
    unittest.main()
