"""SF0-PL1 personal projection, candidate contract, encoder and rule teacher.

No design JSON is loaded here. Native debug truth is accessed only explicitly.
"""
import copy
import ctypes as ct
import json
import math
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parent
VERSION = 'SF0-PL1.0.0'
STATES = ('unknown', 'known', 'estimated', 'conflicted', 'not_applicable')
FIELDS = [
    ('caution', 100), ('patience', 100), ('integrity', 100), ('reciprocity', 100),
    ('goal_income', 100), ('goal_practice', 100), ('goal_help', 100), ('reserve_money', 50),
    ('own_money', 50), ('own_use_in', 240), ('sessions', 2), ('tool_held', 1), ('condition_seen', 100),
    ('trust', 100), ('familiarity', 100), ('return_estimate', 120), ('borrower_budget', 50),
    ('commitment_in', 240), ('obligation_count', 4), ('plan_remaining', 2),
    ('requested_fee', 10), ('requested_deposit', 20), ('requested_duration', 240),
    ('candidate_fee', 10), ('candidate_deposit', 20), ('candidate_duration', 240),
    ('opportunity_delay', 240), ('uncovered_risk', 20), ('negotiation_cost', 1),
    ('acceptance_estimate', 1), ('candidate_target_known', 1),
]
DIM = len(FIELDS) * 7 + 3


def kv(value=None, state='known', stale=False):
    r = {'state': state, 'stale': stale}
    if state in ('known', 'estimated'):
        r['value'] = value
    return r


def value(k, default=0):
    return k.get('value', default) if k['state'] in ('known', 'estimated') else default


def scenario(seed):
    r = random.Random(seed)
    # Explicit experiment-only generation; includes legal but unattractive requests.
    s = dict(seed=seed, caution=r.randrange(101), work_at=r.choice([5, 30, 60, 90, 120, 240, -1]),
             own_money=r.choice([0, 2, 10, 30, 50]), borrower_money=r.choice([0, 8, 20, 50]),
             hidden_crack=int(r.random() < .08), return_delay=r.choice([0, 0, 0, 20, 60]),
             fee=r.choice([0, 1, 2, 4, 8]), deposit=r.choice([0, 4, 8, 12, 16]),
             duration=r.choice([20, 40, 60, 120, 180, 240]))
    s['personal'] = {x: kv(r.randrange(101)) for x in
                     ('patience', 'integrity', 'reciprocity', 'goal_income', 'goal_practice', 'goal_help')}
    s['personal']['reserve_money'] = kv(r.choice([0, 5, 15, 30]))
    state = r.choice(STATES)
    s['personal']['trust'] = kv(r.choice([-80, -30, 0, 40, 90]), state, r.random() < .15)
    s['personal']['familiarity'] = kv(r.choice([0, 30, 80]))
    s['personal']['return_estimate'] = kv(r.choice([0, 10, 30]), r.choice(['unknown', 'estimated', 'conflicted']))
    # A received budget declaration is independent of actual hidden wallet, and can be wrong.
    s['personal']['borrower_budget'] = kv(r.choice([8, 20, 40]), r.choice(['unknown', 'estimated']))
    s['personal']['commitment_in'] = kv(r.choice([40, 100, 200]), r.choice(['known', 'not_applicable']))
    return s


def library():
    dll = ct.CDLL(str(ROOT / 'build/policy_native.dll'))
    dll.pl_create.restype = ct.c_void_p
    dll.pl_destroy.argtypes = [ct.c_void_p]
    dll.pl_reset.argtypes = [ct.c_void_p, ct.c_int, ct.c_longlong, *([ct.c_int] * 4), *([ct.c_longlong] * 3)]
    for name in ('pl_observe', 'pl_debug'):
        getattr(dll, name).argtypes = [ct.c_void_p]
        getattr(dll, name).restype = ct.c_char_p
    dll.pl_step.argtypes = [ct.c_void_p, ct.c_int, *([ct.c_longlong] * 3)]
    dll.pl_request.argtypes = [ct.c_void_p, *([ct.c_longlong] * 3)]
    dll.pl_save.argtypes = [ct.c_void_p, ct.c_wchar_p]
    return dll


