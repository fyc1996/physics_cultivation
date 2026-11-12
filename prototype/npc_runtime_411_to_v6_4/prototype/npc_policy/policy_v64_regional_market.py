"""Compare local market opportunities with existing personal plans."""
import torch
from torch import nn

from prototype.shared_world.regional_trade_v64 import ITEM, options
from .policy_v56 import action_row
from .policy_v63 import rebind_selection
from .policy_v64_cash import choose as cash_policy
from .policy_v64_expansion import choose as expansion_policy


ROLES = ('outbound', 'permit', 'harvest', 'return', 'sell', 'buy')
WIDTH = 10


def facts(view, state, row):
    kind = row['market_role']
    terms = row['action']['terms']
    offer = next((entry for entry in view['offers'] if entry['id'] == terms.get('offer')), {})
    cash = view.get('organization_cash_v64', {})
    own_rice = sum(lot['quantity'] for lot in view['inventory'] if lot['item'] == ITEM)
    harvest = sum(lot['quantity'] for lot in view['regional_trade_v64']['harvests'])
    return [1., min(1., (view['self']['money']-cash.get('restricted', 0))/40.),
            min(1., own_rice/4.), min(1., harvest/4.),
            min(1., terms.get('price', offer.get('price', 0))/6.),
            float(bool(view['society']['skills'])), state['values']['wealth']/100,
            state['values']['cultivation']/100, state['traits']['caution']/100,
            float(kind == 'return' and not view['society']['sources'][0]['stock'])]


def features(view, state, option):
    values = facts(view, state, option)
    return [value if role == option['market_role'] else 0. for role in ROLES for value in values]


class MarketRanker(nn.Module):
    def __init__(self):
        super().__init__()
        self.value = nn.Linear(WIDTH*len(ROLES), 1, bias=False)
        nn.init.zeros_(self.value.weight)

    def forward(self, inputs):
        return self.value(inputs).squeeze(-1)


def choose(context, mind, brain, scorer, **flags):
    parent = cash_policy if hasattr(scorer, 'cash_model') else expansion_policy
    baseline, trace, hidden = parent(context, mind, brain, scorer, **flags)
    if not flags['new_interactions'] or flags['neutral_control']:
        return baseline, trace, hidden
    view = context['observation']
    candidates = options(view)
    if not candidates:
        return baseline, trace, hidden
    with torch.inference_mode():
        scores = scorer.market_model(torch.tensor([features(view, mind.state, row) for row in candidates],
                                                   device=scorer.device, dtype=torch.float32)).tolist()
    winner = max(range(len(scores)), key=scores.__getitem__)
    audit = dict(stage='regional_market_alternatives', baseline=baseline['action'],
                 options=[dict(action=row['action'], role=row['market_role'], relative_value=value)
                          for row, value in zip(candidates, scores)],
                 selected=winner if scores[winner] > 0. else None)
    if scores[winner] <= 0. or candidates[winner]['action'] == baseline['action']:
        return baseline, [*trace, audit], hidden
    goals = {g['id']: g for g in mind.state['personal_goals']}
    old_goal = goals[baseline['goal_id']]
    chosen_plan = next(p for p in baseline['plans_compared'] if p['selected'])
    plans = [dict(chosen_plan, **{key: baseline[key] for key in (
        'key', 'action', 'route', 'target', 'goal', 'goal_id', 'objective', 'domain') if key not in chosen_plan})]
    plans[0].update(score=0., evidence=chosen_plan.get('evidence', []))
    for candidate, score in zip(candidates, scores):
        goal = next((g for g in goals.values() if g['objective'] == candidate['objective']
                     and g['status'] not in ('completed', 'abandoned')), old_goal)
        row = action_row(goal, candidate['action'], candidate['route'], candidate['target'])
        row.update(domain='trade', family='regional_market', feasibility='immediate',
                   evidence=candidate['evidence_refs'], steps=[candidate['action']], first_action_at=view['at'],
                   prediction=dict(relative_value=score), score=score)
        plans.append(row)
    purposes = list({row['goal_id']: goals[row['goal_id']] for row in plans}.values())
    picked, steps = rebind_selection(plans, winner+1, purposes, [0.]*len(purposes),
                                     baseline=baseline, plan_inputs=baseline.get('plan_inputs'))
    return picked, [*steps, audit], hidden
