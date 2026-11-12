"""Object-linked personal evidence in the v57 capture geometry."""
from math import isfinite

import numpy as np
import torch

from . import brain_v59 as inherited, goals_v60 as goals
from .brain_features_v56 import DAY, TOKEN_WIDTH, scale, token
from .brain_v56 import Model as PreviousModel
from .mind_v5 import digest
from .deliberation_v61 import adjust

SCHEMA = 'npc-brain/0.6.1'
PROJECTION = 'personal-costs-and-received-outcomes/2'
STATES = ('open', 'accepted', 'ready', 'waiting', 'working', 'paused', 'awaiting_consent',
          'awaiting_review', 'awaiting_payment', 'payment_awaiting_review', 'overdue',
          'completed', 'fulfilled', 'payment_observed', 'settled', 'released', 'resolved',
          'failed', 'declined', 'expired', 'withdrawn', 'cancelled', 'offer_closed', 'superseded')
TASK_KINDS = ('proposal', 'agreement', 'obligation', 'mediation', 'inquiry', 'work', 'contest')
ROLES = ('offerer', 'recipient', 'debtor', 'creditor', 'mediator', 'initiator', 'participant')
PREFERENCES = dict(zip(goals.KINDS, ('cultivation', 'cultivation', 'cultivation', 'cultivation',
    'wealth', 'reciprocity', 'survival', 'cultivation', 'cultivation', 'reciprocity', 'affiliation',
    'autonomy', 'integrity')))


def number(value):
    return float(value) if type(value) in (int, float) and isfinite(value) else 0.


def _ranked(rows, limit):
    return inherited._bounded(rows, limit)


def _task_token(task, now):
    state = goals.task_state(task)
    deadline = goals.due(task)
    basis = task.get('basis') or {}
    x = token('commitment', age=deadline-now if deadline is not None else None,
              quantity=number(basis.get('remaining', task.get('remaining'))),
              value=number(basis.get('paid')), flags=(float(state in goals.TERMINAL), float(deadline is not None)))
    x[12] = (1+STATES.index(state))/len(STATES) if state in STATES else 0.
    kind = task.get('kind')
    x[13] = (1+TASK_KINDS.index(kind))/len(TASK_KINDS) if kind in TASK_KINDS else 0.
    role = task.get('role')
    x[14] = (1+ROLES.index(role))/len(ROLES) if role in ROLES else 0.
    x[15:17] = (float(bool(basis.get('review'))), float(bool(basis.get('payment'))))
    x[17:22] = (float(deadline is not None and deadline <= now),
                scale(len(task.get('participants', ()))), scale(basis.get('version')),
                float(bool(basis.get('work'))), float(bool(basis.get('delivered'))))
    return x


def _outcomes(mind, peer):
    return mind.state['relation_facets'].get(peer, {}).get('topics', {})


def _outcome_values(mind, peer, family, topic):
    topics = _outcomes(mind, peer).get(family, {})
    records = topics.get(topic, ()) if topic else [r for values in topics.values() for r in values]
    good = ('matches_snapshot', 'repaid', 'compensated', 'settlement_paid', 'completed', 'fulfilled', 'delivered', 'accepted', 'answered')
    bad = ('differs_from_snapshot', 'overdue', 'failed', 'work_failed', 'service_cancelled', 'cancelled', 'declined', 'expired')
    return (scale(sum(r['outcome'] in good for r in records)),
            scale(sum(r['outcome'] in bad for r in records)))


