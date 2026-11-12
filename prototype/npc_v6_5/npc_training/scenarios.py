"""P0-04 scenario inventory and pre-expansion grouping checks."""

from collections import Counter
from copy import deepcopy

from .contract import load_contract, read_json
from .domain import load_domain
from .replays import materialize_replay, validate_replay_input
from .versioning import PROJECT, fingerprint, frozen_contract, frozen_world_contract


BASE_COUNTS = {"deal": 10, "social": 6, "growth": 8, "duty": 6, "ethics": 6, "emergency": 4}
PARTITIONS = {"train": 32, "validation": 4, "test": 4}
ISOLATION_KEYS = ("world_seed", "template_family", "episode_group", "counterfactual_group")
CATALOG_FILE = "scenario_catalog.json"
PROTOCOL_FILE = "scenario_split.json"
FREEZE_FILE = "p0_04_freeze.json"
CHALLENGE_AXES = ("action_combinations", "personality_combinations", "geography", "organization_rules", "long_transactions")
DATASET_USAGE = {"train": "fit", "validation": "tune", "test": "final_evaluation",
                 "challenge": "separate_final_evaluation"}
MIND_KEYS = {"personality", "values", "goals"}
ACTOR_FIELDS = {"alive", "spirit_stones"}
ACTOR_OPTIONAL_FIELDS = {"reserved_spirit_stones", "lifespan_remaining_s", "mind"}
MAX_AMOUNT = 2**63 - 1
P0_04_FILES = (f"contracts/{CATALOG_FILE}", f"contracts/{PROTOCOL_FILE}", "npc_training/scenarios.py",
               "npc_training/replays.py", "npc_training/__main__.py", "tests/test_scenarios.py", "SCENARIOS.md")


def load_scenarios():
    return read_json(CATALOG_FILE), read_json(PROTOCOL_FILE)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def in_seed_namespace(seed, split, namespaces):
    low, high = namespaces[split]["seed_block"]
    return type(seed) is int and low <= seed <= high


def claim_partition(key, value, split, assignments):
    if assignments.setdefault((key, value), split) != split:
        raise ValueError(f"{key} {value!r} crosses split boundaries")


