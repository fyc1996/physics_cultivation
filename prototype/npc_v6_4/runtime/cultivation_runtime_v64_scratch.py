"""An independent random-initialized policy over native v6.4 candidate menus."""

from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import torch
from torch import nn

from prototype.npc_policy import joint_training_v64 as joint
from prototype.npc_policy.bound_policy_v64 import BoundHead
from prototype.npc_policy.brain_features_v56 import GOAL_CONTEXT_WIDTH, HIDDEN, SELF_WIDTH, TOKEN_WIDTH
from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.policy_v56 import action_row
from prototype.npc_policy.policy_v63 import rebind_selection
from . import cultivation_runtime_v64_bound as world_runtime
from .domain_decision_v64 import decide


SCHEMA = 'mind-runtime/0.6.4-scratch'
SocialWorld = world_runtime.SocialWorld
options = world_runtime.options


class PrivateEncoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.entity = nn.Sequential(nn.Linear(TOKEN_WIDTH, 96), nn.Tanh())
        self.self_encoder = nn.Sequential(nn.Linear(SELF_WIDTH, 96), nn.Tanh())
        self.attention = nn.Linear(96, 96)
        self.recurrent = nn.GRUCell(192, HIDDEN)
        self.context = nn.Sequential(nn.Linear(192+HIDDEN, 96), nn.Tanh())
        self.goal = nn.Sequential(nn.Linear(96+32+GOAL_CONTEXT_WIDTH, 96), nn.SiLU(), nn.Linear(96, 1))

    def condition(self, data, *, with_recurrent=False):
        person = self.self_encoder(data['self_state'])
        objects = self.entity(data['entities'])
        if len(objects):
            weights = (objects @ self.attention(person) / 96**.5).softmax(0)
            memory = (objects * weights[:, None]).sum(0)
        else:
            memory = torch.zeros_like(person)
        fused = torch.cat((person, memory))
        state = self.recurrent(fused, data['recurrent'])
        context = self.context(torch.cat((fused, state)))
        return (context, state) if with_recurrent else context

    def goal_logits(self, context, goals, plans):
        return self.goal(torch.cat((context.expand(len(goals), -1), goals, plans), dim=1)).squeeze(-1)


def binding():
    sources = dict(world_runtime.binding()['sources'])
    root = Path(__file__).resolve().parents[2]
    for path in (Path(__file__), Path(joint.__file__)):
        sources[path.resolve().relative_to(root).as_posix()] = sha256(path.read_bytes()).hexdigest()
    return dict(schema=SCHEMA, sha256=digest(sources), sources=sources)


def load(*, seed=6470, checkpoint=None):
    identity = dict(initialization='random', seed=seed, driver=binding()['sha256'])
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(seed)
        net = joint.JointTrainingModel(SimpleNamespace(model=PrivateEncoder(), bound_head=BoundHead()))
        # Initialize every output with a random draw, without pretrained tensors or priors.
        for layer in net.modules():
            if isinstance(layer, nn.Linear):
                layer.reset_parameters()
    if checkpoint is not None:
        checkpoint = Path(checkpoint)
        artifact = checkpoint.with_name('weights.pt')
        identity['weights'] = sha256(artifact.read_bytes()).hexdigest()
        metadata = json.loads(checkpoint.read_text(encoding='utf-8'))
        if metadata['schema'] != SCHEMA or metadata['identity'] != identity:
            raise ValueError('scratch checkpoint binding mismatch')
        net.load_state_dict(torch.load(artifact, map_location='cpu', weights_only=True))
    return SimpleNamespace(identity=digest(identity), joint_model=net.eval(), device=torch.device('cpu'),
                           source='SCRATCH_TRAINED_V64' if checkpoint else 'SCRATCH_RANDOM_V64', metadata={})


def choose(context, mind, brain, scorer, *, capture=False, new_interactions=True, **_):
    rows, _ = options(context, mind, new_interactions=new_interactions)
    unique = {digest(row['action']): row for row in rows}
    wait = dict(verb='wait', terms=dict(seconds=300))
    unique.setdefault(digest(wait), dict(action=wait, route='wait', target='self'))
    rows = list(unique.values())
    goals = mind.state['personal_goals']
    goals = [g for g in goals if g['status'] not in ('completed', 'abandoned')] or goals
    step = joint.prepare_step(context['observation'], mind, brain, goals, rows, scorer.device)
    with torch.inference_mode():
        pred = scorer.joint_model([step])[0]
        scores = pred['choice']
        winner = int(scores.argmax())
    plans = []
    for i, (row, goal_index) in enumerate(zip(rows, step.goal_indices.tolist(), strict=True)):
        action = row['action']
        plan = action_row(goals[goal_index], action, row.get('route', action['verb']), row.get('target') or 'self')
        receipt, settlement, value = pred['candidates'][i].tolist()
        plan.update(evidence=row.get('evidence_refs', []), domain=row.get('domain', plan['domain']),
                    family='scratch', feasibility='immediate', steps=[action], first_action_at=step.at,
                    score=float(scores[i]), prediction=dict(receipt_logit=receipt,
                    settlement_logit=settlement, personal_value=value))
        plans.append(plan)
    selected, stages = rebind_selection(plans, winner, goals, pred['goals'].tolist(), baseline=None)
    if capture:
        selected['plan_inputs'] = None
        stages.append(dict(stage='joint_policy', selected_index=winner, candidates=rows, goals=goals,
                           observation={key: tensor.tolist() for key, tensor in step.observation.items()},
                           encoded_candidates=step.candidates.tolist(), factors=step.factors.tolist(),
                           goal_indices=step.goal_indices.tolist()))
    return selected, stages, pred['hidden'].tolist()


class MindRuntime(world_runtime.MindRuntime):
    def _decide(self, actor):
        return decide(self, actor, choose)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('scratch runtime checkpoint binding mismatch')
        return super().restore(dict(saved, schema=world_runtime.SCHEMA, execution_driver=world_runtime.binding()), scorer)
