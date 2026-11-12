"""Score candidates with the private records their commands actually reference."""

from collections import defaultdict
import json
from hashlib import sha256
from pathlib import Path

import torch
from torch import nn

from .mind_v5 import digest
from .policy_v56 import action_row
from .policy_v63 import rebind_selection
from .policy_v64 import action_fields, vector


SCHEMA = 'v64-bound-policy/1'
WIDTH = 160
OUTPUTS = ('command_accepted', 'settlement_within_900s', 'personal_relative_value')
GROUPS = {
    'society': ('proposals', 'agreements', 'sources', 'organizations', 'jobs', 'places'),
    'interactions': ('proposals', 'obligations', 'evidence'),
    'lesson_appointments_v64': ('slots',),
    'research_v64': ('trials',),
    'evacuation_v64': ('cases',),
    'assisted_recovery_v64': ('cases',),
    'field_stewardship_v64': ('charters', 'appeals', 'transfers'),
    'station_pass_v64': ('cases', 'eligible'),
    'outposts_v64': ('assignments', 'directory', 'requests'),
    'local_station_v64': ('groups', 'directory', 'invitations', 'pacts'),
    'station_shelter_v64': ('requests',),
    'organization_aid_v64': ('requests',),
    'organization_membership_v64': ('invitations',),
    'organization_shelter_v64': ('requests',),
}
PROPERTIES = ('status', 'stage', 'kind', 'condition', 'place', 'destination', 'decision',
              'item', 'quantity', 'remaining', 'stock', 'funds', 'fee', 'amount',
              'seconds', 'minimum', 'together', 'capacity', 'version')
TIMES = ('start', 'end', 'due', 'until', 'reply_due', 'started', 'funded_until', 'pass_until', 'retry_after')
ROLES = ('author', 'applicant', 'patient', 'teacher', 'worker', 'helper', 'steward', 'reviewer',
         'sponsor', 'guest', 'buyer', 'seller', 'recipient', 'holder', 'responder', 'subject')
POINTERS = frozenset(('to', 'teacher', 'guard', 'station', 'from_station', 'to_station', 'organization',
                      'request', 'case', 'agreement', 'charter', 'post', 'slot', 'care', 'order', 'lot',
                      'proposal', 'obligation', 'transfer', 'evacuation', 'appeal', 'proof'))


def _term_references(terms, prefix='terms'):
    for key, value in sorted(terms.items()):
        path = f'{prefix}.{key}'
        if isinstance(value, dict):
            yield from _term_references(value, path)
        elif isinstance(value, str):
            yield value, path


def _typed_terms(terms, index):
    return {key: (_typed_terms(value, index) if isinstance(value, dict)
                  else '@reference' if isinstance(value, str) and (key in POINTERS or value in index)
                  else value) for key, value in terms.items()}


