"""Compare feasible lesson commitments against the inherited decision."""

import torch
from torch import nn

from . import teaching_v63
from .policy_v56 import action_row
from .policy_v63 import rebind_selection
from .policy_v64_estate import choose as inherited_choose


WIDTH = 12


def alternatives(view, mind):
    agreements = {row['id']: row for row in view.get('society', {}).get('agreements', ())
                  if row['kind'] == 'teaching' and row['status'] in ('accepted', 'waiting')
                  and view['actor'] not in row['ready']}
    if not agreements:
        return
    for row in teaching_v63.candidates(view, mind):
        action = row['action']
        if action['verb'] not in ('society_work', 'travel'):
            continue
        agreement = next((agreements[key] for key in row['evidence_refs'] if key in agreements), None)
        if agreement is None:
            continue
        plan = teaching_v63.assess(view, mind, row)
        if plan and plan['feasibility'] != 'blocked':
            yield row, plan, agreement


def features(view, mind, alternative):
    row, plan, agreement = alternative
    terms = agreement['terms']
    age = min(1., max(0, view['at'] - agreement['created']) / 3600)
    tradeoffs = plan.get('tradeoffs', {})
    ready = row['target'] in agreement['ready']
    return [1., float(ready), float(row['action']['verb'] == 'travel'), age,
            min(1., terms['fee'] / 32), float(terms['teacher'] == view['actor']),
            float(bool(tradeoffs.get('cash_shortfall'))), min(1., terms['seconds'] / 7200),
            mind.state['values']['integrity'] / 100, mind.state['values']['wealth'] / 100,
            mind.state['values']['cultivation'] / 100, float(soft_retry(view, mind, row))]


def soft_retry(view, mind, row):
    for episode in reversed(mind.state.get('episodes', ())):
        if episode.get('action') == row['action']:
            return episode.get('accepted') is False and view['at'] - episode['at'] < 600
    return False


class CommitmentRanker(nn.Module):
    def __init__(self):
        super().__init__()
        self.value = nn.Linear(WIDTH, 1)
        nn.init.zeros_(self.value.weight)
        nn.init.zeros_(self.value.bias)

    def forward(self, batch):
        return self.value(batch).squeeze(-1)


def choose(context, mind, brain, scorer, **flags):
    inherited, trace, hidden = inherited_choose(context, mind, brain, scorer, **flags)
    if not flags['new_interactions'] or flags['neutral_control']:
        return inherited, trace, hidden
    view = context['observation']
    possible = list(alternatives(view, mind))
    if not possible:
        return inherited, trace, hidden
    with torch.inference_mode():
        values = scorer.commitment_model(torch.tensor([features(view, mind, alt) for alt in possible],
                                                       device=scorer.device, dtype=torch.float32)).tolist()
    index = max(range(len(possible)), key=values.__getitem__)
    row, plan, agreement = possible[index]
    audit = dict(stage='commitment_alternatives', inherited=inherited['action'],
                 options=[dict(action=candidate[0]['action'], agreement=candidate[2]['id'], value=value)
                          for candidate, value in zip(possible, values)],
                 selected=index if values[index] > 0. else None)
    if values[index] <= 0. or inherited['action'] == row['action']:
        return inherited, [*trace, audit], hidden
    goals = {goal['id']: goal for goal in mind.state['personal_goals']}
    old_goal = goals[inherited['goal_id']]
    goal = next((goal for goal in goals.values() if goal['objective'] == row['objective']
                 and goal['status'] not in ('completed', 'abandoned')), old_goal)
    original = next(p for p in inherited['plans_compared'] if p['selected'])
    retained = dict(inherited, **{key: value for key, value in original.items() if key not in inherited})
    retained.update(score=0., evidence=original.get('evidence', []))
    selected = action_row(goal, row['action'], row['route'], row['target'])
    selected.update(domain='cooperation', family='teaching', feasibility=plan['feasibility'],
                    evidence=plan['evidence'], steps=plan['steps'], first_action_at=view['at'],
                    prediction=dict(relative_value=values[index], agreement=agreement['id']), score=values[index])
    purposes = list({plan['goal_id']: goals[plan['goal_id']] for plan in (retained, selected)}.values())
    result, stages = rebind_selection([retained, selected], 1, purposes, [0.] * len(purposes),
                                      baseline=inherited, plan_inputs=inherited.get('plan_inputs'))
    return result, [*stages, audit], hidden
