import copy,unittest
from prototype.shared_world.tests import test_foundation_practice as fixtures
from prototype.npc_policy import unified_policy_v2 as prior
try:
    from prototype.npc_policy import unified_policy_v3 as policy
except ImportError:policy=None

class UnifiedBudgetPolicyTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(policy,'budget feature protocol missing')
        self.h=fixtures.FoundationPracticeTests();self.w=self.h.world();self.h.grant(self.w)

    def test_budget_features_use_masks_and_do_not_change_bound_candidates(self):
        v=self.w.observe('actor.2');v['practice']['available_seconds']=7*3600;p=prior.initial_plan();pref=dict(preparation=75)
        c=policy.options(v,pref,p);self.assertEqual(c,prior.options(v,pref,p));x=policy.encode(v,pref,p,c)
        i=next(i for i,q in enumerate(c) if q['action'] and q['action'][0]=='use_access')
        self.assertEqual(x.shape,(len(c),144));self.assertEqual(x[i,policy.FEATURES.index('budget_trap')],1)
        self.assertEqual(x[i,policy.FEATURES.index('completion_cost')],1)

    def test_known_authorization_preference_is_relational_and_unknown_is_masked(self):
        v=self.w.observe('actor.1');p=prior.initial_plan()
        for value in (True,False,None):
            pref=dict(preparation=75,standing_access=value);c=policy.options(v,pref,p);x=policy.encode(v,pref,p,c)
            for i,q in enumerate(c):
                if q['action'] and q['action'][0] in ('grant_access','post_reading'):
                    self.assertEqual(x[i,policy.FEATURES.index('permission_preference_known')],value is not None)
                    self.assertEqual(x[i,policy.FEATURES.index('permission_preference_match')],value is not None and (q['action'][0]=='grant_access')==value)

    def test_owned_copy_zero_cost_is_known_and_missing_quote_is_unknown(self):
        v=self.w.observe('actor.1');p=prior.initial_plan();pref=dict(preparation=75)
        q=dict(action=('self_study',dict(copy='copy.foundation.1',seconds=3600)))
        f=policy.budget.facts(v,q);self.assertTrue(f['estimate_known']);self.assertEqual(f['completion_cost'],0)
        f=policy.budget.facts(v,dict(action=('use_access',dict(access='missing',seconds=3600))))
        self.assertFalse(f['fee_known']);self.assertIsNone(f['completion_cost'])

    def test_all_input_objects_remain_unchanged(self):
        v=self.w.observe('actor.2');p=prior.initial_plan();pref=dict(preparation=75);c=policy.options(v,pref,p)
        before=copy.deepcopy((v,p,pref,c));policy.encode(v,pref,p,c);policy.targets(v,pref,p,c)
        self.assertEqual(before,(v,p,pref,c))

if __name__=='__main__':unittest.main()
