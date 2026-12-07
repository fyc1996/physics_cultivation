"""P2-01 deterministic stratified parameter sampler for the 40 base scenarios (V1.2 §8.2a)."""

from copy import deepcopy
from random import Random

from .actor_mind import DEFINITIONS, FIELDS

SAMPLER_VERSION = "p2-sampler/1"

TRAITS = tuple(DEFINITIONS["personality"]["required"])
VALUES = tuple(DEFINITIONS["values"]["required"])
MORAL_SUMMARY_KEYS = tuple(DEFINITIONS["morality"]["properties"]["summary"]["required"])
MORAL_METHODS = tuple(DEFINITIONS["morality"]["properties"]["principles"]["items"]["properties"]["method"]["enum"])
GOAL_KINDS = tuple(DEFINITIONS["goal"]["properties"]["kind"]["enum"])
EMOTION_KEYS = tuple(FIELDS["emotions"]["required"])
REALMS = ("foundation", "formation", "advanced")
PUBLIC_LABELS = ("正道", "魔道", "散修")

# V1.2 §7.3 / P0-04 frozen split seed namespaces
SPLIT_SEED_BOUNDS = {
    "train": (10000, 19999),
    "validation": (20000, 29999),
    "test": (30000, 39999),
    "regression": (40000, 49999),
    "challenge": (50000, 59999),
}
MAX_VARIANT_INDEX = 248


def derive_split_seed(split, base_seed, variant_index=0):
    """Deterministically derive a collision-free world_seed inside the frozen split namespace.

    Each split owns 10,000 seeds; with 40 base scenarios (offsets 1..40), variant_index in
    [0, 248] produces 249 * 40 = 9,960 unique seeds with zero wrap-around collisions.
    """
    if split not in SPLIT_SEED_BOUNDS:
        raise ValueError(f"unknown split: {split}")
    if type(variant_index) is not int or not (0 <= variant_index <= MAX_VARIANT_INDEX):
        raise ValueError(f"variant_index must be an integer in [0, {MAX_VARIANT_INDEX}]")
    low, high = SPLIT_SEED_BOUNDS[split]
    if not (low <= base_seed <= high):
        raise ValueError(f"base_seed {base_seed} outside {split} bounds [{low}, {high}]")
    if variant_index == 0:
        return base_seed
    offset = base_seed - low
    if not (1 <= offset <= 40):
        raise ValueError(f"base_seed {base_seed} has unexpected catalog offset {offset}")
    derived = low + variant_index * 40 + offset
    if not (low <= derived <= high):
        raise ValueError(f"derived seed {derived} escaped {split} namespace")
    return derived


def _sample_stratified_trait(rng):
    """Stratified trait draw: low 20-35 (30%), mid 40-60 (35%), high 65-80 (30%), extreme (5%)."""
    u = rng.random()
    if u < 0.30:
        return rng.randint(20, 35)
    if u < 0.65:
        return rng.randint(40, 60)
    if u < 0.95:
        return rng.randint(65, 80)
    return rng.randint(0, 15) if rng.random() < 0.5 else rng.randint(85, 100)


def sample_personality(rng):
    """Sample all 15 BFI-2 facets independently without binding traits to fixed professions."""
    return {trait: _sample_stratified_trait(rng) for trait in TRAITS}


def sample_values(rng, *, mode=None):
    """Sample 10 Schwartz values across single_dominant, multi_conflict, and near_balanced modes."""
    chosen_mode = mode or rng.choice(("single_dominant", "multi_conflict", "near_balanced"))
    if chosen_mode == "single_dominant":
        dom = rng.choice(VALUES)
        vals = {k: (rng.randint(75, 95) if k == dom else rng.randint(15, 55)) for k in VALUES}
    elif chosen_mode == "multi_conflict":
        k_high = rng.choice((2, 3))
        highs = set(rng.sample(VALUES, k_high))
        vals = {k: (rng.randint(70, 95) if k in highs else rng.randint(15, 50)) for k in VALUES}
    elif chosen_mode == "near_balanced":
        vals = {k: rng.randint(35, 65) for k in VALUES}
    else:
        raise ValueError(f"unknown value sampling mode: {chosen_mode}")
    return vals, chosen_mode


def sample_morality(rng):
    """Sample 15 morality summary floats and independent method principles (decoupled from public labels)."""
    summary = {key: round(rng.uniform(0.05, 0.95), 3) for key in MORAL_SUMMARY_KEYS}
    principles = []
    # Sample 1 to 3 explicit principles across the 4 moral methods
    chosen_methods = sorted(rng.sample(MORAL_METHODS, rng.randint(1, 3)))
    for method in chosen_methods:
        mode = rng.choice(("absolute", "conditional", "permissive"))
        refs = [f"exc.{method}"] if mode == "conditional" else []
        principles.append(dict(method=method, mode=mode, exception_evidence_refs=refs))
    return dict(summary=summary, principles=principles)


