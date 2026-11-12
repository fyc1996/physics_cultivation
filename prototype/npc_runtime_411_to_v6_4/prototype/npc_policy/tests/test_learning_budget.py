import copy,unittest
from prototype.shared_world.tests import test_foundation_practice as fixtures
from prototype.npc_policy import unified_policy_v2 as old
try:
    from prototype.npc_policy import learning_budget_policy as budget
except ImportError:budget=None

class LearningBudgetTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(budget,'budget policy missing')
        h=fixtures.FoundationPracticeTests();w=h.world();license=h.grant(w)
        self.w=w;self.v=w.observe('actor.2');self.v['practice']['available_seconds']=7*3600
        self.plan=old.initial_plan();self.pref=dict(preparation=75,standing_access=True)

    def study(self,v=None):
        v=v or self.v
        return next(q for q in old.options(v,self.pref,self.plan) if q['action'] and q['action'][0]=='use_access')

    def test_paid_short_segment_exhausts_exact_completion_budget_but_remains_legal(self):
        q=self.study();f=budget.facts(self.v,q)
        self.assertEqual(f['completion_cost'],40);self.assertEqual(f['after_choice_cost'],42)
        self.assertTrue(f['short_fee_trap']);self.assertTrue(f['can_wait_for_full_segment'])
        c=old.options(self.v,self.pref,self.plan);p,ok=budget.targets(self.v,self.pref,self.plan,c)
        i=next(i for i,a in enumerate(c) if a['id']==q['id'])
        self.assertFalse(ok[i]);self.assertNotEqual(c[int(p.argmax())]['id'],q['id'])
        receipt=self.w.command('legal-short','actor.2',q['action'][0],**q['action'][1])
        self.assertTrue(receipt['accepted']);self.w.advance(q['action'][1]['seconds'])
        self.assertEqual(self.w.state['actors']['actor.2']['money'],38)

    def test_full_free_final_and_expiring_segments_do_not_receive_trap_penalty(self):
        for mode in ('full','free','final','expiring'):
            v=copy.deepcopy(self.v)
            if mode=='full':v['practice']['available_seconds']=8*3600
            if mode=='free':v['practice']['access'][0]['price']=0
            if mode=='final':v['continuation']['theory_seconds']=159*3600
            if mode=='expiring':v['practice']['access'][0]['expires']=v['at']+8*3600
            q=self.study(v);f=budget.facts(v,q)
            self.assertFalse(f['short_fee_trap'] and f['can_wait_for_full_segment'],mode)

    def test_one_off_quote_does_not_claim_unknown_future_price(self):
        q=copy.deepcopy(self.study());q['action']=['accept_reading',dict(offer='one',seconds=7*3600)]
        v=copy.deepcopy(self.v);v['continuation']['offers'].append(dict(id='one',price=2,expires=v['at']+30*86400))
        f=budget.facts(v,q)
        self.assertTrue(f['fee_known']);self.assertFalse(f['estimate_known']);self.assertIsNone(f['completion_cost'])

    def test_budget_estimate_uses_only_personal_observation_and_preserves_candidates(self):
        c=old.options(self.v,self.pref,self.plan);before=copy.deepcopy((self.v,c,self.plan))
        budget.targets(self.v,self.pref,self.plan,c)
        self.assertEqual((self.v,c,self.plan),before)

if __name__=='__main__':unittest.main()
