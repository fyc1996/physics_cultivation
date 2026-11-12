"""Object-bound personal evidence in the v57 tensor and scorer interfaces.

Instance identifiers join observations to options. Tensor features encode only
observed attributes and fixed game concepts.
"""
from math import fsum, isfinite
from numbers import Real

import numpy as np
import torch

from . import brain_v57
from .brain_features_v56 import DAY, TOKEN_WIDTH, evidence_token, scale, token
from .mind_v5 import digest

SCHEMA = 'npc-brain/0.5.9'
PROJECTION = 'object-bound-observation/1'
VERIFIED = 'verified_personal_snapshot'
DISCLOSED = 'consented_snapshot'
HERB = 'res.dew_herb'
PEER_SKILLS = ('proc.medium1', 'proc.binder')


def _number(value):
    return float(value) if isinstance(value, Real) and isfinite(value) else 0.


def _unit(value):
    return min(1., max(0., _number(value)))


def _reports(view):
    latest = {}
    direct = view.get('interactions', {}).get('evidence', ())
    disclosed = view.get('social_rules', {}).get('disclosures', ())
    for row in (*direct, *disclosed):
        if row['to'] == view['actor'] and row.get('delivered_at', row['at']) <= view['at']:
            key = row['subject'], row['topic']
            if key not in latest or latest[key]['at'] <= row['at']:
                latest[key] = row
    return latest


def _person(view, mind, peer, report, recipe=None):
    state = mind.state
    relation = state['relations'].get(peer, {})
    facets = state['relation_facets'].get(peer, {})
    value = report.get('value') if report else None
    known = isinstance(value, dict) and isinstance(value.get('recipes'), (list, tuple))
    skills = set(value['recipes']) if known else set()
    x = token('person', age=view['at'] - report['at'] if known else None,
              quantity=len(skills), topic='skills' if known else None,
              confidence=float(report.get('source') in (VERIFIED, DISCLOSED)) if known else None,
              relationship=(relation.get('affinity', 0) / 100, facets.get('reliability', 0),
                            facets.get('competence', 0)),
              flags=tuple(float(skill in skills) for skill in PEER_SKILLS))
    if known:
        x[14] = float(report.get('source') == DISCLOSED)
    if recipe is not None:
        x[11:13] = (float(recipe in skills), 1.)
    return x


def _lot(view, lot, assay=None, report=None):
    observed = assay is not None and assay['at'] <= view['at']
    evidence = assay if observed else report
    x = token('item', quantity=lot['quantity'],
              age=view['at'] - evidence['at'] if evidence is not None else None,
              confidence=(float(observed or evidence.get('source') in (VERIFIED, DISCLOSED))
                          if evidence is not None else None),
              flags=(float(observed), float(observed and bool(assay.get('qualified')))))
    x[13:17] = [float(lot.get('item') == item)
                for item in (HERB, 'res.medium_g1', 'res.rice', 'res.clean_water')]
    if observed:
        x[11] = _unit(_number(assay.get('freshness')) / 100)
        x[19] = _unit(_number(assay.get('potency')) / 100)
        x[20] = float(assay.get('potency') is not None)
    return x


def _organizations(view):
    rows = {row['id']: dict(row) for row in view.get('society', {}).get('organizations', ())}
    sect = view.get('cultivation', {}).get('sect')
    if sect:
        rows.setdefault(sect['id'], {}).update(sect)
    duty = view.get('social_rules', {}).get('duty')
    if duty:
        rows.setdefault(duty['organization'], {})['mediation'] = duty
    return rows


def _organization(view, record):
    duty = record.get('mediation', record)
    local = bool(duty.get('local', record.get('place') is not None
                          and record['place'] == view.get('society', {}).get('location')))
    right = record.get('authorized')
    required = max(0., _number(duty.get('required_grams')))
    contributed = max(0., _number(duty.get('contributed_grams', record.get('own_contribution'))))
    x = token('commitment', quantity=max(0., required - contributed), value=contributed,
              confidence=float(right) if right is not None else None,
              flags=(float(local), float(bool(duty.get('member')))))
    x[12] = min(1., contributed / required) if required > 0 else 0.
    x[13] = float('required_grams' in duty)
    if 'mediation' in record:
        x[14:16] = (float(duty['authorized']), 1.)
    x[19:22] = (scale(required), scale(record.get('vacancies')), float(bool(record.get('licensed'))))
    return x


