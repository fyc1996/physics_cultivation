import json
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

from prototype.npc_policy.backend import NativePolicyBackend
from prototype.npc_policy.contracts import Candidate, DecisionRequest, KnowledgeValue
from prototype.npc_policy.encoding import encode_requests


class BackendTests(unittest.TestCase):
    def setUp(self):
        root=Path(__file__).resolve().parents[1]
        self.backend=NativePolicyBackend(root/'checkpoints/pilot-small/manifest.json')
        self.addCleanup(self.backend.close)

    def req(self,actor=0):
        return DecisionRequest(f'r-{actor}',actor,1,0,
            {'self.money':KnowledgeValue('known',20,source='direct',observed_at=0)},
            {'growth':80,'wealth':20},None,None,(),
            (Candidate(0,'cultivate','advance_cultivation',[{'verb':'cultivate'}],{'cash':12,'seconds':172800}),
             Candidate(1,'wait','review_later',[{'verb':'wait','quantity':3600}],{'cash':12,'seconds':172800})))

    def test_batch_matches_individual_cpu(self):
        for n in (1,16,64,500):
            requests=[self.req(i) for i in range(n)]
            batch=self.backend.choose_batch(requests)
            single=[self.backend.choose_batch([r])[0].choice for r in requests]
            self.assertEqual([r.choice for r in batch],single)
            self.assertEqual([r.actor_id for r in batch],list(range(n)))

    def test_no_network_call_no_policy_coverage(self):
        self.backend.enabled=False
        before=len(self.backend.calls)
        with self.assertRaises(RuntimeError):self.backend.choose_batch([self.req()])
        self.assertEqual(len(self.backend.calls),before)

    def test_wrong_features_and_cross_actor_results_rejected(self):
        from prototype.npc_policy.contracts import validate_result
        req=self.req()
        result=self.backend.choose_batch([req])[0]
        with self.assertRaises(ValueError):
            validate_result(req,replace(result,actor_id=1),self.backend.manifest)
        with self.assertRaises(ValueError):
            self.backend.score(np.zeros((1,1),np.float32))
        with self.assertRaises(ValueError):
            self.backend.choose_batch([req,req])

    def test_onnx_parity(self):
        expected=np.load(Path(__file__).resolve().parents[1]/'checkpoints/pilot-small/parity.npz')
        actual=self.backend.score(expected['x'])
        np.testing.assert_allclose(actual,expected['scores'],atol=1e-4,rtol=1e-4)


if __name__=='__main__':unittest.main()