def inputs(view, mind, brain, purposes):
    result = inherited.inputs(view, mind, brain, purposes)
    now = view['at']
    tasks = goals.affairs(view)
    extras = _ranked((((goals.task_state(task) not in goals.TERMINAL,
                        -(goals.due(task) if goals.due(task) is not None else 2**63)), _task_token(task, now))
                      for task in tasks.values()), 24)
    contacts = goals.contacts(view) | {p for task in tasks.values() for p in task.get('participants', ())}
    context_outcomes = []
    for peer in contacts - {view['actor']}:
        for family, topics in _outcomes(mind, peer).items():
            for topic in topics:
                x = token('evidence', topic=topic, flags=(float(family == 'verification'), float(family == 'conduct')))
                x[19:21] = _outcome_values(mind, peer, family, topic)
                context_outcomes.append((sum(x[19:21]), x))
    extras.extend(_ranked(context_outcomes, 16))
    if extras:
        result['entities'] = np.concatenate((result['entities'], np.asarray(extras, np.float32).reshape(-1, TOKEN_WIDTH)))
    result['goals'] = np.asarray([goals.features(g, view, mind.state, tasks=tasks) for g in purposes], np.float32).reshape(-1, 32)
    for row, goal in zip(result['plans'], purposes):
        objective = goal['objective']
        conditions = [*goal.get('believed_gap', ())]
        owns_work = any(goals.relevant_task(t, objective) and goals.task_state(t) not in goals.TERMINAL
                        and t.get('kind') != 'proposal' for t in tasks.values())
        strength = max(({'available': .9, 'conditional': .65, 'pending': .2}.get(g['state'], 0.)
                        for g in conditions), default=0.)
        row[10] = max(strength, .75 if owns_work else 0.)
        value = mind.state['values'][PREFERENCES[objective]] / 100
        if objective == 'exploration.discover':
            value *= .65
        row[11] = value
    return result