def _place(view, place):
    society = view.get('society', {})
    return token('place', flags=(float(place in society.get('known_places', ())),
                                 float(place == society.get('location'))))


def _facility(row):
    return token('place', confidence=1. if row.get('local') else None,
                 flags=(float(bool(row.get('controlled_heat'))),
                        float(bool(row.get('local')) and row.get('busy') is False)))


def entity(view, mind, target, *, recipe=None):
    """Return one 24-wide option token, or None for self.

    A peer token describes the most recent received skills snapshot/claim.
    Pass the proposed recipe for an explicit membership check. A lot token
    joins the observed lot to its assay and keeps unknown assays distinct.
    """
    if target in (None, 'self', view['actor']):
        return None
    content = view.get('cultivation', {})
    for row in view.get('inventory', ()):
        if row['id'] == target and row['quantity'] > 0:
            return _lot(view, row, content.get('assays', {}).get(target))
    organizations = _organizations(view)
    if target in organizations:
        return _organization(view, organizations[target])
    for case in view.get('social_rules', {}).get('cases', ()):
        if case['id'] == target and case.get('organization') in organizations:
            return _organization(view, organizations[case['organization']])
    for row in view.get('society', {}).get('places', ()):
        if row['id'] == target:
            return _place(view, target)
    facility = content.get('facility', {})
    if target == facility.get('id'):
        return _facility(facility)
    for row in content.get('sources', ()):
        if row['id'] == target:
            return token('place', quantity=row['quantity'] if row['available'] else 0,
                         flags=(1., float(row['available'])))
    for row in content.get('scrolls', ()):
        if row['id'] == target:
            return token('skill', flags=(float(target in content.get('knowledge', ())),
                                         float(row['available'])))
    reports = _reports(view)
    skills = reports.get((target, 'skills'))
    if (skills is not None or target in view.get('social', {}).get('contacts', ())
            or target in mind.state['relations'] or any(peer == target for peer, _ in reports)):
        return _person(view, mind, target, skills, recipe)
    lots = ((report['at'], _lot(view, row, report=report))
            for (_, topic), report in reports.items()
            if topic == 'inventory' and isinstance(report.get('value'), list)
            for row in report['value'] if row.get('id') == target and row['quantity'] > 0)
    best = _bounded(lots, 1)
    return best[0] if best else token('commitment')


def _bounded(rows, limit):
    # Compare observable priority first and tensor values second. Equal keys
    # contribute identical tokens even when a group is truncated.
    ranked = sorted(rows, key=lambda pair: (pair[0], pair[1].tobytes()), reverse=True)
    return [x for _, x in ranked[:limit]]


def _context_entities(view, mind, brain):
    state, now, actor = mind.state, view['at'], view['actor']
    content, society = view.get('cultivation', {}), view.get('society', {})
    reports = _reports(view)
    preferred = {plan.get('target') for plan in brain['plans'].values()}
    ended = {peer for pair in view.get('interactions', {}).get('ended_contacts', ())
             if actor in pair for peer in pair if peer != actor}
    peers = set(view.get('social', {}).get('contacts', ())) | {peer for peer, _ in reports}
    skills = {peer: report for (peer, topic), report in reports.items() if topic == 'skills'}
    rows = _bounded((((peer in preferred, peer in skills, skills.get(peer, {}).get('at', 0),
                       state['relations'].get(peer, {}).get('affinity', 0)),
                      _person(view, mind, peer, skills.get(peer))) for peer in peers - ended - {actor}), 32)
    assays = content.get('assays', {})
    rows += _bounded((((lot['id'] in assays, lot['id'] in preferred, lot['quantity']),
                       _lot(view, lot, assays.get(lot['id'])))
                      for lot in view['inventory'] if lot['quantity'] > 0), 32)
    rows += _bounded((((), _place(view, p['id'])) for p in society.get('places', ())), 16)
    rows += _bounded((((), token('skill', flags=(1., float(skill == PEER_SKILLS[0]))))
                      for skill in society.get('skills', ())), 16)
    commitments = [*state['responsibilities'], *society.get('agreements', ())]
    rows += _bounded(((-float(row.get('due') or 2**63),
                       token('commitment', age=max(0, (row.get('due') or now) - now),
                             quantity=row.get('remaining'), status=row.get('status'),
                             flags=(float(row.get('debtor') == actor), float(row.get('due') is not None))))
                      for row in commitments), 24)
    rows += _bounded(((report['at'], evidence_token(report, now)) for (_, topic), report in reports.items()
                      if topic != 'skills'), 24)
    rows += [token('memory', age=now - row['at'], flags=(float(row['accepted'] is True),
                                                        float(row['accepted'] is False)))
             for row in state['episodes'][-16:]]
    work = view.get('active_work')
    if work:
        rows.append(token('work', age=now - (work.get('started') or now), status='working'))
    rows.extend(token('skill', flags=(1., 0.)) for _ in content.get('knowledge', ())[:8])
    for key in ('scrolls', 'sources'):
        rows += _bounded(((row['available'], token('skill' if key == 'scrolls' else 'place',
                          quantity=row.get('quantity', 0) if row['available'] else 0,
                          flags=(float(key == 'sources'), float(row['available']))))
                          for row in content.get(key, ())), 8)
    facility = content.get('facility')
    if facility and facility.get('local'):
        rows.append(_facility(facility))
    rows += _bounded((((bool(row.get('member')), key in preferred), _organization(view, row))
                      for key, row in _organizations(view).items()), 8)
    return np.asarray(rows, dtype=np.float32).reshape(-1, TOKEN_WIDTH)


