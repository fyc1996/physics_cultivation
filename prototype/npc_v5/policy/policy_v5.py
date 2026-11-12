"""Bounded staged decisions over personal knowledge and executable domain actions."""

from copy import deepcopy
from itertools import islice

import numpy as np

from . import unified_policy_v4 as legacy
from .mind_v5 import TRAITS, VALUES, digest, message
from prototype.shared_world.g1_execution import MEDIUM
from prototype.shared_world.open_routes import allocations
from prototype.shared_world.continuation import TARGET


SCHEMA = 'mind-choice-features/0.5'
GOALS = ('growth', 'learning', 'resources', 'relationships', 'recovery')
ROUTES = ('legacy', 'ask', 'answer', 'buy', 'sell', 'respond', 'start', 'wait')
STAGES = ('goal', 'route', 'object', 'terms', 'final')
EFFECTS = ('progress', 'information', 'help', 'income', 'cost', 'time', 'risk', 'uncertainty',
           'repeat', 'commitment', 'refusal', 'waiting', 'known_claim', 'stock_gap', 'learning_gap', 'legacy_value')
EXTRA = (tuple('trait_' + key for key in TRAITS) + tuple('value_' + key for key in VALUES)
         + tuple('goal_' + key for key in GOALS) + tuple('route_' + key for key in ROUTES)
         + tuple('stage_' + key for key in STAGES) + EFFECTS
         + ('busy', 'money', 'frustration', 'gratitude', 'fulfillment_known', 'fulfillment',
            'affinity', 'same_goal', 'interest_learning', 'interest_growth'))
FEATURES = legacy.FEATURES + EXTRA
WIDTH = len(FEATURES)
FEATURE_SHA = digest(FEATURES)
MAX_OPTIONS = 24


def teacher(values):
    array = np.asarray(values, np.float32)
    extras = array[:, 148:]
    field = {key: extras[:, index] for index, key in enumerate(EXTRA)}
    weight = (.5 + 2 * field['value_cultivation']) * field['goal_growth']
    weight += (.6 + 1.5 * field['interest_learning']) * field['goal_learning']
    weight += (.3 + field['value_wealth']) * field['goal_resources']
    weight += (.2 + field['value_affiliation']) * field['goal_relationships']
    weight += (1 + field['value_survival']) * field['goal_recovery']
    score = 2.5 * weight * field['progress']
    score += (1 + 1.5 * field['trait_caution'] + field['trait_suspicion']) * field['information']
    score += (.3 + field['trait_sociability'] + field['value_reciprocity']) * field['help']
    score += (1 + 2 * field['value_wealth']) * field['income']
    score -= (1 + 2 * field['value_wealth']) * field['cost']
    score -= (1.8 - field['trait_patience']) * field['time']
    score -= (1 + 2 * field['trait_caution'] + field['value_survival']) * field['risk']
    score -= (field['trait_caution'] + field['trait_suspicion']) * field['uncertainty']
    score -= 6 * field['repeat'] + field['value_autonomy'] * field['commitment']
    score += .4 * field['same_goal'] + .3 * field['fulfillment'] + .2 * field['affinity']
    score += field['legacy_value']
    score += field['waiting'] * (.1 + .3 * field['trait_patience'] + field['busy'] * 1.5)
    return score.astype(np.float32)


