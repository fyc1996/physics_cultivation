"""Speculation must preserve the serial decision even for shape-sensitive kernels."""
from copy import deepcopy
import unittest

import numpy as np

from prototype.npc_policy.policy_v53 import choose,teacher
from prototype.npc_policy.mind_v53 import Mind
from prototype.shared_world.mind_batch_v53 import MindRuntime
from prototype.shared_world.open_sandbox import sandbox


class ShapeSensitiveScorer:
    source='SHAPE_SENSITIVE_TEST_SCORER'

    def evaluate(self,x):
        # CPU/GPU matrix kernels may choose a different rounding path by shape.
        # Exaggerate that effect so the regression does not depend on BLAS/device.
        noise=((np.arange(len(x))+len(x))%13).astype(np.float32)*.2
        return teacher(x)+noise,None


class BatchGuardTests(unittest.TestCase):
    def test_speculation_matches_each_reference_request(self):
        r=MindRuntime(sandbox(86002,'ready'),ShapeSensitiveScorer(),batch=True)
        before=deepcopy(r.world.state);r.prepare_batch(['actor.0','actor.1'])
        self.assertEqual(before,r.world.state)
        for actor in ('actor.0','actor.1'):
            person=r.world.state['actors'][actor];knowledge=person['K']
            try:c=r.context(actor)
            finally:person['K']=knowledge
            m=Mind.load(r.minds[actor].dump());m.observe(c);c['mind']=m.dump()
            reference=choose(c,m,r.scorer)
            self.assertEqual(reference,r._prepared[actor][1])
        self.assertEqual(2,r.batch_stats['guard_verified'])
        self.assertGreater(r.batch_stats['guard_replaced'],0)

    def test_guarded_world_and_resume_equal_serial(self):
        scorer=ShapeSensitiveScorer()
        left=MindRuntime(sandbox(86002,'ready'),scorer)
        right=MindRuntime.restore(left.checkpoint(),scorer);right.batch=True
        keys=('actor','context','objective','action','receipt','mind_after')
        rows=lambda r:[{k:x.get(k) for k in keys} for x in r.run(12,86400)]
        self.assertEqual(rows(left),rows(right))
        a,b=left.checkpoint(),right.checkpoint();a.pop('batch');b.pop('batch')
        self.assertEqual(a,b)
        restored=MindRuntime.restore(right.checkpoint(),scorer)
        self.assertEqual(rows(right),rows(restored))
        self.assertEqual(right.checkpoint(),restored.checkpoint())


if __name__=='__main__':unittest.main()
