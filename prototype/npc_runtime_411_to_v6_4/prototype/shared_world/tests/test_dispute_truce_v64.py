import json
import unittest

from prototype.shared_world.dispute_truce_v64 import DisputeTruceWorldMixin, options
from prototype.shared_world.world_v61 import SocialWorld


class World(DisputeTruceWorldMixin, SocialWorld):
    pass


class DisputeTruceTests(unittest.TestCase):
    def setUp(self):
        self.world = World.fixture(count=4, seed=61, plants=0)
        self.a, self.b, self.c = ('actor.0', 'actor.1', 'actor.2')
        for actor in (self.a, self.b, self.c):
            if self.world.observe(actor)['society']['location'] != 'guild':
                self.ok(actor, 'travel', place='guild')
        self.world.advance(300)
        loan = self.ok(self.b, 'social_propose', to=self.a, kind='loan', ttl=600,
                       terms=dict(amount=5, duration=1800))
        self.ok(self.a, 'social_respond', proposal=loan, version=1, decision='accept')
        self.obligation = self.world.observe(self.a)['interactions']['obligations'][0]['id']

    def command(self, actor, verb, **terms):
        cid = f'truce-test.{len(self.world.state["receipts"])}'
        return self.world.command(cid, actor, verb, **terms)

    def ok(self, actor, verb, **terms):
        receipt = self.command(actor, verb, **terms)
        self.assertTrue(receipt['accepted'], receipt)
        return receipt['reference']

    def test_truce_requires_both_parties_and_expires_without_extinguishing_debt(self):
        a, b, c = self.a, self.b, self.c
        earlier = self.ok(a, 'life_invite_contest', to=b)
        menu = options(self.world.observe(a))
        offer, = [r['action'] for r in menu if r['action']['verb'] == 'dispute_offer_truce']
        truce = self.ok(a, offer['verb'], **offer['terms'])
        self.assertEqual([], self.world.observe(c)['dispute_truce_v64']['truces'])
        self.assertFalse(self.command(c, 'dispute_reply_truce', truce=truce, decision='accept')['accepted'])
        self.ok(b, 'dispute_reply_truce', truce=truce, decision='accept')
        self.assertEqual('active_dispute_truce', self.command(a, 'life_invite_contest', to=b)['reason'])
        self.assertEqual('active_dispute_truce', self.command(b, 'life_accept_contest', contest=earlier)['reason'])
        self.ok(c, 'life_invite_contest', to=b)
        self.ok(a, 'repay', obligation=self.obligation, amount=1)
        self.assertEqual(4, self.world.observe(a)['interactions']['obligations'][0]['remaining'])
        snapshot = self.world.dump()
        clone = World(json.loads(snapshot), self.world.native)
        self.world.advance(1200)
        clone.advance(1199)
        clone.advance(1)
        self.assertEqual(self.world.dump(), clone.dump())
        self.ok(a, 'life_invite_contest', to=b)

    def test_decline_and_early_exit_have_no_payment(self):
        a, b = self.a, self.b
        truce = self.ok(a, 'dispute_offer_truce', obligation=self.obligation, seconds=120)
        self.ok(b, 'dispute_reply_truce', truce=truce, decision='decline')
        truce = self.ok(b, 'dispute_offer_truce', obligation=self.obligation, seconds=120)
        self.ok(a, 'dispute_reply_truce', truce=truce, decision='accept')
        self.ok(b, 'dispute_end_truce', truce=truce)
        self.assertEqual(5, self.world.observe(a)['interactions']['obligations'][0]['remaining'])
        self.assertEqual(['declined', 'withdrawn'], [r['status'] for r in
                         self.world.observe(a)['dispute_truce_v64']['truces']])
