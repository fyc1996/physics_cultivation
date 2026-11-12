"""Versioned, actor-visible input contract and Utility AI baseline."""

from dataclasses import dataclass
from math import isfinite

FEATURE_VERSION = "personality-value-1"
MAX_CANDIDATES = 16
RESIDUAL_LIMIT = .15
PERSONALITY = tuple("""
intellectual_curiosity aesthetic_sensitivity creative_imagination organization
productiveness responsibility sociability assertiveness energy_level compassion
respectfulness trust anxiety depression emotional_volatility
""".split())
VALUES = tuple("""
self_direction stimulation hedonism achievement power security conformity
tradition benevolence universalism
""".split())
GOALS = ("research", "cultivate", "supplies", "relationships")
ACTIONS = ("wait", "research", "cultivate", "travel", "investigate", "loan",
           "trade", "cooperate", "accept", "counter", "decline", "pressure")
OUTCOMES = ("accepted", "fulfilled_given_accepted", "progress", "loss", "duration", "severe_harm")
BINARY_OUTCOMES = (0, 1, 5)


def fields(prefix, names):
    return tuple(f"{prefix}.{name}" for name in names)


def slots(prefix, names, width):
    names = tuple(names)
    return fields(prefix, names + tuple(f"reserved_{i}" for i in range(width - len(names))))


STATE_FIELDS = (
    fields("personality", PERSONALITY) + fields("value", VALUES)
    + slots("morality", ("absolute", "conditional", "permissive"), 15)
    + slots("resources", ("wealth", "herbs", "research", "cultivation", "lifespan", "has_furnace_access"), 16)
    + tuple(name for i in range(4) for name in fields(f"goal{i}", (*GOALS, "weight", "progress")))
    + slots("emotion", ("discouragement", "agitation"), 8)
    + slots("experience", ("reliability_mean", "reliability_observations"), 16)
    + slots("commitment", ("borrower", "lender", "days_to_due", "proposer", "respondent"), 12)
    + slots("decision", ("active", "response", "evidence_known", "has_relationship_history"), 12)
)
CANDIDATE_FIELDS = (
    fields("action", (*ACTIONS, "proposal", "response", "continuation", "has_target"))
    + slots("terms", ("fee", "deposit", "days", "same_site", "destination", "distance",
                        "loan_terms", "trade_terms", "cooperate_terms"), 16)
    + slots("belief", ("reliability", "affinity", "evidence", "norm_known", "evidence_known",
                         "relationship_known"), 16)
    + fields("estimate", OUTCOMES)
    + fields("estimate_known", OUTCOMES)
    + fields("impact", (*VALUES, "openness", "conscientiousness", "extraversion",
                         "agreeableness", "negative_emotion", *GOALS, "relation"))
    + fields("cost", ("resource", "time", "risk", "moral", "switch", "repeat", "inertia", "burden"))
    + slots("presence", ("terms", "target", "destination", "evidence", "reliability",
                          "outcome_applicable", "goal_effect", "norm"), 8)
)


def clip(value, low=0., high=1.):
    return max(low, min(high, value))


@dataclass(frozen=True)
class Candidate:
    id: str
    kind: str
    target: int | None = None
    terms_kind: str = ""
    fee: int = 0
    deposit: int = 0
    days: int = 1
    destination: int | None = None
    distance: int = 0
    evidence: float | None = None
    reliability: float | None = None
    affinity: float = 0.
    prior: tuple = (None,) * 6
    values: tuple = (0.,) * 10
    methods: tuple = (0.,) * 15
    goals: tuple = (0.,) * 4
    q: float = 0.
    time: float = 0.
    risk: float = 0.
    moral: float = 0.
    inertia: float = 0.
    switching: float = 0.
    repetition: float = 0.
    emotion: float = 0.
    memory: float = 0.


@dataclass(frozen=True)
class Observation:
    revision: int
    personality: tuple
    values: tuple
    moral: str
    resources: tuple
    goal_weights: tuple
    goal_progress: tuple
    emotions: tuple
    experience: tuple
    commitments: tuple
    response: bool
    evidence_known: bool
    candidates: tuple


@dataclass(frozen=True)
class Scored:
    id: str
    score: float
    factors: tuple
    base: float
    residual: float
    inertia: float
    penalty: float


def value_weights(values):
    total = sum(values)
    return tuple(v / total for v in values) if total else (.1,) * len(VALUES)


def utility(v, d, p, r, c, moral=0.):
    return .30 * v + .30 * d + .10 * p + .15 * r - .15 * c - .20 * moral


