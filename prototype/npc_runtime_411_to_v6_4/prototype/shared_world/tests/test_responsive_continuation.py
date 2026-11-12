import copy,json,unittest
try:
    from prototype.shared_world.responsive_continuation import World
except ImportError:World=None
from prototype.shared_world.g1_execution import TARGET,GUARD
H=3600

class ResponsiveTests(unittest.TestCase):
    def world(self,delay=0,owner='actor.1'):
        self.assertIsNotNone(World,'responsive World missing')
        w=World.fixture(count=4,seed=7,rooms=4,owner=owner,notice_delay=delay)
        for a in ('actor.1','actor.2'):
            p=w.state['actors'][a];p.update(stage=TARGET,control=0,chapter_learned=False,source_control=80,
                progress=0,mana_capacity=w.rules.stages[TARGET]['mana_capacity'],life_limit_s=w.rules.life['realm.foundation'])
        w.validate();return w

    def post(self,w):
        r=w.command('post','actor.1','post_reading',copy='copy.foundation.1',price=2,expires=w.state['now']+86400)
        self.assertTrue(r['accepted'],r);return r['reference']

    def test_delayed_actual_delivery_and_private_projection(self):
        w=self.world(delay=30);self.post(w)
        self.assertEqual(w.observe('actor.2')['responsive']['messages'],[])
        self.assertEqual(w.next_delivery(),w.state['now']+30)
        w.advance(29);self.assertFalse(w.observe('actor.2')['responsive']['messages'])
        w.advance(1);m=w.observe('actor.2')['responsive']['messages'];self.assertEqual(len(m),1)
        self.assertEqual(m[0]['kind'],'reading_offer');self.assertNotIn('source_sequence',m[0])

    def test_self_study_real_time_no_fee_and_cancel(self):
        w=self.world();self.post(w);before=w.state['actors']['actor.1']['money']
        r=w.command('self','actor.1','self_study',copy='copy.foundation.1',seconds=8*H);self.assertTrue(r['accepted'],r)
        w.advance(H);self.assertTrue(w.command('cancel','actor.1','cancel')['accepted'])
        self.assertEqual(w.state['continuation']['theory']['actor.1'],H)
        self.assertEqual(w.state['actors']['actor.1']['money'],before)
        self.assertFalse(w.state['actors']['actor.1']['chapter_learned'])

    def test_self_study_withdraws_quote_and_blocks_other_reader(self):
        w=self.world();offer=self.post(w)
        self.assertTrue(w.command('self','actor.1','self_study',copy='copy.foundation.1',seconds=H)['accepted'])
        self.assertFalse(w.command('borrow','actor.2','accept_reading',offer=offer,seconds=H)['accepted'])
        self.assertEqual(w.state['continuation']['offers'][offer]['status'],'withdrawn')

    def test_borrowed_book_prevents_owner_self_study(self):
        w=self.world();offer=self.post(w);w.command('borrow','actor.2','accept_reading',offer=offer,seconds=H)
        self.assertFalse(w.command('self','actor.1','self_study',copy='copy.foundation.1',seconds=H)['accepted'])

    def test_release_notice_hides_private_learning_and_fee(self):
        w=self.world();offer=self.post(w);w.command('borrow','actor.2','accept_reading',offer=offer,seconds=H);w.advance(H)
        notices=w.observe('actor.3')['responsive']['messages'];release=next(n for n in notices if n['kind']=='copy_available')
        self.assertNotIn('actor.2',json.dumps(release));self.assertNotIn('money',release);self.assertNotIn('seconds',release)

    def test_mid_self_study_and_pending_notice_restore_exact(self):
        w=self.world(delay=30);self.post(w);w.command('self','actor.1','self_study',copy='copy.foundation.1',seconds=H);w.advance(12)
        other=World(json.loads(w.dump()),w.native);w.advance(H);other.advance(H);self.assertEqual(w.dump(),other.dump())

    def test_self_study_day_cap_and_zero_time_idempotence(self):
        w=self.world();r=w.command('self','actor.1','self_study',copy='copy.foundation.1',seconds=8*H)
        self.assertEqual(r,w.command('self','actor.1','self_study',copy='copy.foundation.1',seconds=8*H));w.advance(8*H)
        self.assertFalse(w.command('again','actor.1','self_study',copy='copy.foundation.1',seconds=1)['accepted'])

    def test_forged_early_delivery_and_self_source_rejected(self):
        w=self.world(delay=30);self.post(w);s=copy.deepcopy(w.state)
        s['responsive']['inboxes']['actor.2'][0]['received_at']=s['now']
        with self.assertRaises(ValueError):World(s,w.native)
        w.command('self','actor.1','self_study',copy='copy.foundation.1',seconds=H);s=copy.deepcopy(w.state)
        s['responsive']['self_studies']['self']['actor']='actor.2'
        with self.assertRaises(ValueError):World(s,w.native)

    def test_sale_income_is_real_and_only_trade_parties_receive_payment_notice(self):
        w=self.world();lot=next(l for l in w.state['lots'].values() if l['owner']=='actor.1' and l['item']==GUARD)
        r=w.command('sale','actor.1','sell',lot=lot['id'],quantity=1,price=2);self.assertTrue(r['accepted'])
        self.assertEqual(w.state['actors']['actor.1']['money'],40)
        self.assertTrue(w.command('buy','actor.3','accept',offer=r['reference'])['accepted'])
        self.assertEqual(w.state['actors']['actor.1']['money'],42)
        stranger=w.observe('actor.2')['responsive']['messages'];self.assertFalse(any(n['kind']=='payment_feedback' for n in stranger))
        self.assertTrue(any(n['kind']=='payment_feedback' for n in w.observe('actor.1')['responsive']['messages']))

    def test_unadvertised_private_self_study_is_not_broadcast(self):
        w=self.world();w.command('self','actor.1','self_study',copy='copy.foundation.1',seconds=H);w.advance(H)
        self.assertFalse(w.observe('actor.3')['responsive']['messages'])

    def test_later_publication_does_not_reveal_earlier_private_study(self):
        w=self.world();w.command('self','actor.1','self_study',copy='copy.foundation.1',seconds=H);w.advance(H);self.post(w)
        self.assertEqual([n['kind'] for n in w.observe('actor.3')['responsive']['messages']],['reading_offer'])

    def test_public_offer_cannot_be_forged_into_private_self_source(self):
        w=self.world();o=self.post(w);s=copy.deepcopy(w.state)
        s['continuation']['offers'][o]['access_mode']='self'
        with self.assertRaises(ValueError):World(s,w.native)

    def test_self_withdrawal_list_requires_actual_matching_events(self):
        w=self.world();w.command('self','actor.1','self_study',copy='copy.foundation.1',seconds=H);w.advance(H)
        o=self.post(w);s=copy.deepcopy(w.state);r=s['responsive']['self_studies']['self'];r['withdrawn'].append(o)
        s['continuation']['offers'][o].update(status='withdrawn',withdraw_at=r['at'],withdraw_command='self')
        with self.assertRaises(ValueError):World(s,w.native)

    def test_same_second_self_source_cannot_steal_previous_withdrawal(self):
        w=self.world();o=self.post(w)
        w.command('first','actor.1','self_study',copy='copy.foundation.1',seconds=H);w.command('cancel','actor.1','cancel')
        w.command('second','actor.1','self_study',copy='copy.foundation.1',seconds=H)
        s=copy.deepcopy(w.state);s['responsive']['self_studies']['first']['withdrawn']=[]
        s['responsive']['self_studies']['second']['withdrawn']=[o];s['continuation']['offers'][o]['withdraw_command']='second'
        with self.assertRaises(ValueError):World(s,w.native)

    def test_standalone_withdrawal_cannot_be_reassigned_to_later_self(self):
        w=self.world();o=self.post(w);w.command('withdraw','actor.1','withdraw_reading',offer=o)
        w.command('self','actor.1','self_study',copy='copy.foundation.1',seconds=H)
        s=copy.deepcopy(w.state);s['responsive']['self_studies']['self']['withdrawn']=[o]
        s['continuation']['offers'][o]['withdraw_command']='self'
        with self.assertRaises(ValueError):World(s,w.native)

if __name__=='__main__':unittest.main()
