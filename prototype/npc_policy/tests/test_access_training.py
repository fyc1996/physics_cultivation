import unittest,json,tempfile
from pathlib import Path
from unittest.mock import patch,MagicMock
import numpy as np
from prototype.npc_policy import unified_dataset_v4 as course,unified_train_v4 as trainer

class AccessTrainingTests(unittest.TestCase):
    def test_offline_metrics_flatten_candidates_and_use_padding_mask(self):
        rows,_=course.scripted(65211);rows=rows[:3];data=course.arrays(rows)
        class Scorer:
            def score(self,x):
                if x.ndim!=2 or x.shape[1]!=148:raise AssertionError('inference API must receive2D')
                return np.arange(len(x),dtype=np.float32)
        metrics=trainer.evaluate(Scorer(),data,rows,148)
        self.assertEqual(metrics['rows'],3);self.assertIsNone(metrics['parent_acceptable_hit'])
        self.assertTrue(0<=metrics['acceptable_hit']<=1)
    def test_declared_gpu_experiments_and_selection_are_fixed(self):
        cfg=json.loads(trainer.CONFIG.read_bytes());self.assertEqual(cfg['device_preference'],'gpu');self.assertEqual(cfg['initialization_seeds'],[511,519,521]);self.assertEqual(cfg['architectures'],[[64,32]])
    def test_subgroups_have_frame_and_physical_world_counts(self):
        rows,_=course.scripted(65211);data=course.arrays(rows)
        class Scorer:
            def score(self,x):return np.zeros(len(x),np.float32)
        result=trainer.evaluate(Scorer(),data,rows,148)
        self.assertIn('subgroups',result)
        for key in ('budget_trap','consent_choices','unknown_copy_learning'):
            self.assertIn(key,result['subgroups']);self.assertLessEqual(result['subgroups'][key]['physical_worlds'],1)
    def test_rejected_rerun_preserves_existing_training_memory(self):
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as d:
            root=Path(d);data=root/'data';data.mkdir();(data/'manifest.json').write_text('{}',encoding='utf-8');output=root/'old';output.mkdir();memory=output/'training-memory.json';memory.write_text('{"keep":1}',encoding='utf-8');before=memory.read_bytes()
            monitor=MagicMock();monitor.stop.return_value={'overwritten':True}
            with patch.object(course,'checked',return_value=({},[])),patch.object(trainer,'Original'),patch.object(trainer,'evaluate',return_value={}),patch.object(trainer,'train_experiments',side_effect=ValueError('training output exists')),patch.object(trainer.sampler,'Sampler',return_value=monitor):
                with self.assertRaises(ValueError):trainer.run(data,output)
            self.assertEqual(memory.read_bytes(),before)
    def test_training_source_snapshot_includes_optimizer_and_detects_later_change(self):
        self.assertIsNotNone(getattr(trainer,'training_bindings',None),'capture training bytes before use')
        pin=trainer.training_bindings();optimizer='prototype/policy_learning/round2/gpu/optimizer.py';self.assertIn(optimizer,pin);original=course.sha
        def changed(p):return '0'*64 if Path(p).resolve()==Path(optimizer).resolve() else original(p)
        with patch.object(course,'sha',changed),self.assertRaises(ValueError):trainer.check_training_bindings(pin)
    def test_windows_configuration_binding_reaches_admission(self):
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as d:
            caught=None
            with patch.object(course,'checked',side_effect=RuntimeError('reached admission')):
                try:trainer.run('unused',Path(d)/'new')
                except Exception as error:caught=error
            self.assertIsInstance(caught,RuntimeError)
            self.assertEqual(str(caught),'reached admission')

if __name__=='__main__':unittest.main()
