import unittest

from prototype.shared_world.open_autonomy import OpenRuntime
from prototype.shared_world.open_situation import situation
from prototype.shared_world.open_sandbox import sandbox
from prototype.shared_world.tools.audit_open_situation import audit


class OpenSituationTests(unittest.TestCase):
    def test_proposal_roles_deadline_and_unknown_remote_stock(self):
        world = sandbox(7039, 'mixed')
        runtime = OpenRuntime(world, None, player='actor.3')
        player = runtime.context('actor.3')
        lot = next(iter(player['decision_facts']['owned_stock']))
        receipt = runtime.submit_player('propose', to='actor.0', lot=lot, quantity=1, price=41, ttl=120)
        self.assertTrue(receipt['accepted'])
        frame = situation(runtime.context('actor.0'))
        entry, = frame['incoming']
        self.assertEqual((120, 'buyer', 41), (entry['remaining_seconds'], entry['own_role'], entry['total_price']))
        self.assertIn('own_funds_insufficient', entry['known_acceptance_blockers'])
        self.assertEqual('unknown', entry['seller_stock'])
        self.assertFalse(situation(runtime.context('actor.1'))['incoming'])
        world.state['lots'][lot]['effective'] = not world.state['lots'][lot]['effective']
        self.assertEqual(frame, situation(runtime.context('actor.0')))

    def test_mixed_initial_conditions_change_room_to_grow_without_injecting_tasks(self):
        for profile, expected in [('mature', 0), ('mixed', 2)]:
            world = sandbox(7039, profile)
            runtime = OpenRuntime(world, None)
            frames = [situation(runtime.context(actor)) for actor in runtime.reviews]
            self.assertEqual(expected, sum('cultivate' in frame['available_verbs'] for frame in frames))
            self.assertFalse(world.state['open_proposals'])
            self.assertTrue(all(not frame['incoming'] for frame in frames))

    def test_runtime_flag_changes_frame_only(self):
        base = OpenRuntime(sandbox(7039, 'mixed'), None).context('actor.0')
        changed = OpenRuntime(sandbox(7039, 'mixed'), None, situational=True).context('actor.0')
        self.assertEqual(situation(base), changed.pop('situation'))
        self.assertEqual(base, changed)

    def test_audit_distinguishes_available_from_selected_and_world_receipt(self):
        world = sandbox(7039, 'mature')
        runtime = OpenRuntime(world, None, player='actor.3')
        lot = next(iter(runtime.context('actor.3')['decision_facts']['owned_stock']))
        runtime.submit_player('propose', to='actor.0', lot=lot, quantity=1, price=0, ttl=120)
        waiting = dict(actor='actor.0', at=world.state['now'], context=runtime.context('actor.0'), status='waiting',
                       action=dict(verb='wait', terms=dict(seconds=60)))
        blocked = dict(actor='actor.1', at=world.state['now'], context=runtime.context('actor.1'), status='submitted',
                       action=dict(verb='propose', terms={}), receipt=dict(accepted=False, reason='seller_stock_changed'))
        result = audit([waiting, blocked])['counts']
        self.assertEqual(1, result['respond_visible_not_selected'])
        self.assertEqual(1, result['respond_not_offered'])
        self.assertEqual(1, result['world_blocked_seller_stock_changed'])

    def test_mixed_supports_real_growth_without_other_actors(self):
        world = sandbox(8171, 'mixed')
        runtime = OpenRuntime(world, None)
        actor = next(actor for actor in runtime.reviews if situation(runtime.context(actor))['growth']['selectable'])
        before = world.state['actors'][actor]['progress']
        receipt = world.command('controlled-growth', actor, 'cultivate', seconds=86400)
        self.assertTrue(receipt['accepted'])
        world.advance(86400)
        self.assertGreater(world.state['actors'][actor]['progress'], before)
