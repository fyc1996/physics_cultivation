"""Standalone width-96 native parameter decoder (no world-state access).

Parent integration::

    scorer.decoder = ParameterDecoder().to(scorer.device)
    sources = build_sources(context['observation'], mind)
    decoded = scorer.decoder(latent.reshape(96), goal_embedding.reshape(96), sources)
    # decoded.rows are ordinary option rows; assess/encode them using the existing
    # policy_v64 candidate loop BEFORE its old final-12 selection. Do not call
    # policy_v64.options again to regenerate their terms. ProposalModel still gets
    # 32 features + 64 semantic features + 4*16 memory = 160, unchanged.
    observed = command_tensors(actual_native_commands, sources, device=scorer.device)
    loss = scorer.decoder.loss(latent.reshape(96), goal_embedding.reshape(96), sources, observed)

One decision / one selected goal per call. Goal embeddings are supplied by the
parent goal encoder, never derived from goal IDs. Register this module in the
parent optimizer/checkpoint and add this file to its model-source binding.
No parent weights, checkpoint format or runtime are changed by this module.

The legal source menu is factored as verb -> target pointer -> command binding;
numeric terms use an autoregressive discretized logistic distribution. Inference
expands lower/upper/current/learned rounded values at EACH numeric step, filters
known conflicts, and returns all rows without a beam/final-12 limit. ``logits``
are joint log probabilities (not normalized over this sparse expansion);
``log_probs`` normalizes the returned menu for sampling/ranking. Training consumes
actual integer command tensors, including terms absent from the sparse expansion,
and uses the full bounded integer distribution, not detached generated labels.

IDs are opaque replayable pointers in Source/actions only: no hash, embedding,
numeric suffix or lexical ID features reach the network. Source builders accept
only an actor's delivered observation, not SocialWorld/state/debug snapshots.
Unknown counterparty resources/willingness remain uncertain: legal here means
known native constraints, subject to authoritative concurrency/state validation.
Registry coverage is deliberately commission + teaching + wait and teaching's
travel/work/exit/withdraw continuations; unsupported native verbs are not guessed.
"""
from copy import deepcopy
from dataclasses import dataclass
import json
import math
from types import SimpleNamespace

import torch
from torch import nn
from torch.nn import functional as F

from prototype.shared_world import commission_v64 as commissions
from prototype.shared_world.social_v55 import TEACH_SECONDS
from . import teaching_v63 as teaching

WIDTH = 96
VERBS = ('wait', 'commission_offer', 'commission_reply', 'commission_deliver',
         'commission_claim', 'commission_remedy', 'society_propose', 'society_respond',
         'society_withdraw', 'society_work', 'society_exit', 'travel')
PARAMETERS = ('quantity', 'unit_price', 'seconds', 'terms.fee', 'terms.seconds')
# Exact command fields; decision-dependent shapes are declared separately.
NATIVE_SCHEMAS = {
    'commission_offer': ('to:pointer', 'item:pointer', 'quantity:int[1,1000]',
                         'unit_price:int[1,100]', 'seconds:int[1,604800]'),
    'commission_reply': {'accept/decline': ('order:pointer', 'version:exact', 'decision:enum'),
                         'counter': ('order:pointer', 'version:exact', 'decision:enum', 'unit_price:int[1,100]')},
    'commission_deliver': ('order:pointer', 'version:exact', 'lot:pointer', 'quantity:int[1,remaining/stock]'),
    'commission_claim': ('order:pointer', 'version:exact'),
    'commission_remedy': {'close/accept/decline': ('order:pointer', 'version:exact', 'decision:enum'),
                          'extend': ('order:pointer', 'version:exact', 'decision:enum', 'seconds:int[1,604800]')},
    'society_propose': ('to:pointer', 'kind:teaching', 'ttl:int[1,604800]',
                        'terms:{teacher:pointer,recipe:pointer,fee:int[0,10000],seconds:int[TEACH_SECONDS,28800]}'),
    'society_respond': {'accept/decline': ('proposal:pointer', 'version:exact', 'decision:enum'),
                        'counter': ('proposal:pointer', 'version:exact', 'decision:enum',
                                    'terms:{teacher:pointer,recipe:pointer,fee:int[0,10000],seconds:int[TEACH_SECONDS,28800]}')},
    'society_withdraw': ('proposal:pointer', 'version:exact'),
    'society_work': ('agreement:pointer',), 'society_exit': ('agreement:pointer',),
    'travel': ('place:pointer',), 'wait': ('seconds:int[300,300]',),
}


