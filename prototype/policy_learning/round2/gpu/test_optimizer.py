import unittest
import torch
from optimizer import TensorAdamW


class OptimizerTests(unittest.TestCase):
    def test_matches_cpu_adamw_for_nonzero_and_zero_gradients(self):
        torch.manual_seed(42)
        a=torch.nn.Parameter(torch.randn(8,9));b=torch.nn.Parameter(a.detach().clone())
        cpu=torch.optim.AdamW([a],lr=.002,weight_decay=.0001,foreach=False)
        tensor=TensorAdamW([b],lr=.002,weight_decay=.0001)
        for step in range(40):
            grad=torch.randn_like(a) if step%3 else torch.zeros_like(a)
            a.grad=grad.clone();b.grad=grad.clone();cpu.step();tensor.step()
            torch.testing.assert_close(a,b,atol=2e-7,rtol=2e-6)


if __name__=='__main__':unittest.main()
