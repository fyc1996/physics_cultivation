import tempfile
import unittest
from pathlib import Path
import numpy as np
import torch
from experiment import DIM,Environment,make_scenario,candidates,encode
from learning import Scorer,NativeScorer,export_model,split_seeds


class LearningTests(unittest.TestCase):
    def test_capacity_and_split(self):
        counts=[sum(p.numel() for p in Scorer(h).parameters()) for h in ([96,48],[256,128],[512,512])]
        self.assertTrue(25000<counts[0]<40000)
        self.assertTrue(90000<counts[1]<120000)
        self.assertTrue(350000<counts[2]<450000)
        groups=split_seeds(32,16,16)
        self.assertEqual(sum(map(len,groups.values())),len(set(x for g in groups.values() for x in g)))

    def test_native_export_supports_new_dimension_and_permutation(self):
        torch.manual_seed(7);m=Scorer([96,48]).eval()
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent/'build') as tmp:
            p=Path(tmp)/'score.onnx';export_model(m,p)
            with NativeScorer(p) as native:
                with Environment() as e:v=e.reset(make_scenario(18000001))
                x=np.asarray(encode(v,candidates(v)),dtype='float32')
                with torch.no_grad():ref=m(torch.from_numpy(x)).numpy()
                np.testing.assert_allclose(native.score(x),ref,atol=1e-5)
                np.testing.assert_allclose(native.score(x[::-1].copy()),ref[::-1],atol=1e-5)
                with self.assertRaises(ValueError):native.score(np.zeros((7,220),'float32'))


if __name__=='__main__':unittest.main()
