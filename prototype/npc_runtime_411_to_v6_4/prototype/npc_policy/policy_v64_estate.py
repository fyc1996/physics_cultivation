"""Personal value of reading or responding to a received estate archive."""

import torch
from torch import nn

from prototype.shared_world.estate_commitments_v64 import options
from .policy_v56 import action_row
from .policy_v63 import rebind_selection
from .policy_v64_dispute import choose as dispute_choose


ROLES = ('estate_read_commitments', 'acknowledge', 'decline')
WIDTH = 10


def role(action):
    return action['terms'].get('decision', action['verb'])


def facts(view, person, candidate):
    terms = candidate['action']['terms']
    exposure = 0.
    unpaid_by_predecessor = 0.
    if 'obligation' in terms:
        record = next(row for row in view['estate_commitments_v64']['records'] if row['will'] == terms['will'])
        entry = next(row for row in record['commitments'] if row['id'] == terms['obligation'])
        exposure = min(1., entry['remaining'] / 12.)
        unpaid_by_predecessor = float(entry['debtor'] == record['inherited_from'])
    return [1., float(bool(view.get('active_work') or view['life_v60']['busy'])),
            exposure, unpaid_by_predecessor,
            *(person['traits'][key] / 100 for key in ('caution', 'patience', 'resentment')),
            *(person['values'][key] / 100 for key in ('integrity', 'autonomy', 'reciprocity'))]


def features(view, person, candidate):
    inputs = facts(view, person, candidate)
    return [value if name == role(candidate['action']) else 0. for name in ROLES for value in inputs]


class EstateRanker(nn.Module):
    def __init__(self):
        super().__init__()
        self.value = nn.Linear(WIDTH * len(ROLES), 1, bias=False)
        nn.init.zeros_(self.value.weight)

    def forward(self, batch):
        return self.value(batch).squeeze(-1)


def choose(context, mind, brain, scorer, **flags):
    baseline, trace, hidden = dispute_choose(context, mind, brain, scorer, **flags)
    if not flags['new_interactions'] or flags['neutral_control']:
        return baseline, trace, hidden
    view = context['observation']
    available = options(view)
    if not available:
        return baseline, trace, hidden
    with torch.inference_mode():
        values = scorer.estate_model(torch.tensor([features(view, mind.state, row) for row in available],
                                                  device=scorer.device, dtype=torch.float32)).tolist()
    winner = max(range(len(available)), key=values.__getitem__)
    audit = dict(stage='estate_alternatives', inherited=baseline['action'],
                 options=[dict(action=row['action'], relative_value=value)
                          for row, value in zip(available, values)],
                 selected=winner if values[winner] > 0. else None)
    if values[winner] <= 0.:
        return baseline, [*trace, audit], hidden
    goals = {goal['id']: goal for goal in mind.state['personal_goals']}
    inherited_goal = goals[baseline['goal_id']]
    goal = next((goal for goal in goals.values() if goal['objective'] == 'agreement.resolve'
                 and goal['status'] not in ('completed', 'abandoned')), inherited_goal)
    original = next(plan for plan in baseline['plans_compared'] if plan['selected'])
    retained = dict(baseline, **{key: value for key, value in original.items() if key not in baseline})
    plans = [dict(retained, score=0., evidence=original.get('evidence', []))]
    for candidate, score in zip(available, values):
        row = action_row(goal, candidate['action'], candidate['route'], candidate['target'])
        row.update(domain='estate', family='estate_commitments', feasibility='immediate',
                   evidence=candidate['evidence_refs'], steps=[candidate['action']],
                   first_action_at=view['at'], prediction=dict(relative_value=score), score=score)
        plans.append(row)
    purposes = list({row['goal_id']: goals[row['goal_id']] for row in plans}.values())
    picked, steps = rebind_selection(plans, winner+1, purposes, [0.] * len(purposes), baseline=baseline,
                                     plan_inputs=baseline.get('plan_inputs'))
    return picked, [*steps, audit], hidden
