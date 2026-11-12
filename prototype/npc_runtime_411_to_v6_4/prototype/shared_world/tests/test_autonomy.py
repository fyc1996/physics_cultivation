import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from native import NativeWorld
from decisions import RuleBackend
from simulation import Simulation


class AutonomyTests(unittest.TestCase):
    def make(self, n=24, seed=7, scarcity=1):
        world = NativeWorld(n, seed, scarcity)
        self.addCleanup(world.close)
        return Simulation(world, RuleBackend(), seed=seed)

    def test_no_player_autonomy_and_causal_interactions(self):
        sim = self.make()
        sim.run(32)
        state = sim.world.state()
        self.assertTrue(all(p['decisions'] for p in sim.people))
        kinds = {e['kind'] for e in state['events']}
        self.assertIn('Traded', kinds)
        self.assertIn('CommissionSettled', kinds)
        self.assertIn('Learned', kinds)
        self.assertTrue(any(p['progress'] > 0 for p in state['actors']))
        self.assertEqual(sim.report()['model_coverage'], 0)

    def test_blocked_plans_replan_and_do_not_retry_each_second(self):
        sim = self.make(scarcity=20)
        sim.run(30)
        self.assertGreater(sum(p['replans'] for p in sim.people), 0)
        self.assertLess(max(p['decisions'] for p in sim.people), 31)
        self.assertTrue(any(t['receipt']['accepted'] is False for t in sim.traces))
        self.assertTrue(all(p['next_review'] >= 0 for p in sim.people))

    def test_save_restore_continues_identically(self):
        a = self.make()
        a.run(5)
        text = a.dumps()
        b = self.make(seed=8)
        b.loads(text)
        a.run(8)
        b.run(8)
        self.assertEqual(a.world.state(), b.world.state())
        self.assertEqual(a.people, b.people)

    def test_preferences_change_rule_strategy(self):
        sim = self.make()
        choices = [
            {'id': 0, 'strategy': 'cultivate', 'steps': [], 'scores': {'growth': 10}},
            {'id': 1, 'strategy': 'sell', 'steps': [], 'scores': {'wealth': 10}},
        ]
        view = {'self': {'id': 0}}
        a = RuleBackend().choose(view, choices, {'growth': 100, 'wealth': 0}, None)
        b = RuleBackend().choose(view, choices, {'growth': 0, 'wealth': 100}, None)
        self.assertNotEqual(a['choice'], b['choice'])

    def test_concentrated_review_includes_busy_people(self):
        sim = self.make(8)
        sim.run(1)
        sim.run(1, phase='reevaluation', force_review=True)
        reviewed = {d['actor'] for d in sim.decision_log if d['phase'] == 'reevaluation'}
        self.assertEqual(reviewed, set(range(8)))

    def test_goal_completion_requires_observation_not_submission(self):
        sim = self.make(4)
        sim.people[0]['preferences'] = {'growth': 100}
        sim.run(1)
        self.assertEqual(sim.people[0]['goal']['status'], 'awaiting_result')
        sim.run(24)
        self.assertEqual(sim.people[0]['goals_history'][0]['status'], 'completed')

    def test_commission_reward_does_not_spend_worker_budget(self):
        from decisions import candidates
        from knowledge import observe
        sim = self.make(8)
        sim.world.command('commission', 0, 'commission', price=3)
        p = sim.people[4]
        p['K'] = observe(sim.world.state(), 4)
        choice = next(c for c in candidates(p['K'], p['preferences']) if c['strategy'] == 'accept_commission')
        plan = {**choice, 'cursor': 0, 'status': 'active', 'source': 'RULE_BASELINE',
                'decision': 0, 'created_at': p['K']['at'], 'cash_spent': 0}
        plan['budget']['cash'] = 0
        p['goal'] = {'status': 'active'}
        sim._execute(p, plan, 'test')
        self.assertEqual(plan['cursor'], 1)

    def test_invalid_personal_restore_is_atomic_and_checks_plan_cursor(self):
        sim = self.make(8)
        sim.run(1)
        before = sim.dumps()
        bad = json.loads(before)
        bad['people'][0]['preferences']['growth'] = 99
        del bad['message_delay']
        with self.assertRaises(ValueError):
            sim.loads(json.dumps(bad))
        self.assertEqual(sim.dumps(), before)
        for value in (0.5, True):
            bad = json.loads(before)
            bad['people'][0]['plan']['cursor'] = value
            with self.subTest(cursor=value), self.assertRaises(ValueError):
                sim.loads(json.dumps(bad))
            self.assertEqual(sim.dumps(), before)
        bad = json.loads(before)
        bad['people'][0]['plan']['cursor'] = 999
        with self.assertRaises(ValueError):
            sim.loads(json.dumps(bad))
        self.assertEqual(sim.dumps(), before)

    def test_unrelated_sale_does_not_complete_crafting_income_goal(self):
        from decisions import candidates
        from knowledge import observe
        sim = self.make(8)
        w = sim.world
        w.command('extra', 0, 'gather', item=0, quantity=1000)
        w.advance(3600)
        old_offer = w.command('old-sale', 0, 'sell', item=0, quantity=1000, price=2)['reference']
        p = sim.people[0]
        p['K'] = observe(w.state(), 0)
        option = next(c for c in candidates(p['K'], p['preferences']) if c['strategy'] == 'make_and_sell')
        plan = {**option, 'cursor': 0, 'status': 'active', 'source': 'RULE_BASELINE',
                'decision': 0, 'created_at': p['K']['at'], 'cash_spent': 0}
        p['goal'] = {'kind': 'earn_from_crafting', 'status': 'active', 'before': copy.deepcopy(p['K']['self']), 'commands': []}
        sim._execute(p, plan, 'test')
        w.command('unrelated-income', 1, 'accept', old_offer)
        p['K'] = observe(w.state(), 0, p['K'])
        sim._update_goal(p)
        self.assertNotEqual(p['goal']['status'], 'completed')
        w.advance(3600)
        p['K'] = observe(w.state(), 0, p['K'])
        sim._execute(p, plan, 'test', reuse=True)
        new_offer = sim.traces[-1]['receipt']['reference']
        w.command('real-craft-sale', 1, 'accept', new_offer)
        p['K'] = observe(w.state(), 0, p['K'])
        sim._update_goal(p)
        self.assertEqual(p['goal']['status'], 'completed')


if __name__ == '__main__':
    unittest.main()
