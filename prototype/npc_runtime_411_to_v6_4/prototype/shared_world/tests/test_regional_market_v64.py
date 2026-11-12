import json
import unittest

from prototype.shared_world.cultivation_runtime_v64_expansion import SocialWorld
from prototype.shared_world.cultivation_runtime_v64_market import SocialWorld as RegionalWorld
from prototype.shared_world.tools.regional_supply_diagnostic import SOURCE, _fixture


class RegionalMarketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from prototype.shared_world import regional_market_v64
        cls.market = regional_market_v64
        cls.report = cls.market.compare()

    def test_permit_backing_runs_out_then_trade_resumes_after_expiry(self):
        restricted = self.report['branches']['chartered']
        days = restricted['days']
        self.assertEqual([4, 4, 4, 4, 4, 0, 0, 4], [d['sold'] for d in days])
        passes = [a['receipt']['accepted'] for d in days for a in d['decisions']
                  if a['verb'] == 'local_pass']
        self.assertEqual([True] * 5 + [False] * 2, passes)
        for day in days[5:7]:
            self.assertEqual(['local_supply_empty'], [a['receipt']['reason'] for a in day['decisions']])
            self.assertEqual(day['source_before']['withdrawn'], day['source_after']['withdrawn'])
        self.assertEqual(10, restricted['allocated_grams'])
        self.assertEqual(24, restricted['buyer_rice'])
        self.assertEqual(6, restricted['carrier_money_delta'])
        self.assertEqual(-6, restricted['buyer_money_delta'])
        expiry = next(e for e in days[6]['events'] if e['kind'] == 'LocalCharterExpired')
        restarted = next(e for e in days[7]['events'] if e['kind'] == 'SocietyJobStarted')
        self.assertEqual(expiry['at'], restarted['at'])
        self.assertLess(expiry['sequence'], restarted['sequence'])

    def test_open_market_settles_real_batches_until_buyer_runs_out_of_money(self):
        branch = self.report['branches']['open']
        self.assertEqual([4] * 7 + [0], [d['sold'] for d in branch['days']])
        self.assertEqual(28, branch['buyer_rice'])
        self.assertEqual(4, branch['carrier_rice'])
        self.assertEqual(-7, branch['buyer_money_delta'])
        self.assertEqual(7, branch['carrier_money_delta'])
        for day in branch['days'][:7]:
            production = next(e for e in day['events'] if e['kind'] == 'SocietyProduced')
            gather = next(a for a in day['decisions'] if a['verb'] == 'gather')
            listing = next(a for a in day['decisions'] if a['verb'] == 'sell')
            trade = next(e for e in day['events'] if e['kind'] == 'Traded')
            self.assertEqual(gather['receipt']['reference'], production['origin'])
            self.assertEqual(production['lot'], listing['terms']['lot'])
            self.assertEqual(listing['receipt']['reference'], trade['offer'])
            self.assertEqual(900, trade['at'] - day['start'])
        source = branch['days'][-1]['source_after']
        self.assertEqual(32, source['withdrawn'])
        self.assertEqual(80, source['regenerated'])
        self.assertEqual(40, source['stock'])
        self.assertEqual(28, source['overflow'])

    def test_buyer_declines_affordable_offer_above_its_price_ceiling(self):
        world = _fixture(61, SocialWorld)
        first = self.market.advance_market_day(world, asking_price=2)
        second = self.market.advance_market_day(world, asking_price=2)
        self.assertEqual(['travel', 'gather', 'travel', 'sell'], [a['verb'] for a in first['decisions']])
        self.assertEqual([], second['decisions'])
        self.assertEqual(4, second['source_after']['withdrawn'])
        self.assertEqual(0, first['sold'])
        self.assertEqual(7, world.observe('actor.2')['self']['money'])

    def test_market_day_continues_identically_from_serialized_expansion_world(self):
        world = _fixture(61, SocialWorld)
        self.market.advance_market_day(world)
        clone = SocialWorld(json.loads(world.dump()), world.native)
        self.assertEqual(self.market.advance_market_day(world), self.market.advance_market_day(clone))
        self.assertEqual(world.dump(), clone.dump())

    def test_native_field_batch_requires_local_seller_and_buyer(self):
        world = _fixture(61, RegionalWorld)
        seller, buyer = 'actor.4', 'actor.2'

        def command(actor, verb, reason=None, **terms):
            receipt = world.command(f'test.{len(world.state["receipts"])}', actor, verb, **terms)
            self.assertEqual(reason is None, receipt['accepted'], receipt)
            if reason:
                self.assertEqual(reason, receipt['reason'])
            return receipt['reference']

        command(seller, 'travel', place='fields')
        world.advance(300)
        job = command(seller, 'gather', source=SOURCE, quantity=4)
        world.advance(300)
        lot, = [row['lot'] for row in world.state['events'] if row['kind'] == 'SocietyProduced'
                and row['origin'] == job]
        sale = dict(lot=lot, quantity=4, price=1)
        command(seller, 'sell', 'regional_market_not_present', **sale)
        command(seller, 'travel', place='valley')
        world.advance(300)
        offer = command(seller, 'sell', **sale)
        command(seller, 'sell', 'regional_batch_already_listed', **sale)
        command(buyer, 'travel', place='fields')
        world.advance(300)
        self.assertNotIn(offer, world.observe(buyer)['regional_trade_v64']['offers'])
        command(buyer, 'accept', 'regional_market_not_present', offer=offer)
        command(buyer, 'travel', place='valley')
        world.advance(300)
        self.assertIn(offer, world.observe(buyer)['regional_trade_v64']['offers'])
        command(buyer, 'accept', offer=offer)
        self.assertEqual(buyer, world.state['lots'][lot]['owner'])
        world.validate()