class Environment:
    """One independent native World plus a small explicit K sidecar.

    reset(scenario), observe(), candidates(), step(candidate); debug() is W-only.
    step resolves an encounter and its declared scripted continuation. No action
    success is inferred from a network score. request() begins another encounter
    in the same World after previous settlement.
    """
    def __init__(self):
        self.dll = library()
        self.handle = self.dll.pl_create()
        self.spec = None
        self.start = 0
        self._allowed = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        if self.handle:
            self.dll.pl_destroy(self.handle)
            self.handle = None

    def reset(self, s):
        self.spec = copy.deepcopy(s)
        ok = self.dll.pl_reset(self.handle, s['caution'], s['work_at'], s['own_money'], s['borrower_money'],
                               s['hidden_crack'], s['return_delay'], s['fee'], s['deposit'], s['duration'])
        if not ok:
            raise RuntimeError('native reset failed')
        self.start = json.loads(self.dll.pl_observe(self.handle))['now']
        self._allowed = None
        return self.observe()

    def observe(self):
        raw = json.loads(self.dll.pl_observe(self.handle))
        k = copy.deepcopy(self.spec['personal'])
        for field in ('caution', 'own_money', 'sessions', 'tool_held', 'condition_seen'):
            k[field] = kv(int(raw[field]))
        k['own_use_in'] = kv(raw['own_use_at'] - raw['now']) if raw['own_use_at'] >= 0 else kv(state='not_applicable')
        if k['commitment_in']['state'] == 'known':
            k['commitment_in']['value'] -= raw['now'] - self.start
        # Personal appointment, not an implemented social-contract system.
        k['obligation_count'] = kv(int(k['commitment_in']['state'] == 'known'))
        k['plan_remaining'] = kv(max(0, 1 - raw['sessions']))
        for name, v in raw['requested'].items():
            k['requested_' + name] = kv(v)
        for name, field in k.items():
            # Provenance is available to audit and Qwen; tensor encodes state/staleness.
            field['observed_at'] = raw['now'] if name not in self.spec['personal'] else self.start
            field['evidence_refs'] = [
                'received_request' if name.startswith('requested_') else
                'received_budget_declaration' if name == 'borrower_budget' else
                'personal_relationship_memory' if name in ('trust', 'familiarity', 'return_estimate') else
                'self_reported_initial_preferences_or_appointment' if name in self.spec['personal'] else
                'self_observation']
        return dict(version=VERSION, view_revision=raw['now'], actor_ref='self', target_ref='requester', tool_ref='known_tool',
                    now=raw['now'], knowledge=k, feedback=raw['feedback'])

    def candidates(self):
        return candidates(self.observe())

    def step(self, c):
        # Bind only exact candidates from current personal view; stale/forged intents reject.
        if self._allowed == 'consumed' or c not in self.candidates():
            raise ValueError('invalid or consumed candidate')
        ok = self.dll.pl_step(self.handle, ('decline', 'accept', 'counter').index(c['kind']),
                              c['fee'], c['deposit'], c['duration'])
        if not ok:
            raise RuntimeError('native step failed')
        self._allowed = 'consumed'
        return self.observe()

    def request(self, fee=2, deposit=10, duration=60):
        if self._allowed != 'consumed':
            raise ValueError('previous encounter unresolved')
        if not self.dll.pl_request(self.handle, fee, deposit, duration):
            raise RuntimeError('native request failed')
        self._allowed = None
        return self.observe()

    def debug(self):
        return json.loads(self.dll.pl_debug(self.handle))

    def save(self, path):
        if not self.dll.pl_save(self.handle, str(Path(path).resolve())):
            raise RuntimeError('save failed')