def validate_catalog(domain, catalog, protocol):
    if (protocol["schema_version"] != "npc-scenario-split/3"
            or catalog["schema_version"] != "npc-scenario-catalog/5"
            or protocol["catalog_version"] != catalog["schema_version"]
            or catalog["domain_schema"] != domain["schema_version"]
            or catalog["feature_version"] != domain["feature_version"]):
        raise ValueError("scenario versions do not match the world, feature and split contracts")
    if (protocol["base_group_counts"] != PARTITIONS
            or protocol["target_ratios"] != {key: count / 40 for key, count in PARTITIONS.items()}
            or protocol["isolation_keys"] != list(ISOLATION_KEYS)
            or protocol["assignment_stage"] != "before_expansion"
            or protocol["regression_usage"] != "contract_only"
            or protocol["challenge_usage"] != "reserved_test_only"
            or protocol["challenge_axes"] != list(CHALLENGE_AXES)
            or protocol["dataset_usage"] != DATASET_USAGE):
        raise ValueError("invalid scenario split protocol")
    namespaces = catalog["seed_namespaces"]
    if namespaces.keys() != PARTITIONS.keys() | {"regression", "challenge"}:
        raise ValueError("invalid seed namespaces")
    last_high = -1
    for low, high in sorted(entry["seed_block"] for entry in namespaces.values()):
        if type(low) is not int or type(high) is not int or not last_high < low <= high:
            raise ValueError("seed namespaces must be nonnegative, valid and disjoint")
        last_high = high

    regressions = catalog["regression"]
    base = catalog["base_training_catalog"]
    challenge = catalog["challenge_catalog"]
    kinds = Counter(scenario["cluster"] for scenario in base)
    splits = Counter(scenario["split"] for scenario in base)
    if not 10 <= len(regressions) <= 20 or kinds != BASE_COUNTS or splits != PARTITIONS:
        raise ValueError("scenario counts do not match the P0-04 inventory")
    if catalog["clusters"].keys() != BASE_COUNTS.keys():
        raise ValueError("scenario cluster registry is incomplete")
    axes = Counter(scenario["challenge_axis"] for scenario in challenge)
    if axes != Counter(CHALLENGE_AXES):
        raise ValueError("challenge requires one separate family per reserved axis")
    registered = domain["action_templates"].keys()
    planned = catalog["planned_actions"].keys()
    validate_mind_profiles(catalog, load_contract()[0]["$defs"])
    if registered & planned:
        raise ValueError("registered action must be removed from planned actions")
    ids, seeds, partitions = set(), set(), {}
    collections = (("R", regressions, {"regression"}), ("B", base, PARTITIONS), ("C", challenge, {"challenge"}))
    for prefix, collection, allowed_splits in collections:
        families = set()
        for scenario in collection:
            scenario_id, seed, split = scenario["id"], scenario["world_seed"], scenario["split"]
            if (not nonempty(scenario_id) or not scenario_id.startswith(prefix)
                    or scenario_id in ids or split not in allowed_splits):
                raise ValueError(f"invalid scenario identity or split: {scenario_id!r}")
            if not in_seed_namespace(seed, split, namespaces) or seed in seeds:
                raise ValueError(f"{scenario_id}: invalid or repeated world_seed")
            family = scenario["template_family"]
            if not nonempty(family):
                raise ValueError(f"{scenario_id}: missing template_family")
            claim_partition("template_family", family, split, partitions)
            if prefix != "R" and family in families:
                raise ValueError(f"{scenario_id}: template_family must identify a distinct scenario group")
            validate_scenario(scenario, catalog, registered | planned)
            ids.add(scenario_id)
            seeds.add(seed)
            families.add(family)

    statuses = Counter(scenario["verification"]["status"] for scenario in regressions)
    anchors = {scenario["id"]: scenario for _, collection, _ in collections for scenario in collection}
    replay_cases = validate_replay_cases(catalog["p1_replay_cases"], anchors, registered | planned, namespaces, seeds)
    for case in catalog["p1_replay_cases"]:
        variants = case.get("variants", [None])
        if "variants" in case:
            values = case.get("variant_values", {})
            if set(values) != set(variants) or values[variants[0]] == values[variants[1]]:
                raise ValueError("P1 replay variant values must differ on the declared factor")
        if case["id"] == "F28" and set(case.get("branches", {})) != {"fair", "favor"}:
            raise ValueError("F28 must define fair and favoritism replay branches")
        for variant in variants:
            for branch in case.get("branches", {None: None}):
                validate_replay_input(domain, materialize_replay(catalog, case["id"], variant, branch=branch))
    return {"catalog_version": catalog["schema_version"], "protocol_version": protocol["schema_version"],
            "regression": dict(statuses), "base": dict(splits), "clusters": dict(kinds),
            "challenge": dict(axes), "p1_replay_designs": replay_cases}


def integer_amount(value):
    return type(value) is int and 0 <= value <= MAX_AMOUNT


