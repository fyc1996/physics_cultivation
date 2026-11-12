"""Learn whether to fund, approve or accept an organization cash grant."""
import torch
from torch import nn

from prototype.shared_world.organization_cash_v64 import options
from .policy_v56 import action_row
from .policy_v63 import rebind_selection
from .policy_v64_expansion import choose as inherited


ROLES = ('org_cash_deposit', 'org_cash_offer', 'accept', 'decline')
WIDTH = 10


def role(action):
    return action['terms'].get('decision', action['verb'])


def facts(view, mind, candidate):
    layer = view['organization_cash_v64']
    action, peer = candidate['action'], candidate['target']
    terms = action['terms']
    grant = next((r for r in layer['grants'] if r['id'] == terms.get('proposal')), {})
    demand = any(r['member'] == peer and r['status'] == 'requested'
                 for r in view['organization_aid_v64']['requests'])
    served = any(r['to'] == peer and r['status'] in ('paid', 'open', 'declined') and r['due'] >= view['at']
                 for r in layer['grants'])
    return [1., *(mind['values'][key]/100 for key in ('affiliation', 'reciprocity', 'autonomy')),
            min(100, view['self']['money']-layer['restricted'])/100,
            min(10, terms.get('amount', grant.get('amount', 0)))/10, float(demand), float(served),
            min(20, layer['restricted'])/20, float(bool(view['life_v60']['busy']))]


def features(view, mind, candidate):
    values = facts(view, mind, candidate)
    return [value if arm == role(candidate['action']) else 0. for arm in ROLES for value in values]


class CashRanker(nn.Module):
    def __init__(self):
        super().__init__()
        self.value = nn.Linear(WIDTH*len(ROLES), 1, bias=False)
        nn.init.zeros_(self.value.weight)

    def forward(self, batch):
        return self.value(batch).squeeze(-1)


def choose(context, mind, brain, scorer, **flags):
    prior, trace, hidden = inherited(context, mind, brain, scorer, **flags)
    if not flags['new_interactions'] or flags['neutral_control']:
        return prior, trace, hidden
    view = context['observation']
    rows = options(view)
    if not rows:
        return prior, trace, hidden
    with torch.inference_mode():
        scores = scorer.cash_model(torch.tensor([features(view, mind.state, row) for row in rows],
                                                 device=scorer.device, dtype=torch.float32)).tolist()
    winner = max(range(len(rows)), key=scores.__getitem__)
    audit = dict(stage='organization_cash_alternatives', inherited=prior['action'],
                 options=[dict(action=row['action'], relative_value=value) for row, value in zip(rows, scores)],
                 selected=winner if scores[winner] > 0. else None)
    if scores[winner] <= 0. or rows[winner]['action'] == prior['action']:
        return prior, [*trace, audit], hidden
    goals = {g['id']: g for g in mind.state['personal_goals']}
    inherited_goal = goals[prior['goal_id']]
    purpose = next((goal for goal in goals.values() if goal['objective'] == 'organization.belong'
                    and goal['status'] not in ('completed', 'abandoned')), inherited_goal)
    item = next(p for p in prior['plans_compared'] if p['selected'])
    plans = [dict(item, **{key: prior[key] for key in (
        'key', 'action', 'route', 'target', 'goal', 'goal_id', 'objective', 'domain') if key not in item})]
    plans[0].update(score=0., evidence=item.get('evidence', []))
    for option, value in zip(rows, scores):
        row = action_row(purpose, option['action'], option['route'], option['target'])
        row.update(domain='organization', family='organization_cash', feasibility='immediate',
                   evidence=option['evidence_refs'], steps=[option['action']], first_action_at=view['at'],
                   prediction=dict(relative_value=value), score=value)
        plans.append(row)
    purposes = list({row['goal_id']: goals[row['goal_id']] for row in plans}.values())
    picked, steps = rebind_selection(plans, winner+1, purposes, [0.]*len(purposes), baseline=prior,
                                     plan_inputs=prior.get('plan_inputs'))
    return picked, [*steps, audit], hidden
