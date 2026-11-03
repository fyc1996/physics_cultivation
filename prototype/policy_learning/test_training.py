import unittest
import tempfile
from pathlib import Path
import numpy as np

from training import split_seeds, Scorer, NativeScorer, export_model
from policy import DIM


class TrainingTests(unittest.TestCase):
    def test_disjoint_groups(self):
        s = split_seeds(30, 10, 10)
        self.assertFalse(set(s['train']) & set(s['validation']))
        self.assertFalse(set(s['train']) & set(s['test']))
        self.assertFalse(set(s['test']) & set(s['validation']))
        self.assertEqual(s, split_seeds(30, 10, 10))

    def test_native_dynamic_batch_equivalence(self):
        import torch
        torch.manual_seed(123)
        m = Scorer().eval()
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent / 'build') as tmp:
            path = Path(tmp) / 'test.onnx'
            export_model(m, path)
            with NativeScorer(path) as native:
                for n in (1, 16, 64, 500):
                    x = np.random.default_rng(n).normal(size=(n, DIM)).astype('float32')
                    with torch.no_grad():
                        expected = m(torch.from_numpy(x)).numpy().reshape(-1)
                    np.testing.assert_allclose(native.score(x), expected, atol=2e-5, rtol=2e-5)
                    reverse = native.score(x[::-1].copy())
                    np.testing.assert_allclose(reverse, native.score(x)[::-1], atol=2e-5)


if __name__ == '__main__':
    unittest.main()
