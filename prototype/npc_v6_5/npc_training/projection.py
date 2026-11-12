"""Reference operations that build or consume the versioned feature payload."""

from dataclasses import dataclass
from math import exp, isfinite, log


@dataclass(frozen=True)
class GoalProjection:
    fields: dict
    slot_refs: tuple


def goal_priority(goal, *, at_s, urgency_horizon_s=86400):
    deadline = goal.get("deadline_s")
    urgency = None if deadline is None else 1 - min(max(deadline - at_s, 0), urgency_horizon_s) / urgency_horizon_s
    return goal["activation"] * goal["importance"] * (1 + (urgency or 0)), urgency


def unique_goal_refs(refs):
    used = [ref for ref in refs if ref is not None]
    if len(set(used)) != len(used):
        raise ValueError("goal references must be unique")


def active_goal_weights(goals, at_s, urgency_horizon_s):
    records = tuple(goals)
    unique_goal_refs(goal["ref"] for goal in records)
    if type(at_s) is not int or at_s < 0 or type(urgency_horizon_s) is not int or urgency_horizon_s <= 0:
        raise ValueError("invalid goal clock")
    return [(goal, *goal_priority(goal, at_s=at_s, urgency_horizon_s=urgency_horizon_s))
            for goal in records if goal["status"] == "active"]


def desire_utility(goals, impacts, *, at_s, urgency_horizon_s=86400):
    weights = active_goal_weights(goals, at_s, urgency_horizon_s)
    return (sum(weight * impacts.get(goal["ref"], 0) for goal, weight, _ in weights)
            / max(1, sum(weight for _, weight, _ in weights)))


def goal_features(goals, *, at_s, available_time_s=None, urgency_horizon_s=86400):
    """Select four active goals without reducing the raw goal records."""
    if available_time_s is not None and (type(available_time_s) is not int or available_time_s < 0):
        raise ValueError("invalid goal clock or time budget")
    active = active_goal_weights(goals, at_s, urgency_horizon_s)
    active.sort(key=lambda entry: (
        -entry[1], entry[0].get("deadline_s") is None,
        entry[0].get("deadline_s") or 0, entry[0]["ref"],
    ))
    fields = {f"goal{i}.present": i <= len(active) for i in range(1, 5)}
    for i, (goal, weight, urgency) in enumerate(active[:4], 1):
        prefix = f"goal{i}"
        fields[f"{prefix}.kind"] = goal["kind"]
        fields[f"{prefix}.priority"] = weight / 2
        fields[f"{prefix}.progress"] = goal["progress"]
        fields[f"{prefix}.attainability"] = goal["attainability"]
        if "deadline_s" in goal:
            fields[f"{prefix}.urgency"] = urgency
        reserved = goal["reserved_time_s"]
        fields[f"{prefix}.reservation_fraction"] = (
            None if available_time_s is None else min(reserved / max(1, available_time_s), 1)
        )
    refs = tuple(goal["ref"] for goal, _, _ in active[:4])
    return GoalProjection(fields, refs + (None,) * (4 - len(refs)))


def verified_coefficients(groups, coefficients):
    traits = [trait for group in groups.values() for trait in group]
    if (len(traits) != 15 or len(set(traits)) != 15 or set(coefficients) != set(traits)
            or any(type(value) not in (int, float) or not -1 <= value <= 1
                   for value in coefficients.values())):
        raise ValueError("method coefficients must cover the 15 traits with scores in [-1, 1]")
    return traits


def method_summary(groups, coefficients):
    verified_coefficients(groups, coefficients)
    return {
        name: sum(coefficients[trait] for trait in traits) / len(traits)
        for name, traits in groups.items()
    }


def method_preference(groups, personality, coefficients):
    traits = verified_coefficients(groups, coefficients)
    if (set(personality) != set(traits)
            or any(type(value) is not int or not 0 <= value <= 100 for value in personality.values())):
        raise ValueError("personality must cover the 15 integer trait points")
    numerator = sum((personality[trait] - 50) / 50 * coefficients[trait] for trait in traits)
    return numerator / max(1, sum(abs(value) for value in coefficients.values()))


def packed_vector(vector):
    if (len(vector.values) != len(vector.applicable) or len(vector.values) != len(vector.known)
            or any(type(a) is not bool or type(k) is not bool or (k and not a)
                   for a, k in zip(vector.applicable, vector.known, strict=True))
            or any(type(v) not in (int, float) or not isfinite(v) or (not k and v != 0)
                   for v, k in zip(vector.values, vector.known, strict=True))):
        raise ValueError("invalid values or feature masks")
    return vector.values + tuple(map(float, vector.applicable)) + tuple(map(float, vector.known))


@dataclass(frozen=True)
class CandidateBatch:
    ids: tuple
    tensors: tuple
    valid_candidate: tuple


def pack_candidates(candidates, *, width, size, valid_ids=None):
    """Use stable candidate IDs for alignment. IDs never enter the numeric tensor."""
    if type(width) is not int or width < 1 or type(size) is not int or size < len(candidates):
        raise ValueError("invalid candidate tensor width or padding size")
    if any(type(identity) is not str or not identity for identity in candidates):
        raise ValueError("candidate ID must be a nonempty string")
    eligible = set(candidates) if valid_ids is None else set(valid_ids)
    if not eligible <= candidates.keys():
        raise ValueError("candidate validity refers to an unknown ID")
    order = tuple(sorted(candidates))
    empty = (0.,) * (3 * width)
    rows = tuple(packed_vector(candidates[key]) if key in eligible else empty for key in order)
    if any(len(row) != 3 * width for row in rows):
        raise ValueError("candidate feature width does not match batch contract")
    padding = size - len(order)
    return CandidateBatch(order + (None,) * padding, rows + (empty,) * padding,
                          tuple(key in eligible for key in order) + (False,) * padding)


def target_mask(batch, applicable, observed):
    keys = {key for key in batch.ids if key is not None}
    for data in (applicable, observed):
        if (not isinstance(data, dict) or not data.keys() <= keys
                or any(type(flag) is not bool for flag in data.values())):
            raise ValueError("outcome label masks must be boolean and keyed by candidate ID")
    return tuple(valid and applicable.get(key, False) and observed.get(key, False)
                 for key, valid in zip(batch.ids, batch.valid_candidate, strict=True))


def masked_log_softmax(batch, scores):
    scores = tuple(scores)
    valid = [score for active, score in zip(batch.valid_candidate, scores, strict=True) if active]
    if any(type(score) not in (int, float) or not isfinite(score) for score in valid):
        raise ValueError("non-finite score for a valid candidate")
    if not valid:
        return (None,) * len(scores)
    peak = max(valid)
    log_total = log(sum(exp(score - peak) for score in valid))
    return tuple(score - peak - log_total if active else None
                 for active, score in zip(batch.valid_candidate, scores, strict=True))


def select_candidate(batch, scores):
    valid = [(identity, score) for identity, eligible, score in zip(
        batch.ids, batch.valid_candidate, scores, strict=True
    ) if eligible]
    if any(type(score) not in (int, float) or not isfinite(score) for _, score in valid):
        raise ValueError("non-finite score for a valid candidate")
    return min(valid, key=lambda row: (-row[1], row[0]))[0] if valid else None
