"""Generate integer terms for known command bindings from a private observation."""

from copy import deepcopy
from dataclasses import dataclass
from math import expm1, log1p

import torch
from torch import nn
from torch.nn import functional as F

from .bound_policy_v64 import PersonalBindings
from .decoder_v64 import ParameterDecoder
from .mind_v5 import digest
from .policy_v64 import vector


SCHEMA = 'v64-numeric-terms/1'
REGISTRY = {
    'lesson_propose_slot': (('delay', 60, 14400), ('window', 300, 3600)),
    'lesson_counter_slot': (('delay', 60, 14400), ('window', 300, 3600)),
    'research_propose': (('minimum', 1, 12),),
    'evacuation_request': (('seconds', 600, 86400),),
    'care_request': (('seconds', 600, 1209600),),
    'station_pass_seek': (('seconds', 300, 900),),
    'outpost_deploy': (('seconds', 900, 86400),),
    'outpost_request': (('quantity', 1, 2),),
    'field_propose': (('seconds', 600, 172800), ('capacity', 1, 16)),
    'commission_deliver': (('quantity', 1, 1000),),
}
FIELDS = tuple(dict.fromkeys(field for rules in REGISTRY.values() for field, _, _ in rules))
TIME_FIELDS = {'delay', 'window', 'seconds'}


@dataclass
class Source:
    row: dict
    bounds: tuple
    features: list
    forbidden: tuple = ()


def lookup(rows, ref):
    return next((r for r in rows if r.get('id') == ref), {})


def sources(view, mind, rows):
    """Take eligible target/binding choices from the native menu; only vary registered fields."""
    result = {}
    memory = PersonalBindings(view, mind)
    for row in rows:
        original = row['action']
        verb, terms = original['verb'], original['terms']
        rules = REGISTRY.get(verb)
        if not rules or any(type(terms.get(key)) is not int for key, _, _ in rules):
            continue
        blueprint = {k: v for k, v in terms.items() if k not in {key for key, _, _ in rules}}
        key = digest((verb, blueprint))
        if key in result:
            continue
        now, caps, forbidden = view['at'], {}, ()
        if verb == 'lesson_counter_slot':
            slot = lookup(view['lesson_appointments_v64']['slots'], terms['slot'])
            if not slot or slot['version'] != terms['version']:
                continue
            forbidden = (slot['start']-now, slot['end']-slot['start'])
        if verb in ('outpost_deploy', 'field_propose'):
            group = lookup(view.get('local_station_v64', {}).get('groups', ()), terms['station'])
            if type(group.get('funded_until')) is int:
                caps['seconds'] = group['funded_until']-now
        if verb == 'station_pass_seek':
            access = view['field_stewardship_v64']['district_access']
            dates = [r['until'] for r in access.values() if r['charter'] == terms['charter']]
            if dates:
                caps['seconds'] = min(dates)-now
        if verb == 'commission_deliver':
            order = lookup(view.get('commissions', ()), terms['order'])
            lot = lookup(view.get('inventory', ()), terms['lot'])
            if not order or not lot:
                continue
            caps['quantity'] = min(lot['quantity'], order['quantity']-order['delivered'])
        bounds = tuple((name, low, min(high, caps.get(name, high))) for name, low, high in rules)
        if any(low > high for _, low, high in bounds):
            continue
        slotless = dict(row, action=dict(verb=verb, terms=blueprint))
        features = memory.fields(slotless)
        for name in ('wealth', 'cultivation', 'reciprocity', 'survival', 'autonomy'):
            features.append((f'numeric.{name}', mind.state['values'][name]/100.))
        result[key] = Source(row, bounds, vector(features), forbidden)
    return list(result.values())


class NumericDecoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.binding = nn.Linear(64, 64)
        self.context = nn.Linear(96, 64, bias=False)
        self.fields = nn.Embedding(len(FIELDS), 64)
        self.range = nn.Linear(2, 64, bias=False)
        self.readout = nn.Linear(64, 2)
        self.revise = nn.GRUCell(1, 64)

    def initial(self, context, source):
        return (self.context(context.reshape(-1)) + self.binding(context.new_tensor(source.features))).tanh()

    def distribution(self, state, key, low, high):
        limits = state.new_tensor([log1p(low)/14, log1p(high)/14])
        raw = self.readout((state + self.fields.weight[FIELDS.index(key)] + self.range(limits)).tanh())
        return raw[0].sigmoid(), F.softplus(raw[1]) + .016

    @staticmethod
    def normalize(key, value, low, high):
        if low == high:
            return 0.
        if key in TIME_FIELDS:
            return (log1p(value)-log1p(low))/(log1p(high)-log1p(low))
        return (value-low)/(high-low)

    def next_state(self, state, key, value, low, high):
        return self.revise(state.new_tensor([self.normalize(key, value, low, high)]), state)

    def log_prob(self, key, value, low, high, mean, scale):
        if key not in TIME_FIELDS or low == high:
            return ParameterDecoder._integer_log_prob(value, low, high, mean, scale)
        left = self.normalize(key, max(low, value-.5), low, high)
        right = self.normalize(key, min(high, value+.5), low, high)
        mean, scale = mean.double(), scale.double()
        mass = torch.sigmoid((right-mean)/scale) - torch.sigmoid((left-mean)/scale)
        total = torch.sigmoid((1-mean)/scale) - torch.sigmoid(-mean/scale)
        return (mass.clamp_min(1e-30).log()-total.clamp_min(1e-30).log()).float()

    def proposal(self, context, source):
        state = self.initial(context, source)
        terms = deepcopy(source.row['action']['terms'])
        proposed = []
        for key, low, high in source.bounds:
            mean, _ = self.distribution(state, key, low, high)
            position = float(mean.detach())
            value = (round(expm1(log1p(low)+position*(log1p(high)-log1p(low))))
                     if key in TIME_FIELDS else low + round(position*(high-low)))
            value = max(low, min(high, value))
            proposed.append(value)
            terms[key] = value
            state = self.next_state(state, key, value, low, high)
        if tuple(proposed) == source.forbidden:
            return None
        action = dict(verb=source.row['action']['verb'], terms=terms)
        return dict(source.row, key=digest(action), action=action)

    def loss(self, context, source, action):
        state = self.initial(context, source)
        losses, values = [], []
        for key, low, high in source.bounds:
            value = action['terms'][key]
            if type(value) is not int or not low <= value <= high:
                raise ValueError('observed term outside known bounds')
            values.append(value)
            mean, scale = self.distribution(state, key, low, high)
            losses.append(-self.log_prob(key, value, low, high, mean, scale))
            state = self.next_state(state, key, value, low, high)
        if tuple(values) == source.forbidden:
            raise ValueError('observed terms leave the existing proposal unchanged')
        return torch.stack(losses).mean()