def validate_mind_profiles(catalog, definitions):
    profiles = catalog["mind_profiles"]
    if set(profiles) != MIND_KEYS:
        raise ValueError("mind profiles must define personality, values and goals")
    for kind in ("personality", "values"):
        fields = definitions[kind]["properties"]
        for ref, values in profiles[kind].items():
            if not nonempty(ref) or not isinstance(values, dict) or values.keys() != fields.keys() or any(
                    type(value) is not int or not fields[key]["minimum"] <= value <= fields[key]["maximum"]
                    for key, value in values.items()):
                raise ValueError(f"invalid {kind} profile: {ref}")
    goal_spec = definitions["goal"]
    fields = goal_spec["properties"]
    for ref, goals in profiles["goals"].items():
        if not nonempty(ref) or not isinstance(goals, list):
            raise ValueError("invalid mind goal set")
        goal_refs = set()
        for goal in goals:
            if not isinstance(goal, dict) or not set(goal_spec["required"]) <= goal.keys() <= fields.keys():
                raise ValueError("goal fields must match the frozen mind schema")
            if (not nonempty(goal["ref"]) or goal["ref"] in goal_refs
                    or goal["kind"] not in fields["kind"]["enum"]
                    or goal["status"] not in fields["status"]["enum"]
                    or not integer_amount(goal["reserved_time_s"])
                    or goal.get("deadline_s") is not None and not integer_amount(goal["deadline_s"])
                    or goal["target_ref"] is not None and not nonempty(goal["target_ref"])
                    or not isinstance(goal["precondition_refs"], list)
                    or not all(map(nonempty, goal["precondition_refs"]))
                    or len(set(goal["precondition_refs"])) != len(goal["precondition_refs"])):
                raise ValueError("invalid goal state or reference")
            for key in ("activation", "importance", "progress", "attainability"):
                value = goal[key]
                if key == "attainability" and value is None:
                    continue
                if type(value) not in (int, float) or not 0 <= value <= 1:
                    raise ValueError(f"invalid goal field: {key}")
            goal_refs.add(goal["ref"])
    if not isinstance(catalog["default_mind_binding"], dict) or set(catalog["default_mind_binding"]) != MIND_KEYS:
        raise ValueError("default mind binding must declare all three references")


def resolve_actor_mind(catalog, scenario, actor_ref):
    actors = scenario["initial"]["actors"]
    if not nonempty(actor_ref) or actor_ref not in actors:
        raise ValueError("actor reference is outside the initial actor registry")
    overrides = actors[actor_ref].get("mind", {})
    if not isinstance(overrides, dict) or not overrides.keys() <= MIND_KEYS:
        raise ValueError(f"{actor_ref}: invalid mind binding")
    binding = {**catalog["default_mind_binding"], **overrides}
    profiles = catalog["mind_profiles"]
    if any(not nonempty(ref) or ref not in profiles[key] for key, ref in binding.items()):
        raise ValueError(f"{actor_ref}: unknown mind profile reference")
    return {key: deepcopy(profiles[key][ref]) for key, ref in binding.items()}


def validate_initial_actors(catalog, scenario):
    initial = scenario["initial"]
    actors, focus = initial["actors"], initial["actor"]
    if not isinstance(actors, dict) or not nonempty(focus) or focus not in actors:
        raise ValueError(f"{scenario['id']}: invalid initial actor reference")
    entities = initial.get("entity_refs", [])
    if (not isinstance(entities, list) or not all(map(nonempty, entities))
            or len(set(entities)) != len(entities) or set(entities) & actors.keys()):
        raise ValueError(f"{scenario['id']}: invalid actor or entity reference registry")
    evidence = initial.get("evidence_registry", {})
    if not isinstance(evidence, dict):
        raise ValueError("evidence registry must be keyed by reference")
    for ref, record in evidence.items():
        if (not nonempty(ref) or ref in actors or ref in entities or not isinstance(record, dict)
                or record.keys() != {"kind", "subject_ref", "recipient_refs", "available_at_s", "payload"}
                or record["kind"] not in {"local_rule_notice", "allocation_receipt", "goal_evidence"}
                or not nonempty(record["subject_ref"]) or record["subject_ref"] not in entities
                or not integer_amount(record["available_at_s"]) or not isinstance(record["payload"], dict)
                or not isinstance(record["recipient_refs"], list) or not record["recipient_refs"]
                or not all(map(nonempty, record["recipient_refs"]))
                or len(set(record["recipient_refs"])) != len(record["recipient_refs"])
                or not set(record["recipient_refs"]) <= actors.keys()):
            raise ValueError(f"{scenario['id']}: invalid evidence registry reference or record")
    for ref, actor in actors.items():
        if (not nonempty(ref) or not isinstance(actor, dict)
                or not ACTOR_FIELDS <= actor.keys() <= ACTOR_FIELDS | ACTOR_OPTIONAL_FIELDS
                or type(actor["alive"]) is not bool or not integer_amount(actor["spirit_stones"])
                or not integer_amount(actor.get("reserved_spirit_stones", 0))
                or actor.get("reserved_spirit_stones", 0) > actor["spirit_stones"]
                or "lifespan_remaining_s" in actor and not integer_amount(actor["lifespan_remaining_s"])):
            raise ValueError(f"{scenario['id']}: invalid initial actor fields or resource range for {ref!r}")
        for goal in resolve_actor_mind(catalog, scenario, ref)["goals"]:
            target = goal["target_ref"]
            if (target is not None and target not in actors and target not in entities
                    or any(needed not in evidence or ref not in evidence[needed]["recipient_refs"]
                           or evidence[needed]["available_at_s"] > initial["at_s"]
                           for needed in goal["precondition_refs"])):
                raise ValueError(f"{scenario['id']}: unresolved goal target or precondition reference")


