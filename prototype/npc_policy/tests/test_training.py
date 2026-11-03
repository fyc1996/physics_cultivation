import unittest
import numpy as np
import torch

from prototype.npc_policy.model import CandidateScorer, masked_probabilities, policy_loss


class TrainingTests(unittest.TestCase):
    def test_ragged_loss_has_no_cross_actor_softmax(self):
        scores=torch.tensor([[1.,2.,100.],[1000.,1001.,1002.]])
        mask=torch.tensor([[True,True,False],[True,True,True]])
        target=torch.tensor([[0.,1.,0.],[0.,0.,1.]])
        p=masked_probabilities(scores,mask)
        torch.testing.assert_close(p.sum(-1),torch.ones(2))
        torch.testing.assert_close(p[0,:2],torch.tensor([.26894143,.7310586]))
        changed=scores.clone();changed[1]+=9000
        torch.testing.assert_close(masked_probabilities(changed,mask)[0],p[0])
        self.assertTrue(torch.isfinite(policy_loss(scores,target,mask)))

    def test_padding_never_selected(self):
        scores=torch.tensor([[0.,1.,1e9]])
        p=masked_probabilities(scores,torch.tensor([[True,True,False]]))
        self.assertEqual(p.argmax(-1).item(),1)
        self.assertEqual(p[0,2].item(),0)
        with self.assertRaises(ValueError):
            masked_probabilities(scores,torch.zeros_like(scores,dtype=torch.bool))

    def test_multiple_acceptable_choices(self):
        mask=torch.tensor([[True,True,False]])
        acceptable=mask.clone()
        scores=torch.tensor([[8.,-8.,1e9]],requires_grad=True)
        loss=policy_loss(scores,None,mask,acceptable=acceptable)
        self.assertLess(abs(loss.item()),1e-5)
        loss.backward();self.assertTrue(torch.isfinite(scores.grad).all())

    def test_scorer_permutation_and_short_optimization_generalization(self):
        torch.manual_seed(11)
        model=CandidateScorer(4,[16,8])
        rng=np.random.default_rng(17)
        x=torch.tensor(rng.normal(size=(32,3,4)),dtype=torch.float32)
        target=torch.softmax(x[:,:,0]*2,dim=-1)
        val=x+.01*torch.tensor(rng.normal(size=x.shape),dtype=torch.float32)
        mask=torch.ones((32,3),dtype=torch.bool)
        before=policy_loss(model(val),target,mask).item()
        opt=torch.optim.SGD(model.parameters(),lr=.2)
        for _ in range(50):
            opt.zero_grad();loss=policy_loss(model(x),target,mask);loss.backward();opt.step()
        after=policy_loss(model(val),target,mask).item()
        self.assertLess(after,before-.05)
        torch.testing.assert_close(model(val[:,[2,0,1]]),model(val)[:,[2,0,1]])


if __name__=='__main__': unittest.main()
