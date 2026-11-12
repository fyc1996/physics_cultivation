import copy
import json
import unittest

try:
    from prototype.shared_world.continuation import World
except ImportError:
    World=None
from prototype.shared_world.g1_information import World as OldWorld
from prototype.shared_world.g1_execution import TARGET

H=3600

class ContinuationTests(unittest.TestCase):
    def world(self):
        self.assertIsNotNone(World,'continuation World missing')
        w=World.fixture(count=4,seed=7,rooms=4)
        # Explicit T0 foundation fixture, no free operational chapter/control.
        for actor in ('actor.1','actor.2'):
            p=w.state['actors'][actor];p.update(stage=TARGET,control=0,chapter_learned=False,
                source_control=80,mana_capacity=w.rules.stages[TARGET]['mana_capacity'],
                life_limit_s=w.rules.life['realm.foundation'],progress=0)
        w.validate();return w

    def post(self,w,price=8):
        r=w.command('post','actor.0','post_reading',copy='copy.foundation.1',price=price,expires=w.state['now']+40*86400)
        self.assertTrue(r['accepted'],r);return r['reference']

    def accept(self,w,offer):
        r=w.command('read','actor.1','accept_reading',offer=offer,seconds=8*H)
        self.assertTrue(r['accepted'],r);return r

    def test_real_time_payment_and_no_free_operational_ability(self):
        w=self.world();o=self.post(w);self.accept(w,o);w.advance(8*H)
        self.assertEqual(w.state['continuation']['theory']['actor.1'],8*H)
        self.assertEqual([w.state['actors'][a]['money'] for a in ('actor.0','actor.1')],[48,32])
        self.assertFalse(w.state['actors']['actor.1']['chapter_learned'])
        self.assertEqual(w.state['actors']['actor.1']['control'],0)

    def test_copy_competition_and_body_busy_are_atomic(self):
        w=self.world();o=self.post(w);self.accept(w,o);before=w.dump()
        r=w.command('other','actor.2','accept_reading',offer=o,seconds=H)
        self.assertFalse(r['accepted']);self.assertEqual(w.state['continuation']['theory']['actor.2'],0)
        self.assertFalse(w.command('busy','actor.1','breathe',seconds=H)['accepted'])
        self.assertEqual(w.state['continuation']['copies']['copy.foundation.1']['holder'],'actor.1')

    def test_cancel_retains_partial_credit_and_charges_ceil(self):
        w=self.world();o=self.post(w);self.accept(w,o);w.advance(1)
        self.assertTrue(w.command('cancel','actor.1','cancel')['accepted'])
        self.assertEqual(w.state['continuation']['theory']['actor.1'],1)
        self.assertEqual(w.state['actors']['actor.1']['money'],39)
        self.assertEqual(w.state['continuation']['copies']['copy.foundation.1']['holder'],'actor.0')

    def test_unaccepted_and_expired_offer_do_not_teach(self):
        w=self.world();o=self.post(w);w.advance(41*86400)
        self.assertFalse(w.command('late','actor.1','accept_reading',offer=o,seconds=H)['accepted'])
        self.assertEqual(w.state['continuation']['theory']['actor.1'],0)

    def test_personal_information_does_not_reveal_other_progress(self):
        w=self.world();o=self.post(w);self.accept(w,o);w.advance(H)
        view=w.observe('actor.2')['continuation']
        self.assertNotIn('theory',view);self.assertEqual(view['theory_seconds'],0)
        self.assertNotIn('actor.1',json.dumps(view))

    def test_daily_cap_and_partial_restore(self):
        w=self.world();o=self.post(w);self.accept(w,o);w.advance(3*H)
        saved=w.dump();other=World(json.loads(saved),w.native)
        w.advance(5*H);other.advance(5*H);self.assertEqual(w.dump(),other.dump())
        o2=w.command('post2','actor.0','post_reading',copy='copy.foundation.1',price=2,expires=w.state['now']+86400)['reference']
        self.assertFalse(w.command('excess','actor.1','accept_reading',offer=o2,seconds=1)['accepted'])

    def test_receipt_idempotence_and_forged_credit_rejected(self):
        w=self.world();o=self.post(w);r=self.accept(w,o)
        self.assertEqual(r,w.command('read','actor.1','accept_reading',offer=o,seconds=8*H))
        w.advance(H);w.command('cancel','actor.1','cancel');s=copy.deepcopy(w.state)
        s['continuation']['theory']['actor.1']+=1
        with self.assertRaises(ValueError):World(s,w.native)

    def test_unqualified_realm_insufficient_funds_and_withdrawal(self):
        w=self.world();o=self.post(w,price=41)
        self.assertFalse(w.command('poor','actor.1','accept_reading',offer=o,seconds=H)['accepted'])
        self.assertFalse(w.command('qi','actor.3','accept_reading',offer=o,seconds=H)['accepted'])
        self.assertTrue(w.command('withdraw','actor.0','withdraw_reading',offer=o)['accepted'])
        self.assertEqual(w.state['continuation']['offers'][o]['status'],'withdrawn')

    def test_borrower_death_finishes_and_returns_copy(self):
        w=self.world();o=self.post(w);self.accept(w,o)
        p=w.state['actors']['actor.1'];p['birth_at']=w.state['now']-p['life_limit_s']+H
        w.advance(H)
        self.assertFalse(p['alive']);self.assertFalse(w.state['continuation']['jobs'])
        self.assertEqual(w.state['continuation']['theory']['actor.1'],H)

    def test_balanced_money_forgery_and_copy_owner_forgery_rejected(self):
        w=self.world();o=self.post(w);self.accept(w,o);w.advance(H);w.command('cancel','actor.1','cancel')
        s=copy.deepcopy(w.state);s['actors']['actor.1']['money']+=1;s['actors']['actor.0']['money']-=1
        with self.assertRaises(ValueError):World(s,w.native)
        s=copy.deepcopy(w.state);s['continuation']['copies']['copy.foundation.1']['owner']='actor.2'
        with self.assertRaises(ValueError):World(s,w.native)

    def test_wrong_reading_event_counterparty_rejected(self):
        w=self.world();self.accept(w,self.post(w));s=copy.deepcopy(w.state)
        next(e for e in s['events'] if e['kind']=='ReadingStarted')['other']='actor.2'
        with self.assertRaises(ValueError):World(s,w.native)

    def test_dead_active_reader_rejected(self):
        w=self.world();self.accept(w,self.post(w));s=copy.deepcopy(w.state)
        s['actors']['actor.1']['alive']=False
        with self.assertRaises(ValueError):World(s,w.native)

    def test_invalid_withdraw_reference_is_atomic_rejection(self):
        w=self.world();self.post(w)
        self.assertFalse(w.command('malformed','actor.0','withdraw_reading',offer=[])['accepted'])

    def test_revised_personal_budget_can_interrupt_reading(self):
        from prototype.npc_policy.continuation_policy import choose
        w=self.world();o=self.post(w,price=2);self.accept(w,o);w.advance(H)
        action,_,_=choose(w.observe('actor.1'),{'preparation':0},{'goal':'understand_foundation_theory'})
        self.assertEqual(action,('cancel',{}))
        self.assertTrue(w.command('changed_goal','actor.1',action[0],**action[1])['accepted'])
        self.assertEqual(w.state['continuation']['theory']['actor.1'],H)

    def test_many_public_reading_offers_keep_same_order_after_restore(self):
        w=self.world()
        for i in range(12):
            offer=w.command(f'post.{i}','actor.0','post_reading',copy='copy.foundation.1',price=2,expires=w.state['now']+86400)['reference']
            w.command(f'read.{i}','actor.1','accept_reading',offer=offer,seconds=H)
            w.command(f'cancel.{i}','actor.1','cancel')
        expected=w.observe('actor.2');restored=World(json.loads(w.dump()),w.native)
        self.assertEqual(expected['continuation'],restored.observe('actor.2')['continuation'])

if __name__=='__main__':unittest.main()
