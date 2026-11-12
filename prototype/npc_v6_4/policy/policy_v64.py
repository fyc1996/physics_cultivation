"""Trainable proposal ranking over personally visible native options."""
from collections import defaultdict
from hashlib import blake2s
from math import log1p, tanh
import re
from time import perf_counter

import torch
from torch import nn

from prototype.shared_world import commission_v64 as commissions, facilities_v64 as facilities
from prototype.shared_world import relationships_v64 as relationships

from . import evidence_v63, policy_v62 as prior, policy_v63 as previous, teaching_v63
from .brain_v61 import Evidence
from .deliberation_v62 import calendar_plan, describe
from .mind_v5 import digest
from .policy_v56 import action_row, pause
from .policy_v55 import goal_features
from .decoder_v64 import build_sources
from .social_choice_v64 import assess as social_assess, relationship_input, slot_paths


CATEGORIES = 64
WIDTH = 96
REFERENCE = re.compile(r'.+\.\d+$')


def action_fields(action):
    fields = [('verb', action['verb'])]
    def visit(path, value):
        if isinstance(value, dict):
            for key in sorted(value):
                visit(f'{path}.{key}', value[key])
        elif type(value) in (int, float):
            fields.append((path, tanh(log1p(abs(value))/6) * (-1 if value < 0 else 1)))
        elif isinstance(value, str):
            fields.append((path, '@reference' if REFERENCE.fullmatch(value) else value))
    visit('terms', action['terms'])
    return fields


def vector(fields):
    result = [0.] * CATEGORIES
    for field, value in fields:
        category = field if isinstance(value, float) else f'{field}={value}'
        bucket = int.from_bytes(blake2s(category.encode(), digest_size=4).digest(), 'big') % CATEGORIES
        result[bucket] += value if isinstance(value, float) else 1.
    return result


def memory_tokens(view, mind, target, objective):
    records = []
    for fact in view.get('interactions', {}).get('evidence', ()):
        if fact.get('subject') == target and fact.get('to') == view['actor'] and fact['at'] <= view['at']:
            fields = action_fields(dict(verb='evidence', terms=dict(
                topic=fact.get('topic', ''), value=fact.get('value'), source=fact.get('source', ''))))
            records.append((fact['at'], fields))
    for episode in mind.state.get('episodes', ()):
        if episode.get('target') == target and episode['at'] <= view['at']:
            fields = action_fields(episode['action']) + [('reason', episode.get('reason') or ''),
                                                       ('accepted', float(episode.get('accepted') is True))]
            records.append((episode['at'], fields))
    records.sort(key=lambda r: (r[0], str(r[1])), reverse=True)
    tokens = []
    for at, fields in records[:3]:
        token = vector(fields + [('age', tanh((view['at']-at)/86400)),
                                 ('objective', objective)])
        tokens.extend(sum(token[i::16]) for i in range(16))
    while len(tokens) < 48:
        tokens.extend([0.] * 16)
    personality = [(f'trait.{k}', float(v)/100) for k, v in mind.state.get('traits', {}).items()]
    personality += [(f'value.{k}', float(v)/100) for k, v in mind.state.get('values', {}).items()]
    encoded = vector(personality)
    tokens.extend(sum(encoded[i::16]) for i in range(16))
    return tokens


class ProposalModel(nn.Module):
    def __init__(self):
        super().__init__()
        self.fields = nn.Linear(CATEGORIES + 32, WIDTH)
        self.context = nn.Linear(WIDTH, WIDTH)
        self.memory = nn.Linear(16, WIDTH, bias=False)
        self.relationship = nn.Linear(5, 1)
        nn.init.zeros_(self.relationship.weight)
        nn.init.zeros_(self.relationship.bias)
        self.readout = nn.Linear(WIDTH, 3)
        nn.init.zeros_(self.readout.weight)
        nn.init.zeros_(self.readout.bias)

    def forward(self, context, fields):
        query = (self.fields(fields[:, :96]) + self.context(context)).tanh()
        tokens = fields[:, 96:].reshape(-1, 4, 16)
        encoded = self.memory(tokens)
        mask = tokens.abs().sum(-1) > 0
        logits = (encoded * query[:, None]).sum(-1) / WIDTH**.5
        weights = logits.masked_fill(~mask, -1e9).softmax(-1) * mask
        weights = weights / weights.sum(-1, keepdim=True).clamp_min(1e-8)
        attended = (encoded * weights[:, :, None]).sum(1)
        return self.readout((query + attended).tanh())


def learned_scope(row):
    """Only use the value head for choices represented in this training round."""
    verb = row['action']['verb']
    if row['family'] == 'evidence':
        return row.get('reason') in ('snapshot_conflict', 'loan_evidence_unresolved')
    if row['family'] in ('commission', 'relationship', 'facility'):
        return True
    return (row['family'] == 'teaching' and verb in ('travel', 'society_work', 'society_exit')
            and any(ref.startswith('society-agreement.') for ref in row['evidence']))


def options(context, mind, *, new_interactions=True):
    rows, audit = previous.options(context, mind, new_interactions=new_interactions)
    if new_interactions:
        scheduled = list(slot_paths(context['observation']))
        rows = scheduled + [r for r in rows if r['action'] not in [s['action'] for s in scheduled]]
        rows.extend(commissions.options(context['observation']))
        rows.extend(facilities.options(context['observation']))
        rows.extend(relationships.options(context['observation']))
    return rows, audit