def candidates(v):
    k = v['knowledge']
    fee, dep, dur = [int(value(k['requested_' + x])) for x in ('fee', 'deposit', 'duration')]
    result = [dict(kind='decline', fee=fee, deposit=dep, duration=dur, target='requester', tool='known_tool'),
              dict(kind='accept', fee=fee, deposit=dep, duration=dur, target='requester', tool='known_tool')]
    if value(k['tool_held']) == 0:
        result[0]['view_revision'] = v['view_revision']
        return result[:1]
    own = value(k['own_use_in'], 240)
    short = max(20, min(120, int(own) - 13))
    for f, d, t in [(2, 12, short), (2, 8, 40), (4, 14, 60), (1, 0, 40), (4, 6, 180)]:
        if (f, d, t) != (fee, dep, dur):
            result.append(dict(kind='counter', fee=f, deposit=d, duration=t, target='requester', tool='known_tool'))
    # Order is arbitrary, reproducible from visible terms/time, never actor IDs or W secrets.
    random.Random(fee * 997 + dep * 73 + dur + v['now']).shuffle(result)
    for c in result:
        c['view_revision'] = v['view_revision']
    return result


def features(v, c):
    # Existing KnowledgeValues are read-only; only derived keys are replaced.
    k = dict(v['knowledge'])
    for name in ('fee', 'deposit', 'duration'):
        k['candidate_' + name] = kv(c[name])
    delay = c['duration'] + 5 + value(k['return_estimate'])
    k['opportunity_delay'] = (kv(max(0, delay - value(k['own_use_in'])))
                              if k['own_use_in']['state'] == 'known' else kv(state='not_applicable'))
    k['uncovered_risk'] = kv(max(0, value(k['condition_seen']) / 10 - c['deposit']), 'estimated')
    k['negotiation_cost'] = kv(int(c['kind'] == 'counter'))
    budget = k['borrower_budget']
    accept = .9 if budget['state'] == 'unknown' else (0.95 if c['fee'] + c['deposit'] <= value(budget, 20) else .15)
    k['acceptance_estimate'] = kv(accept, 'estimated')
    k['candidate_target_known'] = kv(1)
    return k


def encode(v, cs):
    rows = []
    for c in cs:
        k = features(v, c)
        row = [float(c['kind'] == x) for x in ('decline', 'accept', 'counter')]
        for name, scale in FIELDS:
            x = k[name]
            if x['state'] not in STATES:
                raise ValueError('unregistered knowledge state')
            n = value(x) / scale
            row += [max(-4., min(4., n)), *[float(x['state'] == st) for st in STATES], float(x.get('stale', False))]
        rows.append(row)
    return rows


def teacher(v, cs):
    """Rule teacher v1: multiple reasonable replies receive soft ranking mass.

    Reads the same K/candidates as every backend. Never sees scenario/debug truth.
    Utilities are illustrative lending preferences, not official world rules.
    """
    k = v['knowledge']
    get = lambda x, default=0: value(k[x], default)
    caution, patience, integrity = [get(x) / 100 for x in ('caution', 'patience', 'integrity')]
    income, practice, help_goal = [get('goal_' + x) / 100 for x in ('income', 'practice', 'help')]
    trust = get('trust') / 100
    if k['trust'].get('stale'):
        trust *= .5
    uncertainty = {'known': .0, 'estimated': .3, 'unknown': .6, 'conflicted': 1., 'not_applicable': .5}[k['trust']['state']]
    scarcity = 1 + max(0, get('reserve_money') - get('own_money')) / 30
    scores = []
    for c in cs:
        if c['kind'] == 'decline':
            scores.append(0.)
            continue
        f = features(v, c)
        uncovered = value(f['uncovered_risk']) / 10
        risk = (0.5 + 2 * caution) * uncovered * (1.0 - .65 * trust + .4 * uncertainty)
        delay = value(f['opportunity_delay']) / 60
        appointment_delay = max(0, c['duration'] + 5 + get('return_estimate') - get('commitment_in', 10000)) / 60
        benefit = income * scarcity * c['fee'] / 2 + help_goal * (0.5 + .8 * trust + get('reciprocity') / 150)
        cost = risk + practice * 3 * delay + integrity * 2 * appointment_delay
        friction = (0.3 + .7 * (1 - patience)) * int(c['kind'] == 'counter')
        score = value(f['acceptance_estimate']) * (benefit - cost) - friction - caution * .2 * uncertainty
        scores.append(score)
    top = max(scores)
    mass = [math.exp(max(-60, (s - top) / .7)) for s in scores]
    return scores, [x / sum(mass) for x in mass]