class DecisionSpace:
    def __init__(self, context, mind):
        self.context, self.mind = context, mind
        self.view = context['observation']
        self.now = self.view['at']
        self.inventory = self.view['inventory']
        self.stock = sum(row['quantity'] for row in self.inventory if row['item'] == MEDIUM)
        self.gap = max(0, self.view['routes']['material_count'] - self.stock)
        self.busy = self.view.get('active_work') is not None
        self.learning = self.view['self']['stage'] == TARGET
        self.contacts = sorted(self.view['social']['contacts'], key=lambda contact: (
            -int(bool(mind.claims(contact, 'stock' if self.gap else 'learning', self.now))),
            -mind.state['relations'].get(contact, {}).get('affinity', 0), contact))[:MAX_OPTIONS]
        self.legacy = []
        personal = context.get('personal_view')
        if personal is not None:
            plans = mind.state['legacy_plan'] or legacy.initial_plan()
            preferences = dict(preparation=50, standing_access=True)
            candidates = legacy.options(personal, preferences, plans)
            vectors = legacy.encode(personal, preferences, plans, candidates)
            for candidate, vector in zip(candidates, vectors):
                verb, terms = candidate['action'] or ('wait', dict(seconds=max(1, candidate['review'] - self.now)))
                terms = deepcopy(terms)
                if verb == 'wait':
                    terms['seconds'] = min(30 * 86400, terms['seconds'])
                if verb in ('grant_access', 'post_reading') and 'expires' in terms:
                    terms['ttl'] = terms.pop('expires') - self.now
                goal = {'theory': 'learning', 'practice': 'learning', 'access': 'relationships',
                        'resources': 'resources', 'recovery': 'recovery'}.get(candidate.get('goal'), 'growth')
                self.legacy.append(dict(key=candidate['id'], goal=goal, route='legacy',
                                        action=dict(verb=verb, terms=deepcopy(terms)),
                                        legacy_plan=candidate['plan'], base=vector.tolist(),
                                        contact=None))

    def _routes(self, goal):
        routes = ['wait']
        if any(row['goal'] == goal for row in self.legacy):
            routes.append('legacy')
        if goal in ('resources', 'learning') and self.contacts:
            routes.append('ask')
        if goal == 'resources' and self.gap and self.contacts and not self.busy:
            routes.append('buy')
        if goal == 'relationships' and self.mind.state['questions']:
            routes.append('answer')
        if goal == 'resources' and self.stock > self.view['routes']['material_count'] and self.contacts and not self.busy:
            routes.append('sell')
        if goal == 'relationships' and any(row['to'] == self.context['actor'] and row['status'] == 'open'
                                           for row in self.view['social'].get('buy_requests', [])):
            routes.append('respond')
        if goal == 'growth' and not self.view['routes']['blockers']:
            routes.append('start')
        return routes

    def _targets(self, goal, route):
        if route in ('ask', 'buy', 'sell'):
            return self.contacts
        if route == 'answer':
            return sorted(self.mind.state['questions'], key=int)[-MAX_OPTIONS:]
        if route == 'respond':
            return [row['id'] for row in self.view['social']['buy_requests']
                    if row['to'] == self.context['actor'] and row['status'] == 'open'][-MAX_OPTIONS:]
        if route == 'legacy':
            return [row['key'] for row in self.legacy if row['goal'] == goal]
        return ['self']

    def _terms(self, goal, route, target):
        action = lambda verb, **terms: dict(verb=verb, terms=terms)
        if route == 'legacy':
            return [deepcopy(next(row for row in self.legacy if row['key'] == target))]
        if route == 'ask':
            return [dict(action=action('say', to=target, text=message('ask', 'stock' if goal == 'resources' else 'learning')))]
        if route == 'answer':
            question = self.mind.state['questions'][target]
            value = self.stock if question['topic'] == 'stock' else len(self.view['continuation']['copies'])
            return [dict(action=action('say', to=question['speaker'], text=message(kind, question['topic'],
                         **(dict(value=value) if kind == 'inform' else {}), reply_to=question['sequence'])))
                    for kind in ('inform', 'decline')]
        if route == 'buy':
            return [dict(action=action('buy_request', to=target, item=MEDIUM, quantity=self.gap, price=price, ttl=ttl))
                    for price in (4, 12, 20) if price <= self.view['self']['money'] for ttl in (86400, 7 * 86400)]
        if route == 'sell':
            return [dict(action=action('propose', to=target, lot=row['id'], quantity=quantity, price=price, ttl=86400))
                    for row in self.inventory if row['item'] == MEDIUM
                    for quantity in (1, min(4, row['quantity'])) if quantity > 0 for price in (4, 12)]
        if route == 'respond':
            request = next(row for row in self.view['social']['buy_requests'] if row['id'] == target)
            result = [dict(action=action('buy_respond', request=target, decision='decline'), contact=request['buyer'])]
            for lot in self.inventory:
                if lot['item'] != request['item'] or lot['quantity'] < request['quantity']:
                    continue
                if not self.busy:
                    result.append(dict(action=action('buy_respond', request=target, decision='accept', lot=lot['id']),
                                       contact=request['buyer']))
                result.append(dict(action=action('buy_respond', request=target, decision='counter', lot=lot['id'],
                                                price=min(10000, request['price'] + 4)), contact=request['buyer']))
            return result[:MAX_OPTIONS]
        if route == 'start':
            return [dict(action=action('start_with_lots', inputs=inputs))
                    for inputs in islice(allocations(self.view['routes']['medium_lots'], self.view['routes']['material_count']), 8)]
        due = self.view.get('active_work', {}).get('due') if self.busy else None
        seconds = max(1, due - self.now) if due else 86400
        return [dict(action=action('wait', seconds=min(30 * 86400, seconds)))]

    def decorate(self, goal, route, target, row, stage):
        row = deepcopy(row)
        effects = dict.fromkeys(EFFECTS, 0.)
        effects['stock_gap'] = min(1., self.gap / 4)
        effects['learning_gap'] = float(self.learning and self.view['continuation']['theory_seconds'] < self.view['continuation']['required_theory_seconds'])
        topic = 'stock' if goal == 'resources' else 'learning'
        claims = self.mind.claims(target, topic, self.now)
        useful = self.gap > 0 if goal == 'resources' else bool(effects['learning_gap'])
        if route == 'ask':
            effects.update(information=float(useful and not claims), time=.05, uncertainty=.1)
            if target != 'self':
                effects['repeat'] = float(self.mind.repeated(dict(verb='say', terms=dict(
                    to=target, text=message('ask', topic))), self.now))
        elif route == 'buy':
            effects.update(progress=1. if claims else .35, uncertainty=.1 if claims else .7, cost=.3, time=.05)
        elif route == 'sell':
            effects.update(income=.3, time=.1, risk=.15)
        elif route == 'answer':
            effects.update(help=.8, time=.03)
        elif route == 'respond':
            effects.update(help=.5, income=.3, time=.05)
        elif route == 'start':
            effects.update(progress=1., risk=.25, time=.7)
        elif route == 'legacy':
            effects.update(progress=.8, time=.2, legacy_value=.2)
        else:
            effects.update(waiting=1., time=.3)
        if stage == 'goal':
            effects.update(waiting=0., time=.1)
            if goal == 'growth':
                effects.update(progress=1. if not self.view['routes']['blockers'] else .08,
                               risk=.2 if not self.view['routes']['blockers'] else 0.)
            elif goal == 'learning':
                effects.update(progress=.8 if effects['learning_gap'] else .02,
                               information=.4 if effects['learning_gap'] else 0.)
            elif goal == 'resources':
                surplus = self.stock > self.view['routes']['material_count']
                effects.update(progress=.6 if self.gap else .3 if surplus else .03,
                               information=.5 if self.gap else 0.)
            elif goal == 'relationships':
                effects.update(help=.9 if self.mind.state['questions'] else .05,
                               progress=.4 if any(row['to'] == self.context['actor'] and row['status'] == 'open'
                                                  for row in self.view['social'].get('buy_requests', [])) else 0.)
            else:
                effects.update(progress=max(0., 1 - self.view['self']['mana'] / max(1, self.view['self']['mana_capacity'])))
        row.update(goal=goal, route=route, target=target, stage=stage,
                   key=row.get('key', target), evidence_refs=[claim['reference'] for claim in claims])
        if row.get('action'):
            verb, terms = row['action']['verb'], row['action']['terms']
            if verb == 'wait':
                effects.update(progress=0., waiting=1., time=.3)
            if route == 'legacy' and verb in ('cancel', 'pause_recovery'):
                effects.update(progress=-.2, risk=.8, time=.05)
            if route == 'legacy' and verb in ('revoke_access', 'withdraw_reading', 'unpublish_practice'):
                effects.update(progress=-.1, help=0., risk=.3, time=.05)
            if route == 'legacy' and verb in ('post_reading', 'grant_access', 'publish_practice'):
                effects.update(progress=.1, help=.6, time=.1)
            if route == 'legacy' and verb == 'read_label':
                known = terms['lot'] in self.context['decision_facts']['verified_labels']
                effects.update(progress=.05, information=0. if known else .7, time=.1)
            if route in ('buy', 'sell'):
                effects['cost' if route == 'buy' else 'income'] = terms['price'] / max(1, self.view['self']['money'])
            if verb in ('buy_respond', 'respond'):
                if terms['decision'] == 'decline':
                    effects.update(help=0., income=0., refusal=1.)
                elif terms['decision'] == 'counter':
                    effects.update(help=.3, income=.4, commitment=.2)
            if route == 'answer' and '"kind":"decline"' in terms['text']:
                effects.update(help=0., refusal=1.)
            effects['repeat'] = float(self.mind.repeated(row['action'], self.now))
            if route == 'buy' and any(request['buyer'] == self.context['actor'] and request['to'] == target
                                       and request['status'] == 'open'
                                       for request in self.view['social']['buy_requests']):
                effects['repeat'] = 1.
            row['key'] = digest(row['action'])
        if route in ('ask', 'buy', 'sell'):
            row['contact'] = target
        row['effects'] = effects
        return row

    def options(self, prefix):
        if len(prefix) == 0:
            return [self.decorate(goal, 'wait', 'self', dict(key=goal), 'goal') for goal in GOALS]
        goal = prefix[0]
        if goal not in GOALS:
            raise ValueError('unknown goal')
        if len(prefix) == 1:
            return [self.decorate(goal, route, 'self', dict(key=route), 'route') for route in self._routes(goal)]
        route = prefix[1]
        if route not in self._routes(goal):
            raise ValueError('unknown route')
        if len(prefix) == 2:
            return [self.decorate(goal, route, target, dict(key=target), 'object') for target in self._targets(goal, route)]
        target = prefix[2]
        if target not in self._targets(goal, route):
            raise ValueError('unknown target')
        if len(prefix) == 3:
            return [self.decorate(goal, route, target, row, 'terms') for row in self._terms(goal, route, target)][:MAX_OPTIONS]
        raise ValueError('invalid decision stage')