def _key(value):
    # Serialization is a replay key, never a neural feature or identity hash.
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


def _get(terms, path):
    for part in path.split('.'):
        terms = terms[part]
    return terms


def _set(terms, path, value):
    parts = path.split('.')
    for part in parts[:-1]:
        terms = terms[part]
    terms[parts[-1]] = value


@dataclass(frozen=True)
class Bound:
    """Inclusive native integer bound and its actor-visible provenance."""
    path: str
    low: int
    high: int
    provenance: str


@dataclass
class Source:
    """One typed binding; IDs live in action/target/references, not records."""
    action: dict
    target: str
    bounds: tuple[Bound, ...] = ()
    references: tuple[str, ...] = ()
    records: tuple[tuple[float, ...], ...] = ()
    objective: str = 'agreement.resolve'
    forbidden: tuple[str, ...] = ()
    # Forbidden teaching lesson payloads, independent of TTL/proposal ID.
    forbidden_lessons: tuple[str, ...] = ()

    @property
    def verb(self):
        return self.action['verb']


def _number(value):
    return math.copysign(math.log1p(abs(value)) / 12, value)


def _records(view, target, mind):
    rows = []
    topics = ('money', 'inventory', 'skills', 'location')
    for r in view.get('interactions', {}).get('evidence', ()):
        if r.get('to') != view['actor'] or r.get('subject') != target or r['at'] > view['at']:
            continue
        topic, value = r.get('topic'), r.get('value')
        numbers = []
        if type(value) in (int, float):
            numbers = [value]
        elif topic == 'inventory' and isinstance(value, list):
            numbers = [l['quantity'] for l in value if type(l.get('quantity')) is int]
        elif topic == 'skills' and isinstance(value, dict):
            numbers = [len(value.get('recipes', ()))]
        rows.append(tuple([float(topic == t) for t in topics] +
            [float(r.get('source') == 'verified_personal_snapshot'),
             _number(view['at'] - r['at']), _number(sum(numbers)), _number(len(numbers))] + [0.] * 8))
    for ep in getattr(mind, 'state', {}).get('episodes', ()):
        if ep.get('target') == target and ep.get('at', math.inf) <= view['at']:
            verb = ep.get('action', {}).get('verb')
            rows.append(tuple([0.] * 8 + [float(ep.get('accepted') is True),
                float(ep.get('accepted') is False), _number(view['at'] - ep['at']),
                float(verb in commissions.VERBS), float(str(verb).startswith('society_'))] + [0.] * 3))
    return tuple(rows)


