import unittest

from prototype.shared_world.g1_execution import MEDIUM, SOURCE, TARGET
from prototype.shared_world.open_autonomy import OpenRuntime, _action_schema
from prototype.shared_world.open_sandbox import sandbox
from prototype.shared_world.open_social import OpenWorld


class OpenRoutesTests(unittest.TestCase):
    def test_breakthrough_uses_selected_lot_and_does_not_export_quality(self):
        world = sandbox(20341, 'ready')
        runtime = OpenRuntime(world, lambda _: dict(goal='my own progress', action=dict(
            verb='start_with_lots', terms=dict(inputs=[dict(lot='medium.0', quantity=4)]))), routes=True, continuity=True)
        exposed = runtime.context('actor.0')
        schema = _action_schema(exposed['observation'])
        material = next(item['properties']['terms']['properties']['inputs'] for item in
                        schema['properties']['action']['oneOf']
                        if item['properties']['verb']['const'] == 'start_with_lots')
        self.assertEqual([[dict(lot='medium.0', quantity=4)]], material['enum'])
        world.state['lots']['medium.0']['effective'] = False
        self.assertEqual(exposed, runtime.context('actor.0'))
        started, = runtime.run(1, 60)
        self.assertTrue(started['receipt']['accepted'])
        self.assertEqual(0, world.state['lots']['medium.0']['quantity'])
        self.assertEqual(SOURCE, world.state['actors']['actor.0']['stage'])
        world.advance(started['work_after']['due'] - world.state['now'])
        self.assertTrue(any(event.get('outcome') == 'material_preparation_failed' for event in world.state['events']))

    def test_buy_request_is_private_and_direct_acceptance_checks_both_sides(self):
        world = sandbox(20719, 'scarce')
        buyer, seller, lot = 'actor.0', 'actor.1', 'medium.1'
        if world.state['lots'][lot]['owner'] != seller:
            world = OpenWorld.fixture(count=4)
        posted = world.command('bid', buyer, 'buy_request', to=seller, item=MEDIUM, quantity=2, price=9, ttl=120)
        self.assertTrue(posted['accepted'])
        order = posted['reference']
        self.assertFalse(world.observe('actor.2')['social']['buy_requests'])
        self.assertIsNone(world.observe(seller)['social']['buy_requests'][0].get('lot'))
        self.assertEqual(40, world.state['actors'][buyer]['money'])
        reply = world.command('fill', seller, 'buy_respond', request=order, decision='accept', lot=lot)
        self.assertTrue(reply['accepted'])
        self.assertEqual(31, world.state['actors'][buyer]['money'])
        self.assertEqual(49, world.state['actors'][seller]['money'])
        self.assertEqual(1, sum(event['kind'] == 'Traded' for event in world.state['events']))

    def test_counter_is_not_consent_and_invalid_settlement_is_atomic(self):
        world = OpenWorld.fixture(count=4)
        posted = world.command('bid', 'actor.0', 'buy_request', to='actor.1',
                               item=MEDIUM, quantity=2, price=45, ttl=120)['reference']
        failed = world.command('fill', 'actor.1', 'buy_respond', request=posted, decision='accept', lot='medium.1')
        self.assertFalse(failed['accepted'])
        self.assertEqual('open', world.state['open_buy_requests'][posted]['status'])
        self.assertFalse(world.state['offers'])
        alternative = world.command('counter', 'actor.1', 'buy_respond', request=posted, decision='counter',
                                    lot='medium.1', price=12)
        self.assertTrue(alternative['accepted'])
        self.assertEqual(40, world.state['actors']['actor.0']['money'])
        self.assertEqual(0, len(world.state['offers']))
        settled = world.command('accept', 'actor.0', 'respond', proposal=alternative['reference'], decision='accept')
        self.assertTrue(settled['accepted'])
        self.assertEqual(28, world.state['actors']['actor.0']['money'])

    def test_decline_and_stock_failure_preserve_assets(self):
        world = OpenWorld.fixture(count=4)
        request = world.command('bid-large', 'actor.0', 'buy_request', to='actor.1',
                                item=MEDIUM, quantity=5, price=1, ttl=120)['reference']
        refused = world.command('short-stock', 'actor.1', 'buy_respond', request=request,
                                decision='accept', lot='medium.1')
        self.assertEqual('buy_lot_unavailable', refused['reason'])
        self.assertEqual(4, world.state['lots']['medium.1']['quantity'])
        self.assertFalse(world.state['offers'])
        outside = world.command('outside', 'actor.2', 'buy_respond', request=request, decision='decline')
        self.assertFalse(outside['accepted'])
        self.assertTrue(world.command('decline', 'actor.1', 'buy_respond', request=request, decision='decline')['accepted'])
        self.assertFalse(world.command('late-fill', 'actor.1', 'buy_respond', request=request,
                                       decision='accept', lot='medium.1')['accepted'])
        self.assertFalse(world.state['offers'])

    def test_real_stable_outcome_requires_all_125_days_in_control(self):
        world = sandbox(211, 'ready')
        receipt = world.command('independent', 'actor.0', 'start_with_lots',
                                inputs=[dict(lot='medium.0', quantity=4)])
        self.assertTrue(receipt['accepted'])
        world.advance(125 * world.rules.day - 1)
        self.assertEqual('stabilizing', world.state['attempts'][receipt['reference']]['phase'])
        self.assertFalse(any(event['kind'] == 'FoundationStable' for event in world.state['events']))
        world.advance(1)
        self.assertEqual('stable', world.state['attempts'][receipt['reference']]['outcome'])
        self.assertEqual(TARGET, world.state['actors']['actor.0']['stage'])

    def test_scarce_initial_conditions_expose_both_routes_without_a_script(self):
        world = sandbox(20719, 'scarce')
        runtime = OpenRuntime(world, None, routes=True, continuity=True)
        options = []
        for actor in sorted(world.state['actors']):
            observation = runtime.context(actor)['observation']
            options.append({row['properties']['verb']['const']
                            for row in _action_schema(observation)['properties']['action']['oneOf']})
        self.assertTrue(any('start_with_lots' not in menu for menu in options))
        self.assertTrue(any('start_with_lots' in menu for menu in options))
        self.assertTrue(all('buy_request' in menu for menu in options))
        self.assertFalse(world.state['events'])
