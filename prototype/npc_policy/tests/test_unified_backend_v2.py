import json,tempfile,unittest
from pathlib import Path
import numpy as np
from prototype.npc_policy import unified_policy_v2 as policy
from prototype.shared_world.tests import test_foundation_practice as fixtures
try:
    from prototype.npc_policy.unified_backend_v2 import Scorer,choose
except ImportError:Scorer=choose=None


class CorrectionBackendTests(unittest.TestCase):
    def setUp(self):self.assertIsNotNone(Scorer,'unified backend missing')

    def test_wrong_feature_protocol_rejected_before_loading_weights(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'wrong.json';p.write_text(json.dumps(dict(schema='g1-information-checkpoint/0.1')),encoding='utf-8')
            with self.assertRaises(ValueError):Scorer(p)

    def test_rule_decision_not_reported_as_model_and_bound_to_actual_proposal(self):
        w=fixtures.FoundationPracticeTests().ready();v=w.observe('actor.2');pref=dict(preparation=75);plans=policy.initial_plan()
        c,r=choose(v,pref,plans,None)
        self.assertEqual(r['source'],'RULE_UNIFIED_RUBRIC_V2');self.assertEqual(c['id'],r['selected_id'])
        self.assertEqual(c,policy.select(v,pref,plans,policy.options(v,pref,plans),c['id']))

    def test_nonfinite_model_output_stops_without_rule_fallback(self):
        w=fixtures.FoundationPracticeTests().ready()
        class Broken:
            def score(self,x):return np.full(len(x),np.nan)
        with self.assertRaises(ValueError):choose(w.observe('actor.2'),dict(preparation=75),policy.initial_plan(),Broken())

if __name__=='__main__':unittest.main()
