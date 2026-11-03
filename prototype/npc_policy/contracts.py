"""Versioned policy boundaries. No World, model runtime, or executor is imported.

Validation proves shape/version/binding, not the truth of a supplied observation
or the existence of a network call. Projection and execution audits prove those.
"""
from collections.abc import Mapping
from dataclasses import dataclass, fields, is_dataclass
import math
import re
from types import MappingProxyType

REQUEST_SCHEMA = 'npc-policy-request/0.1'
RESULT_SCHEMA = 'npc-policy-result/0.1'
MANIFEST_SCHEMA = 'npc-policy-manifest/0.1'
KNOWLEDGE_SCHEMA = 'npc-policy-knowledge/0.1'
ACTION_SCHEMA = 'npc-policy-actions/0.1'
FEATURE_SCHEMA = 'npc-policy-features/0.1'
MAX_I64 = 2**63 - 1
RESOURCES = ('res.charcoal', 'res.binder', 'res.clean_water', 'res.ink')
PREFERENCES = ('growth', 'wealth', 'learning', 'autonomy', 'patience')

# These are executable subsets, not a list of capabilities a trained model has.
STRATEGIES = {
    'continue_plan': ('plan_control', 'preserve_current_work', ('continue',)),
    'interrupt_plan': ('plan_control', 'release_time_and_accept_loss', ('cancel',)),
    'cultivate': ('cultivation', 'advance_cultivation', ('cultivate',)),
    'make_and_sell': ('processing', 'earn_from_crafting', ('process', 'sell')),
    'commission': ('cooperation', 'obtain_crafted_ink', ('commission',)),
    'offer_teaching': ('learning', 'earn_by_teaching', ('teach',)),
    'gather_and_make': ('processing', 'prepare_crafting_inputs', None),
    'sell_material': ('trade', 'earn_from_owned_material', ('sell',)),
    'sell_ink': ('trade', 'earn_from_owned_ink', ('sell',)),
    'buy_material': ('trade', 'obtain_known_offer', ('accept',)),
    'buy_ink': ('trade', 'obtain_known_offer', ('accept',)),
    'accept_commission': ('cooperation', 'earn_by_cooperation', ('accept',)),
    'seek_teaching': ('learning', 'learn_ink_recipe', ('accept',)),
    'decline': ('cooperation', 'avoid_unwanted_commitment', ('decline',)),
    'wait': ('plan_control', 'review_later', ('wait',)),
}
CAPABILITIES = tuple(sorted({entry[0] for entry in STRATEGIES.values()} | {'resource_acquisition'}))
# key -> (unit, scalar kind, inclusive minimum/maximum). F is NOT defined here.
FACT_FIELDS = {
    'self.money': ('currency_unit', 'integer', 0, MAX_I64),
    'self.progress': ('basis_point', 'integer', 0, 10000),
    'self.knows_ink': ('boolean', 'boolean', 0, 1),
    'self.busy': ('boolean', 'boolean', 0, 1),
    'self.alive': ('boolean', 'boolean', 0, 1),
    'seats.capacity': ('seat', 'integer', 0, MAX_I64),
    'seats.occupied': ('seat', 'integer', 0, MAX_I64),
    'workstation.busy': ('boolean', 'boolean', 0, 1),
    **{f'{owner}.{resource}': (unit, 'integer', 0, MAX_I64)
       for owner in ('self', 'stock')
       for resource, unit in zip(RESOURCES, ('gram', 'gram', 'litre', 'gram'))},
}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _integer(value, low=0, high=MAX_I64, label='integer'):
    _require(type(value) is int and low <= value <= high, f'invalid {label}')


def _text(value, label='identifier'):
    _require(isinstance(value, str) and bool(value.strip()) and len(value) <= 256,
             f'invalid {label}')


def _sequence(value):
    _require(isinstance(value, (list, tuple)), 'list/tuple required, not a string or scalar')
    return value


