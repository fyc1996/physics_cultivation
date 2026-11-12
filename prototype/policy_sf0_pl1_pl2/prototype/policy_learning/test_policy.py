import copy
import unittest

from policy import Environment, scenario, candidates, encode, teacher


class ContractTests(unittest.TestCase):
    def test_hidden_truth_does_not_change_input(self):
        s = scenario(101)
        with Environment() as e:
            a = e.reset(s)
            s['hidden_crack'] = 1 - s['hidden_crack']
            s['borrower_money'] = 0
            b = e.reset(s)
        self.assertEqual(a, b)
        self.assertEqual(candidates(a), candidates(b))
        self.assertEqual(encode(a, candidates(a)), encode(b, candidates(b)))

    def test_states_ids_and_permutation(self):
        with Environment() as e:
            v = e.reset(scenario(102))
        c = candidates(v)
        a = encode(v, c)
        changed = copy.deepcopy(v)
        changed['actor_ref'] = 'unseen_actor'
        changed['target_ref'] = 'unseen_borrower'
        self.assertEqual(a, encode(changed, c))
        self.assertEqual(a[::-1], encode(v, c[::-1]))
        changed['knowledge']['trust'] = {'state': 'known', 'value': 0, 'stale': False}
        zero = encode(changed, c)
        changed['knowledge']['trust'] = {'state': 'unknown', 'stale': False}
        self.assertNotEqual(zero, encode(changed, c))
        seen = set()
        for state in ('known', 'unknown', 'estimated', 'conflicted', 'not_applicable'):
            changed['knowledge']['trust'] = {'state': state, 'value': 0, 'stale': False}
            seen.add(tuple(encode(changed, c)[0]))
        self.assertEqual(len(seen), 5)

    def test_real_execution_and_replay(self):
        s = scenario(103)
        s.update(hidden_crack=0, borrower_money=50, work_at=120, fee=2, deposit=10, duration=60, return_delay=0)
        with Environment() as e:
            v = e.reset(s)
            c = next(x for x in candidates(v) if x['kind'] == 'accept')
            r = e.step(c)
            log = e.debug()
            self.assertTrue(log['loans'][0]['complete'])
            self.assertEqual(log['money_total'], log['initial_money_total'])
            self.assertEqual(log['borrower_money'], 48)
            self.assertEqual(log['owner_money'], s['own_money'] + 2)
            self.assertGreaterEqual(log['owner_sessions'], 1)
            self.assertGreater(log['borrower_sessions'], 0)
            self.assertTrue(log['ledger'])
            e.reset(s)
            self.assertEqual(r, e.step(c))
            self.assertEqual(log, e.debug())

    def test_failed_payment_has_no_transfer(self):
        s = scenario(104)
        s.update(borrower_money=0, work_at=120, fee=2, deposit=10, duration=60)
        with Environment() as e:
            v = e.reset(s)
            e.step(next(x for x in candidates(v) if x['kind'] == 'accept'))
            d = e.debug()
        self.assertFalse(d['loans'])
        self.assertEqual(d['owner_money'], s['own_money'])
        self.assertEqual(d['borrower_money'], 0)

    def test_subjective_conflicts_do_not_mask_accept(self):
        s = scenario(105)
        s.update(work_at=5, fee=0, deposit=0, duration=180, caution=100)
        with Environment() as e:
            v = e.reset(s)
        self.assertIn('accept', [x['kind'] for x in candidates(v)])
        self.assertAlmostEqual(sum(teacher(v, candidates(v))[1]), 1.)

    def test_consumed_and_stale_actions_reject(self):
        s = scenario(106)
        s.update(hidden_crack=0, borrower_money=50, work_at=120, fee=2, deposit=10, duration=60, return_delay=0)
        with Environment() as e:
            v = e.reset(s)
            old = next(c for c in candidates(v) if c['kind'] == 'accept')
            e.step(old)
            with self.assertRaises(ValueError):
                e.step(old)
            e.request(2, 10, 60)
            with self.assertRaises(ValueError):
                e.step(old)

    def test_resource_ledger_has_item_sources_and_sinks(self):
        s = scenario(107)
        s.update(hidden_crack=0, borrower_money=50, work_at=120, fee=2, deposit=10, duration=60, return_delay=0)
        with Environment() as e:
            v = e.reset(s)
            e.step(next(c for c in candidates(v) if c['kind'] == 'accept'))
            ledger = e.debug()['ledger']
        snapshots = [r['inventory'] for r in ledger]
        self.assertIn('raw_player', snapshots[0])
        self.assertNotIn('raw_player', snapshots[-1])
        self.assertTrue(any(any(k.startswith('powder/pl-') for k in s) for s in snapshots))
        self.assertTrue(any(any(k.startswith('powder/npc-') for k in s) for s in snapshots))


if __name__ == '__main__':
    unittest.main()