def sample_emotions(rng):
    """Sample event-plausible initial emotion intensities in [0, 1] or None."""
    emotions = {}
    for key in EMOTION_KEYS:
        if rng.random() < 0.55:
            emotions[key] = round(rng.uniform(0.0, 0.65), 3)
        else:
            emotions[key] = None
    return emotions


def sample_relationships(rng, actor_ref, peers):
    """Sample directed relationships to registered peers at updated_at_s=0."""
    rels = []
    for peer in sorted(peers):
        if peer == actor_ref:
            continue
        trust = round(rng.uniform(-0.6, 0.8), 3)
        affinity = round(rng.uniform(-0.5, 0.8), 3)
        rels.append(dict(
            peer_ref=peer,
            trust=trust,
            affinity=affinity,
            respect=round(rng.uniform(-0.3, 0.7), 3),
            favor=round(rng.uniform(0.0, 0.4), 3),
            obligation=round(rng.uniform(0.0, 0.4), 3),
            hostility=round(max(0.0, -trust * 0.7), 3),
            updated_at_s=0,
        ))
    return rels


def sample_goals(rng, cluster, at_s):
    """Sample at least 2 active, distinct-kind, potentially conflicting goals appropriate for the cluster."""
    primary_by_cluster = {
        "deal": ("resources", "cultivation"),
        "social": ("relationships", "knowledge"),
        "growth": ("cultivation", "knowledge"),
        "duty": ("duty", "resources"),
        "ethics": ("duty", "status"),
        "emergency": ("security", "cultivation"),
    }
    primary_choices = primary_by_cluster.get(cluster, ("cultivation", "resources"))
    k1 = rng.choice(primary_choices)
    remaining = [k for k in GOAL_KINDS if k != k1]
    k2 = rng.choice(remaining)
    g1 = dict(
        ref=f"goal.{cluster}.1",
        kind=k1,
        target_ref=None,
        activation=round(rng.uniform(0.60, 0.98), 3),
        importance=round(rng.uniform(0.60, 0.98), 3),
        progress=round(rng.uniform(0.0, 0.50), 3),
        status="active",
        deadline_s=at_s + rng.choice((30, 60, 120, 240)),
        precondition_refs=[],
        attainability=round(rng.uniform(0.50, 0.95), 3),
        reserved_time_s=0,
    )
    g2 = dict(
        ref=f"goal.{cluster}.2",
        kind=k2,
        target_ref=None,
        activation=round(rng.uniform(0.25, 0.85), 3),
        importance=round(rng.uniform(0.30, 0.90), 3),
        progress=round(rng.uniform(0.0, 0.40), 3),
        status="active",
        deadline_s=None if rng.random() < 0.4 else at_s + rng.choice((120, 240, 480)),
        precondition_refs=[],
        attainability=round(rng.uniform(0.50, 0.95), 3),
        reserved_time_s=0,
    )
    return [g1, g2]


def sample_context_params(rng, scenario):
    """Sample independent realm, lifespan, wealth, terms grid, and external public label."""
    cluster = scenario["cluster"]
    at_s = scenario["initial"]["at_s"]
    realm = rng.choice(REALMS)
    # Lifespan pressure scenarios sample tighter lifespan; otherwise broad range
    if scenario["template_family"] == "lifespan_pressure" or cluster == "emergency":
        lifespan_remaining_s = rng.randint(15, 90)
    else:
        lifespan_remaining_s = rng.randint(180, 1200)
    spirit_stones = rng.choice((0, 4, 8, 12, 20, 35, 60))
    price_multiplier = rng.choice((0.8, 1.0, 1.2))
    window_tier = rng.choice(("short", "medium", "long"))
    public_label = rng.choice(PUBLIC_LABELS)
    return dict(
        realm=realm,
        lifespan_remaining_s=lifespan_remaining_s,
        spirit_stones=spirit_stones,
        price_multiplier=price_multiplier,
        window_tier=window_tier,
        public_label=public_label,
        at_s=at_s,
    )


def sample_actor_bundle(seed, scenario, actor_ref, *, value_mode=None, overrides=None):
    """Deterministically sample a full decoupled actor bundle for a scenario instance."""
    rng = Random(seed)
    personality = sample_personality(rng)
    values, v_mode = sample_values(rng, mode=value_mode)
    morality = sample_morality(rng)
    emotions = sample_emotions(rng)
    peers = [ref for ref in scenario["initial"]["actors"] if ref != actor_ref]
    relationships = sample_relationships(rng, actor_ref, peers)
    goals = sample_goals(rng, scenario["cluster"], scenario["initial"]["at_s"])
    context = sample_context_params(rng, scenario)

    bundle = dict(
        sampler_version=SAMPLER_VERSION,
        seed=seed,
        value_mode=v_mode,
        mind=dict(
            personality=personality,
            values=values,
            morality=morality,
            goals=goals,
            emotions=emotions,
            relationships=relationships,
        ),
        context=context,
    )
    if overrides:
        for section, patch in overrides.items():
            if section in bundle and isinstance(bundle[section], dict) and isinstance(patch, dict):
                bundle[section].update(deepcopy(patch))
            else:
                bundle[section] = deepcopy(patch)
    return bundle