def _freeze(value):
    if isinstance(value, Mapping):
        _require(all(isinstance(k, str) for k in value), 'mapping keys must be strings')
        return MappingProxyType({k: _freeze(v) for k, v in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(v) for v in value)
    if is_dataclass(value) or value is None or type(value) in (str, int, bool):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    raise ValueError('snapshot must contain finite structured values')


def _wire(value):
    if is_dataclass(value):
        return {f.name: _wire(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, Mapping):
        return {k: _wire(v) for k, v in value.items()}
    if isinstance(value, tuple):
        return [_wire(v) for v in value]
    return value


class Wire:
    def to_dict(self):
        return _wire(self)

    @classmethod
    def from_dict(cls, data):
        _require(isinstance(data, Mapping), f'{cls.__name__} must be an object')
        _require(not set(data) - {f.name for f in fields(cls)}, f'unknown {cls.__name__} fields')
        if any(f.name == 'schema' for f in fields(cls)):
            _require('schema' in data, 'wire schema is required; no implicit migration')
        try:
            return cls(**data)
        except TypeError as exc:
            raise ValueError(f'malformed {cls.__name__}: {exc}') from exc


@dataclass(frozen=True)
class KnowledgeValue(Wire):
    state: str
    value: int | float | bool | None = None
    source: str = 'unknown'
    observed_at: int | None = None
    lower: int | float | None = None
    upper: int | float | None = None
    evidence_refs: tuple[str, ...] = ()
    declared_by: str | None = None

    def __post_init__(self):
        _require(self.state in ('unknown', 'known', 'estimate', 'conflicted', 'stale', 'not_applicable'),
                 'unsupported knowledge state')
        _require(self.source in ('unknown', 'direct', 'inspection', 'public_notice',
                                 'previous_public_notice', 'claim', 'inference', 'execution_feedback'),
                 'unsupported knowledge source')
        object.__setattr__(self, 'evidence_refs', tuple(_sequence(self.evidence_refs)))
        for ref in self.evidence_refs:
            _text(ref, 'evidence reference')
        if self.declared_by is not None:
            _text(self.declared_by, 'declarer')
        for number in (self.value, self.lower, self.upper):
            _require(number is None or type(number) in (int, bool) or
                     (type(number) is float and math.isfinite(number)), 'nonfinite/non-numeric fact')
        _require((self.lower is None) == (self.upper is None), 'incomplete estimate interval')
        if self.lower is not None:
            _require(type(self.lower) is not bool and type(self.upper) is not bool and
                     self.lower <= self.upper, 'invalid estimate interval')
            if self.value is not None:
                _require(self.lower <= self.value <= self.upper, 'estimate outside interval')
        if self.state in ('unknown', 'not_applicable'):
            _require(self.value is None and self.lower is None and self.observed_at is None and
                     self.source == 'unknown' and self.declared_by is None and not self.evidence_refs,
                     'unknown/inapplicable cannot carry a value or fabricated observation')
            return
        _require(self.source != 'unknown', 'known information needs provenance')
        _integer(self.observed_at, label='observation time')
        if self.source == 'claim':
            _require(self.declared_by is not None, 'a claim needs its declarer')
        if self.state == 'known':
            _require(self.value is not None and self.lower is None, 'known value required')
        elif self.state == 'estimate':
            _require(self.lower is not None, 'estimate needs an interval')
        elif self.state == 'conflicted':
            _require(self.value is None and self.lower is None and len(set(self.evidence_refs)) >= 2,
                     'conflict must keep distinct evidence, not a resolved value')
        elif self.state == 'stale':
            _require(self.value is not None or self.lower is not None, 'stale needs an old value/estimate')


def _step(data):
    _require(isinstance(data, Mapping), 'step must be an object')
    verb = data.get('verb')
    required = {
        'continue': set(), 'cancel': set(), 'cultivate': set(), 'process': set(),
        'sell': {'item', 'quantity', 'price'}, 'gather': {'item', 'quantity'},
        'commission': {'price'}, 'teach': {'price'}, 'accept': {'target'},
        'decline': {'target'}, 'wait': {'quantity'},
    }
    _require(verb in required and set(data) == required[verb] | {'verb'}, 'unsupported/malformed step')
    if 'item' in data:
        _integer(data['item'], 0, 2 if verb == 'gather' else 3, 'item index')
    if 'target' in data:
        _integer(data['target'], label='known offer reference')
    if 'price' in data:
        _integer(data['price'], 0, 10000, 'price')
    if 'quantity' in data:
        _integer(data['quantity'], 3600 if verb == 'wait' else 1,
                 172800 if verb == 'wait' else 1000000, 'quantity')
    return _freeze(data)


def _budget(data):
    _require(isinstance(data, Mapping) and set(data) == {'cash', 'seconds'}, 'invalid budget')
    _integer(data['cash'], label='cash budget')
    _integer(data['seconds'], 1, MAX_I64, 'time budget')
    return _freeze(data)


def _terms(data):
    if data is None:
        return None
    required = {'id', 'maker', 'kind', 'item', 'quantity', 'price', 'status', 'expires', 'declined_by_me'}
    _require(isinstance(data, Mapping) and set(data) == required, 'invalid quoted terms')
    for key in ('id', 'maker', 'expires'):
        _integer(data[key], label=key)
    _integer(data['item'], 0, 3, 'quoted item')
    _integer(data['quantity'], 0, 1000000, 'quoted quantity')
    _integer(data['price'], 0, 10000, 'quoted price')
    _require(data['kind'] in ('sell', 'commission', 'teach') and
             data['status'] in ('open', 'running', 'done', 'withdrawn', 'failed', 'expired') and
             type(data['declined_by_me']) is bool, 'invalid offer state')
    return _freeze(data)


@dataclass(frozen=True)
class Candidate(Wire):
    id: int
    strategy: str
    goal: str
    steps: tuple[Mapping, ...]
    budget: Mapping
    terms: Mapping | None = None

    def __post_init__(self):
        _integer(self.id, label='candidate id')
        _require(self.strategy in STRATEGIES, 'unsupported strategy')
        _, expected_goal, expected_verbs = STRATEGIES[self.strategy]
        _require(self.goal == expected_goal, 'strategy/goal mismatch')
        steps = tuple(_step(s) for s in _sequence(self.steps))
        verbs = tuple(s['verb'] for s in steps)
        if expected_verbs is None:
            _require(3 <= len(verbs) <= 5 and verbs[-2:] == ('process', 'sell') and
                     all(v == 'gather' for v in verbs[:-2]), 'invalid gather plan')
        else:
            _require(verbs == expected_verbs, 'unsupported strategy expansion')
        if self.strategy in ('sell_ink', 'make_and_sell', 'gather_and_make'):
            _require(steps[-1]['item'] == 3, 'ink strategy must sell ink')
        elif self.strategy == 'sell_material':
            _require(steps[-1]['item'] < 3, 'material strategy cannot sell ink')
        terms = _terms(self.terms)
        if self.strategy in ('buy_material', 'buy_ink', 'accept_commission', 'seek_teaching', 'decline'):
            _require(terms is not None and steps[0]['target'] == terms['id'], 'unbound offer')
            if self.strategy != 'decline':
                expected_kind = {'accept_commission': 'commission', 'seek_teaching': 'teach'}.get(self.strategy, 'sell')
                _require(terms['kind'] == expected_kind, 'wrong offer kind')
            if self.strategy == 'buy_ink':
                _require(terms['item'] == 3, 'buy ink requires ink quote')
            elif self.strategy == 'buy_material':
                _require(terms['item'] < 3, 'buy material requires material quote')
        else:
            _require(terms is None, 'unexpected quoted terms')
        object.__setattr__(self, 'steps', steps)
        object.__setattr__(self, 'budget', _budget(self.budget))
        object.__setattr__(self, 'terms', terms)

    @property
    def capability(self):
        return STRATEGIES[self.strategy][0]

    @property
    def required_capabilities(self):
        capabilities = {self.capability}
        by_verb = {'process': 'processing', 'gather': 'resource_acquisition', 'sell': 'trade'}
        capabilities.update(by_verb[s['verb']] for s in self.steps if s['verb'] in by_verb)
        if self.strategy == 'accept_commission':
            capabilities.add('processing')
        return frozenset(capabilities)


def _goal(data, at):
    if data is None:
        return None
    _require(isinstance(data, Mapping) and set(data) ==
             {'goal_id', 'kind', 'status', 'parent_id', 'known_since', 'cause_refs'}, 'invalid goal snapshot')
    for key in ('goal_id', 'kind'):
        _text(data[key], key)
    if data['parent_id'] is not None:
        _text(data['parent_id'], 'parent goal')
        _require(data['parent_id'] != data['goal_id'], 'goal cannot parent itself')
    _integer(data['known_since'], 0, at, 'goal creation time')
    _require(data['status'] in ('dormant', 'active', 'blocked', 'suspended', 'completed', 'abandoned'),
             'invalid goal status')
    for ref in _sequence(data['cause_refs']):
        _text(ref, 'goal evidence')
    return _freeze(data)


def _plan(data, at, actor):
    if data is None:
        return None
    required = {'plan_id', 'goal_id', 'source_request_id', 'strategy', 'steps', 'cursor',
                'status', 'created_at', 'budget', 'cash_spent', 'blocked_reason'}
    _require(isinstance(data, Mapping) and required <= set(data) and
             set(data) <= required | {'terms'}, 'invalid plan snapshot')
    for key in ('plan_id', 'goal_id', 'source_request_id'):
        _text(data[key], key)
    _require(data['strategy'] in STRATEGIES and
             data['status'] in ('active', 'blocked', 'submitted', 'completed', 'cancelled'), 'invalid plan state')
    steps = tuple(_step(s) for s in _sequence(data['steps']))
    _require(bool(steps), 'empty plan')
    _integer(data['cursor'], 0, len(steps), 'plan cursor')
    if data['status'] == 'active':
        _require(data['cursor'] < len(steps), 'active cursor exhausted')
    _integer(data['created_at'], 0, at, 'plan creation time')
    budget = _budget(data['budget'])
    # Reused plans retain the original quote and the same supported expansion.
    previous = Candidate(0, data['strategy'], STRATEGIES[data['strategy']][1], steps, budget, data.get('terms'))
    _require(previous.terms is None or previous.terms['maker'] != actor, 'cannot accept/decline own quote')
    _integer(data['cash_spent'], 0, budget['cash'], 'cumulative cash spent')
    if data['blocked_reason'] is not None:
        _text(data['blocked_reason'], 'observed blocked reason')
    return _freeze({**data, 'steps': steps, 'budget': budget})


def _memories(items, at):
    answer = []
    for item in _sequence(items):
        _require(isinstance(item, Mapping) and set(item) ==
                 {'subject_ref', 'kind', 'event_ref', 'known_at', 'count', 'source'}, 'invalid memory')
        for key in ('subject_ref', 'kind', 'event_ref'):
            _text(item[key], key)
        _integer(item['known_at'], 0, at, 'memory time')
        _integer(item['count'], 1, MAX_I64, 'memory count')
        _require(item['source'] in ('execution_feedback', 'claim', 'inspection'), 'invalid memory source')
        answer.append(_freeze(item))
    return tuple(answer)


def _ongoing(items, actor):
    answer = []
    for item in _sequence(items):
        required = {'kind', 'actor', 'owner', 'reference', 'due'}
        _require(isinstance(item, Mapping) and required <= set(item) and
                 set(item) <= required | {'role', 'cancel_effect'}, 'invalid personal work')
        _require(item['kind'] in ('cultivate', 'process', 'gather', 'learn', 'wait'), 'unsupported work kind')
        for key in ('actor', 'owner', 'due'):
            _integer(item[key], label=key)
        _integer(item['reference'], -1, MAX_I64, 'work reference')
        _require(item['actor'] == actor or (item['kind'] == 'learn' and item['owner'] == actor),
                 'another persons private work')
        if item['kind'] == 'learn':
            _require(item.get('role') == ('pupil' if item['actor'] == actor else 'teacher'),
                     'invalid lesson role')
        else:
            _require('role' not in item, 'unexpected lesson role')
        if 'cancel_effect' in item:
            _text(item['cancel_effect'], 'known cancellation explanation')
        answer.append(_freeze(item))
    return tuple(answer)


def _agreements(items, actor):
    answer, seen = [], set()
    for item in _sequence(items):
        _require(isinstance(item, Mapping) and set(item) ==
                 {'id', 'kind', 'maker', 'taker', 'price', 'status', 'expires'}, 'invalid personal agreement')
        for key in ('id', 'maker', 'taker', 'expires'):
            _integer(item[key], label=key)
        _integer(item['price'], 0, 10000, 'agreed price')
        _require(item['kind'] in ('commission', 'teach') and item['status'] == 'running' and
                 item['maker'] != item['taker'] and actor in (item['maker'], item['taker']) and
                 item['id'] not in seen, 'invalid or foreign agreement')
        seen.add(item['id'])
        answer.append(_freeze(item))
    return tuple(answer)


@dataclass(frozen=True)
class DecisionRequest(Wire):
    request_id: str
    actor_id: int
    k_version: int
    at: int
    view: Mapping[str, KnowledgeValue]
    preferences: Mapping[str, int]
    goal: Mapping | None
    plan: Mapping | None
    memories: tuple[Mapping, ...]
    candidates: tuple[Candidate, ...]
    ongoing: tuple[Mapping, ...] = ()
    agreements: tuple[Mapping, ...] = ()
    notices_observed_at: int | None = None
    schema: str = REQUEST_SCHEMA
    knowledge_schema: str = KNOWLEDGE_SCHEMA
    action_schema: str = ACTION_SCHEMA

    def __post_init__(self):
        _require((self.schema, self.knowledge_schema, self.action_schema) ==
                 (REQUEST_SCHEMA, KNOWLEDGE_SCHEMA, ACTION_SCHEMA), 'unsupported request version')
        _text(self.request_id, 'request id')
        _integer(self.actor_id, label='actor id')
        _integer(self.k_version, 1, MAX_I64, 'K version')
        _integer(self.at, label='world time')
        if self.notices_observed_at is not None:
            _integer(self.notices_observed_at,0,self.at,'notice observation time')
        _require(isinstance(self.view, Mapping) and not set(self.view) - set(FACT_FIELDS), 'unregistered view field')
        view = {}
        for name, fact in self.view.items():
            if not isinstance(fact, KnowledgeValue):
                fact = KnowledgeValue.from_dict(fact)
            _require(fact.observed_at is None or fact.observed_at <= self.at, 'future observation')
            _, kind, low, high = FACT_FIELDS[name]
            for number in (fact.value, fact.lower, fact.upper):
                if number is None:
                    continue
                if kind == 'boolean':
                    _require(type(number) is bool and fact.lower is None, 'invalid boolean fact')
                else:
                    _integer(number, low, high, name)
            view[name] = fact
        _require(isinstance(self.preferences, Mapping) and
                 not set(self.preferences) - set(PREFERENCES), 'unsupported preference')
        for value in self.preferences.values():
            _integer(value, 0, 100, 'preference')
        options = tuple(c if isinstance(c, Candidate) else Candidate.from_dict(c) for c in _sequence(self.candidates))
        _require(bool(options) and tuple(c.id for c in options) == tuple(range(len(options))),
                 'candidates must have unique request-local indices 0..n-1')
        _require(all(c.terms is None or c.terms['maker'] != self.actor_id for c in options),
                 'cannot accept/decline own quote')
        object.__setattr__(self, 'view', _freeze(view))
        object.__setattr__(self, 'preferences', _freeze(self.preferences))
        object.__setattr__(self, 'goal', _goal(self.goal, self.at))
        object.__setattr__(self, 'plan', _plan(self.plan, self.at, self.actor_id))
        object.__setattr__(self, 'memories', _memories(self.memories, self.at))
        object.__setattr__(self, 'candidates', options)
        object.__setattr__(self, 'ongoing', _ongoing(self.ongoing, self.actor_id))
        object.__setattr__(self, 'agreements', _agreements(self.agreements, self.actor_id))

    def fact(self, field):
        _require(field in FACT_FIELDS, 'unregistered view field')
        return self.view.get(field, KnowledgeValue('unknown'))


@dataclass(frozen=True)
class PolicyManifest(Wire):
    rule_binding: str
    content_binding: str
    supported_capabilities: tuple[str, ...] = CAPABILITIES
    model_id: str = 'untrained'
    model_sha256: str | None = None
    feature_schema: str | None = None
    feature_count: int | None = None
    schema: str = MANIFEST_SCHEMA
    request_schema: str = REQUEST_SCHEMA
    knowledge_schema: str = KNOWLEDGE_SCHEMA
    action_schema: str = ACTION_SCHEMA

    def __post_init__(self):
        _require((self.schema, self.request_schema, self.knowledge_schema, self.action_schema) ==
                 (MANIFEST_SCHEMA, REQUEST_SCHEMA, KNOWLEDGE_SCHEMA, ACTION_SCHEMA), 'unsupported manifest version')
        for value in (self.rule_binding, self.content_binding, self.model_id):
            _text(value)
        caps = tuple(_sequence(self.supported_capabilities))
        _require(bool(caps) and len(set(caps)) == len(caps) and set(caps) <= set(CAPABILITIES),
                 'unsupported capabilities')
        object.__setattr__(self, 'supported_capabilities', caps)
        _require(self.feature_schema in (None, FEATURE_SCHEMA,'npc-policy-features/0.2'), 'unsupported feature version')
        _require((self.feature_count is None) == (self.feature_schema is None), 'incomplete feature binding')
        if self.feature_count is not None:
            _integer(self.feature_count, 1, 1000000, 'feature count')
        _require(self.model_sha256 is None or
                 (isinstance(self.model_sha256, str) and re.fullmatch('[0-9a-f]{64}', self.model_sha256)),
                 'invalid model digest')

    def require_deployable(self):
        _require(self.model_sha256 is not None and self.feature_count is not None and self.model_id != 'untrained',
                 'contract-only manifest is not a deployable network')


@dataclass(frozen=True)
class DecisionResult(Wire):
    request_id: str
    actor_id: int
    k_version: int
    choice: int
    backend_kind: str
    source: str
    model_id: str
    elapsed_ms: float
    call_id: str | None = None
    model_sha256: str | None = None
    feature_schema: str | None = None
    error: str | None = None
    schema: str = RESULT_SCHEMA

    def __post_init__(self):
        _require(self.schema == RESULT_SCHEMA, 'unsupported result version')
        for value in (self.request_id, self.model_id):
            _text(value)
        _integer(self.actor_id, label='actor id')
        _integer(self.k_version, 1, MAX_I64, 'K version')
        _integer(self.choice, label='choice')
        _require(type(self.elapsed_ms) in (int, float) and math.isfinite(self.elapsed_ms) and
                 self.elapsed_ms >= 0, 'invalid elapsed milliseconds')
        sources = {'policy_network': ('NETWORK_NEW', 'NETWORK_POLICY_REUSE'),
                   'rule': ('RULE_BASELINE',), 'qwen': ('MODEL_NEW', 'MODEL_POLICY_REUSE'),
                   'fallback': ('FALLBACK_RULE',), 'initialization': ('INITIALIZATION',)}
        _require(self.backend_kind in sources and self.source in sources[self.backend_kind], 'source/backend mismatch')
        if self.backend_kind in ('policy_network', 'qwen'):
            _text(self.call_id, 'model call/source authorization id')
        if self.backend_kind == 'fallback':
            _text(self.error, 'fallback reason')
        elif self.error is not None:
            _text(self.error, 'error')


def validate_batch(requests, manifest):
    _require(isinstance(manifest, PolicyManifest), 'manifest required')
    seen = set()
    for req in requests:
        _require(isinstance(req, DecisionRequest), 'versioned request required')
        _require(req.request_id not in seen, 'duplicate request id')
        seen.add(req.request_id)
        _require(all(c.required_capabilities <= set(manifest.supported_capabilities) for c in req.candidates),
                 'candidate capability unsupported by policy')


def validate_result(request, result, manifest):
    validate_batch((request,), manifest)
    _require(isinstance(result, DecisionResult), 'versioned result required')
    _require((result.request_id, result.actor_id, result.k_version) ==
             (request.request_id, request.actor_id, request.k_version), 'request/actor/K binding mismatch')
    _require(result.choice < len(request.candidates), 'choice outside own request')
    if result.backend_kind == 'policy_network':
        manifest.require_deployable()
        _require(result.model_id == manifest.model_id and result.model_sha256 == manifest.model_sha256 and
                 result.feature_schema == manifest.feature_schema and result.error is None,
                 'network/feature binding mismatch')


def read_legacy_qwen_input(data):
    """Historical inspection only. Never auto-migrate raw Qwen payloads to training."""
    _require(isinstance(data, Mapping) and data.get('schema') == 'strategy-choice/0.1',
             'unsupported legacy Qwen version')
    _require(all(k in data for k in ('self', 'K_version', 'at', 'candidates')), 'incomplete legacy input')
    _integer(data['K_version'], 1, MAX_I64, 'legacy K version')
    _integer(data['at'], label='legacy time')
    return _wire(_freeze(data))


def validate_experiment(config):
    """Reject a leaking world split before a sampler/trainer can consume it."""
    _require(isinstance(config, Mapping) and config.get('schema') == 'npc-policy-experiment/0.1',
             'unsupported experiment version')
    _require(config.get('split_unit') == 'world_and_shared_history', 'unsafe split unit')
    names = {'train', 'validation', 'blind_test'}
    groups, seeds = config.get('world_groups', {}), config.get('seed_pools', {})
    _require(isinstance(groups, Mapping) and isinstance(seeds, Mapping) and
             set(groups) == names and set(seeds) == names, 'incomplete split pools')
    seen_groups, seen_seeds = set(), set()
    for name in sorted(names):
        _require(isinstance(groups[name], (list, tuple)) and isinstance(seeds[name], (list, tuple)) and
                 bool(groups[name]) and len(groups[name]) == len(seeds[name]), 'inconsistent seed/group pool')
        for group, seed in zip(groups[name], seeds[name]):
            _text(group, 'world history group')
            _integer(seed, 1, 2**31 - 1, 'world seed')
            _require(group not in seen_groups and seed not in seen_seeds, 'world history/seed crosses splits')
            seen_groups.add(group)
            seen_seeds.add(seed)
    _require(config.get('generation_rules', {}).get('schema') == 'shared-world-grid/0.1',
             'unsupported world generator')
    PolicyManifest.from_dict(config.get('policy_manifest', {}))
