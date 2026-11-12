"""Rank private guild shelter actions against the existing decision."""
import torch
from torch import nn

from prototype.shared_world.organization_shelter_v64 import options
from prototype.shared_world.private_information_v64 import options as information_options

from .private_information_choice_v64 import features as information_features
from .policy_v56 import action_row
from .policy_v63 import rebind_selection
from .policy_v64_aid import choose as inherited


ROLES = ('org_shelter_contribute', 'org_shelter_request', 'org_shelter_assign',
         'accept', 'decline', 'org_shelter_end')


def features(view, mind, option):
    action = option['action']
    role = action['terms'].get('decision', action['verb'])
    layer = view['organization_shelter_v64']
    values, traits = mind['values'], mind['traits']
    facts = [1., *(values.get(key, 50) / 100 for key in ('reciprocity', 'survival', 'affiliation', 'autonomy')),
             traits.get('caution', 50) / 100,
             float(any(c['status'] == 'invited' for c in view['life_v60']['contests'])),
             float(bool(view['life_v60']['busy'])), min(1., (layer['budget'] or {}).get('available', 0) / 4)]
    return [value if role == verb else 0. for verb in ROLES for value in facts]


class ShelterRanker(nn.Module):
    def __init__(self):
        super().__init__()
        self.value = nn.Linear(9*len(ROLES), 1, bias=False)
        nn.init.zeros_(self.value.weight)

    def forward(self, batch):
        return self.value(batch).squeeze(-1)


def choose(context, mind, brain, scorer, **flags):
    baseline, trace, hidden = inherited(context, mind, brain, scorer, **flags)
    if not flags['new_interactions'] or flags['neutral_control']:
        return baseline, trace, hidden
    view = context['observation']
    candidates, scores = [], []
    for model, build, feature in (
        (getattr(scorer, 'shelter_model', None), options, features),
        (getattr(scorer, 'information_model', None), information_options, information_features),
    ):
        if model is None:
            continue
        rows = build(view)
        if not rows:
            continue
        with torch.inference_mode():
            scores.extend(model(torch.tensor([feature(view, mind.state, row) for row in rows],
                                             device=scorer.device, dtype=torch.float32)).tolist())
        candidates.extend(rows)
    if not candidates:
        return baseline, trace, hidden
    winner = max(range(len(scores)), key=scores.__getitem__)
    audit = dict(stage='expansion_alternatives', baseline=baseline['action'],
                 options=[dict(action=row['action'], relative_value=v) for row, v in zip(candidates, scores)],
                 selected=winner if scores[winner] > 0. else None)
    if scores[winner] <= 0.:
        return baseline, [*trace, audit], hidden
    goals = {g['id']: g for g in mind.state['personal_goals']}
    goal = goals[baseline['goal_id']]
    recovery = next((g for g in goals.values() if g['objective'] == 'recovery.restore'
                     and g['status'] not in ('completed', 'abandoned')), goal)
    selected_plan = next(p for p in baseline['plans_compared'] if p['selected'])
    plans = [dict(selected_plan, **{key: baseline[key] for key in
                    ('key', 'action', 'route', 'target', 'goal', 'goal_id', 'objective', 'domain')
                    if key not in selected_plan})]
    plans[0].update(score=0., evidence=selected_plan.get('evidence', []))
    for candidate, score in zip(candidates, scores):
        intent = recovery if candidate['action']['verb'] == 'org_shelter_request' else goal
        row = action_row(intent, candidate['action'], candidate['route'], candidate['target'])
        row.update(domain=candidate['domain'], family=('information' if candidate['domain'] == 'information'
                                                        else 'shelter'), feasibility='immediate',
                   evidence=candidate['evidence_refs'], steps=[candidate['action']],
                   first_action_at=view['at'], prediction=dict(relative_value=score), score=score)
        plans.append(row)
    purposes = list({row['goal_id']: goals[row['goal_id']] for row in plans}.values())
    picked, steps = rebind_selection(plans, winner+1, purposes, [0.] * len(purposes),
                                     baseline=baseline, plan_inputs=baseline.get('plan_inputs'))
    return picked, [*steps, audit], hidden
