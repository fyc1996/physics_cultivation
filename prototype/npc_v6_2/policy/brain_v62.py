"""Local outcome estimates for NPC plans, initialized from the v6.1 encoder."""
import numpy as np
import torch
from torch import nn


SCHEMA = 'npc-brain/0.6.2'
FEATURES = 32
OUTCOMES = ('response', 'completion', 'duration', 'cost')


class OutcomeModel(nn.Module):
    def __init__(self, width=96):
        super().__init__()
        self.plan = nn.Sequential(nn.Linear(FEATURES, width), nn.Tanh())
        self.context_gate = nn.Linear(width, width)
        self.readout = nn.Sequential(nn.Linear(width * 2, width), nn.Tanh(), nn.Linear(width, len(OUTCOMES)))
        with torch.no_grad():
            self.readout[-1].weight.mul_(.1)
            self.readout[-1].bias.copy_(torch.tensor([0., 0., -3., -3.]))

    def forward(self, context, features):
        encoded = self.plan(features)
        context = context.reshape(1, -1).expand(encoded.shape[0], -1)
        related = encoded * self.context_gate(context).tanh()
        return self.readout(torch.cat((encoded, related), dim=-1))


class Scorer:
    source = 'WARM_STARTED_PLAN_BRAIN_V62'

    def __init__(self, parent, head, identity):
        self.parent = parent
        self.head = head.eval()
        self.identity = identity
        self.device = parent.device
        self.model = parent.model
        self.metadata = parent.metadata

    def context(self, *args, **kwargs):
        return self.parent.context(*args, **kwargs)

    def stage(self, *args, **kwargs):
        return self.parent.stage(*args, **kwargs)

    def legacy(self, *args, **kwargs):
        return self.parent.legacy(*args, **kwargs)

    @torch.no_grad()
    def outcomes(self, latent, features):
        array = np.asarray(features, dtype=np.float32).reshape(-1, FEATURES)
        values = self.head(latent, torch.from_numpy(array).to(self.device)).sigmoid()
        if not torch.isfinite(values).all().item():
            raise ValueError('invalid plan outcome prediction')
        return [dict(zip(OUTCOMES, row)) for row in values.cpu().tolist()]
