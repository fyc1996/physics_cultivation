import json
import unittest

from prototype.shared_world.cultivation_runtime_v64_expansion import SocialWorld
from prototype.shared_world.cultivation_world_v57 import DUTY_GRAMS, HERB, SECT
from prototype.shared_world.observer.play_v64_aid import prepare_aid_demo
from prototype.shared_world.organization_cash_v64 import OrganizationCashWorldMixin
from prototype.shared_world.tools.evaluate_interactions_v63 import MODEL


class World(OrganizationCashWorldMixin, SocialWorld):
    pass


class CashTests(unittest.TestCase):
    def setUp(self):
        self.world = World.fixture(count=4, seed=60, plants=0)
        prepare_aid_demo(self.world)
        self.a, self.b, self.c, self.d = (f'actor.{i}' for i in range(4))

    def command(self, actor, verb, **terms):
        result = self.world.command(f'cash-test.{len(self.world.state["receipts"])}', actor, verb, **terms)
        return result

    def ok(self, actor, verb, **terms):
        result = self.command(actor, verb, **terms)
        self.assertTrue(result['accepted'], result)
        return result['reference']

    def view(self, actor):
        return self.world.observe(actor)['organization_cash_v64']

    def test_locked_wallet_cash_cannot_be_spent_personally_and_payout_is_real(self):
        a, b, c, d = self.a, self.b, self.c, self.d
        amount = self.world.observe(b)['self']['money']
        self.ok(b, 'org_cash_deposit', amount=amount)
        self.assertEqual(amount, self.view(a)['account']['available'])
        self.assertIsNone(self.view(d)['account'])
        personal = self.ok(b, 'social_propose', to=d, kind='gift', ttl=600, terms={'amount': 1})
        self.assertFalse(self.command(d, 'social_respond', proposal=personal, version=1,
                                      decision='accept')['accepted'])

        asset = self.ok(a, 'org_cash_offer', to=c, amount=7, seconds=600)
        self.assertEqual(amount - 7, self.view(a)['account']['available'])
        self.assertEqual([], self.view(d)['grants'])
        old = self.world.observe(c)['self']['money']
        saved = json.loads(self.world.dump())
        restored = World(saved, self.world.native)
        self.assertEqual(saved, json.loads(restored.dump()))
        self.world = restored
        self.ok(c, 'social_respond', proposal=asset, version=1, decision='accept')
        self.assertEqual(old + 7, self.world.observe(c)['self']['money'])
        self.assertEqual(amount - 7, self.view(a)['account']['total'])
        self.assertEqual(amount - 7, self.world.observe(b)['self']['money'])
        self.world.validate()

    def test_departing_office_holder_cannot_pay_unaccepted_grant(self):
        a, b, c = self.a, self.b, self.c
        self.ok(b, 'org_cash_deposit', amount=12)
        grant = self.ok(a, 'org_cash_offer', to=c, amount=7, seconds=600)
        self.ok(a, 'organization_leave', organization=SECT)
        self.assertFalse(self.command(c, 'social_respond', proposal=grant, version=1,
                                      decision='accept')['accepted'])
        self.assertEqual('lapsed', self.view(c)['grants'][0]['status'])
        self.assertEqual(12, self.view(b)['restricted'])

    def test_successor_can_use_the_same_account(self):
        a, b, c = self.a, self.b, self.c
        self.ok(b, 'org_cash_deposit', amount=12)
        for place in ('valley', 'fields'):
            self.ok(b, 'travel', place=place)
            self.world.advance(300)
        self.ok(b, 'gather', source='dew.spring_bank', quantity=DUTY_GRAMS)
        self.world.advance(300)
        for place in ('valley', 'guild'):
            self.ok(b, 'travel', place=place)
            self.world.advance(300)
        herb = next(x for x in self.world.observe(b)['inventory'] if x['item'] == HERB)
        self.ok(b, 'organization_contribute', organization=SECT, lot=herb['id'], quantity=DUTY_GRAMS)
        handover = self.ok(a, 'life_offer_handover', to=b, seconds=1200)
        self.ok(b, 'life_accept_handover', handover=handover)
        self.assertIsNone(self.view(a)['account'])
        self.assertEqual(12, self.view(b)['account']['available'])
        gift = self.ok(b, 'org_cash_offer', to=c, amount=7, seconds=600)
        self.ok(c, 'social_respond', proposal=gift, version=1, decision='accept')
        self.assertEqual(5, self.view(b)['account']['total'])
        self.world.validate()

    def test_player_menu_pays_through_shared_runtime_and_restores(self):
        from prototype.shared_world.cultivation_runtime_v64_cash import MindRuntime, load, options

        a, b, c = self.a, self.b, self.c
        self.ok(b, 'org_cash_deposit', amount=12)
        scorer = load(MODEL)
        runtime = MindRuntime(self.world, scorer, player=a)
        context = runtime.context(a)
        runtime.minds[a].observe(context)
        rows, _ = options(context, runtime.minds[a])
        amount = next(row['action'] for row in rows if row['action'] == dict(
            verb='org_cash_offer', terms=dict(to=c, amount=5, seconds=1200)))
        receipt = runtime.submit_player(amount['verb'], **amount['terms'])
        self.assertTrue(receipt['accepted'])
        saved = runtime.checkpoint()
        restored = MindRuntime.restore(json.loads(json.dumps(saved)), scorer)
        self.assertEqual(saved, restored.checkpoint())
        self.world = restored.world
        self.ok(c, 'social_respond', proposal=receipt['reference'], version=1, decision='accept')
        self.assertEqual(7, self.view(a)['account']['available'])
