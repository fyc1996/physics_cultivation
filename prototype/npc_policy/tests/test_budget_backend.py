import unittest
import numpy as np
from prototype.shared_world.tests import test_foundation_practice as fixtures
from prototype.npc_policy.unified_backend_v3 import choose,Scorer
from prototype.npc_policy import unified_policy_v3 as policy

class BudgetBackendTests(unittest.TestCase):
    def test_new_features_reach_actual_scorer_and_invalid_scores_do_not_fall_back(self):
        w=fixtures.FoundationPracticeTests().ready();v=w.observe('actor.2')
        class Invalid:
            def score(self,x):
                if x.shape[1]!=144:raise AssertionError('wrong feature width')
                return np.full(len(x),np.nan)
        with self.assertRaises(ValueError):choose(v,dict(preparation=75),policy.initial_plan(),Invalid())
    def test_rule_source_is_explicit_and_chosen_proposal_bound(self):
        w=fixtures.FoundationPracticeTests().ready();v=w.observe('actor.2');p=policy.initial_plan();pref=dict(preparation=75)
        c,r=choose(v,pref,p)
        self.assertEqual(r['source'],'RULE_UNIFIED_RUBRIC_V3')
        self.assertEqual(c,policy.select(v,pref,p,policy.options(v,pref,p),r['selected_id']))

if __name__=='__main__':unittest.main()
