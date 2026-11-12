"""Score whom to inform and how to attribute personally known evidence."""
import torch
from torch import nn

from prototype.shared_world.private_information_v64 import CLAIM


ROLES = ('source', 'anonymous', 'report-source', 'report-anonymous', 'expose')
FEATURE_WIDTH = 10


def role(action):
    verb, terms = action['verb'], action['terms']
    if verb == 'social_expose':
        return 'expose'
    mode = terms['attribution']
    return 'report-' + mode if verb == 'social_report' else mode


def facts(view, state, row):
    actor, target = view['actor'], row['target']
    subject_evidence = {}
    for entry in (*view.get('interactions', {}).get('evidence', ()),
                  *view.get('social_rules', {}).get('disclosures', ())):
        subject_evidence[entry['id']] = entry
    for event in view.get('private_information', {}).get('events', ()):
        if event['other'] == actor and 'evidence' in event['result']:
            subject_evidence[event['result']['id']] = event['result']['evidence']
    sample = subject_evidence[row['evidence_refs'][0]]
    friend = view.get('relationships_v64', {}).get('peers', {}).get(target, {}).get('relationship') == 'friendship'
    dealings = any(target in (p.get('from'), p.get('to'), p.get('author'), p.get('responder'))
                   for p in view.get('interactions', {}).get('proposals', ()))
    return [1., float(sample['source'] != CLAIM), float(sample['subject'] == target),
            float(friend), float(dealings), min(max(view['at'] - sample['at'], 0) / 3600, 1.),
            state['values']['integrity'] / 100, state['values']['reciprocity'] / 100,
            state['traits']['caution'] / 100, state['traits']['sociability'] / 100]


def features(view, state, row):
    values = facts(view, state, row)
    choice = role(row['action'])
    return [v if arm == choice else 0. for arm in ROLES for v in values]


class InformationRanker(nn.Module):
    def __init__(self):
        super().__init__()
        self.value = nn.Linear(FEATURE_WIDTH*len(ROLES), 1, bias=False)
        nn.init.zeros_(self.value.weight)

    def forward(self, inputs):
        return self.value(inputs).squeeze(-1)
