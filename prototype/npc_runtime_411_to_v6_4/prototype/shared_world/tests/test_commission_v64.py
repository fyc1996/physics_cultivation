from copy import deepcopy
import unittest
from types import SimpleNamespace

from prototype.shared_world.commission_v64 import SocialWorld, assessment


class CommissionTests(unittest.TestCase):
    def test_delivery_rejection_applies_to_other_quantities_for_same_version(self):
        terms = dict(order='commission.1', version=2, lot='lot.1', quantity=2)
        action = dict(verb='commission_deliver', terms=terms)
        mind = SimpleNamespace(state=dict(episodes=[
            dict(at=10, action=action, accepted=False, reason='actor_busy')]))
        row = dict(action=dict(action, terms=dict(terms, quantity=1)), evidence_refs=['commission.1'])
        self.assertEqual(assessment({'at': 11}, mind, row)['feasibility'], 'blocked')
        self.assertEqual(assessment({'at': 910}, mind, row)['feasibility'], 'conditional')

    def test_partial_payment_privacy_retry_and_default(self):
        world = SocialWorld.fixture(count=4, seed=197107, variant='market',
                                    practice_source=True, redistribute=True)
        buyer, seller, third = 'actor.1', 'actor.0', 'actor.2'
        lot = next(l for l in world.state['lots'].values()
                   if l['owner'] == seller and l['quantity'] >= 4)
        proposal = world.command('p', buyer, 'commission_offer', to=seller, item=lot['item'],
                                 quantity=4, unit_price=1, seconds=60)['reference']
        self.assertIsNotNone(proposal)
        self.assertEqual(world.observe(third)['commissions'], [])
        self.assertFalse(any(e['kind'] == 'MaterialCommissionChanged' for e in world.observe(third)['events']))
        self.assertTrue(world.command('a', seller, 'commission_reply', order=proposal, version=1,
                                      decision='accept')['accepted'])
        money = world.state['actors'][seller]['money']
        delivery = dict(order=proposal, version=1, lot=lot['id'], quantity=2)
        first = world.command('d', seller, 'commission_deliver', **delivery)
        self.assertTrue(first['accepted'], first)
        self.assertEqual(world.command('d', seller, 'commission_deliver', **delivery), first)
        self.assertFalse(world.command('stale', seller, 'commission_deliver', **delivery)['accepted'])
        self.assertEqual(world.state['actors'][seller]['money'], money+2)
        world.advance(60)
        self.assertTrue(world.command('c', buyer, 'commission_claim', order=proposal, version=2)['accepted'])
        restored = SocialWorld(deepcopy(world.state), world.native)
        restored.validate()
        order, = restored.observe(buyer)['commissions']
        self.assertEqual((order['delivered'], order['status']), (2, 'disputed'))
        self.assertTrue(restored.command('proposal-close', buyer, 'commission_remedy', order=proposal,
                                         version=3, decision='close')['accepted'])
        self.assertFalse(restored.command('self-close', buyer, 'commission_remedy', order=proposal,
                                          version=4, decision='accept')['accepted'])
        self.assertTrue(restored.command('close', seller, 'commission_remedy', order=proposal,
                                         version=4, decision='accept')['accepted'])
        closed, = restored.observe(buyer)['commissions']
        self.assertEqual((closed['status'], closed['delivered'], closed['paid']), ('settled', 2, 2))

    def test_counter_must_be_accepted_by_other_party_and_full_delivery_closes(self):
        world = SocialWorld.fixture(count=4, seed=197107, variant='market',
                                    practice_source=True, redistribute=True)
        buyer, seller = 'actor.1', 'actor.0'
        lot = next(l for l in world.observe(seller)['inventory'] if l['quantity'] >= 4)
        reference = world.command('offer', buyer, 'commission_offer', to=seller, item=lot['item'],
                                  quantity=4, unit_price=1, seconds=60)['reference']
        self.assertTrue(world.command('counter', seller, 'commission_reply', order=reference,
                                      version=1, decision='counter', unit_price=2)['accepted'])
        self.assertFalse(world.command('own', seller, 'commission_reply', order=reference,
                                       version=2, decision='accept')['accepted'])
        self.assertTrue(world.command('accept', buyer, 'commission_reply', order=reference,
                                      version=2, decision='accept')['accepted'])
        journey = world.command('travel', buyer, 'travel', place='fields')
        self.assertTrue(journey['accepted'], journey)
        self.assertTrue(world._busy(buyer))
        for version in (2, 3):
            action = world.command(f'batch.{version}', seller, 'commission_deliver',
                                   order=reference, version=version, lot=lot['id'], quantity=2)
            self.assertTrue(action['accepted'], action)
        order, = world.observe(seller)['commissions']
        self.assertEqual((order['delivered'], order['paid'], order['status']), (4, 8, 'completed'))
        self.assertTrue(world._busy(buyer))
