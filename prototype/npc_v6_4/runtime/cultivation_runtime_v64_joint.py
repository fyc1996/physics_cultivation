"""Run joint-trained goals, bindings, and consequences on the native world."""

from functools import partial
from hashlib import sha256
import json
from pathlib import Path

import torch

from prototype.npc_policy import joint_training_v64 as joint
from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.policy_v56 import action_row
from prototype.npc_policy.policy_v63 import rebind_selection
from prototype.npc_policy.policy_v64_expansion import choose as inherited_default
from . import cultivation_runtime_v64_bound as parent
from .domain_decision_v64 import decide


SCHEMA = 'mind-runtime/0.6.4-joint'
LEGACY_RUNTIMES = ('e9bfe924df974069f10a8a5e5157daac2b6fc3181dfc3459a5d259166e5386e2',
                   '9edfcbbd008d783c2338e5b47990d4ac0421101a6e3eabb73152761de9aaee71')
SocialWorld = parent.SocialWorld
options = parent.options


def binding():
    sources = dict(parent.binding()['sources'])
    root = Path(__file__).resolve().parents[2]
    for source in (Path(__file__), Path(joint.__file__)):
        sources[source.resolve().relative_to(root).as_posix()] = sha256(source.read_bytes()).hexdigest()
    return dict(schema=SCHEMA, sha256=digest(sources), sources=sources)


def load(manifest, weights=None, *, bound_weights=None, joint_weights=None, **parents):
    scorer = parent.load(manifest, weights, bound_weights=bound_weights, **parents)
    current = binding()
    identity = dict(parent=scorer.identity, driver=current['sha256'])
    scorer.joint_parent = scorer.identity
    scorer.source = 'INITIAL_JOINT_POLICY_V64'
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(6440)
        model = joint.JointTrainingModel(scorer).eval()
    if joint_weights is not None:
        path = Path(joint_weights)
        meta = json.loads(path.read_text(encoding='utf-8'))
        checkpoint = path.with_name('weights.pt')
        identity['weights'] = sha256(checkpoint.read_bytes()).hexdigest()
        valid_identities = [identity]
        for legacy in LEGACY_RUNTIMES:
            earlier = dict(current['sources'])
            earlier['prototype/shared_world/cultivation_runtime_v64_joint.py'] = legacy
            valid_identities.append(dict(identity, driver=digest(earlier)))
        if meta['schema'] != SCHEMA or meta['identity'] not in valid_identities:
            raise ValueError('joint policy checkpoint binding mismatch')
        model.load_state_dict(torch.load(checkpoint, map_location='cpu', weights_only=True))
        scorer.source = 'TRAINED_JOINT_POLICY_V64'
    scorer.joint_model = model.to(scorer.device)
    scorer.identity = digest(identity)
    return scorer


def candidates(context, mind, baseline):
    available, _ = options(context, mind, new_interactions=True)
    view = context['observation']
    inherited = next(row for row in baseline['plans_compared'] if row['selected'])
    base = dict(baseline, evidence_refs=inherited.get('evidence', []))
    key = digest(base['action'])
    rows = {key: base}
    for row in baseline['plans_compared']:
        if row.get('feasibility') != 'blocked' and (row.get('first_action_at') or 0) <= view['at']:
            rows.setdefault(digest(row['action']), dict(row, evidence_refs=row.get('evidence', [])))
    for row in available:
        if digest(row['action']) != key:
            rows[digest(row['action'])] = row
    wait = dict(verb='wait', terms=dict(seconds=300))
    rows.setdefault(digest(wait), dict(action=wait, route='wait', target='self', goal_id=base['goal_id']))
    goals = [g for g in mind.state['personal_goals'] if g['status'] not in ('completed', 'abandoned')]
    old_goal = next(g for g in mind.state['personal_goals'] if g['id'] == base['goal_id'])
    goals = [old_goal, *(g for g in goals if g['id'] != old_goal['id'])]
    return goals, list(rows.values())


def choose(context, mind, brain, scorer, *, inherited, expand=None, **flags):
    baseline, trace, hidden = inherited(context, mind, brain, scorer, **flags)
    if not flags['new_interactions'] or flags['neutral_control']:
        return baseline, trace, hidden
    goals, rows = candidates(context, mind, baseline)
    numeric = []
    if expand is not None:
        numeric = expand(context, mind, brain, scorer, goals, rows)
        rows.extend(numeric)
    step = joint.prepare_step(context['observation'], mind, brain, goals, rows, scorer.device)
    with torch.inference_mode():
        result = scorer.joint_model([step])[0]
        # Preserve the inherited option as a comparison for the experimental rollout.
        scores = result['choice']
        scores = scores - scores[0]
        scores[1:] -= .35
        winner = int(scores.argmax())
        audit = dict(stage='joint_policy', selected_index=winner, scores=scores.tolist())
        if numeric:
            audit['generated_terms'] = [row['action'] for row in numeric]
        audit['continuation_value'] = float(result['continuation'])
        hidden = result['hidden'].cpu().tolist()
        if flags['capture']:
            audit.update(observation={key: v.cpu().tolist() for key, v in step.observation.items()},
                         encoded_candidates=step.candidates.cpu().tolist(), factors=step.factors.cpu().tolist(),
                         goal_indices=step.goal_indices.cpu().tolist(), goals=goals,
                         candidates=rows)
        else:
            audit['candidates'] = [r['action'] for r in rows]
    if winner == 0:
        return baseline, [*trace, audit], hidden
    plans = []
    for i, (row, goal_index) in enumerate(zip(rows, step.goal_indices.tolist())):
        goal = goals[goal_index]
        plan = action_row(goal, row['action'], row.get('route', row['action']['verb']), row.get('target') or 'self')
        receipt, settlement, value = result['candidates'][i].tolist()
        plan.update(evidence=list(row.get('evidence_refs', ())), domain=row.get('domain', plan['domain']),
                    family=row.get('family', 'joint'), feasibility='immediate',
                    steps=row.get('steps', [row['action']]),
                    first_action_at=context['observation']['at'], score=float(scores[i]),
                    prediction=dict(receipt_logit=receipt, settlement_logit=settlement, personal_value=value))
        plans.append(plan)
    selected, stages = rebind_selection(plans, winner, goals, result['goals'].tolist(),
                                        baseline=baseline, plan_inputs=baseline.get('plan_inputs'))
    return selected, [*stages, audit], hidden


class MindRuntime(parent.MindRuntime):
    def _decide(self, actor):
        inherited = next((policy for attr, policy in parent.INHERITED if hasattr(self.scorer, attr)),
                         inherited_default)
        policy = partial(choose, inherited=inherited)
        return decide(self, actor, policy)

    def checkpoint(self):
        return dict(super().checkpoint(), schema=SCHEMA, execution_driver=binding())

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != SCHEMA or saved.get('execution_driver') != binding():
            raise ValueError('invalid joint policy checkpoint binding')
        return super().restore(dict(saved, schema=parent.SCHEMA, execution_driver=parent.binding()), scorer)