def candidates(context, mind, brain, scorer, *, new_interactions=True):
    view = context['observation']
    active = [g for g in mind.state['personal_goals'] if g['status'] not in ('completed', 'abandoned')]
    active = active or mind.state['personal_goals']
    latent, hidden, scores = scorer.context(view, mind, brain, active)
    priorities = dict(zip((g['id'] for g in active), map(float, scores)))
    top = max(priorities.values())
    evaluators = {}
    rows, _ = options(context, mind, new_interactions=new_interactions)
    if new_interactions and getattr(scorer, 'decoder', None) is not None:
        sources = defaultdict(list)
        for source in build_sources(view, mind):
            if source.bounds:
                sources[source.objective].append(source)
        goals_by_objective = {goal['objective']: goal for goal in active}
        for objective, bindings in sources.items():
            goal = goals_by_objective.get(objective, active[0])
            features = torch.as_tensor(goal_features(context, mind, [goal]), device=scorer.device)
            encoded_goal = torch.nn.functional.pad(features.reshape(-1), (0, 64))
            with torch.inference_mode():
                decoded = scorer.decoder(latent, encoded_goal, bindings)
                best = decoded.logits.argsort(descending=True, stable=True)[:12].tolist()
            rows.extend(decoded.rows[i] for i in best)
    rows.append(pause(active[0]))
    prepared = {}
    for source in rows:
        action = source['action']
        key = digest(action)
        if key in prepared:
            continue
        goal = prior.goals.for_row(source, active)
        gid = goal['id']
        row = dict(action_row(goal, action, source['route'], source.get('target', 'self')),
                   **{k: source[k] for k in ('facts54', 'evidence_refs', 'domain') if k in source})
        assessment = (social_assess(view, mind, source) or commissions.assessment(view, mind, source)
                      or teaching_v63.assess(view, mind, source)
                      or evidence_v63.assess(view, mind, source)
                      if new_interactions else None)
        assessment = assessment or calendar_plan(view, row, describe(view, mind, row))
        if (assessment['feasibility'] == 'blocked'
                or (assessment.get('first_action_at') or view['at']) > view['at']):
            continue
        if gid not in evaluators:
            evaluators[gid] = Evidence(view, mind, plan=brain['plans'].get(gid))
        profile = prior._personal_profile(view, goal, row, assessment, evaluators[gid])
        features = prior.candidate_features(view, mind, row, dict(assessment, profile=profile))
        fields = action_fields(action) + [('objective', goal['objective']), ('family', assessment['family'])]
        if assessment.get('reason'):
            fields.append(('reason', assessment['reason']))
        row.update({k: v for k, v in assessment.items() if k in previous.PUBLIC_PLAN_FIELDS},
                   features=features, inputs=[*features, *vector(fields),
                       *memory_tokens(view, mind, row['target'], goal['objective'])], profile=profile)
        prepared[key] = row
    return list(prepared.values()), latent, hidden, active, {g: s-top for g, s in priorities.items()}


def choose(context, mind, brain, scorer, *, parked, parallel=True, neutral_control=False,
           new_interactions=True, capture=False):
    started = perf_counter()
    baseline, baseline_trace, baseline_hidden = previous.choose(
        context, mind, brain, scorer, parked=parked, parallel=parallel,
        neutral_control=neutral_control, new_interactions=new_interactions, capture=capture)
    rows, latent, hidden, goals, priorities = candidates(context, mind, brain, scorer,
                                                          new_interactions=new_interactions)
    if not any(learned_scope(row) for row in rows):
        return baseline, baseline_trace, baseline_hidden
    model = scorer.proposal_model
    data = torch.as_tensor([r['inputs'] for r in rows], dtype=torch.float32, device=scorer.device)
    with torch.inference_mode():
        learned = model(latent, data).cpu().tolist()
    predictions = scorer.outcomes(latent, [r['features'] for r in rows])
    inherited_scores = {digest(p['action']): p['score'] for p in baseline['plans_compared']}
    by_goal = defaultdict(list)
    for row, estimate, (binding, consequence, value) in zip(rows, predictions, learned):
        row['prediction'] = dict(estimate, receipt=torch.sigmoid(torch.tensor(consequence)).item())
        score = inherited_scores.get(digest(row['action']))
        if score is None:
            score = prior._selection_score(row, row, row['profile'], priorities[row['goal_id']], baseline, estimate)
        row['score'] = score + (.25*tanh(binding) + .8*tanh(value) if learned_scope(row) else 0.)
        relationship = relationship_input(context['observation'], mind, row)
        if relationship is not None:
            with torch.inference_mode():
                preference = model.relationship(torch.tensor(relationship, device=scorer.device)).item()
            decision = row['action']['terms']['decision']
            row['score'] += tanh(preference) * (1. if decision == 'accept' else -1.)
        by_goal[row['goal_id']].append(row)
    ranked = sorted(rows, key=lambda r: (-r['score'], r['key']))
    if not learned_scope(ranked[0]):
        return baseline, baseline_trace, baseline_hidden
    first_by_goal = [max(group, key=lambda r: (r['score'], r['key'])) for group in by_goal.values()]
    first_by_goal.sort(key=lambda r: (-r['score'], r['key']))
    wait = next(r for r in rows if r['action']['verb'] == 'wait')
    kept = list({r['key']: r for r in [ranked[0], wait, *first_by_goal[:3], *ranked]}.values())[:12]
    retained = {row['goal_id'] for row in kept}
    purposes = [goal for goal in goals if goal['id'] in retained]
    encoded = prior.encode_context(context['observation'], mind, brain, goals) if capture else None
    selected, trace = previous.rebind_selection(kept, 0, purposes, [priorities[g['id']] for g in purposes],
                                                 baseline=baseline, plan_inputs=encoded)
    trace[-1]['timing_ms'] = dict(plan=(perf_counter()-started)*1000)
    trace[-1]['audit'] = dict(scored=len(rows), retained=len(kept))
    return selected, trace, hidden