def factors(obs, c, estimates=None):
    estimates = c.prior if estimates is None else estimates
    accept, fulfill, progress, loss, duration, harm = estimates
    reliability = (accept if accept is not None else 1.) * (fulfill if fulfill is not None else 1.)
    # The unconditional progress head already incorporates outcomes of failed proposals.
    progress_scale = reliability if progress is None else clip(progress, -1., 1.)
    value = sum(a * b for a, b in zip(c.values, value_weights(obs.values)))
    desire = sum(weight * impact for weight, impact in zip(obs.goal_weights, c.goals))
    desire *= progress_scale / max(1., sum(obs.goal_weights))
    method = sum((p - 50) / 50 * b for p, b in zip(obs.personality, c.methods))
    method /= max(1., sum(abs(b) for b in c.methods))
    relation = .5 * c.affinity + .3 * c.emotion + .2 * c.memory
    risk = c.risk if harm is None else clip(c.risk + harm * (1 + obs.personality[12] / 100))
    cost = .35 * (c.q if loss is None else loss) + .25 * (c.time if duration is None else duration) + .40 * risk
    return (value, desire, method, relation, cost, c.moral)


def rank(obs, residuals=None, forecasts=None, alpha=RESIDUAL_LIMIT):
    from math import tanh

    ranked = []
    for c in obs.candidates:
        forecast = None if forecasts is None else forecasts.get(c.id)
        if forecast is not None and any(v is not None and not isfinite(v) for v in forecast):
            forecast = None
        details = factors(obs, c, forecast)
        base = utility(*details)
        raw = 0. if residuals is None else residuals.get(c.id, 0.)
        adjustment = alpha * tanh(raw) if isfinite(raw) else 0.
        penalty = c.switching + c.repetition
        ranked.append(Scored(c.id, base + adjustment + c.inertia - penalty,
                             details, base, adjustment, c.inertia, penalty))
    return tuple(sorted(ranked, key=lambda result: (-result.score, result.id)))


def pack(values, width):
    return tuple(values) + (0.,) * (width - len(values))


def encode(obs, forecasts=None):
    goals = tuple(slot for i, (weight, progress) in enumerate(zip(obs.goal_weights, obs.goal_progress))
                  for slot in (*(float(i == j and weight > 0) for j in range(4)), weight / 2, progress))
    state = (
        tuple((p - 50) / 50 for p in obs.personality) + value_weights(obs.values)
        + pack(tuple(float(obs.moral == name) for name in ("absolute", "conditional", "permissive")), 15)
        + pack(obs.resources, 16) + goals + pack(obs.emotions, 8)
        + pack(obs.experience, 16) + pack(obs.commitments, 12)
        + pack((float(not obs.response), float(obs.response), float(obs.evidence_known),
                float(obs.experience[1] > 0)), 12)
    )
    rows = []
    for c in obs.candidates:
        estimate = c.prior if forecasts is None else forecasts.get(c.id, c.prior)
        target_known = c.target is not None
        has_terms = bool(c.terms_kind)
        known = tuple(float(item is not None) for item in estimate)
        methods = tuple(sum(c.methods[i:i + 3]) / 3 for i in range(0, 15, 3))
        rows.append(
            tuple(float({"return": "accept", "cancel": "decline"}.get(c.kind, c.kind) == kind) for kind in ACTIONS)
            + (float(c.kind in ("loan", "trade", "cooperate", "counter")), float(obs.response),
               float(c.kind in ("return", "cancel") or c.inertia > 0), float(target_known))
            + pack((c.fee / 16, c.deposit / 16, c.days / 12, float(target_known),
                    float(c.destination is not None), c.distance / 2,
                    *(float(c.terms_kind == kind) for kind in ("loan", "trade", "cooperate"))), 16)
            + pack((c.reliability or 0., c.affinity, c.evidence or 0., float(c.evidence is not None),
                    float(c.evidence is not None), float(c.reliability is not None)), 16)
            + tuple(item if item is not None else 0. for item in estimate) + known
            + c.values + methods + c.goals + (c.affinity,)
            + (c.q, c.time, c.risk, c.moral, c.switching, c.repetition, c.inertia, 0.)
            + pack((float(has_terms), float(target_known), float(c.destination is not None),
                    float(c.evidence is not None), float(c.reliability is not None),
                    float(any(known)), float(any(c.goals)), float(c.evidence is not None)), 8)
        )
    return state, tuple(rows)

