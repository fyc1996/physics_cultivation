import unittest
from prototype.shared_world.tests import test_responsive_continuation as fixtures
from prototype.npc_policy.responsive_policy import choose,deliver_wakes
from prototype.npc_policy import responsive_policy as policy
from prototype.shared_world.g1_execution import GUARD,FOCUS

class ResponsivePolicyTests(unittest.TestCase):
    def setUp(self):self.helper=fixtures.ResponsiveTests()
    def test_owned_source_selected_without_payment(self):
        w=self.helper.world();action,_,_=choose(w.observe('actor.1'),{'preparation':50},{})
        self.assertEqual(action[0],'self_study')

    def test_delivery_is_consumed_once_and_delay_does_not_wake(self):
        w=self.helper.world(delay=10);self.helper.post(w)
        plans={a:{} for a in w.state['actors']};reviews=dict.fromkeys(plans,w.state['now']+86400)
        self.assertFalse(deliver_wakes(w,plans,reviews,True));w.advance(10)
        self.assertEqual(len(deliver_wakes(w,plans,reviews,True)),4)
        self.assertFalse(deliver_wakes(w,plans,reviews,True))

    def test_funding_only_posts_real_asset_without_crediting_income(self):
        w=self.helper.world(owner='actor.2')
        # A K-only counterfactual, not a World funding operation.
        view=w.observe('actor.1');view['self']['money']=0;action,_,_=choose(view,{'preparation':100},{})
        self.assertEqual(action[0],'sell');self.assertEqual(view['self']['money'],0)

    def test_actual_rejected_auxiliary_quote_is_temporarily_avoided(self):
        w=self.helper.world();view=w.observe('actor.3')
        view['inventory']=[l for l in view['inventory'] if l['item'] not in (GUARD,FOCUS)]
        view['offers']=[dict(id='offer.test',maker='actor.0',lot='guard.0',item=GUARD,quantity=1,price=2,status='open')]
        action,_,plan=choose(view,{'preparation':100},{})
        self.assertEqual(action,('accept',{'offer':'offer.test'}))
        plan['last_receipt']=dict(command_id='actual-failed',accepted=False,reason='seller_stock_changed')
        next_action,_,_=choose(view,{'preparation':100},plan)
        self.assertNotEqual(action,next_action)

    def test_owner_waits_for_loaned_copy_without_budgeting_borrow_fees(self):
        w=self.helper.world();o=self.helper.post(w);w.command('borrow','actor.2','accept_reading',offer=o,seconds=3600)
        action,_,_=choose(w.observe('actor.1'),{'preparation':100},{})
        self.assertIsNone(action)

    def test_dead_owner_is_inactive_instead_of_requesting_study(self):
        w=self.helper.world();view=w.observe('actor.1');view['self']['alive']=False
        action,_,plan=choose(view,{'preparation':100},{})
        self.assertIsNone(action);self.assertEqual(plan['status'],'inactive')

    def test_unsubscribed_actual_delivery_is_retained_without_waking(self):
        w=self.helper.world(delay=10);self.helper.post(w)
        plans={a:dict(watch_kinds=[]) for a in w.state['actors']};reviews=dict.fromkeys(plans,w.state['now']+86400)
        w.advance(10);before=dict(reviews)
        self.assertFalse(deliver_wakes(w,plans,reviews,True));self.assertEqual(before,reviews)
        self.assertTrue(w.observe('actor.2')['responsive']['messages'])

    def test_accepted_body_work_suspends_nonurgent_book_wakes(self):
        w=self.helper.world();view=w.observe('actor.1')
        self.assertEqual(policy.watch_kinds(view,('self_study',{'copy':'copy.foundation.1','seconds':3600}),{'accepted':True}),[])

    def test_equal_price_short_nonfinal_session_can_be_declined(self):
        w=self.helper.world(owner='actor.2')
        w.command('offer','actor.2','post_reading',copy='copy.foundation.1',price=2,expires=w.state['now']+2*86400)
        w.advance(23*3600);view=w.observe('actor.1');view['self']['money']=100
        action,review,plan=choose(view,{'preparation':100},{})
        self.assertIsNone(action);self.assertGreater(review,view['at']);self.assertEqual(plan['status'],'wait_for_full_price_session')

if __name__=='__main__':unittest.main()