class Evidence:
    def __init__(self, view, mind, plan=None):
        self.view, self.mind, self.plan = view, mind, plan or {}
        self.actor = view['actor']
        self.tasks = goals.affairs(view)
        self.reports = inherited._reports(view)
        self.places = goals.visited(view)
        self.lots = {r['id']: r for r in view['inventory']}
        self.proofs = {r['id']: r for scope in (view.get('interactions', {}), *goals.scopes(view))
                       for field in ('evidence', 'disclosures', 'surveys', 'news')
                       for r in scope.get(field, ()) if isinstance(r, dict) and r.get('id')
                       and (goals.known_at(r, ('delivered_at', 'known_at', 'at')) or 0) <= view['at']}
        self.records = {r['id']: r for scope in (view.get('interactions', {}), view.get('society', {}), *goals.scopes(view))
                        for field in ('proposals', 'agreements', 'obligations', 'cases', 'inquiries')
                        for r in scope.get(field, ()) if isinstance(r, dict) and r.get('id')}
        self.known = goals.contacts(view)
        self._entities = {}

    def linked(self, row=None, spec=None):
        refs = goals.action_refs(row['action']) if row else {spec.get('counter')}
        if row:
            refs.update(row.get('evidence_refs', ()))
            refs.add(row.get('target'))
        # Numbered native rooms are valid action targets. They remain in the
        # command, while affair and evidence references use string identities.
        return {ref for ref in refs if isinstance(ref, str)}

    def details(self, refs):
        return [dict(reference=ref, kind=r['kind'], state=goals.task_state(r), deadline=goals.due(r),
                     role=r.get('role'), basis=r.get('basis', {}))
                for ref in sorted(refs & self.tasks.keys()) if (r := self.tasks[ref])]

    def entity(self, target, *, row=None, spec=None, recipe=None, topic=None):
        refs = self.linked(row, spec) if row or spec else {target}
        tasks = refs & self.tasks.keys()
        if tasks:
            task = min(tasks, key=lambda ref: (ref != target, ref != self.plan.get('reference'),
                       goals.due(self.tasks[ref]) or 2**63, _task_token(self.tasks[ref], self.view['at']).tobytes()))
            return _task_token(self.tasks[task], self.view['at'])
        key = (target, recipe, topic)
        if key not in self._entities:
            if target in self.known:
                x = inherited._person(self.view, self.mind, target, self.reports.get((target, 'skills')), recipe)
                x[19:21] = _outcome_values(self.mind, target, 'conduct',
                                          'work' if topic in ('skills', 'work') else 'agreement')
                x[21:23] = _outcome_values(self.mind, target, 'verification', topic)
            elif target in self.proofs:
                report = self.proofs[target]
                x = token('evidence', topic=report.get('topic'), age=self.view['at']-report.get('at', self.view['at']),
                          confidence=float(report.get('source') != 'speaker_claim'))
            else:
                x = inherited.entity(self.view, self.mind, target, recipe=recipe)
            self._entities[key] = x
        return self._entities[key]

    def profile(self, goal, *, row=None, spec=None):
        """The effects and evidence for one available row or parameter domain."""
        view, objective = self.view, goal['objective']
        time, cost, risk, progress, commitment = inherited.option_values(view, self.mind, row=row, spec=spec)
        action = row['action'] if row else {'verb': 'propose', 'terms': spec['fixed']}
        verb, outer = action['verb'], action['terms']
        refs = self.linked(row, spec)
        tasks = [self.tasks[ref] for ref in refs if ref in self.tasks]
        record = next((self.records[outer[k]] for k in ('proposal', 'agreement', 'case', 'obligation')
                       if outer.get(k) in self.records), {})
        target = row.get('target') if row else spec['peer']
        terms = outer.get('terms', record.get('terms', outer))
        kind = (spec['kind'] if spec else outer.get('kind', record.get('kind')))
        facts = row.get('facts54', {}) if row else {}
        topic = outer.get('topic') or ('skills' if kind == 'teaching' else 'inventory' if kind == 'cooperation' else None)
        report = self.reports.get((target, topic))
        quality = (1. if tasks or record else .8 if report and report.get('source') in (inherited.VERIFIED, inherited.DISCLOSED)
                   else .35 if report else .15 if target in self.known else .65)
        relevance = 1. if row and row.get('objective') == objective else 0.
        if verb == 'journey_propose' or verb == 'journey_respond' and outer.get('decision') in ('accept', 'counter'):
            source_id = outer.get('source', record.get('source'))
            source = next((s for s in view.get('interaction_v60', {}).get('known_sources', ())
                           if s['id'] == source_id), {})
            destination = outer.get('destination', record.get('destination', 'fields'))
            quantity = outer.get('quantity', record.get('quantity', 10))
            place = view.get('society', {}).get('location', 'valley')
            travel_seconds = 0 if destination == place else 300 if 'valley' in (place, destination) else 600
            time = max(time, (travel_seconds+300)/DAY)
            progress = min(1., quantity/10.)*.5
            quality = .8 if source else .3
            stock = source.get('stock')
            if type(stock) in (int, float) and stock < 2*quantity:
                risk = max(risk, .8)
            elif source and stock is None:
                quality = min(quality, .4)
            if outer.get('decision') == 'counter':
                cost += .12
        if kind == 'teaching':
            teacher = terms.get('teacher') == self.actor
            relevance = float(objective == ('resources.money' if teacher else 'learning.skill'))
            progress = max(progress, .45 if relevance else 0.)
        elif kind in ('service', 'cooperation', 'loan', 'borrow') and (spec or verb.endswith(('propose', 'respond', 'work'))):
            match = {'service': 'resources.materials', 'cooperation': 'cooperation.produce'}.get(kind)
            relevance = float(objective == match) if match else 0.
        if verb == 'travel' and objective == 'exploration.discover':
            relevance = float(outer['place'] not in self.places)
            progress = relevance
        elif verb == 'travel' and objective == 'growth.advance' and outer['place'] == 'valley':
            relevance, progress = .86, .65
        if verb == 'inquire':
            match = {'skills': 'learning.skill', 'inventory': 'resources.materials', 'money': 'resources.money',
                     'work': 'cooperation.produce'}.get(topic, 'relationships.exchange')
            relevance = .65 if objective == match and not report else .2 if objective == match else 0.
            progress = relevance * .4
        if verb in ('social_verify', 'news_answer', 'news_ask') and objective == 'relationships.exchange':
            progress = max(progress, .65 if verb == 'social_verify' else .4)
        actual = any(goals.relevant_task(t, objective) and goals.task_state(t) not in goals.TERMINAL for t in tasks)
        if actual:
            relevance = max(relevance, .7)
        defers_progress = (verb == 'journey_pause' or facts.get('exit') or outer.get('decision') == 'decline')
        if verb == 'wait' or defers_progress:
            relevance = 0. if verb == 'wait' else relevance * .25
        if defers_progress:
            progress = 0.
        if verb != 'wait' and not defers_progress:
            progress = max(progress, number(facts.get('fulfillment')), number(facts.get('perform'))*.55,
                           number(facts.get('income')) if objective == 'resources.money' else 0.)
            if relevance and not progress:
                progress = .18
        if cost and cost*40 > self.view['self']['money'] or time*DAY > goal['budget']['seconds']:
            risk = 1.
        deadline = min((d for task in tasks if goals.task_state(task) not in goals.TERMINAL
                        and (d := goals.due(task)) is not None), default=None)
        urgency = 1/(1+max(0, deadline-view['at'])/DAY) if deadline is not None else 0.
        linked = float(self.plan.get('reference') in refs)
        return adjust(view, self.mind, goal, action, target,
                      (time, cost, risk, min(1., progress), relevance, quality, urgency, linked), spec=spec)


