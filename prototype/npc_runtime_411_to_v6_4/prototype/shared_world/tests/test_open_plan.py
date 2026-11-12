import unittest

from prototype.shared_world.open_autonomy import OpenRuntime, OpenWorld


def choose(goal, verb, **terms):
    return dict(goal=goal, action=dict(verb=verb, terms=terms))


def world():
    return OpenWorld.fixture(count=4, seed=211, rooms=2, practice_source=True)


class OpenPlanTests(unittest.TestCase):
    def test_actor_remembers_blocked_approach_while_waiting_then_can_switch(self):
        seen = []

        def planner(context):
            if context['actor'] != 'actor.0':
                return choose('rest', 'wait', seconds=86400)
            seen.append(context['pursuit'])
            if len(seen) == 1:
                return choose('trade my supplies', 'propose', to='actor.1', lot='focus.0', quantity=200, price=0, ttl=3600)
            if len(seen) == 2:
                return choose('trade my supplies', 'wait', seconds=60)
            return choose('trade my supplies', 'propose', to='actor.2', lot='focus.0', quantity=1, price=0, ttl=3600)

        runtime = OpenRuntime(world(), planner, planning=True)
        rows = [row for row in runtime.run(6, 121) if row['actor'] == 'actor.0']
        self.assertEqual(3, len(rows))
        blocked = seen[1]['previous']
        self.assertEqual('seller_stock_changed', blocked['outcome']['reason'])
        self.assertEqual('actor.1', blocked['approach']['terms']['to'])
        self.assertEqual(blocked['approach'], seen[2]['previous']['approach'])
        self.assertEqual('waiting', seen[2]['previous']['last']['status'])
        self.assertTrue(rows[2]['receipt']['accepted'])
        self.assertEqual('actor.2', rows[2]['pursuit']['approach']['terms']['to'])

    def test_evidence_is_personal_and_does_not_replace_the_action(self):
        def planner(context):
            if context['actor'] == 'actor.0':
                return choose('learn a label', 'read_label', lot='focus.0')
            return choose('rest', 'wait', seconds=86400)

        runtime = OpenRuntime(world(), planner, planning=True, player='actor.3')
        runtime.run(1, 61)
        runtime.submit_player('say', to='actor.0', text='Would you care to talk?')
        actor = runtime.context('actor.0')['pursuit']
        self.assertEqual('OpenMessage', actor['new_evidence']['social'][0]['kind'])
        self.assertIsNone(runtime.context('actor.1')['pursuit']['previous'])
        runtime.run(4, 61)
        own_rows = runtime.memory['actor.0'].context(runtime.world.observe('actor.0'))['recent']
        self.assertGreaterEqual(len(own_rows), 2)
        self.assertTrue(all(row['verb'] == 'read_label' for row in own_rows))

    def test_non_baseline_flag_keeps_original_personal_input_protocol(self):
        runtime = OpenRuntime(world(), lambda _: choose('rest', 'wait', seconds=86400))
        self.assertNotIn('pursuit', runtime.context('actor.0'))
        self.assertNotIn('pursuit', runtime.run(1, 10)[0])

