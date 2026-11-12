"""Contextual recurrent controller initialized on the strictly verified v55 lineage."""
import hashlib

import numpy as np
import torch
from torch import nn

from .brain_features_v56 import GOAL_CONTEXT_WIDTH, HIDDEN, OPTION_WIDTH, SELF_WIDTH, TOKEN_WIDTH, inputs
from .mind_v5 import digest
from .model_v55 import Scorer as Previous

SCHEMA = 'npc-brain/0.5.6'
STAGES = ('control', 'route', 'target', 'terms')


class Model(nn.Module):
    def __init__(self, inherited, width=96):
        super().__init__()
        if type(width) is not int or not 32 <= width <= 256:
            raise ValueError('brain hidden width must be between 32 and 256')
        self.inherited = inherited.requires_grad_(False).eval()
        self.entity = nn.Sequential(nn.Linear(TOKEN_WIDTH, width), nn.Tanh())
        self.self_encoder = nn.Sequential(nn.Linear(SELF_WIDTH, width), nn.Tanh())
        self.attention = nn.Linear(width, width)
        self.recurrent = nn.GRUCell(2*width, HIDDEN)
        self.context = nn.Sequential(nn.Linear(2*width+HIDDEN, width), nn.Tanh())
        self.goal = nn.Sequential(nn.Linear(width+32+GOAL_CONTEXT_WIDTH, width), nn.Tanh(), nn.Linear(width, 1))
        self.heads = nn.ModuleDict({
            stage: nn.Sequential(nn.Linear(width+OPTION_WIDTH, width), nn.Tanh(), nn.Linear(width, 1))
            for stage in STAGES
        })
        # Initialization keeps a route through the inherited skills available.
        # Both priors are ordinary trainable parameters of the new controller.
        self.control_prior = nn.Parameter(torch.tensor([.65, .4, -.25, -.6, -.5]))
        self.route_prior = nn.Parameter(torch.tensor([.85, -.45]))
        # A small initialized contextual correction preserves the inherited goal prior.
        with torch.no_grad():
            self.goal[-1].weight.mul_(.05)
            self.goal[-1].bias.zero_()

    def condition(self, data, *, with_recurrent=False):
        own = self.self_encoder(data['self_state'])
        entities = self.entity(data['entities'])
        if entities.shape[0]:
            keys = entities @ self.attention(own)
            pool = (torch.softmax(keys / entities.shape[-1]**.5, dim=0)[:, None] * entities).sum(dim=0)
        else:
            pool = torch.zeros_like(own)
        fused = torch.cat((own, pool))
        hidden = self.recurrent(fused, data['recurrent'])
        context = self.context(torch.cat((fused, hidden)))
        return (context, hidden) if with_recurrent else context

    def goal_logits(self, context, goals, plans):
        expanded = context.expand(goals.shape[0], -1)
        correction = self.goal(torch.cat((expanded, goals, plans), dim=-1)).squeeze(-1)
        return self.inherited.score_goals(goals)+correction

    def logits(self, stage, context, options):
        score = self.heads[stage](torch.cat((context.expand(options.shape[0], -1), options), dim=-1)).squeeze(-1)
        if stage == 'control':
            score = score + options[:, 45:50] @ self.control_prior
        elif stage == 'route':
            score = score + options[:, [53, 55]] @ self.route_prior
        return score


class Scorer:
    source = 'INHERITED_CONTEXTUAL_BRAIN_V56_INITIALIZED'

    def __init__(self, manifest, *, width=96, seed=56006, device='cpu'):
        previous = Previous(manifest, device='cpu')
        self.device = torch.device(device)
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(seed)
            self.model = Model(previous.model, width=width).to(self.device).eval()
        hasher = hashlib.sha256()
        for key, tensor in self.model.state_dict().items():
            hasher.update(key.encode())
            hasher.update(tensor.detach().cpu().contiguous().numpy().tobytes())
        self.metadata = dict(inherited=previous.identity, width=width, seed=seed,
                             initialized=True, parameters_sha256=hasher.hexdigest())
        self.identity = digest(dict(schema=SCHEMA, **self.metadata))

    def context(self, view, mind, brain, purposes):
        encoded = {k: torch.from_numpy(v).to(self.device) for k, v in inputs(view, mind, brain, purposes).items()}
        with torch.no_grad():
            context, hidden = self.model.condition(encoded, with_recurrent=True)
            goals = self.model.goal_logits(context, encoded['goals'], encoded['plans'])
        return context, hidden.cpu().tolist(), goals.cpu().numpy()

    def stage(self, name, context, features):
        array = np.asarray(features, dtype=np.float32).reshape(-1, OPTION_WIDTH)
        with torch.no_grad():
            return self.model.logits(name, context, torch.from_numpy(array).to(self.device)).cpu().numpy()

    def legacy(self, features):
        with torch.no_grad():
            tensor = torch.from_numpy(np.asarray(features, np.float32)).to(self.device)
            return self.model.inherited(tensor).cpu().numpy()
