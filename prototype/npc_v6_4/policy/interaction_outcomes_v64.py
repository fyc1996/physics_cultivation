"""A shared, optional immediate-outcome predictor for v6.4 commands."""

import json
from hashlib import sha256
from pathlib import Path

import torch
from torch import nn

from .policy_v64 import action_fields, vector


HORIZON = 900
SCHEMA = 'v64-interaction-outcomes/1'
LABELS = ('command_accepted', 'settlement_within_900s')
WIDTH = 160


class OutcomeHead(nn.Module):
    def __init__(self):
        super().__init__()
        self.layers = nn.Sequential(nn.Linear(WIDTH, 64), nn.SiLU(), nn.Linear(64, len(LABELS)))

    def forward(self, features):
        return self.layers(features)


def features(context, mind, brain, scorer, action):
    view = context['observation']
    goals = [g for g in mind.state['personal_goals'] if g['status'] not in ('completed', 'abandoned')]
    with torch.inference_mode():
        latent, _, _ = scorer.context(view, mind, brain, goals or mind.state['personal_goals'])
    fields = action_fields(action)
    fields.extend([
        ('location', view['society']['location']),
        ('wounded', float(view['backlash_present'])),
        ('busy', float(bool(view.get('active_work') or view['society']['jobs']))),
        ('knows_recovery', float(view['self']['recovery_learned'])),
    ])
    for layer in ('lesson_appointments_v64', 'research_v64', 'evacuation_v64', 'assisted_recovery_v64',
                  'station_pass_v64', 'outposts_v64'):
        for key in ('slots', 'trials', 'cases', 'assignments', 'requests', 'directory'):
            for status in sorted({row.get('status', 'visible') for row in view[layer].get(key, ())}):
                fields.append((layer, f'{key}.{status}'))
    encoded = latent.detach().reshape(-1).cpu().tolist() + vector(fields)
    if len(encoded) != WIDTH:
        raise ValueError('unexpected v6.4 outcome feature width')
    return encoded


def load(path, *, parent, driver):
    path = Path(path)
    manifest = json.loads(path.read_text(encoding='utf-8'))
    weights = path.with_name('weights.pt')
    expected = dict(schema=SCHEMA, parent=parent, driver=driver, width=WIDTH, horizon=HORIZON,
                    implementation=sha256(Path(__file__).read_bytes()).hexdigest(),
                    labels=list(LABELS), weights=sha256(weights.read_bytes()).hexdigest())
    if any(manifest.get(key) != value for key, value in expected.items()):
        raise ValueError('v6.4 outcome weights binding mismatch')
    model = OutcomeHead()
    model.load_state_dict(torch.load(weights, weights_only=True, map_location='cpu'))
    return model.eval()