def _limits(source, bound, terms):
    high = bound.high
    if source.verb == 'commission_offer' and bound.path == 'unit_price':
        high = min(high, 10000 // terms['quantity'])
    return bound.low, high


def _legal(source, action):
    if action['verb'] != source.verb:
        return False
    shape = deepcopy(action)
    try:
        for bound in source.bounds:
            n = _get(action['terms'], bound.path)
            lo, hi = _limits(source, bound, action['terms'])
            if type(n) is not int or not lo <= n <= hi:
                return False
            _set(shape['terms'], bound.path, _get(source.action['terms'], bound.path))
    except (KeyError, TypeError, ZeroDivisionError):
        return False
    if shape != source.action or _key(action) in source.forbidden:
        return False
    lesson = action['terms'].get('terms')
    return not isinstance(lesson, dict) or _key(lesson) not in source.forbidden_lessons


def build_sources(view, mind=None):
    """Read only private K. No legacy goal, option, or memory-count truncation.

    Native caps are combined with received inventory/remaining order stock.
    Teaching fees are capped by own spendable cash when the actor is student;
    a teacher's asking price never assumes unseen student funds.
    """
    mind = mind or SimpleNamespace(state={'episodes': []})
    actor, now = view['actor'], view['at']
    if not view.get('self', {}).get('alive', True):
        return []
    rows = list(commissions.options(view))
    # A current boundary quote (seller asks 100 / buyer offers 1) may have no
    # +/-1 legacy counter seed, but still admits many legal counterprices.
    for order in view.get('commissions', ()):
        if (order['status'] == 'open' and order['due'] > now and order['author'] != actor
                and actor in (order['buyer'], order['seller'])):
            peer = order['seller'] if actor == order['buyer'] else order['buyer']
            rows.append(dict(action=dict(verb='commission_reply', terms=dict(
                order=order['id'], version=order['version'], decision='counter',
                unit_price=order['unit_price'])), target=peer, evidence_refs=[order['id']]))
    t = teaching._Teaching(view, mind)
    rows.extend(t.rows() or ())
    # Include free/low-cash initial lessons even when old fixed FEES has no seed.
    for peer in sorted(t.contacts - t.ended):
        known = t.peer_skills(peer)
        for recipe, minimum in TEACH_SECONDS.items():
            if (recipe in t.skills) == (recipe in known):
                continue
            teacher = actor if recipe in t.skills else peer
            if teacher == peer and not t.skill_report(peer):
                continue
            lesson = dict(teacher=teacher, recipe=recipe, seconds=minimum, fee=0)
            rows.append(teaching._row(dict(verb='society_propose', terms=dict(
                to=peer, kind='teaching', ttl=86400, terms=lesson)), actor, peer, lesson))
    rows.append(dict(action=dict(verb='wait', terms=dict(seconds=300)), target=actor,
                     objective='self.wait', evidence_refs=[]))
    orders = {r['id']: r for r in view.get('commissions', ())}
    lots = {r['id']: r for r in view.get('inventory', ())}
    sources = {}
    for row in rows:
        action = deepcopy(row['action'])
        verb, terms = action['verb'], action['terms']
        peer = row.get('target', actor)
        bounds, forbidden, lessons = [], [], []
        refs = tuple(row.get('evidence_refs', ()))
        if verb == 'commission_offer':
            # Aggregate only the latest verified, delivered inventory report.
            facts = [r for r in view.get('interactions', {}).get('evidence', ())
                     if r.get('to') == actor and r.get('subject') == peer and r.get('topic') == 'inventory'
                     and r.get('source') == 'verified_personal_snapshot' and now-1800 <= r['at'] <= now
                     and isinstance(r.get('value'), list)]
            if not facts:
                continue
            fact = max(facts, key=lambda r: r['at'])
            stock = sum(l['quantity'] for l in fact['value'] if l['item'] == terms['item'])
            if stock < 1:
                continue
            bounds = [Bound('quantity', 1, min(1000, stock), fact['id']),
                      Bound('unit_price', 1, 100, 'native:commission_terms'),
                      Bound('seconds', 600, 7200, 'decision:response_and_delivery_window')]
        elif verb == 'commission_reply' and terms['decision'] == 'counter':
            order = orders[terms['order']]
            bounds = [Bound('unit_price', 1, min(100, 10000 // order['quantity']), order['id'])]
            forbidden.append(_key(dict(verb=verb, terms=dict(terms, unit_price=order['unit_price']))))
        elif verb == 'commission_deliver':
            order, lot = orders[terms['order']], lots[terms['lot']]
            if view.get('active_work'):
                continue
            bounds = [Bound('quantity', 1, min(lot['quantity'], order['quantity']-order['delivered']), lot['id'])]
        elif verb == 'commission_remedy' and terms['decision'] == 'extend':
            bounds = [Bound('seconds', 600, 7200, terms['order'])]
        if verb in ('society_propose', 'society_respond') and isinstance(terms.get('terms'), dict):
            lesson = terms['terms']
            if lesson.get('recipe') not in TEACH_SECONDS:
                continue
            if peer in t.ended or t.skill_conflict(peer, lesson):
                continue
            cap = 10000 if lesson['teacher'] == actor else min(10000, t.cash or 0)
            bounds = [Bound('terms.fee', 0, cap, 'own:spendable_money' if lesson['teacher'] != actor else 'native:teaching_terms'),
                      Bound('terms.seconds', TEACH_SECONDS[lesson['recipe']], 28800, 'native:TEACH_SECONDS')]
            proposal = t.proposals.get(terms.get('proposal'))
            for p in t.related(t.open, peer, lesson):
                lessons.append(_key(p['terms']))
            if proposal:
                lessons.extend(_key(p['terms']) for p in t.history(proposal))
            if not proposal and t.related(t.active, peer, lesson):
                continue
        elif verb.startswith('society_') or verb == 'travel':
            plan = t.assess(row)
            if plan and plan['feasibility'] == 'blocked':
                continue
        source = Source(action, peer, tuple(bounds), refs, _records(view, peer, mind),
                        row.get('objective', 'agreement.resolve'), tuple(forbidden), tuple(lessons))
        # Canonicalize templates by replacing only variable fields. Keep quote
        # values in the representative, so current terms are generation anchors.
        shape = deepcopy(action)
        for bound in bounds:
            _set(shape['terms'], bound.path, None)
        key = _key((shape, peer))
        if key not in sources:
            sources[key] = source
    return list(sources.values())


@dataclass
class CommandTensors:
    """Observed native commands: source pointers [N], actual values [N,5].

    NaN denotes an absent parameter. Pointers refer to exactly the supplied
    source list; rebuild after permutations. IDs never enter float features.
    """
    source: torch.Tensor
    values: torch.Tensor


def command_tensors(actions, sources, *, device=None):
    indices, values = [], []
    for action in actions:
        matches = [i for i, s in enumerate(sources) if _legal(s, action)]
        if len(matches) != 1:
            raise ValueError('Observed command must match exactly one legal visible source')
        i = matches[0]
        row = [float('nan')] * len(PARAMETERS)
        for b in sources[i].bounds:
            row[PARAMETERS.index(b.path)] = _get(action['terms'], b.path)
        indices.append(i)
        values.append(row)
    return CommandTensors(torch.tensor(indices, dtype=torch.long, device=device),
                          torch.tensor(values, dtype=torch.float32, device=device).reshape(-1, len(PARAMETERS)))


@dataclass
class DecoderOutput:
    rows: list[dict]
    logits: torch.Tensor

    @property
    def log_probs(self):
        return self.logits.log_softmax(0)


class ParameterDecoder(nn.Module):
    """Trainable structured pointer decoder; forward and loss retain autograd.

    context/goal: [96] or [1,96]. Sources are one decision's visible bindings.
    ``loss`` is teacher-forced NLL of verb, target, binding and all integer
    parameters. No inference candidate label or final rank is used as a target.
    """
    def __init__(self, width=WIDTH):
        super().__init__()
        if width != WIDTH:
            raise ValueError('v64 decoder width must be 96')
        self.context = nn.Linear(width, width)
        self.goal = nn.Linear(width, width, bias=False)
        self.memory = nn.Linear(16, width, bias=False)
        self.verb = nn.Embedding(len(VERBS), width)
        self.binding = nn.Linear(16, width)
        self.readout = nn.Linear(width, 1)
        self.parameter = nn.Embedding(len(PARAMETERS), width)
        self.parameter_head = nn.Linear(width, 2)
        self.update = nn.GRUCell(1, width)

    def _states(self, context, goal, sources):
        context, goal = context.reshape(-1), goal.reshape(-1)
        if context.shape != (WIDTH,) or goal.shape != (WIDTH,):
            raise ValueError('One context and selected goal of width 96 required')
        query = (self.context(context) + self.goal(goal)).tanh()
        states = []
        for s in sources:
            records = query.new_tensor(s.records).reshape(-1, 16)
            if records.numel():
                encoded = self.memory(records)
                weights = (encoded @ query / WIDTH**.5).softmax(0)
                memory = (weights[:, None] * encoded).sum(0)
            else:
                memory = torch.zeros_like(query)
            terms = s.action['terms']
            decision = terms.get('decision', '')
            features = [float(decision == d) for d in ('accept', 'decline', 'counter', 'extend', 'close')]
            lesson = terms.get('terms', {})
            features += [float(lesson.get('recipe') == r) for r in TEACH_SECONDS]
            features += [float(lesson.get('teacher') == s.target)]
            for path in ('version', 'ttl', 'quantity', 'unit_price', 'seconds', 'terms.fee', 'terms.seconds'):
                try:
                    features.append(_number(_get(terms, path)))
                except KeyError:
                    features.append(0.)
            features.append(float(bool(s.bounds)))
            state = (query + memory + self.verb.weight[VERBS.index(s.verb)]
                     + self.binding(query.new_tensor(features))).tanh()
            states.append(state)
        return torch.stack(states) if states else query.new_empty((0, WIDTH))

    def _source_log_probs(self, states, sources):
        if not sources:
            return states.new_empty(0)
        score = self.readout(states).squeeze(-1)
        # Mean pooling, rather than sum/logsumexp, prevents option multiplicity
        # from automatically increasing a verb or target's probability.
        verbs = list(dict.fromkeys(s.verb for s in sources))
        verb_scores, target_scores, groups = [], [], []
        for verb in verbs:
            targets = list(dict.fromkeys(s.target for s in sources if s.verb == verb))
            indices = [[i for i, s in enumerate(sources) if s.verb == verb and s.target == target]
                       for target in targets]
            scores = torch.stack([score[ix].mean() for ix in indices])
            groups.append(indices)
            target_scores.append(scores.log_softmax(0))
            verb_scores.append(scores.mean())
        verb_log = torch.stack(verb_scores).log_softmax(0)
        result = [None] * len(sources)
        for v, targets in enumerate(groups):
            for t, ix in enumerate(targets):
                binding_log = score[ix].log_softmax(0)
                for j, i in enumerate(ix):
                    result[i] = verb_log[v] + target_scores[v][t] + binding_log[j]
        return torch.stack(result)

    def _distribution(self, state, bound, low, high):
        h = (state + self.parameter.weight[PARAMETERS.index(bound.path)]).tanh()
        mean, raw_scale = self.parameter_head(h).unbind()
        return mean.sigmoid(), F.softplus(raw_scale) + .02

    @staticmethod
    def _integer_log_prob(value, low, high, mean, scale):
        if high == low:
            return mean * 0
        # Float64 CDF subtraction keeps large second ranges numerically stable.
        width = high - low + 1
        mean, scale = mean.double(), scale.double()
        x = (value - low + .5) / width
        left, right = (x - .5/width - mean)/scale, (x + .5/width - mean)/scale
        mass = torch.sigmoid(right) - torch.sigmoid(left)
        normalizer = torch.sigmoid((1-mean)/scale) - torch.sigmoid(-mean/scale)
        return (mass.clamp_min(1e-30).log() - normalizer.clamp_min(1e-30).log()).float()

    def _next(self, state, value, low, high):
        normalized = (value-low) / max(1, high-low)
        return self.update(state.new_tensor([normalized]), state)

    def forward(self, context, goal, sources):
        states = self._states(context, goal, sources)
        source_log = self._source_log_probs(states, sources)
        rows, logits, seen = [], [], set()
        for i, source in enumerate(sources):
            partial = [(deepcopy(source.action), states[i], source_log[i])]
            for bound in source.bounds:
                expanded = []
                for action, state, score in partial:
                    low, high = _limits(source, bound, action['terms'])
                    mean, scale = self._distribution(state, bound, low, high)
                    predicted = round(low + float(mean.detach()) * (high-low))
                    current = _get(source.action['terms'], bound.path)
                    choices = sorted({low, high, predicted, max(low, min(high, current))})
                    for value in choices:
                        revised = deepcopy(action)
                        _set(revised['terms'], bound.path, value)
                        probability = self._integer_log_prob(value, low, high, mean, scale)
                        expanded.append((revised, self._next(state, value, low, high), score+probability))
                partial = expanded
            for action, _, score in partial:
                key = _key(action)
                if key in seen or not _legal(source, action):
                    continue
                seen.add(key)
                rows.append(dict(key=key, action=action, route=source.verb, target=source.target,
                                 objective=source.objective, domain='cooperation' if source.verb.startswith('society_') else 'agreement',
                                 evidence_refs=list(source.references), decoder_source=i))
                logits.append(score)
        return DecoderOutput(rows, torch.stack(logits) if logits else states.new_empty(0))

    def loss(self, context, goal, sources, observed):
        """Mean teacher-forced NLL from actual source pointers/integer tensors.

        Empty batches and malformed/out-of-range/forbidden observations raise;
        no clipping or silent dropping. ``command_tensors`` validates dictionary
        commands, and this entry point also validates directly supplied tensors.
        """
        if observed.source.ndim != 1 or observed.values.shape != (len(observed.source), len(PARAMETERS)) or not len(observed.source):
            raise ValueError('Nonempty source [N] and values [N,5] required')
        if observed.source.dtype != torch.long:
            raise ValueError('source must contain long pointers')
        states = self._states(context, goal, sources)
        log_probs = self._source_log_probs(states, sources)
        losses = []
        for pointer, values in zip(observed.source, observed.values):
            i = int(pointer)
            if not 0 <= i < len(sources):
                raise ValueError('Source pointer out of range')
            source, state, score = sources[i], states[i], log_probs[i]
            action = deepcopy(source.action)
            present = {PARAMETERS.index(b.path) for b in source.bounds}
            if any(not bool(torch.isnan(v)) for j, v in enumerate(values) if j not in present):
                raise ValueError('Unexpected parameter tensor value')
            for bound in source.bounds:
                value = float(values[PARAMETERS.index(bound.path)])
                low, high = _limits(source, bound, action['terms'])
                if not math.isfinite(value) or value != int(value) or not low <= value <= high:
                    raise ValueError('Observed integer outside visible bounds')
                _set(action['terms'], bound.path, int(value))
                mean, scale = self._distribution(state, bound, low, high)
                score = score + self._integer_log_prob(value, low, high, mean, scale)
                state = self._next(state, value, low, high)
            if not _legal(source, action):
                raise ValueError('Observed forbidden command')
            losses.append(-score)
        return torch.stack(losses).mean()
