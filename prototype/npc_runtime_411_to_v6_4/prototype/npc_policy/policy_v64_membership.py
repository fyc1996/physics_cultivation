"""Private features and a compact ranking head for guild invitations."""
import torch
from torch import nn


ROLES = ('org_membership_invite', 'accept', 'decline')
VALUES = ('affiliation', 'autonomy', 'reciprocity')
TRAITS = ('sociability', 'caution')


def role(action):
    return action['terms']['decision'] if action['verb'] == 'org_membership_reply' else action['verb']


def features(view, state, row):
    kind = role(row['action'])
    target = row['target']
    relationship = view.get('relationships_v64', {}).get('peers', {}).get(target, {})
    attempts = [r for r in view['organization_membership_v64']['invitations']
                if target in (r['steward'], r['to']) and r['status'] in ('declined', 'expired', 'unavailable')
                and r['due'] > view['at'] - 3600]
    fields = [
        1., float(relationship.get('relationship') == 'friendship'),
        min(len(attempts), 2) / 2, float(bool(view.get('life_v60', {}).get('busy'))),
    ]
    fields += [state[field].get(key, 50) / 100
               for field, keys in (('values', VALUES), ('traits', TRAITS)) for key in keys]
    return [value if kind == label else 0. for label in ROLES for value in fields]


class MembershipRanker(nn.Module):
    def __init__(self):
        super().__init__()
        self.value = nn.Linear(len(ROLES) * (4 + len(VALUES) + len(TRAITS)), 1, bias=False)
        nn.init.zeros_(self.value.weight)

    def forward(self, inputs):
        return self.value(inputs).squeeze(-1)


def predict(model, view, state, choices, device):
    with torch.inference_mode():
        return model(torch.tensor([features(view, state, row) for row in choices],
                                  device=device, dtype=torch.float32)).tolist()
