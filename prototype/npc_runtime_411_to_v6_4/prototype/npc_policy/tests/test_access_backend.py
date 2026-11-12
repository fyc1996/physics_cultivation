import json,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
import numpy as np
from prototype.shared_world.tests import test_foundation_practice as fixtures
try:
    from prototype.npc_policy import unified_backend_v4 as backend
except ImportError:backend=None

class AccessBackendTests(unittest.TestCase):
    def setUp(self):self.assertIsNotNone(backend,'actual v4 inference backend missing')
    def test_actual_new_features_and_explicit_neural_source(self):
        w=fixtures.FoundationPracticeTests().world();fixtures.FoundationPracticeTests().grant(w);v=w.observe('actor.2')
        class Scorer:
            def score(self,x):
                if x.shape[1]!=148:raise AssertionError('wrong protocol')
                return np.arange(len(x),dtype=np.float32)
        q,r=backend.choose(v,dict(preparation=75),backend.policy.initial_plan(),Scorer());self.assertEqual(r['source'],'UNIFIED_NEURAL_POLICY_V4');self.assertEqual(q['id'],r['selected_id'])
        class Invalid:
            def score(self,x):return np.full(len(x),np.nan)
        with self.assertRaises(ValueError):backend.choose(v,dict(preparation=75),backend.policy.initial_plan(),Invalid())
    def test_rule_mode_is_explicit(self):
        w=fixtures.FoundationPracticeTests().world();v=w.observe('actor.2');_,r=backend.choose(v,dict(preparation=75),backend.policy.initial_plan());self.assertEqual(r['source'],'RULE_UNIFIED_RUBRIC_V4')
    def test_legacy_checkpoint_cannot_be_renamed_to_new_protocol(self):
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as d:
            p=Path(d)/'old.json';p.write_text(json.dumps(dict(schema='unified-checkpoint/0.3')),encoding='utf-8')
            with self.assertRaises(ValueError):backend.Scorer(p)
    def test_optimizer_provenance_is_enforced_during_load(self):
        import torch
        from prototype.npc_policy.model import CandidateScorer
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as d:
            root=Path(d);pt=root/'unit.pt';p=root/'unit.manifest.json';feature=backend.policy.FEATURE_SHA
            torch.save(dict(width=148,hidden=[64,32],state_dict=CandidateScorer(148,[64,32]).state_dict(),feature_schema=backend.policy.SCHEMA,feature_sha256=feature,dataset_manifest_sha256='f'*64),pt)
            files=['prototype/npc_policy/unified_train_v4.py','prototype/npc_policy/configs/unified_access_gpu_v1.json','prototype/npc_policy/train.py','prototype/policy_learning/round2/gpu/optimizer.py']
            meta=dict(schema='unified-checkpoint/0.4',feature_schema=backend.policy.SCHEMA,feature_sha256=feature,sources=backend.bindings(),inference_sources={f:backend.sha(f) for f in ['prototype/npc_policy/unified_backend_v4.py','prototype/npc_policy/model.py']},
                checkpoint=pt.name,checkpoint_sha256=backend.sha(pt),dataset_manifest_sha256='f'*64,training_sources={f:backend.sha(f) for f in files})
            p.write_text(json.dumps(meta),encoding='utf-8');backend.Scorer(p);original=backend.sha
            def changed(file):return '0'*64 if Path(file).resolve()==Path(files[-1]).resolve() else original(file)
            with patch.object(backend,'sha',changed),self.assertRaises(ValueError):backend.Scorer(p)

if __name__=='__main__':unittest.main()