def utility(values):
    time, cost, risk, progress, fit, confidence, urgency, linked = values
    return fit * (.35 + .65*progress) + .16*confidence*fit + .14*urgency + .17*linked - .36*risk - .32*cost - .25*time


def route_summary(view, mind, goal, route, rows, specs, operation, *, evidence=None):
    evidence = evidence or Evidence(view, mind)
    candidates = [(row, None) for row in rows] + [(None, spec) for spec in specs]
    values = (0.,)*8
    obj = None
    if candidates:
        def describe(row, spec):
            profile = evidence.profile(goal, row=row, spec=spec)
            target = row.get('target') if row else spec['peer']
            target_features = evidence.entity(target, row=row, spec=spec,
                                              recipe=spec['fixed'].get('recipe') if spec else None)
            return profile, target_features
        values, obj = max((describe(row, spec) for row, spec in candidates),
                          key=lambda pair: (utility(pair[0]), pair[0], b'' if pair[1] is None else pair[1].tobytes()))
    prefix = (scale(len(candidates)), float(route == 'legacy'), float(bool(specs)), float(route == 'wait'))
    return prefix+values, obj


def route_values(view, mind, goal, route, rows, specs, operation):
    return route_summary(view, mind, goal, route, rows, specs, operation)[0]


class Model(PreviousModel):
    def goal_logits(self, context, goals, plans):
        expanded = context.expand(goals.shape[0], -1)
        learned = self.goal(torch.cat((expanded, goals, plans), dim=-1)).squeeze(-1)
        prior = .28*torch.tanh(self.inherited.score_goals(goals))
        opportunity = .70*plans[:, 10] + .45*plans[:, 11] + .35*goals[:, 17]
        active = .14*goals[:, 14]
        return learned + prior + opportunity + active

    def logits(self, stage, context, options):
        score = super().logits(stage, context, options)
        if stage == 'route':
            time, cost, risk, progress, fit, confidence, urgency, linked = options[:, 56:64].unbind(-1)
            grounded = fit*(.35+.65*progress) + .16*confidence*fit + .14*urgency + .17*linked
            grounded = grounded - .36*risk - .32*cost - .25*time
            score = score + grounded - .80*options[:, 53]
        elif stage in ('target', 'terms'):
            score = score + options[:, 63]
        return score


class Scorer(inherited.Scorer):
    source = 'INHERITED_CONTEXTUAL_BRAIN_V61_INITIALIZED'

    def __init__(self, manifest, **kwargs):
        super().__init__(manifest, **kwargs)
        original = self.model
        with torch.random.fork_rng(devices=[]):
            model = Model(original.inherited, width=self.metadata['width']).to(self.device).eval()
        model.load_state_dict(original.state_dict())
        self.model = model
        self.identity = digest(dict(schema=SCHEMA, projection=PROJECTION, parent=self.identity))

    @torch.no_grad()
    def context(self, view, mind, brain, purposes):
        encoded = {key: torch.from_numpy(value).to(self.device)
                   for key, value in inputs(view, mind, brain, purposes).items()}
        context, hidden = self.model.condition(encoded, with_recurrent=True)
        scores = self.model.goal_logits(context, encoded['goals'], encoded['plans'])
        return context, hidden.cpu().tolist(), scores.cpu().numpy()
