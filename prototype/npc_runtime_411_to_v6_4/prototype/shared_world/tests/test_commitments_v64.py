import unittest
from types import SimpleNamespace

from prototype.npc_policy.policy_v64_commitments import alternatives, features
from prototype.shared_world.tools.collect_experience_v59 import Commands
from prototype.shared_world.tools.train_commitments_v64 import A, B, consequence, fixture


class CommitmentTests(unittest.TestCase):
    def setUp(self):
        self.mind = SimpleNamespace(state=dict(values=dict(integrity=50, wealth=50, cultivation=50)))

    def test_attendance_compares_native_time_payment_and_learning(self):
        world, setup = fixture(209000, ready=True)
        view = world.observe(B)
        option, = alternatives(view, self.mind)
        self.assertEqual('society_work', option[0]['action']['verb'])
        self.assertEqual(1., features(view, self.mind, option)[1])
        now = consequence(world, B, setup, option[0]['action'])
        later = consequence(world, B, setup, None)
        self.assertTrue(now['completed'] and later['completed'])
        self.assertEqual((2, 2), (now['paid'], later['paid']))
        self.assertEqual(900, later['seconds'] - now['seconds'])
        self.assertEqual({'Traded', 'SocietySkillLearned', 'SocietyReady', 'SocietyWorkStarted',
                          'SocietyWorkEnded'}, {event['kind'] for event in now['events']})

    def test_busy_and_already_ready_are_excluded_without_interrupting_work(self):
        world, setup = fixture(209001)
        commands = Commands(world, 'busy.teacher')
        commands.submit(B, 'travel', place='fields')
        self.assertFalse(list(alternatives(world.observe(B), self.mind)))
        self.assertEqual('travel', world.state['social_v55']['jobs'][B]['verb'])
        ready, _ = fixture(209001, ready=True)
        self.assertFalse(list(alternatives(ready.observe(A), self.mind)))

    def test_finite_rice_opportunity_trades_time_for_real_production(self):
        world, setup = fixture(209100)
        option, = alternatives(world.observe(A), self.mind)
        immediate = consequence(world, A, setup, option[0]['action'])
        with_harvest = consequence(world, A, setup, None, gather=True)
        self.assertEqual((0, 4), (immediate['rice'], with_harvest['rice']))
        self.assertEqual(300, with_harvest['seconds'] - immediate['seconds'])
        self.assertEqual((True, 2), (with_harvest['completed'], with_harvest['paid']))


if __name__ == '__main__':
    unittest.main()
