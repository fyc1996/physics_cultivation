import unittest

from prototype.shared_world.open_autonomy import OpenRuntime
from prototype.shared_world.tools.measure_open_purchase import (
    BUYER, SELLER, branches, prepare, market, new_world, witness)


class PurchaseOpportunityTests(unittest.TestCase):
    def test_branches_keep_identical_buyer_input_for_busy_and_idle(self):
        worlds = branches(prepare(), None)
        known = worlds['known_idle'].context(BUYER)
        self.assertEqual(known, worlds['known_busy'].context(BUYER))
        unknown = worlds['unknown_idle'].context(BUYER)
        self.assertEqual(known['observation']['self'], unknown['observation']['self'])
        self.assertNotEqual(known['direct_inputs'], unknown['direct_inputs'])
        self.assertFalse(worlds['known_idle'].world._busy(SELLER))
        self.assertTrue(worlds['known_busy'].world._busy(SELLER))

    def test_witness_preserves_atomicity_and_busy_request_expires(self):
        scenario = branches(prepare(), None)
        idle = witness(scenario['known_idle'])
        busy = witness(scenario['known_busy'])
        self.assertTrue(idle['fill']['accepted'])
        self.assertEqual(1, idle['trade_count'])
        self.assertEqual('actor_busy', busy['fill']['reason'])
        self.assertEqual(0, busy['trade_count'])
        self.assertEqual('expired', busy['after_expiry'])

    def test_natural_world_has_an_idle_surplus_holder_without_injected_actions(self):
        for seed in (23141, 23609):
            world = new_world(seed)
            runtime = OpenRuntime(world, None, continuity=True, routes=True)
            self.assertFalse(world.state['events'])
            facts = [market(world, runtime.context(actor)) for actor in world.state['actors']]
            opportunities = [row for row in facts if row and row['fillable_now']]
            self.assertTrue(opportunities)
            self.assertTrue(all(not row['known_offer'] for row in opportunities))
