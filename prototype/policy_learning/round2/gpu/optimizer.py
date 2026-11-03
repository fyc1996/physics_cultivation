"""AdamW equations using tensor ops supported by this DirectML backend.

torch 2.4's lerp_ implementation falls back to CPU on DML. Multiplication and
addition implement the same first-moment update without that unsupported op.
"""
import math
import torch


class TensorAdamW(torch.optim.Optimizer):
    def __init__(self,params,lr=.002,betas=(.9,.999),eps=1e-8,weight_decay=.0001):
        super().__init__(params,dict(lr=lr,betas=betas,eps=eps,weight_decay=weight_decay))

    @torch.no_grad()
    def step(self,closure=None):
        if closure is not None:raise ValueError('closure not supported by experimental optimizer')
        for group in self.param_groups:
            beta1,beta2=group['betas']
            for p in group['params']:
                if p.grad is None:continue
                g=p.grad
                if g.is_sparse:raise ValueError('sparse gradient unsupported')
                state=self.state[p]
                if not state:
                    state.update(step=0,exp_avg=torch.zeros_like(p),exp_avg_sq=torch.zeros_like(p))
                state['step']+=1;t=state['step']
                p.mul_(1-group['lr']*group['weight_decay'])
                avg,sq=state['exp_avg'],state['exp_avg_sq']
                avg.mul_(beta1).add_(g,alpha=1-beta1)
                sq.mul_(beta2).addcmul_(g,g,value=1-beta2)
                denom=sq.sqrt().div_(math.sqrt(1-beta2**t)).add_(group['eps'])
                p.addcdiv_(avg,denom,value=-group['lr']/(1-beta1**t))


def freeze_unidentifiable_bias(model):
    # Listwise softmax is invariant to a scalar offset shared by all candidates.
    # Its theoretically zero gradient gets amplified by Adam's epsilon across
    # different floating-point backends. Keep this redundant scalar fixed on both.
    modules=[m for m in model.modules() if isinstance(m,torch.nn.Linear)]
    if modules[-1].bias is not None:modules[-1].bias.requires_grad_(False)
    return model
