"""Shared candidate scorer and per-person masked training objectives."""
import torch
from torch import nn


class CandidateScorer(nn.Module):
    def __init__(self,width,hidden):
        super().__init__()
        dims=[width,*hidden,1]; layers=[]
        for i,(a,b) in enumerate(zip(dims,dims[1:])):
            layers.append(nn.Linear(a,b,bias=i<len(dims)-2))
            if i<len(dims)-2:layers.append(nn.Tanh())
        self.net=nn.Sequential(*layers)

    def forward(self,x):
        return self.net(x).squeeze(-1)


def masked_probabilities(scores,mask):
    if not bool(mask.any(-1).all().cpu()):raise ValueError('actor has no valid candidates')
    return scores.masked_fill(~mask,-1e4).softmax(-1)


def policy_loss(scores,target,mask,acceptable=None):
    logp=scores.masked_fill(~mask,-1e4).log_softmax(-1)
    if target is not None:
        return -(target*logp).sum(-1).mean()
    if acceptable is None:raise ValueError('training labels required')
    return -(logp.exp()*acceptable).sum(-1).clamp_min(1e-8).log().mean()