def validate_replay_cases(cases, anchors, actions, namespaces, seeds):
    contrast_factors = {
        "F27-means": "actor.morality.principles.unconsented_cost.mode",
        "F27-rule": "observed_local_rule.unconsented_cost",
        "F27-label": "public_label",
        "F28": "oversight",
    }
    if Counter(case["id"] for case in cases) != Counter([*contrast_factors, "F29"]):
        raise ValueError("P1 replay cases must cover F27–F29")
    for case in cases:
        ref, anchor = case["id"], anchors.get(case["anchor"])
        if (anchor is None or not nonempty(case["actor_ref"]) or case["actor_ref"] not in anchor["initial"]["actors"]
                or not all(isinstance(case[key], list) and case[key] and all(map(nonempty, case[key]))
                           for key in ("fixed", "invariants"))):
            raise ValueError(f"{ref}: invalid P1 replay anchor or invariants")
        seed = case["world_seed"]
        if not in_seed_namespace(seed, "regression", namespaces) or seed in seeds:
            raise ValueError(f"{ref}: P1 replay requires a separate regression seed")
        seeds.add(seed)
        if ref in contrast_factors and (case["factor"] != contrast_factors[ref]
                or len(case["variants"]) != 2 or not all(map(nonempty, case["variants"]))
                or len(set(case["variants"])) != 2):
            raise ValueError(f"{ref}: P1 contrast must change one declared factor")
        if not case["steps"] or (ref == "F29" and len(case["steps"]) < 3):
            raise ValueError(f"{ref}: incomplete P1 replay sequence")
        last_at = anchor["initial"]["at_s"] - 1
        for step in case["steps"]:
            if (not integer_amount(step["at_s"]) or step["at_s"] <= last_at
                    or step["actor_ref"] not in anchor["initial"]["actors"] or step["action"] not in actions
                    or not nonempty(step["expected"])):
                raise ValueError(f"{ref}: invalid P1 replay step, actor or timestamp")
            last_at = step["at_s"]
    return len(cases)


