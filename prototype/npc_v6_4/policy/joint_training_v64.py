"""Differentiable v6.4 training over ordered private decision observations."""

from copy import deepcopy
from dataclasses import dataclass

import torch
from torch import nn
from torch.nn import functional as F

from . import brain_v61
from .bound_policy_v64 import PersonalBindings
from .policy_v64 import action_fields, vector


@dataclass
class DecisionStep:
    actor: str
    at: int
    observation: dict
    candidates: torch.Tensor
    factors: torch.Tensor
    goal_indices: torch.Tensor


def prepare_step(view, mind, brain, goals, candidates, device):
    """Prepare raw encoder inputs and bound candidate features, without caching a latent."""
    if not goals or not candidates:
        raise ValueError('joint training requires at least one goal and one candidate')
    projected = brain_v61.inputs(view, mind, brain, goals)
    bindings = PersonalBindings(view, mind)
    goal_ids = {g['id']: i for i, g in enumerate(goals)}
    objectives = {g['objective']: i for i, g in enumerate(goals)}
    indices, rows, factors = [], [], []
    work = view.get('active_work')
    ongoing = view.get('preparation', {})
    active = work or ongoing.get('ongoing') or {}
    for row in candidates:
        action = row['action']
        bound = bindings.fields(row)
        if action['verb'] == 'wait':
            current = [('pending.kind', active.get('kind', active.get('verb', 'unknown'))),
                       ('pending.recovery', float(ongoing.get('recovery_active', False)))]
            if type(active.get('due')) is int:
                current.extend(action_fields(dict(verb='pending', terms=dict(remaining=active['due']-view['at']))))
            bound.extend(current)
        rows.append(vector(bound))
        factors.append([vector([('verb', action['verb'])]),
                        vector([(field, value) for field, value in bound
                                if field.startswith(('terms.', 'evidence.')) and '.binding' in field]
                               + [(field, value) for field, value in bound if '.status' in field
                                  or '.role' in field]),
                        vector(action_fields(action)[1:])])
        indices.append(goal_ids.get(row.get('goal_id'), objectives.get(row.get('objective'), 0)))
    return DecisionStep(view['actor'], view['at'],
                        {key: torch.as_tensor(value, device=device) for key, value in projected.items()},
                        torch.tensor(rows, device=device, dtype=torch.float32),
                        torch.tensor(factors, device=device, dtype=torch.float32),
                        torch.tensor(indices, device=device, dtype=torch.long))


class JointTrainingModel(nn.Module):
    """Warm-start the recurrent encoder, goal head and bound interaction outputs."""

    def __init__(self, scorer, mode='full'):
        super().__init__()
        if mode not in ('frozen', 'last', 'full'):
            raise ValueError('unknown joint training mode')
        self.backbone = deepcopy(scorer.model)
        self.bound = deepcopy(scorer.bound_head)
        self.factor_keys = nn.ModuleList(nn.Linear(64, 24, bias=False) for _ in range(3))
        self.factor_query = nn.Linear(96, 3*24)
        nn.init.zeros_(self.factor_query.weight)
        nn.init.zeros_(self.factor_query.bias)
        self.continuation = nn.Linear(96, 1)
        nn.init.zeros_(self.continuation.weight)
        nn.init.zeros_(self.continuation.bias)
        self.backbone.requires_grad_(False)
        self.backbone.goal.requires_grad_(True)
        if mode in ('last', 'full'):
            self.backbone.context.requires_grad_(True)
        if mode == 'full':
            for layer in (self.backbone.entity, self.backbone.self_encoder,
                          self.backbone.attention, self.backbone.recurrent):
                layer.requires_grad_(True)
        self.bound.requires_grad_(True)

    def forward(self, sequence):
        if not sequence:
            raise ValueError('joint training needs an ordered decision sequence')
        hidden = None
        previous_at = sequence[0].at
        predictions = []
        for step in sequence:
            if step.actor != sequence[0].actor or step.at < previous_at:
                raise ValueError('recurrent training steps must follow the same actor in time order')
            observation = step.observation
            if hidden is not None:
                observation = dict(observation, recurrent=hidden)
            context, hidden = self.backbone.condition(observation, with_recurrent=True)
            goals = self.backbone.goal_logits(context, observation['goals'], observation['plans'])
            bound = torch.cat((context.reshape(1, -1).expand(len(step.candidates), -1), step.candidates), dim=1)
            query = self.factor_query(context).reshape(3, -1)
            factors = torch.stack([(layer(step.factors[:, i]) * query[i]).sum(-1) / 24**.5
                                   for i, layer in enumerate(self.factor_keys)], dim=1)
            candidates = self.bound(bound)
            choice = candidates[:, 2] + factors.sum(1) + goals[step.goal_indices]
            predictions.append(dict(goals=goals, candidates=candidates, hidden=hidden, factors=factors,
                                    choice=choice, continuation=self.continuation(context).squeeze()))
            previous_at = step.at
        return predictions


def supervised_losses(prediction, *, goal=None, preferred=None, accepted=None, settled=None,
                      groups=None, continuation=None):
    """Mask unknown targets and keep native outcome and preference supervision separate."""
    scores = prediction['candidates']
    losses = {}
    for key, index, targets in (('receipt', 0, accepted), ('settlement', 1, settled)):
        if targets is not None:
            if len(targets) != len(scores):
                raise ValueError(f'{key} targets must align with candidates')
            observed = [i for i, target in enumerate(targets) if target is not None]
            if observed:
                truth = scores.new_tensor([targets[i] for i in observed])
                losses[key] = F.binary_cross_entropy_with_logits(scores[observed, index], truth)
    for name, values, target in (('goal', prediction['goals'], goal), ('choice', prediction['choice'], preferred)):
        if target is not None:
            index = torch.tensor([target], dtype=torch.long, device=values.device)
            losses[name] = F.cross_entropy(values.unsqueeze(0), index)
    if groups is not None:
        for i, name in enumerate(('verb', 'object', 'terms')):
            mask = scores.new_tensor(groups[i], dtype=torch.bool)
            column = prediction['factors'][:, i]
            if mask.any().item() and (~mask).any().item():
                losses[name] = torch.logsumexp(column, 0) - torch.logsumexp(column[mask], 0)
    if continuation is not None:
        target = scores.new_tensor(continuation)
        losses['continuation'] = F.smooth_l1_loss(prediction['continuation'], target)
    return losses