def inputs(view, mind, brain, purposes):
    """Build v57-compatible tensors with a bounded, variable entity count."""
    result = brain_v57.inputs(view, mind, brain, purposes)
    result['entities'] = _context_entities(view, mind, brain)
    return result


def option_values(view, mind, *, row=None, spec=None):
    """Return time, cost, risk, progress and commitment in [0, 1].

    Rows expose projected effects in facts54. For a parameterized spec, use
    its fixed terms or axis minima as the cheapest/shortest visible bounds.
    """
    if row is not None:
        facts = row.get('facts54', row.get('facts', {}))
        terms = row['action']['terms']
        terms = terms.get('terms', terms)
        seconds = _number(terms.get('seconds'))
        time = seconds / DAY if seconds else facts.get('time')
        return (_unit(time), _unit(facts.get('cost')),
                max(_unit(facts.get('risk')), _unit(facts.get('uncertainty'))),
                _unit(facts.get('progress')), _unit(facts.get('commitment')))
    if spec is None:
        return (0.,) * 5

    fixed, axes = spec.get('fixed', {}), spec.get('axes', {})
    kind = spec['kind']
    seconds = min(axes.get('seconds') or (fixed.get('seconds', 0),))
    seconds = max(seconds, spec.get('base_duration', 0))
    fee = min(axes.get('fee') or (fixed.get('fee', 0),))
    own_work = fixed.get('teacher') == view['actor']
    cost = (min(axes.get('amount') or (fixed.get('amount', 0),)) if kind == 'loan'
            else fee if not own_work else 0)
    risk, progress, commitment = {
        'teaching': (.3, .05 if own_work else .7, .5),
        'service': (.2, .8, .2), 'cooperation': (.3, .5, .5),
        'loan': (.25, 0., .2), 'borrow': (.15, 0., .6),
    }.get(kind, (0., 0., 0.))
    return (_unit(seconds / DAY), _unit(cost / 40), risk, progress, commitment)


def route_values(view, mind, goal, route, rows, specs, operation):
    """Return the four v58 fields followed by mean time/cost/risk/progress."""
    prefix = (scale(len(rows) + len(specs)), float(route == 'legacy'), float(bool(specs)), float(route == 'wait'))
    estimates = [option_values(view, mind, row=row) for row in rows]
    estimates += [option_values(view, mind, spec=spec) for spec in specs]
    means = tuple(fsum(column) / len(estimates) for column in zip(*estimates))
    return prefix + (means[:4] if means else (0.,) * 4)


class Scorer(brain_v57.Scorer):
    """Initialized v59 projection over the same verified model lineage as v57."""

    source = 'INHERITED_CONTEXTUAL_BRAIN_V59_INITIALIZED'

    def __init__(self, manifest, **kwargs):
        super().__init__(manifest, **kwargs)
        self.identity = digest(dict(schema=SCHEMA, parent=self.identity, projection=PROJECTION))

    @torch.no_grad()
    def context(self, view, mind, brain, purposes):
        encoded = {k: torch.from_numpy(v).to(self.device) for k, v in inputs(view, mind, brain, purposes).items()}
        context, hidden = self.model.condition(encoded, with_recurrent=True)
        goals = self.model.goal_logits(context, encoded['goals'], encoded['plans'])
        return context, hidden.cpu().tolist(), goals.cpu().numpy()
