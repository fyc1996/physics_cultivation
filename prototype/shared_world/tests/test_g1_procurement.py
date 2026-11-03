import copy
import json
import unittest

from prototype.shared_world.g1_supply import World as SupplyWorld
from prototype.shared_world.g1_execution import MEDIUM
from prototype.shared_world.tools.validate_supply import choose as old_choose
try:
    from prototype.shared_world.g1_procurement import World
    from prototype.shared_world.procurement_policy import choose
except ImportError:
    World, choose = SupplyWorld, old_choose

DAY = 86400


class ProcurementTests(unittest.TestCase):
    def setUp(self):
        self.w = World.fixture(count=16, seed=17, plants=2)
        self.n = 0

    def command(self, actor, verb, **terms):
        self.n += 1
        return self.w.command('p.'+str(self.n), actor, verb, **terms)

    def offer(self, actor='actor.2', quantity=2, price=4):
        lot = next(l for l in self.w.state['lots'].values() if l['owner']==actor and l['item']==MEDIUM)
        return self.command(actor,'sell',lot=lot['id'],quantity=quantity,price=price)['reference']

    def view(self):
        v = self.w.observe('actor.4')
        # Personal input fixture: a ready person's originally owned doses are
        # not labelled fresh. Execution tests above/below use actual World.
        for lot in v['inventory']:
            if lot['item']==MEDIUM: lot['label_made_at']=v['at']-181*DAY
        return v

    def plan(self):
        return dict(status='unstarted',goal='prepare_G1_and_respond_to_actual_feedback')

    def test_atomic_multi_seller_consent_and_idempotent_command(self):
        a,b = self.offer(),self.offer('actor.3')
        before = self.w.state['actors']['actor.4']['money']
        result = self.w.command('basket','actor.4','accept_set',offers=[a,b])
        self.assertTrue(result['accepted'])
        self.assertEqual(self.w.state['actors']['actor.4']['money'],before-8)
        self.assertEqual(sum(e['kind']=='Traded' for e in self.w.state['events']),2)
        saved = self.w.dump()
        self.assertEqual(result,self.w.command('basket','actor.4','accept_set',offers=[a,b]))
        self.assertEqual(saved,self.w.dump())

    def test_later_invalid_offer_rolls_back_first_transfer_and_events(self):
        a,b = self.offer(),self.offer('actor.3')
        self.command('actor.5','accept',offer=b)
        before = copy.deepcopy(self.w.state)
        r = self.command('actor.4','accept_set',offers=[a,b])
        self.assertFalse(r['accepted'])
        after = copy.deepcopy(self.w.state)
        before.pop('receipts');after.pop('receipts')
        self.assertEqual(before,after)
        self.assertEqual(r['reason'],'offer_closed')

    def test_duplicate_offer_and_insufficient_total_money_are_rejected(self):
        a,b = self.offer(price=25),self.offer('actor.3',price=25)
        duplicate = self.command('actor.4','accept_set',offers=[a,a])
        self.assertEqual(duplicate['reason'],'basket_terms')
        poor = self.command('actor.4','accept_set',offers=[a,b])
        self.assertEqual(poor['reason'],'insufficient_money')
        self.assertEqual(self.w.state['offers'][a]['status'],'open')
        self.w.validate()

    def test_resale_preserves_batch_date_and_lineage(self):
        a,b = self.offer(),self.offer('actor.3')
        self.assertTrue(self.command('actor.4','accept_set',offers=[a,b])['accepted'])
        split = self.w.state['lots']['lot.split.'+a]
        before = {k:copy.deepcopy(split[k]) for k in ('created_at','label_made_at','expires','effective','lineage')}
        sale = self.command('actor.4','sell',lot=split['id'],quantity=2,price=4)['reference']
        self.command('actor.5','accept_set',offers=[sale])
        self.assertEqual(before,{k:split[k] for k in before})
        self.w.validate()

    def test_cautious_plan_waits_for_whole_set_then_buys(self):
        self.offer(quantity=2)
        p = self.plan()
        action,_,_ = choose(self.view(),{'preparation':80},p,DAY)
        self.assertIsNone(action)
        self.assertEqual(p['procurement']['missing'],4)
        self.offer('actor.3',quantity=2)
        action,_,_ = choose(self.view(),{'preparation':80},p,DAY)
        self.assertEqual(action[0],'accept_set')
        self.assertEqual(len(action[1]['offers']),2)

    def test_incremental_choice_remains_possible(self):
        self.offer(quantity=2)
        action,_,_ = choose(self.view(),{'preparation':20},self.plan(),DAY)
        self.assertEqual(action[0],'accept_set')
        self.assertEqual(len(action[1]['offers']),1)

    def test_budget_counts_success_once_and_survives_json(self):
        self.offer(quantity=2);self.offer('actor.3',quantity=2)
        p = self.plan();v=self.view()
        action,_,_=choose(v,{'preparation':80},p,DAY)
        self.assertEqual(action[0],'accept_set')
        p['last_receipt']=self.command('actor.4',*action[:1],**action[1])
        choose(v,{'preparation':80},p,DAY)
        self.assertEqual(p['procurement']['spent'],8)
        restored = json.loads(json.dumps(p))
        choose(v,{'preparation':80},restored,DAY)
        self.assertEqual(restored['procurement']['spent'],8)
        self.assertEqual(restored['procurement']['budget'],12)

    def test_failed_offer_replans_without_spending(self):
        self.offer(quantity=2);b=self.offer('actor.3',quantity=2)
        p=self.plan()
        action,_,_=choose(self.view(),{'preparation':80},p,DAY)
        self.assertEqual(action[0],'accept_set')
        self.command('actor.5','accept',offer=b)
        p['last_receipt']=self.command('actor.4','accept_set',**action[1])
        action,_,_=choose(self.view(),{'preparation':80},p,DAY)
        self.assertIsNone(action)
        self.assertEqual(p['procurement']['spent'],0)
        self.assertEqual(p['procurement']['blocked'],1)

    def test_deadline_sells_partial_stock_without_refund_or_guaranteed_buyer(self):
        p=self.plan();v=self.view()
        choose(v,{'preparation':20},p,DAY)
        v['at']+=91*DAY
        own=next(x for x in v['inventory'] if x['item']==MEDIUM)
        own['quantity']=2;own['label_made_at']=v['at']-DAY
        action,_,_=choose(v,{'preparation':20},p,DAY)
        self.assertEqual(action,('sell',dict(lot=own['id'],quantity=2,price=4)))
        self.assertEqual(p['procurement']['phase'],'liquidating')
        self.assertEqual(p['procurement']['spent'],0)

    def test_unknown_dates_not_treated_as_known_fresh_and_expired_not_ready(self):
        self.offer(quantity=4,price=8)
        v=self.view();v['offers'][0]['label_made_at']=None
        action,_,_=choose(v,{'preparation':80},self.plan(),DAY)
        self.assertIsNone(action)

    def test_hidden_truth_cannot_change_personal_choice(self):
        self.offer(quantity=4,price=8)
        x=World(json.loads(self.w.dump()))
        for lot in x.state['lots'].values():
            lot['effective']=False;lot['potency']=1
        a,b=self.w.observe('actor.4'),x.observe('actor.4')
        self.assertEqual(a,b)
        self.assertEqual(choose(a,{'preparation':80},self.plan(),DAY),choose(b,{'preparation':80},self.plan(),DAY))

    def test_stock_changed_feedback_chooses_known_alternative(self):
        a=self.offer(quantity=4,price=1)
        b=self.offer('actor.3',quantity=4,price=8)
        p=self.plan()
        action,_,_=choose(self.view(),{'preparation':80},p,DAY)
        self.assertEqual(action[1]['offers'],[a])
        # Seller transfers the underlying lot through a different real quote;
        # a remains publicly open, but its stock is gone.
        other=self.offer(quantity=4,price=1)
        self.command('actor.5','accept',offer=other)
        p['last_receipt']=self.command('actor.4','accept_set',**action[1])
        self.assertEqual(p['last_receipt']['reason'],'seller_stock_changed')
        action,_,_=choose(self.view(),{'preparation':80},p,DAY)
        self.assertEqual(action[1]['offers'],[b])
        self.assertEqual(p['procurement']['spent'],0)

    def test_procurement_restore_checks_own_schema_and_basket_before_publication(self):
        a,b=self.offer(),self.offer('actor.3')
        self.assertTrue(self.command('actor.4','accept_set',offers=[a,b])['accepted'])
        saved=self.w.dump()
        for field in ('price','schema'):
            state=json.loads(saved)
            if field=='price':
                next(e for e in state['events'] if e['kind']=='BasketAccepted')['price']=999
            else: state['procurement_execution']='wrong'
            with self.subTest(field=field),self.assertRaises(ValueError):
                self.w.restore(json.dumps(state))
            self.assertEqual(self.w.dump(),saved)


if __name__=='__main__': unittest.main()
