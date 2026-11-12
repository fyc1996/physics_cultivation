"""CPU-only replay contract tests; never invoke training or a server."""
from copy import deepcopy
import importlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import torch

from prototype.npc_policy import model_v55 as arch, train_v55 as base


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recipe=importlib.import_module('prototype.npc_policy.train_replay_v55')

    def arrays(self):
        # Five groups: return-only, goal-only, hard failure, continuous-only,
        # entirely unobserved. The last must never enter either sampling pool.
        n=5;rows=2*n
        data=dict(x=np.zeros((rows,504),np.float32),offsets=np.arange(0,rows+1,2),
                  selected=np.zeros(n,np.int64),returns=np.full(n,np.nan,np.float32),
                  return_mask=np.zeros(n,bool),behavior_logp=np.full(n,-np.log(2),np.float32),
                  probability=np.full((rows,2),np.nan,np.float32),probability_mask=np.zeros((rows,2),bool),
                  continuous=np.full((rows,8),np.nan,np.float32),continuous_mask=np.zeros((rows,8),bool),
                  goal_x=np.zeros((rows,32),np.float32),goal_offsets=np.arange(0,rows+1,2),
                  goal_selected=np.zeros(n,np.int64),goal_returns=np.full(n,np.nan,np.float32),
                  goal_return_mask=np.zeros(n,bool),goal_behavior_logp=np.full(n,-np.log(2),np.float32))
        data['returns'][0]=1;data['return_mask'][0]=True
        data['goal_returns'][1]=.5;data['goal_return_mask'][1]=True
        data['probability'][4,1]=1;data['probability_mask'][4,1]=True
        data['continuous'][6,5]=.3;data['continuous_mask'][6,5]=True
        data['x'][::2,344]=1;data['x'][1::2,344]=-1
        data['goal_x'][::2,0]=1;data['goal_x'][1::2,0]=-1
        return base.validate_arrays(data)

    def test_supervised_pools_and_exact_independent_8_24_sampling(self):
        data=self.arrays();original=deepcopy(data)
        pool,stats=self.recipe.supervision(data)
        np.testing.assert_array_equal(pool,[0,1,2,3])
        self.assertEqual(1,stats['mature_returns']);self.assertEqual(1,stats['observed_failures'])
        a,b=self.recipe.sample_ids(pool,np.array([91,92]),np.random.default_rng(1),np.random.default_rng(2))
        self.assertEqual((8,),(a.shape));self.assertEqual((24,),b.shape)
        self.assertTrue(set(a)<=set(pool));self.assertTrue(set(b)<={91,92})
        for key in data:np.testing.assert_array_equal(data[key],original[key])

    def test_parity_uses_declared_continuous_units_and_rejects_real_drift(self):
        cpu=[np.zeros((2,)) for _ in range(5)]+[np.zeros((2,8))]
        gpu=deepcopy(cpu)
        gpu[-1][:,3]=.28320312  # Seconds on a 1728000-second head.
        metrics=self.recipe.check_parity(gpu,cpu)
        self.assertAlmostEqual(.28320312,metrics['continuous_raw_max_error'])
        self.assertLess(metrics['continuous_normalized_max_error'],1e-6)
        gpu[-1][:,5]=.01  # Goal progress is already in unit scale.
        with self.assertRaises(AssertionError):self.recipe.check_parity(gpu,cpu)
        gpu=deepcopy(cpu);gpu[0][0]=.01
        with self.assertRaises(AssertionError):self.recipe.check_parity(gpu,cpu)

    def test_weighted_loss_is_two_masked_objectives_and_preserves_frozen_parent(self):
        torch.set_num_threads(1);torch.manual_seed(55)
        model=arch.Model(8);new=self.arrays();old=deepcopy(new)
        old['returns'][0]=-.75;old['goal_returns'][1]=-.4
        ids=np.arange(4);parent={k:v.clone() for k,v in model.parent.state_dict().items()}
        nl,_=base.batch_loss(model,new,ids,'cpu');ol,_=base.batch_loss(model,old,ids,'cpu')
        actual,stats=self.recipe.mixed_loss(model,new,old,ids,ids,'cpu')
        torch.testing.assert_close(actual,.25*nl+.75*ol)
        model.zero_grad();(.25*nl+.75*ol).backward()
        expected={k:p.grad.clone() for k,p in model.named_parameters() if p.grad is not None}
        model.zero_grad();actual,_=self.recipe.mixed_loss(model,new,old,ids,ids,'cpu');actual.backward()
        for key,p in model.named_parameters():
            if key in expected:torch.testing.assert_close(p.grad,expected[key])
        self.assertTrue(all(p.grad is None and not p.requires_grad for p in model.parent.parameters()))
        for key,value in parent.items():torch.testing.assert_close(model.parent.state_dict()[key],value,atol=0,rtol=0)
        self.assertIn('new_loss',stats);self.assertIn('replay_loss',stats)
        # Unobserved NaNs stay inert in both independent objectives.
        zero,_=self.recipe.mixed_loss(model,new,old,np.array([4]),np.array([4]),'cpu')
        self.assertEqual(0.,zero.item())

    def test_rejects_identical_data_and_train_dev_split_leakage(self):
        fresh=dict(path=Path('new/train.npz').resolve(),identity=dict(dataset_sha256='new'),
                   trajectory_artifacts={'new-trajectory':'digest-new'})
        old=dict(path=Path('old/train.npz').resolve(),identity=dict(dataset_sha256='old'),
                 trajectory_artifacts={'old-trajectory':'digest-old'})
        self.recipe.distinct_data(fresh,old)
        for invalid in (deepcopy(fresh),dict(old,identity=fresh['identity']),
                        dict(old,trajectory_artifacts={'old-trajectory':'digest-new'})):
            with self.assertRaisesRegex(ValueError,'distinct|overlap'):self.recipe.distinct_data(fresh,invalid)
        freeze=dict(splits=dict(train=[96006],dev=[97003]))
        meta=dict(provenance=dict(worlds=[96006]))
        self.recipe.validate_train_split(Path('train.npz'),meta,freeze)
        for path,worlds in ((Path('dev.npz'),[97003]),(Path('train.npz'),[97003]),
                            (Path('train.npz'),[98000])):
            with self.assertRaisesRegex(ValueError,'train|split'):
                self.recipe.validate_train_split(path,dict(provenance=dict(worlds=worlds)),freeze)

    def test_rechecks_every_bound_artifact_for_drift(self):
        with tempfile.TemporaryDirectory() as temp:
            paths=[Path(temp)/n for n in ('train.npz','train.json','source-freeze.json','trace.gz')]
            for path in paths:path.write_bytes(path.name.encode())
            bundle=dict(artifacts={str(p):arch.sha(p) for p in paths})
            self.recipe.verify_artifacts(bundle)
            for path in paths:
                original=path.read_bytes();path.write_bytes(original+b' drift')
                with self.assertRaisesRegex(ValueError,'changed'):self.recipe.verify_artifacts(bundle)
                path.write_bytes(original)

    def test_neural_provenance_requires_matching_actual_trajectory_identity(self):
        behavior=dict(source='SAMPLED_NEURAL_INDIVIDUAL_MIND_V55',manifest_sha256='model',version=1)
        from prototype.npc_policy.course_v55 import digest
        identity=digest(dict(source=behavior['source'],manifest_sha256='model',seed=96006,version=1))
        trace=dict(behavior=dict(source=behavior['source'],identity=identity,provenance=behavior))
        self.recipe.validate_neural_trace(trace,behavior,96006)
        for mutate in (lambda t:t['behavior'].update(source='EXPLORATORY_TEACHER_V55'),
                       lambda t:t['behavior'].update(identity='different model/seed'),
                       lambda t:t['behavior']['provenance'].update(manifest_sha256='different')):
            wrong=deepcopy(trace);mutate(wrong)
            with self.assertRaisesRegex(ValueError,'neural'):self.recipe.validate_neural_trace(wrong,behavior,96006)


if __name__=='__main__':unittest.main()
