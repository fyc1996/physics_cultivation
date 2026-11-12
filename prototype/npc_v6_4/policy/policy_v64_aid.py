"""Compare privately known organization aid options with the inherited plan."""
from math import log1p

import torch
from torch import nn

from prototype.shared_world import organization_aid_v64 as aid
from prototype.shared_world import organization_membership_v64 as membership

from . import policy_v64 as parent
from . import policy_v64_membership as membership_rank
from .mind_v5 import TRAITS, VALUES
from .policy_v56 import action_row
from .policy_v63 import rebind_selection


ROLES = ('org_aid_request', 'org_aid_fund', 'org_aid_offer', 'org_aid_decline',
         'accept', 'decline')


def role(action):
    return action['terms']['decision'] if action['verb'] == 'social_respond' else action['verb']


def features(view, state, row):
    action, target = row['action'], row['target']
    kind = role(action)
    terms = action['terms']
    layer = view['organization_aid_v64']
    req = next((r for r in layer['requests'] if r['id'] in row['evidence_refs']), {})
    amount = terms.get('amount', req.get('granted', 0))
    budget = layer['budget'] or {}
    relation = view.get('relationships_v64', {}).get('peers', {}).get(target, {})
    if kind == 'org_aid_fund':
        proposal = next((p for p in view.get('interactions', {}).get('proposals', ())
                         if p['id'] == terms['proposal']), None)
        amount = proposal['terms']['amount'] if proposal else 0
    recent = [r for r in layer['requests'] if r['member'] == view['actor'] and r['steward'] == target
              and r['status'] in ('declined', 'expired', 'unavailable', 'withdrawn')
              and r['due'] > view['at'] - 3600]
    office_experience = [e for e in layer['events'] if e['other'] == target or e['actor'] == target]
    duration = max(0, req.get('due', view['at'] + terms.get('seconds', 0)) - view['at'])
    goal = 'resources.money' if kind in ('org_aid_request', 'accept', 'decline') else 'organization.belong'
    active = any(g['objective'] == goal and g['status'] not in ('completed', 'abandoned')
                 for g in state.get('personal_goals', ()))
    numeric = [
        min(view['self']['money'], 100) / 100,
        min(amount, 50) / 50, min(req.get('amount', 0), 50) / 50,
        min(budget.get('available', 0), 100) / 100,
        min(duration, 7200) / 7200, min(len(recent), 3) / 3,
        min(log1p(len(office_experience)), 3) / 3,
        float(bool(view.get('life_v60', {}).get('busy'))),
        float(relation.get('relationship') == 'friendship'), float(active),
    ]
    return [float(kind == option) for option in ROLES] + numeric + [
        state[field].get(key, 50) / 100 for field, keys in (('traits', TRAITS), ('values', VALUES)) for key in keys
    ]


class AidRanker(nn.Module):
    """Small private-state ranking head trained independently of v6.4 weights."""
    def __init__(self):
        super().__init__()
        self.hidden = nn.Linear(len(ROLES) + 10 + len(TRAITS) + len(VALUES), 32)
        self.value = nn.Linear(32, 1)
        nn.init.zeros_(self.value.weight)
        nn.init.zeros_(self.value.bias)

    def forward(self, inputs):
        return self.value(self.hidden(inputs).tanh()).squeeze(-1)


def choose(context, mind, brain, scorer, **flags):
    baseline, trace, hidden = parent.choose(context, mind, brain, scorer, **flags)
    if not flags['new_interactions'] or flags['neutral_control']:
        return baseline, trace, hidden
    view = context['observation']
    ranker = getattr(scorer, 'aid_model', None)
    invitations = getattr(scorer, 'membership_model', None)
    choices = aid.options(view) if ranker is not None else []
    scores = []
    if choices:
        with torch.inference_mode():
            scores = ranker(torch.tensor([features(view, mind.state, row) for row in choices],
                                         device=scorer.device, dtype=torch.float32)).tolist()
    if invitations is not None:
        membership_choices = membership.options(view)
        if membership_choices:
            scores.extend(membership_rank.predict(invitations, view, mind.state, membership_choices, scorer.device))
            choices.extend(membership_choices)
    if not choices:
        return baseline, trace, hidden
    alternatives = [dict(action=row['action'], relative_value=score, target=row['target'])
                    for row, score in zip(choices, scores)]
    winner = max(range(len(choices)), key=scores.__getitem__)
    audit = dict(stage='organization_alternatives', baseline=baseline['action'],
                 options=alternatives, selected=winner if scores[winner] > 0 else None)
    if scores[winner] <= 0 or choices[winner]['action'] == baseline['action']:
        return baseline, [*trace, audit], hidden

    goals = {g['id']: g for g in mind.state['personal_goals']}
    prior_goal = goals[baseline['goal_id']]
    selected_plan = next(p for p in baseline['plans_compared'] if p['selected'])
    plans = [dict(selected_plan, **{key: baseline[key] for key in
                                  ('key', 'action', 'route', 'target', 'goal', 'goal_id', 'objective', 'domain')
                                  if key not in selected_plan})]
    plans[0].update(score=0., evidence=selected_plan.get('evidence', []))
    for option, score in zip(choices, scores):
        action = option['action']
        objective = ('resources.money' if role(action) in ('org_aid_request', 'accept', 'decline')
                     else 'organization.belong')
        goal = next((g for g in goals.values() if g['objective'] == objective
                     and g['status'] not in ('completed', 'abandoned')), prior_goal)
        plan = action_row(goal, action, option['route'], option['target'])
        plan.update(domain='organization', family='organization', feasibility='immediate',
                    steps=[action], evidence=option['evidence_refs'], first_action_at=view['at'],
                    score=score, prediction=dict(relative_value=score))
        plans.append(plan)
    purposes = [goals[key] for key in dict.fromkeys(p['goal_id'] for p in plans)]
    selection, steps = rebind_selection(plans, winner + 1, purposes, [0.] * len(purposes),
                                        baseline=baseline, plan_inputs=baseline.get('plan_inputs'))
    return selection, [*steps, audit], hidden