def encode(context, mind, options):
    vectors = []
    state = mind.state
    view = context['observation']
    for option in options:
        relation = state['relations'].get(option.get('contact', option['target']), {})
        extras = [state['traits'][key] / 100 for key in TRAITS] + [state['values'][key] / 100 for key in VALUES]
        extras += [float(option['goal'] == key) for key in GOALS]
        extras += [float(option['route'] == key) for key in ROUTES]
        extras += [float(option['stage'] == key) for key in STAGES]
        extras += [option['effects'][key] for key in EFFECTS]
        extras += [float(view.get('active_work') is not None), min(2., view['self']['money'] / 40),
                   state['emotions']['frustration'] / 100, state['emotions']['gratitude'] / 100,
                   float(relation.get('fulfillment') is not None), (relation.get('fulfillment') or 0) / 100,
                   relation.get('affinity', 0) / 100,
                   float(bool(state['goals']) and state['goals'][0]['kind'] == option['goal']),
                   state['interests']['learning'] / 100, state['interests']['growth'] / 100]
        vectors.append(option.get('base', [0.] * 148) + extras)
    return np.asarray(vectors, np.float32).reshape(len(options), WIDTH)


def choose(context, mind, scorer, beam=2, collect=None):
    space = DecisionSpace(context, mind)
    frontier, trace = [()], []
    for stage in range(4):
        next_frontier = []
        groups = [(prefix, space.options(prefix)) for prefix in frontier]
        nonempty = [(prefix, options) for prefix, options in groups if options]
        if not nonempty:
            raise ValueError('no staged options')
        stacked = np.concatenate([encode(context, mind, options) for _, options in nonempty])
        scores = np.asarray(scorer.score(stacked), np.float32)
        if scores.shape != (len(stacked),) or not np.isfinite(scores).all():
            raise ValueError('invalid staged model scores')
        offset = 0
        for prefix, options in nonempty:
            local = scores[offset:offset + len(options)]
            offset += len(options)
            order = sorted(range(len(options)), key=lambda index: (-float(local[index]), options[index]['key']))
            retained = order[:beam]
            trace.append(dict(stage=STAGES[stage], prefix=list(prefix), options=options,
                              scores=local.tolist(), retained=retained, truncated=max(0, len(options) - beam)))
            if collect is not None:
                collect(context, mind, options)
            for index in retained:
                option = options[index]
                next_frontier.append(option if stage == 3 else prefix + (option['key'],))
        frontier = next_frontier[:16]
    final = [dict(option, stage='final') for option in frontier]
    waiting = space.decorate(mind.state['goals'][0]['kind'] if mind.state['goals'] else 'growth',
                              'wait', 'self', space._terms('growth', 'wait', 'self')[0], 'final')
    final.append(waiting)
    values = encode(context, mind, final)
    scores = np.asarray(scorer.score(values), np.float32)
    if scores.shape != (len(final),) or not np.isfinite(scores).all():
        raise ValueError('invalid final scores')
    selected = sorted(range(len(final)), key=lambda index: (-float(scores[index]), final[index]['key']))[0]
    trace.append(dict(stage='final', options=final, scores=scores.tolist(), selected=selected))
    if collect is not None:
        collect(context, mind, final)
    return final[selected], trace
