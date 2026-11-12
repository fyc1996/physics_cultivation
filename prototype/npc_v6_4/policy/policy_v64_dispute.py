"""Trainable dispute choices over a voluntary native game truce."""
import torch
from torch import nn

from prototype.shared_world.dispute_truce_v64 import options
from .policy_v56 import action_row
from .policy_v63 import rebind_selection
from .policy_v64_cash import choose as cash_choose
from .policy_v64_expansion import choose as expansion_choose
from .policy_v64_regional_market import choose as market_choose


ROLES = ('dispute_offer_truce', 'accept', 'decline', 'dispute_end_truce')
WIDTH = 9


def role(action):
    return action['terms'].get('decision', action['verb'])


def facts(view, mind, candidate):
    peer = candidate['target']
    flags = view['life_v60']['contests']
    pending = any(peer in c['players'] and c['status'] == 'invited' for c in flags)
    older = any(peer in (truce['author'], truce['recipient'])
                and truce['status'] in ('declined', 'withdrawn')
                and view['at'] <= truce['expires']+600 for truce in view['dispute_truce_v64']['truces'])
    return [1., float(pending), float(older),
            *(mind['traits'][key]/100 for key in ('caution', 'assertiveness', 'resentment')),
            *(mind['values'][key]/100 for key in ('integrity', 'autonomy', 'reciprocity'))]


def features(view, mind, candidate):
    values = facts(view, mind, candidate)
    return [value if name == role(candidate['action']) else 0. for name in ROLES for value in values]


class DisputeRanker(nn.Module):
    def __init__(self):
        super().__init__()
        self.value = nn.Linear(WIDTH*len(ROLES), 1, bias=False)
        nn.init.zeros_(self.value.weight)

    def forward(self, batch):
        return self.value(batch).squeeze(-1)


def choose(context, mind, brain, scorer, **flags):
    inherited = market_choose if hasattr(scorer, 'market_model') else (
        cash_choose if hasattr(scorer, 'cash_model') else expansion_choose)
    baseline, trace, hidden = inherited(context, mind, brain, scorer, **flags)
    if not flags['new_interactions'] or flags['neutral_control']:
        return baseline, trace, hidden
    view = context['observation']
    available = options(view)
    if not available:
        return baseline, trace, hidden
    with torch.inference_mode():
        values = scorer.dispute_model(torch.tensor([features(view, mind.state, row) for row in available],
                                                      device=scorer.device, dtype=torch.float32)).tolist()
    winner = max(range(len(available)), key=values.__getitem__)
    audit = dict(stage='dispute_alternatives', inherited=baseline['action'],
                 options=[dict(action=row['action'], relative_value=value)
                          for row, value in zip(available, values)],
                 selected=winner if values[winner] > 0. else None)
    if values[winner] <= 0.:
        return baseline, [*trace, audit], hidden
    goals = {g['id']: g for g in mind.state['personal_goals']}
    old_goal = goals[baseline['goal_id']]
    goal = next((g for g in goals.values() if g['objective'] == 'agreement.resolve'
                 and g['status'] not in ('completed', 'abandoned')), old_goal)
    original = next(p for p in baseline['plans_compared'] if p['selected'])
    plans = [dict(original, **{key: baseline[key] for key in (
        'key', 'action', 'route', 'target', 'goal', 'goal_id', 'objective', 'domain') if key not in original})]
    plans[0].update(score=0., evidence=original.get('evidence', []))
    for candidate, score in zip(available, values):
        row = action_row(goal, candidate['action'], candidate['route'], candidate['target'])
        row.update(domain='dispute', family='dispute_truce', feasibility='immediate',
                   evidence=candidate['evidence_refs'], steps=[candidate['action']],
                   first_action_at=view['at'], prediction=dict(relative_value=score), score=score)
        plans.append(row)
    purposes = list({row['goal_id']: goals[row['goal_id']] for row in plans}.values())
    picked, steps = rebind_selection(plans, winner+1, purposes, [0.]*len(purposes), baseline=baseline,
                                     plan_inputs=baseline.get('plan_inputs'))
    return picked, [*steps, audit], hidden