class BoundHead(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = nn.Sequential(nn.Linear(WIDTH, 64), nn.SiLU())
        self.consequences = nn.Linear(64, 2)
        self.value = nn.Linear(64, 1)
        for head in (self.consequences, self.value):
            nn.init.zeros_(head.weight)
            nn.init.zeros_(head.bias)

    def forward(self, features):
        encoded = self.encoder(features)
        return torch.cat((self.consequences(encoded), self.value(encoded)), dim=-1)


def load(path, *, parent, driver):
    path = Path(path)
    meta = json.loads(path.read_text(encoding='utf-8'))
    weights = path.with_name('weights.pt')
    expected = dict(schema=SCHEMA, parent=parent, driver=driver, width=WIDTH,
                    outputs=list(OUTPUTS), weights=sha256(weights.read_bytes()).hexdigest())
    if any(meta.get(key) != value for key, value in expected.items()):
        raise ValueError('bound policy weights do not match their parent or execution driver')
    head = BoundHead()
    head.load_state_dict(torch.load(weights, weights_only=True, map_location='cpu'))
    return head.eval()


class PersonalBindings:
    def __init__(self, view, mind):
        self.view, self.mind = view, mind
        self.index = defaultdict(list)
        for layer, names in GROUPS.items():
            for name in names:
                self._index(f'{layer}.{name}', (view.get(layer) or {}).get(name, ()))
        for layer in ('inventory', 'commissions', 'facility_reservations', 'facilities'):
            self._index(layer, view.get(layer, ()))
        access = view.get('field_stewardship_v64', {}).get('district_access', {})
        for key, row in access.items():
            self.index[key].append(('field_access', row))
            self.index[row['charter']].append(('field_access', row))

    def _index(self, kind, rows):
        if isinstance(rows, dict):
            rows = rows.values()
        for row in rows or ():
            if not isinstance(row, dict):
                continue
            ref = row.get('id', row.get('agreement'))
            if isinstance(ref, str):
                self.index[ref].append((kind, row))

    def fields(self, candidate):
        action = candidate['action']
        actor, now = self.view['actor'], self.view['at']
        target = candidate.get('target')
        values = {'self': actor, 'target': target}
        fields = action_fields(dict(verb=action['verb'], terms=_typed_terms(action['terms'], self.index)))
        fields.extend(action_fields(dict(verb='personal', terms=dict(
            location=self.view['society']['location'], wounded=int(self.view['backlash_present']),
            busy=int(bool(self.view.get('active_work') or self.view['society']['jobs'])),
            traits=self.mind.state.get('traits', {}), values=self.mind.state.get('values', {})))))
        references = {}
        for ref, path in _term_references(action['terms']):
            references.setdefault(ref, path)
        for ref in candidate.get('evidence_refs', ()):
            if isinstance(ref, str):
                references.setdefault(ref, 'evidence')
        for ref, path in references.items():
            records = self.index.get(ref, ())
            if not records and path.rsplit('.', 1)[-1] in POINTERS and ref != target:
                fields.append((f'{path}.observation', 'unknown'))
            for kind, record in records:
                prefix = f'{path}.{kind}'
                properties = {key: record[key] for key in PROPERTIES if key in record}
                for key in TIMES:
                    if type(record.get(key)) is int:
                        properties[key] = record[key] - now
                for key in ROLES:
                    if key in record:
                        properties[key] = next((role for role, person in values.items()
                                                if record[key] == person and person is not None), 'other')
                for key in ('allowed', 'requested'):
                    if type(record.get(key)) is bool:
                        properties[key] = int(record[key])
                fields.append((f'{path}.binding', kind))
                fields.extend((f'{prefix}.{name}', value) for name, value in
                              action_fields(dict(verb='record', terms=properties)) if name != 'verb')
        object_refs = references.keys() & self.index.keys()
        episodes = list(reversed(self.mind.state.get('episodes', ())))
        related = next((episode for episode in episodes if any(
            ref in object_refs for ref, _ in _term_references(episode.get('action', {}).get('terms', {})))), None)
        if related is None and target not in (None, 'self', actor):
            related = next((episode for episode in episodes if episode.get('target') == target), None)
        if related:
            terms = dict(age=max(0, now-related['at']), accepted=int(related.get('accepted') is True))
            fields.extend(action_fields(dict(verb='related_episode', terms=terms)))
        return fields


def features(context, mind, brain, scorer, candidates, goals):
    with torch.inference_mode():
        latent, _, _ = scorer.context(context['observation'], mind, brain, goals)
    bindings = PersonalBindings(context['observation'], mind)
    encoded = torch.tensor([vector(bindings.fields(row)) for row in candidates],
                           device=scorer.device, dtype=torch.float32)
    prefix = latent.detach().reshape(1, -1).expand(len(candidates), -1)
    result = torch.cat((prefix, encoded), dim=1)
    if result.shape[1] != WIDTH:
        raise ValueError('unexpected bound policy feature width')
    return result


def choose(context, mind, brain, scorer, *, menu, inherited, **flags):
    if not flags['new_interactions'] or flags['neutral_control']:
        return inherited(context, mind, brain, scorer, **flags)
    available, _ = menu(context, mind, new_interactions=True)
    baseline, trace, hidden = inherited(context, mind, brain, scorer, **flags)
    goals = mind.state['personal_goals']
    by_id = {g['id']: g for g in goals}
    old_goal = next(g for g in goals if g['id'] == baseline['goal_id'])
    live_goals = {g['objective']: g for g in goals if g['status'] not in ('completed', 'abandoned')}
    base = next(p for p in baseline['plans_compared'] if p['selected'])
    base = dict(base, **{k: v for k, v in baseline.items() if k not in base})
    legacy = {digest(p['action']): p for p in baseline['plans_compared']}
    base_key = digest(baseline['action'])
    nodes = {base_key: dict(base, evidence_refs=base.get('evidence', ()))}
    for key, row in legacy.items():
        if row.get('feasibility') != 'blocked' and (row.get('first_action_at') or 0) <= context['observation']['at']:
            nodes.setdefault(key, dict(row, evidence_refs=row.get('evidence', ())))
    for row in available:
        nodes[digest(row['action'])] = row
    wait = dict(verb='wait', terms=dict(seconds=300))
    nodes.setdefault(digest(wait), dict(action=wait, route='wait', objective=old_goal['objective'], target='self'))
    with torch.inference_mode():
        batch = features(context, mind, brain, scorer, list(nodes.values()), list(live_goals.values()) or [old_goal])
        predictions = scorer.bound_head(batch).cpu().tolist()
    rated = []
    for (key, row), (receipt, completion, value) in zip(nodes.items(), predictions):
        same = key == base_key
        inherited_plan = legacy.get(key)
        goal = old_goal if same else by_id.get(row.get('goal_id'), live_goals.get(row.get('objective'), old_goal))
        item = dict(base) if same else action_row(goal, row['action'], row['route'], row.get('target', 'self'))
        item.update(domain=row.get('domain', item['domain']), family=row.get('family', 'bound'),
                    evidence=list(row.get('evidence_refs', item.get('evidence', ()))),
                    steps=row.get('steps', [row['action']]), feasibility=row.get('feasibility', 'immediate'),
                    first_action_at=context['observation']['at'],
                    prediction=dict(item.get('prediction', {}), receipt_logit=receipt, settlement_logit=completion,
                                    personal_value=value),
                    score=(0. if same else -0.25 if inherited_plan is not None else -0.5) + value)
        rated.append(item)
    winner = max(range(len(rated)), key=lambda i: rated[i]['score'])
    audit = dict(stage='bound_policy', selected_index=winner,
                 candidates=[dict(action=row['action'], evidence=row['evidence'], score=row['score'],
                                  prediction=row['prediction']) for row in rated])
    if flags['capture']:
        audit['features'] = batch.cpu().tolist()
    if winner == 0:
        return baseline, [*trace, audit], hidden
    purposes = list({row['goal_id']: by_id[row['goal_id']] for row in rated}.values())
    selected, stages = rebind_selection(rated, winner, purposes, [0.] * len(purposes),
                                        baseline=baseline, plan_inputs=baseline.get('plan_inputs'))
    return selected, [*stages, audit], hidden