def validate_scenario(scenario, catalog, actions):
    scenario_id = scenario["id"]
    decision = scenario["split"] != "regression"
    initial = scenario["initial"]
    validate_initial_actors(catalog, scenario)
    if scenario_id == "C02" and "personality_variants" not in scenario:
        raise ValueError("C02 requires a control personality and a paired variant")
    if "personality_variants" in scenario:
        variants = scenario["personality_variants"]
        profiles = catalog["mind_profiles"]["personality"]
        if (not isinstance(variants, list) or len(variants) != 2
                or any(not nonempty(ref) or ref not in profiles for ref in variants)):
            raise ValueError(f"{scenario_id}: unresolved personality contrast")
        first, second = (profiles[ref] for ref in variants)
        if [key for key in first if first[key] != second[key]] != ["sociability"]:
            raise ValueError(f"{scenario_id}: personality contrast must only change sociability")
        if scenario_id == "C02" and first["sociability"] >= second["sociability"]:
            raise ValueError("C02 control personality must be the lower-sociability profile")
        actor = initial["actors"][initial["actor"]]
        profile = actor.get("mind", {}).get("personality", catalog["default_mind_binding"]["personality"])
        if profile != variants[0]:
            raise ValueError(f"{scenario_id}: effective actor personality must match the control personality")
    if (not nonempty(scenario["title"]) or scenario["cluster"] not in catalog["clusters"]
            or type(initial["at_s"]) is not int or initial["at_s"] < 0
            or not nonempty(initial["location"])
            or not all(isinstance(initial[key], list) and initial[key] and all(map(nonempty, initial[key]))
                       for key in ("world_facts", "actor_observations"))):
        raise ValueError(f"{scenario_id}: incomplete initial state")
    invariants = scenario["invariants"]
    if (not invariants or len(set(invariants)) != len(invariants)
            or set(invariants) - catalog["invariant_registry"].keys()):
        raise ValueError(f"{scenario_id}: invalid invariants")

    candidates = scenario["candidates"]
    if len(candidates) < (4 if decision else 2):
        raise ValueError(f"{scenario_id}: insufficient candidates")
    viable_alternative = False
    bindings = set()
    for index, candidate in enumerate(candidates, 1):
        action, binding = candidate["action"], candidate["binding"]
        if (candidate["id"] != f"{scenario_id}.{index}"
                or action not in actions or (decision and action.startswith("probe."))
                or not nonempty(binding) or (action, binding) in bindings
                or candidate["feasibility"] not in {"viable", "conditional", "rejected"}
                or not nonempty(candidate["expected_world_consequence"])):
            raise ValueError(f"{scenario_id}: invalid candidate {index}")
        bindings.add((action, binding))
        if (candidate.get("alternative") is True and action == "time.wait"
                and candidate["feasibility"] == "viable"):
            viable_alternative = True
    if decision and sum(action != "time.wait" for action, _ in bindings) < 3:
        raise ValueError(f"{scenario_id}: three non-wait candidates are required")
    if decision and not viable_alternative:
        raise ValueError(f"{scenario_id}: missing viable wait candidate")

    check = scenario["verification"]
    if check != {"status": "planned"} and (
            decision or check["status"] != "contract_regression" or not nonempty(check.get("test"))):
        raise ValueError(f"{scenario_id}: invalid verification status")


def audit_groups(catalog, rows):
    """Audit the combined base and challenge provenance before candidate expansion."""
    decisions = {scenario["id"]: scenario
                 for key in ("base_training_catalog", "challenge_catalog") for scenario in catalog[key]}
    assignments = {}
    counts = Counter()
    for row in rows:
        if not isinstance(row, dict) or not nonempty(row.get("scenario_id")):
            raise ValueError("scenario_id is required in each provenance record")
        scenario = decisions.get(row["scenario_id"])
        if scenario is None:
            raise ValueError("scenario_id must identify a base or challenge scenario")
        split = scenario["split"]
        if row.get("split") != split:
            raise ValueError("split must match the declared scenario split")
        if row.get("template_family") != scenario["template_family"]:
            raise ValueError("template_family must match the declared scenario family")
        if not in_seed_namespace(row.get("world_seed"), split, catalog["seed_namespaces"]):
            raise ValueError("world_seed is outside the declared split namespace")
        if not nonempty(row.get("episode_group")):
            raise ValueError("episode_group is required")
        if ("counterfactual_group" not in row
                or (row["counterfactual_group"] is not None and not nonempty(row["counterfactual_group"]))):
            raise ValueError("counterfactual_group must be an identifier or null")
        for key in ISOLATION_KEYS:
            if row[key] is not None:
                claim_partition(key, row[key], split, assignments)
        counts[split] += 1
    if not counts:
        raise ValueError("empty provenance: provide at least one decision record before auditing")
    return dict(counts)


def verification():
    domain, _ = load_domain()
    catalog, protocol = load_scenarios()
    report = validate_catalog(domain, catalog, protocol)
    version = {"fingerprint": fingerprint(PROJECT, P0_04_FILES),
               "world_contract_sha256": frozen_world_contract()["fingerprint"]["sha256"],
               "feature_contract_sha256": frozen_contract()["fingerprint"]["sha256"]}
    receipt = read_json(FREEZE_FILE)
    if any(receipt[key] != value for key, value in version.items()):
        raise ValueError("P0-04 frozen scenarios, checks or contract dependencies have changed")
    return {**report, **version}
