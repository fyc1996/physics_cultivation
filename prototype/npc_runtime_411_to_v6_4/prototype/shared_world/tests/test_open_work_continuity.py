import unittest

from prototype.shared_world.open_autonomy import OpenRuntime, _action_schema
from prototype.shared_world.open_sandbox import sandbox


def choose(verb, **terms):
    return dict(goal='my own work', action=dict(verb=verb, terms=terms))


class OpenWorkContinuityTests(unittest.TestCase):
    def scenario(self, reaction, proposal=False):
        world = sandbox(2087, 'mixed')
        seen = []

        def planner(context):
            if context['actor'] != 'actor.0':
                return choose('wait', seconds=86400)
            seen.append(context)
            if len(seen) == 1:
                return choose('cultivate', seconds=900)
            if len(seen) == 2:
                return reaction
            return choose('wait', seconds=86400)

        runtime = OpenRuntime(world, planner, player='actor.3', continuity=True)
        started, = runtime.run(1, 1800)
        self.assertTrue(started['receipt']['accepted'])
        start = world.state['now']
        if proposal:
            lot = next(iter(runtime.context('actor.3')['decision_facts']['owned_stock']))
            receipt = runtime.submit_player('propose', to='actor.0', lot=lot, quantity=1, price=0, ttl=120)
        else:
            receipt = runtime.submit_player('say', to='actor.0', text='Do you have time to talk?')
        self.assertTrue(receipt['accepted'])
        self.assertEqual(started['receipt']['reference'], world.state['preparation']['jobs']['actor.0']['id'])
        rows = [row for row in runtime.run(18, 1800) if row['actor'] == 'actor.0']
        busy = rows[0]
        self.assertEqual(start + 1, busy['at'])
        self.assertEqual(started['receipt']['reference'], busy['work_before']['id'])
        self.assertEqual('OpenProposal' if proposal else 'OpenMessage', busy['stimuli'][0]['kind'])
        schema = _action_schema(seen[1]['observation'])
        verbs = {variant['properties']['verb']['const'] for variant in schema['properties']['action']['oneOf']}
        self.assertFalse({'cultivate', 'read_label', 'self_study', 'post_reading'} & verbs)
        self.assertTrue({'say', 'cancel', 'wait'} <= verbs)
        self.assertFalse(any(row.get('stimuli') for row in runtime.run(2, 2)))
        return world, busy, rows, start

    def test_message_and_wait_do_not_interrupt_or_overshoot_completion(self):
        world, busy, rows, start = self.scenario(choose('wait', seconds=86400))
        self.assertEqual(busy['work_before'], busy['work_after'])
        ended, = [event for event in world.state['events'] if event['kind'] == 'PreparationEnded']
        self.assertEqual((start + 900, 'completed'), (ended['at'], ended['outcome']))
        self.assertEqual(start + 900, rows[1]['at'])

    def test_can_talk_while_work_continues(self):
        world, busy, _, _ = self.scenario(choose('say', to='actor.3', text='After I finish.'))
        self.assertTrue(busy['receipt']['accepted'])
        self.assertEqual(busy['work_before'], busy['work_after'])
        self.assertEqual('completed', next(event['outcome'] for event in world.state['events']
                                           if event['kind'] == 'PreparationEnded'))

    def test_only_explicit_cancel_ends_work_early(self):
        world, busy, _, start = self.scenario(choose('cancel'))
        self.assertTrue(busy['receipt']['accepted'])
        self.assertIsNone(busy['work_after'])
        ended, = [event for event in world.state['events'] if event['kind'] == 'PreparationEnded']
        self.assertEqual((start + 1, 'cancelled'), (ended['at'], ended['outcome']))

    def test_out_of_menu_planner_reply_does_not_submit_duplicate_physical_work(self):
        world, busy, _, _ = self.scenario(choose('cultivate', seconds=600))
        self.assertEqual('planner_error', busy['status'])
        self.assertEqual(busy['work_before'], busy['work_after'])
        self.assertEqual(1, sum(event['kind'] == 'PreparationStarted' for event in world.state['events']))

    def test_declining_is_available_while_busy_but_immediate_settlement_is_not(self):
        proposal = 'open-proposal.1'
        world, busy, _, _ = self.scenario(choose('respond', proposal=proposal, decision='decline'), proposal=True)
        self.assertTrue(busy['receipt']['accepted'])
        self.assertEqual(busy['work_before'], busy['work_after'])
        self.assertEqual('declined', world.state['open_proposals'][proposal]['status'])
        world, busy, _, _ = self.scenario(choose('respond', proposal=proposal, decision='accept'), proposal=True)
        self.assertEqual('planner_error', busy['status'])
        self.assertEqual('open', world.state['open_proposals'][proposal]['status'])

    def test_delayed_notice_wakes_only_at_delivery_without_stopping_work(self):
        world = sandbox(2087, 'mixed')
        start = world.state['now']

        def planner(context):
            if context['actor'] == 'actor.0' and context['observation']['at'] == start:
                return choose('cultivate', seconds=900)
            return choose('wait', seconds=86400)

        runtime = OpenRuntime(world, planner, player='actor.1', continuity=True)
        started, = runtime.run(1, 60)
        receipt = runtime.submit_player('post_reading', copy='copy.foundation.1', price=0, ttl=600)
        self.assertTrue(receipt['accepted'])
        rows = runtime.run(12, 500)
        after, = [row for row in rows if row['actor'] == 'actor.0']
        self.assertEqual(start + 300, after['at'])
        self.assertEqual('reading_offer', after['stimuli'][0]['kind'])
        self.assertEqual(after['at'], after['stimuli'][0]['at'])
        self.assertEqual(started['receipt']['reference'], after['work_after']['id'])
