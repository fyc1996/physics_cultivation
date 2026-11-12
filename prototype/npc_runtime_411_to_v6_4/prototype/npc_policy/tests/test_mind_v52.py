import copy
import unittest

import numpy as np

from prototype.shared_world.open_sandbox import sandbox
from prototype.npc_policy.mind_v5 import message


class Mind52Tests(unittest.TestCase):
    def runtime(self,seed=82000,profile='scarce'):
        from prototype.shared_world.mind_runtime_v52 import MindRuntime
        return MindRuntime(sandbox(seed,profile),None)

    def test_incoming_request_can_serve_money_and_relationship_goals(self):
        from prototype.npc_policy.policy_v52 import DecisionSpace
        r=self.runtime();seller=next(a for a in r.minds if r.context(a)['observation']['routes']['medium_lots'])
        buyer=next(a for a in r.minds if a!=seller)
        receipt=r.world.command('request',buyer,'buy_request',to=seller,item='res.medium_g1',quantity=1,price=12,ttl=86400)
        c=r.context(seller);m=r.minds[seller];m.observe(c);space=DecisionSpace(c,m)
        self.assertIn('respond',space.routes('resources.money'))
        self.assertIn('respond',space.routes('relationships.exchange'))
        self.assertEqual('open',m.state['threads'][receipt['reference']]['status'])

    def test_expired_attempt_updates_personal_feedback_not_completion(self):
        r=self.runtime();actor='actor.0'
        r.world.command('request',actor,'buy_request',to='actor.1',item='res.medium_g1',quantity=1,price=4,ttl=60)
        m=r.minds[actor];m.observe(r.context(actor));r.world.advance(61);m.observe(r.context(actor))
        thread=next(iter(m.state['threads'].values()))
        self.assertEqual('expired',thread['status'])
        self.assertEqual(1,m.peer_stats('actor.1')['expired'])
        self.assertEqual(0,m.peer_stats('actor.1')['settled'])

    def test_claimed_availability_stays_claimed_and_hidden_work_is_not_read(self):
        r=self.runtime();m=r.minds['actor.0'];before=r.context('actor.0')
        due=r.world.state['now']+86400
        r.world.command('statement','actor.1','say',to='actor.0',text=message('inform','stock',value=4,busy_until=due))
        m.observe(r.context('actor.0'))
        self.assertEqual(due,m.availability('actor.1',r.world.state['now'])['until'])
        self.assertFalse(m.availability('actor.1',r.world.state['now'])['verified'])
        hidden=next(row for row in r.world.state['lots'].values() if row['owner']!='actor.0')
        c=r.context('actor.0');hidden['quantity']+=99
        self.assertEqual(c,r.context('actor.0'))

    def test_fast_reference_features_and_decisions_are_equal(self):
        from prototype.npc_policy.policy_v52 import choose
        r=self.runtime();c=r.context('actor.0');m=r.minds['actor.0'];m.observe(c)
        left,lt=choose(c,m,r.scorer,optimized=False)
        right,rt=choose(c,m,r.scorer,optimized=True)
        self.assertEqual(left,right)
        self.assertEqual(lt,rt)

    def test_money_goal_retains_its_cash_predicate(self):
        r=self.runtime();m=r.minds['actor.0'];c=r.context('actor.0')
        selected=dict(goal='resources',objective='resources.money',route='wait',action=dict(verb='wait',terms=dict(seconds=60)))
        m.record(c,selected,None);first=copy.deepcopy(m.state['goals'][0])
        m.observe(c)
        self.assertEqual('active',m.state['goals'][0]['status'])
        later=copy.deepcopy(c);later['observation']['self']['money']+=12;m.observe(later)
        self.assertEqual('completed',m.state['goals'][0]['status'])
        self.assertEqual(first['id'],m.state['goals'][0]['id'])

    def test_outcome_targets_only_use_observed_future(self):
        from prototype.npc_policy.outcomes_v52 import targets
        r=self.runtime();before=r.context('actor.0')
        row=dict(actor='actor.0',context=before,action=dict(verb='buy_request',terms=dict(to='actor.1',quantity=4,price=4,ttl=86400)),
                 objective='resources.materials',receipt=dict(accepted=True,reference='open-buy.1'))
        values,mask=targets(row,None)
        self.assertFalse(mask.any())
        after=copy.deepcopy(before);after['observation']['at']+=86401
        after['observation']['social']['buy_requests']=[dict(id='open-buy.1',buyer='actor.0',to='actor.1',status='expired')]
        values,mask=targets(row,after)
        self.assertEqual(0,values[6])
        self.assertEqual(1,values[7])

    def test_counter_followup_settlement_credits_the_original_request_once(self):
        from prototype.npc_policy.outcomes_v52 import targets
        r=self.runtime();buyer=next(a for a in r.minds if not r.context(a)['observation']['routes']['medium_lots'])
        seller=next(a for a in r.minds if r.context(a)['observation']['routes']['medium_lots'])
        lot=next(iter(r.context(seller)['observation']['routes']['medium_lots']));before=r.context(buyer)
        receipt=r.world.command('ask',buyer,'buy_request',to=seller,item='res.medium_g1',quantity=1,price=4,ttl=86400)
        counter=r.world.command('counter',seller,'buy_respond',request=receipt['reference'],decision='counter',lot=lot,price=8)
        self.assertTrue(r.world.command('accept',buyer,'respond',proposal=counter['reference'],decision='accept')['accepted'])
        after=r.context(buyer);row=dict(actor=buyer,context=before,action=dict(verb='buy_request',terms=dict(to=seller)),
            objective='resources.materials',receipt=receipt)
        y,mask=targets(row,after)
        self.assertTrue(mask[6]);self.assertGreater(y[6],0)
        m=r.minds[buyer];m.observe(after);m.observe(after)
        self.assertEqual('accepted',m.state['threads'][receipt['reference']]['status'])
        self.assertEqual(1,m.peer_stats(seller)['settled'])


if __name__=='__main__':unittest.main()
