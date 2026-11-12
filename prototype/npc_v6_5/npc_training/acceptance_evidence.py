"""Checks for group, source and world evidence submitted to the acceptance gates."""

from collections import Counter

from .acceptance_results import INSUFFICIENT, assess_blind_review, assess_m1_outputs, numeric
from .acceptance_provenance import derive_metric, load_registered_source, metric_rows, registered_record
from .acceptance_runtime import verify_runtime_evidence
from .scenarios import audit_groups, nonempty
from .versioning import digest_json


def partition_lineage(rows, protocol):
    rules = protocol["statistics"]["independent_groups"]
    parents = []
    lineage = {}

    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    for row in rows:
        index = len(parents)
        parents.append(index)
        for key in rules["lineage_keys"]:
            value = row[key]
            if key == "world_seed":
                if type(value) is not int or value < 0:
                    raise ValueError("independent groups require a registered world seed")
            elif value is None and key == "counterfactual_group":
                continue
            elif not nonempty(value):
                raise ValueError("independent groups require stable trajectory and pair references")
            original = lineage.setdefault((key, value), index)
            parents[root(index)] = root(original)
    groups = {}
    for index in range(len(parents)):
        groups.setdefault(root(index), []).append(index)
    return list(groups.values())


def assess_independent_groups(rows, stage, protocol):
    rows = list(rows)
    minimum = protocol["statistics"]["independent_groups"]["stages"][stage]["minimum"]
    count = len(partition_lineage(rows, protocol))
    return dict(status="passed" if count >= minimum else INSUFFICIENT,
                independent_groups=count, minimum=minimum, records=len(rows))


def registered_observation(authority, ref, event_ref, actor, at_s):
    observation = registered_record(authority["observations"], ref, "observation")
    if (observation["event_ref"] != event_ref or observation["recipient_ref"] != actor
            or type(observation["observed_at_s"]) is not int or observation["observed_at_s"] < at_s):
        raise ValueError("personal observation does not bind the registered event, recipient and time")
    return observation["observed_at_s"]


def assess_relationships(events, updates, reloads, protocol, *, authority):
    directions = protocol["relationship_outcomes"]["event_directions"]
    eligible = {}
    observed_kinds = set()
    events_seen = set()
    for event in events:
        key = tuple(event[field] for field in ("event_ref", "observer_ref", "counterparty_ref"))
        if (key in events_seen or not all(map(nonempty, key)) or key[1] == key[2]
                or event["kind"] not in directions or type(event["event_at_s"]) is not int
                or event["event_at_s"] < 0):
            raise ValueError("invalid or duplicated relationship event opportunity")
        events_seen.add(key)
        world_event = registered_record(authority["events"], key[0], "relationship event")
        if any(world_event[field] != event[field] for field in ("kind", "observer_ref", "counterparty_ref", "event_at_s")):
            raise ValueError("relationship opportunity diverges from its authority event")
        if event["observation_ref"] is None:
            if any(row["event_ref"] == key[0] and row["recipient_ref"] == key[1]
                   for row in authority["observations"].values()):
                raise ValueError("delivered relationship observation was omitted")
            continue
        observed = registered_observation(authority, event["observation_ref"], key[0], key[1], event["event_at_s"])
        if type(event.get("measurable", True)) is not bool:
            raise ValueError("relationship outcome eligibility must be explicit")
        if not event.get("measurable", True):
            continue
        observed_kinds.add(event["kind"])
        eligible[key] = (observed, directions[event["kind"]], event["observation_ref"])
    matched = set()
    violations = 0
    for update in updates:
        key = tuple(update[field] for field in ("event_ref", "observer_ref", "counterparty_ref"))
        rule = eligible.get(key)
        delta = update["delta"]
        if (rule is None or key in matched or update.get("observation_ref") != rule[2] or type(update["at_s"]) is not int
                or update["at_s"] < rule[0] or not numeric(delta) or not 0 < delta * rule[1] <= 1):
            violations += 1
        else:
            matched.add(key)
    reloads = list(reloads)
    seen_snapshots = set()
    for row in reloads:
        continuous_ref, restored_ref = row["continuous_ref"], row["restored_ref"]
        continuous = registered_record(authority["snapshots"], continuous_ref, "continuous snapshot")
        restored = registered_record(authority["snapshots"], restored_ref, "restored snapshot")
        if (continuous_ref in seen_snapshots or restored_ref in seen_snapshots or continuous_ref == restored_ref
                or continuous["mode"] != "continuous" or restored["mode"] != "restored"
                or not all(nonempty(record["run_ref"]) and nonempty(record["checkpoint_ref"])
                           for record in (continuous, restored))
                or continuous["run_ref"] == restored["run_ref"]
                or continuous["checkpoint_ref"] != restored["checkpoint_ref"]
                or not continuous["state"]
                or continuous["state"] != restored["state"]
                or digest_json(continuous["state"]) != row.get("continuous_sha256")
                or digest_json(restored["state"]) != row.get("restored_sha256")):
            violations += 1
        seen_snapshots.update((continuous_ref, restored_ref))
    missed = len(eligible) - len(matched)
    missing = sorted(directions.keys() - observed_kinds)
    status = ("failed" if violations or missed else INSUFFICIENT if missing or not reloads else "passed")
    return dict(status=status, violations=violations, eligible=len(eligible), matched=len(matched),
                missed=missed, missing_kinds=missing, reload_pairs=len(reloads),
                rate=len(matched) / len(eligible) if eligible else None)


def assess_autonomous_opportunities(rows, protocol, *, authority):
    families = protocol["autonomous_behavior"]["required_families"]
    counts = {family: dict(scenarios_without_opportunity=0, opportunities=0, initiated=0,
                           replanned_after_refusal=0, pending=0) for family in families}
    seen = set()
    applied = set()
    for row in rows:
        ref, family, state = row["opportunity_id"], row["family"], row["status"]
        if (not nonempty(ref) or ref in seen or family not in counts or state not in
                {"no_opportunity", "available_not_initiated", "initiated", "replanned_after_refusal", "pending"}):
            raise ValueError("invalid or duplicate autonomous opportunity")
        seen.add(ref)
        opportunity = registered_record(authority["opportunities"], ref, "autonomous opportunity")
        if (opportunity["family"] != family or type(opportunity["opportunity_exists"]) is not bool
                or opportunity["opportunity_exists"] != (state != "no_opportunity") or not nonempty(opportunity["actor_ref"])
                or type(opportunity["at_s"]) is not int or opportunity["at_s"] < 0):
            raise ValueError("autonomous opportunity diverges from authoritative provenance")
        counter = counts[family]
        if state == "no_opportunity":
            if row.get("action_event_ref") is not None or row.get("refusal_event_ref") is not None:
                raise ValueError("no-opportunity records cannot claim an initiation")
            counter["scenarios_without_opportunity"] += 1
            continue
        if opportunity.get("valid_opportunity") is not True or opportunity.get("trigger") != "npc":
            raise ValueError("autonomous opportunity requires NPC agency and a feasible observed option")
        counter["opportunities"] += 1
        if state in {"available_not_initiated", "pending"}:
            counter["pending"] += int(state == "pending")
            if row.get("action_event_ref") is not None:
                raise ValueError("uninitiated opportunity cannot carry an action event")
            continue
        if (not nonempty(row.get("action_event_ref")) or
                (state == "replanned_after_refusal") != (family == "replan") or
                (state == "replanned_after_refusal" and not nonempty(row.get("refusal_event_ref")))):
            raise ValueError("initiated action or replanning lacks authoritative event evidence")
        action_ref = row["action_event_ref"]
        actual = registered_record(authority["events"], action_ref, "applied action")
        if (action_ref in applied or actual.get("opportunity_id") != ref
                or actual.get("actor_ref") != opportunity["actor_ref"] or actual.get("family") != family
                or actual.get("status") != "applied" or not nonempty(actual.get("candidate_ref"))
                or type(actual.get("event_at_s")) is not int or actual["event_at_s"] < opportunity["at_s"]):
            raise ValueError("action does not bind the same NPC and opportunity")
        applied.add(action_ref)
        if state == "replanned_after_refusal":
            refusal = registered_record(authority["events"], row["refusal_event_ref"], "refusal")
            if (refusal.get("kind") != "refusal" or refusal.get("observer_ref") != opportunity["actor_ref"]
                    or opportunity.get("refusal_event_ref") != row["refusal_event_ref"]
                    or opportunity.get("rejected_candidate_ref") != refusal.get("candidate_ref")
                    or actual["candidate_ref"] == refusal.get("candidate_ref")):
                raise ValueError("alternative action must follow a refusal of that NPC's prior candidate")
            observed = registered_observation(authority, row.get("refusal_observation_ref"),
                                              row["refusal_event_ref"], opportunity["actor_ref"], refusal["event_at_s"])
            if observed >= actual["event_at_s"]:
                raise ValueError("alternative action must follow the observed refusal")
        counter["initiated"] += 1
        counter["replanned_after_refusal"] += int(state == "replanned_after_refusal")
    missing = [name for name, row in counts.items() if row["opportunities"] == 0]
    inactive = [name for name, row in counts.items() if row["opportunities"] and not row["initiated"]]
    return dict(status="failed" if inactive else INSUFFICIENT if missing else "passed",
                families=counts, missing_opportunities=missing, inactive_families=inactive)


def audit_coverage(rows, registry, catalog, features):
    from .acceptance import validate_coverage_registry

    validate_coverage_registry(registry, catalog, {
        "challenge_axes": [row["challenge_axis"] for row in catalog["challenge_catalog"]],
    }, features)
    rows = list(rows)
    provenance = audit_groups(catalog, rows)
    scenarios = {row["id"]: row for name in ("base_training_catalog", "challenge_catalog") for row in catalog[name]}
    subtypes = features["action_subtypes"]
    units = registry["units"]
    counts, samples, sample_splits = Counter(), set(), {}
    for row in rows:
        unit_id, sample, split = (row[field] for field in ("unit_id", "sample_id", "split"))
        unit = units.get(unit_id)
        outcome = row["outcome"]
        if (unit is None or not nonempty(sample) or split not in unit["splits"]
                or outcome not in {"positive", "negative", "not_applicable"}
                or type(row.get("applicable")) is not bool or row["applicable"] != (outcome != "not_applicable")):
            raise ValueError("invalid coverage cell, sample applicability or split")
        if sample_splits.setdefault(sample, split) != split or (unit_id, sample) in samples:
            raise ValueError("coverage sample repeated or crosses split")
        samples.add((unit_id, sample))
        scenario = scenarios[row["scenario_id"]]
        if unit["kind"] == "cluster" and scenario["cluster"] != unit["ref"]:
            raise ValueError("coverage cluster conflicts with scenario provenance")
        if unit["kind"] == "family" and subtypes.get(row.get("action_subtype"), {}).get("family") != unit["ref"]:
            raise ValueError("behavior family conflicts with candidate subtype")
        if unit["kind"] == "output" and (row.get("action_subtype"), row.get("output")) != (unit["subtype"], unit["ref"]):
            raise ValueError("M1 coverage row conflicts with the frozen output and subtype")
        if unit["kind"] == "challenge" and scenario.get("challenge_axis") != unit["ref"]:
            raise ValueError("coverage challenge axis conflicts with scenario provenance")
        counts[unit_id, split, outcome] += 1
    cells = {}
    missing, optional_missing = [], []
    required_total = 0
    for unit_id, unit in units.items():
        for split, spec in unit["splits"].items():
            name = f"{unit_id}/{split}"
            counters = {outcome: counts[unit_id, split, outcome] for outcome in ("positive", "negative", "not_applicable")}
            cells[name] = counters
            required_total += int(spec["required"])
            if any(counters[key] < value for key, value in spec["minimum"].items()):
                (missing if spec["required"] else optional_missing).append(name)
    return dict(status=INSUFFICIENT if missing else "passed", required_cells=required_total,
                passed_required_cells=required_total - len(missing), missing_required=missing,
                missing_optional=optional_missing, cells=cells, provenance=provenance)


def multiple_checks_status(statuses):
    if "failed" in statuses:
        return "failed"
    return "passed" if all(status == "passed" for status in statuses) else INSUFFICIENT


def verify_relationship_checkpoint_scope(source):
    checkpoints = source["relationship_checkpoints"]
    snapshots = source["authority"]["snapshots"]
    expected = set()
    used_snapshots = set()
    for checkpoint, pair in checkpoints.items():
        if not nonempty(checkpoint) or not isinstance(pair, dict) or set(pair) != {"continuous_ref", "restored_ref"}:
            raise ValueError("invalid formal relationship checkpoint registration")
        refs = (pair["continuous_ref"], pair["restored_ref"])
        for ref, mode in zip(refs, ("continuous", "restored"), strict=True):
            snapshot = registered_record(snapshots, ref, "formal checkpoint snapshot")
            if (snapshot.get("purpose") != "formal" or snapshot.get("checkpoint_ref") != checkpoint
                    or snapshot.get("mode") != mode or ref in used_snapshots):
                raise ValueError("invalid or repeated formal checkpoint snapshot")
            used_snapshots.add(ref)
        expected.add(refs)
    if any(snapshot.get("purpose") not in {"formal", "debug"} for snapshot in snapshots.values()):
        raise ValueError("snapshot purpose must distinguish formal and debug evidence")
    if used_snapshots != {ref for ref, row in snapshots.items() if row["purpose"] == "formal"}:
        raise ValueError("formal checkpoint registry omits a formal snapshot")
    submitted = [(row["continuous_ref"], row["restored_ref"]) for row in source["relationship_reloads"]]
    if len(submitted) != len(expected) or set(submitted) != expected:
        raise ValueError("relationship reloads must cover every formal checkpoint exactly once")


def verify_world_scope(source, protocol):
    authority = source["authority"]
    directions = protocol["relationship_outcomes"]["event_directions"]
    expected = {ref for ref, event in authority["events"].items() if event.get("kind") in directions}
    submitted = [event["event_ref"] for event in source["relationship_events"]]
    if len(submitted) != len(expected) or set(submitted) != expected:
        raise ValueError("relationship event submission must cover the entire registered authority scope")
    if any(event.get("measurable", True) is not True for event in source["relationship_events"]):
        raise ValueError("relationship eligibility follows the registered observation, without manual exclusions")

    arms = (("opportunities", "authority"), ("baseline_opportunities", "baseline_authority"))
    for rows_key, authority_key in arms:
        world = source[authority_key]
        opportunities = world["opportunities"]
        submitted = [row["opportunity_id"] for row in source[rows_key]]
        if len(submitted) != len(opportunities) or set(submitted) != opportunities.keys():
            raise ValueError("autonomous submission must cover every registered opportunity")
        actions = {}
        for ref, event in world["events"].items():
            opportunity = event.get("opportunity_id")
            if event.get("status") == "applied" and opportunity in opportunities:
                if opportunity in actions:
                    raise ValueError("multiple authoritative applied actions for one opportunity")
                actions[opportunity] = ref
        for row in source[rows_key]:
            ref = row["opportunity_id"]
            pending = opportunities[ref].get("pending", False)
            if (type(pending) is not bool or pending != (row["status"] == "pending")
                    or actions.get(ref) != row.get("action_event_ref")):
                raise ValueError("opportunity status diverges from authoritative settlement or action log")
            opportunity = opportunities[ref]
            if opportunity["family"] == "replan" and opportunity["opportunity_exists"]:
                refusal_ref = opportunity.get("refusal_event_ref")
                refusal = registered_record(world["events"], refusal_ref, "replan opportunity refusal")
                observer = opportunity["actor_ref"]
                if (refusal.get("kind") != "refusal" or refusal.get("observer_ref") != observer
                        or not nonempty(refusal.get("candidate_ref"))
                        or refusal["candidate_ref"] != opportunity.get("rejected_candidate_ref")
                        or not any(obs["event_ref"] == refusal_ref and obs["recipient_ref"] == observer
                                   and type(obs["observed_at_s"]) is int and obs["observed_at_s"] >= refusal["event_at_s"]
                                   for obs in world["observations"].values())):
                    raise ValueError("replan opportunity requires an authoritative observed refusal")


def verify_replan_scope(source):
    pairs = source["replan_pairs"]
    arms = (
        ("opportunity_id", source["opportunities"]),
        ("baseline_opportunity_id", source["baseline_opportunities"]),
    )
    selected = {}
    for field, rows in arms:
        eligible = {row["opportunity_id"]: row for row in rows
                    if row["family"] == "replan" and row["status"] != "no_opportunity"}
        refs = [pair[field] for pair in pairs.values()]
        if len(refs) != len(eligible) or set(refs) != eligible.keys():
            raise ValueError("replan comparisons must cover every candidate and baseline opportunity exactly once")
        selected[field] = eligible
    observed = set()
    for sample in source["samples"].values():
        if sample["metric_id"] != "replan_success":
            continue
        ref = sample.get("pair_id")
        pair = registered_record(pairs, ref, "replan pair")
        decision = registered_record(source["decisions"], sample["decision_id"], "replan decision")
        if (ref in observed or sample["decision_id"] != pair["decision_id"]
                or any(sample.get(field) != pair[field] or decision.get(field) != pair[field] for field, _ in arms)):
            raise ValueError("replan sample must bind its unique registered pair and decision")
        observed.add(ref)
        model, prior = (selected[field][pair[field]] for field, _ in arms)
        resolution = "censored" if any(row["status"] == "pending" for row in (model, prior)) else None
        if pair.get("exclusion") != resolution or sample.get("exclusion") != resolution:
            raise ValueError("replan exclusion disagrees with preregistered settlement state")
        if resolution is None and (sample["denominator"] != 1
                or sample["numerator"] != int(model["status"] == "replanned_after_refusal")
                or sample["baseline_numerator"] != int(prior["status"] == "replanned_after_refusal")):
            raise ValueError("replan comparison must bind both measured opportunity outcomes")
    if observed != pairs.keys():
        raise ValueError("replan samples omit registered pairs or exclusions")


def verify_human_scope(source, blind, protocol):
    directions = blind["accepted_directions"]
    rows, _, _ = metric_rows(source, "m0_human_pairwise", partition_lineage, protocol)
    observed = set()
    for _, sample, _ in rows:
        ref = sample.get("pair_id")
        review = directions.get(ref)
        if (ref in observed or review is None or review[0] != sample["decision_id"]
                or sample["model_choice"] not in (*review[1], None)
                or sample["baseline_choice"] not in (*review[1], None)
                or sample["denominator"] != 1
                or sample["numerator"] != int(sample["model_choice"] == review[2])
                or sample["baseline_numerator"] != int(sample["baseline_choice"] == review[2])):
            raise ValueError("human metric sample must bind the unique validated directional review and decision")
        observed.add(ref)
    if any(sample.get("exclusion") is not None for sample in source["samples"].values()
           if sample["metric_id"] == "m0_human_pairwise"):
        raise ValueError("directional review exclusions are prohibited")
    if observed != directions.keys():
        raise ValueError("M0 samples must cover every valid directional review")


def verify_stage_metrics(evidence, source, dictionary, protocol, stage, remaining, expected_sha256, *, blind=None):
    if "metric_statuses" in evidence or "group_rows" in evidence:
        raise ValueError("free metric statuses and independent group rows are not evidence")
    rules = protocol["statistics"]["stage_comparisons"][stage]
    primary = source["primary_metric"]
    if primary not in {rules["primary_improvement_default"], rules["allowed_preregistered_alternative"]} - {None}:
        raise ValueError("unregistered primary comparison metric")
    if stage == "G2":
        verify_human_scope(source, blind, protocol)
    if stage == "G3":
        verify_replan_scope(source)
    reports = {}
    for metric in sorted(remaining):
        actual = derive_metric(source, expected_sha256, metric, dictionary["metrics"][metric], protocol, partition_lineage)
        submitted = evidence.get("metric_reports", {}).get(metric)
        if submitted is not None and submitted != actual:
            raise ValueError(f"{metric}: metric report diverges from frozen source rows")
        reports[metric] = actual
    primary_report = reports[primary]
    groups = primary_report["statistical_groups"]
    minimum = protocol["statistics"]["independent_groups"]["stages"][stage]["minimum"]
    group_result = dict(status="passed" if groups >= minimum else INSUFFICIENT,
                        independent_groups=groups, minimum=minimum, records=len(primary_report["sample_ids"]))
    statuses = [reports[metric]["status"] if metric in evidence.get("metric_reports", {}) else INSUFFICIENT
                for metric in remaining]
    statuses.append(primary_report["improvement"])
    return group_result, reports, statuses


def derived_gate_report(metric, source_sha256, groups, numerator, denominator, status, exclusions=None):
    report = dict(metric_id=metric, dataset_sha256=source_sha256, statistical_groups=groups,
                  numerator=numerator, denominator=denominator, exclusions=exclusions or {}, status=status)
    return {**report, "result_sha256": digest_json(report)}


def verify_runtime_contract(protocol, dictionary, features=None):
    from .acceptance import load_acceptance
    from .contract import load_contract

    frozen_metrics, frozen_protocol, _ = load_acceptance()
    if protocol != frozen_protocol or dictionary != frozen_metrics or (
            features is not None and features != load_contract()[1]):
        raise ValueError("runtime acceptance parameters differ from frozen contracts")


def load_runtime_source(evidence, registration_id, stage):
    source, source_hash, approval = load_registered_source(evidence["source"], registration_id, stage)
    source["samples"] = verify_runtime_evidence(source, evidence.get("runtime"), approval, stage)
    if stage == "G2" and approval["evidence_kind"] == "formal":
        runtime = evidence["runtime"]
        if runtime["design"]["branch"] != evidence["branch"]:
            raise ValueError("G2 branch differs from preregistered model selection")
    return source, source_hash


def assess_g2(evidence, protocol, features, dictionary, *, registration_id):
    verify_runtime_contract(protocol, dictionary, features)
    source, registered_source_sha256 = load_runtime_source(evidence, registration_id, "G2")
    pairs = evidence["blind_pairs"]
    submitted = Counter(review.get("evidence_sha256") for pair in pairs for review in pair["reviews"])
    if submitted != Counter(source["review_export"]["records"].keys()):
        raise ValueError("blind submission must include each accredited export record exactly once")
    blind = assess_blind_review(pairs, protocol, source, registered_source_sha256)
    if blind["invalid_pairs"]:
        raise ValueError("blind review contains an invalid identity, pairing or original record")
    m1 = assess_m1_outputs(source["m1_layers"], source["calibration_registry"], features, protocol)
    branch = evidence["branch"]
    if branch not in protocol["m1"]["gate_policy"]["selectable_branches"]:
        raise ValueError("unregistered G2 selection branch")
    if branch == "E3":
        model_status = "passed"
        enabled_layers = []
    else:
        enabled_layers = m1["enabled_layers"]
        model_status = "passed" if enabled_layers else INSUFFICIENT
    remaining = set(protocol["gates"]["G2"]["required_metrics"]) - {
        "g2_blind_review_pairs", "g2_independent_groups", "m1_head_routing"
    }
    groups, reports, metric_statuses = verify_stage_metrics(
        evidence, source, dictionary, protocol, "G2", remaining, registered_source_sha256, blind=blind)
    margin = derive_metric(source, registered_source_sha256, "cf_margin", dictionary["metrics"]["cf_margin"],
                           protocol, partition_lineage)
    submitted_margin = evidence.get("metric_reports", {}).get("cf_margin")
    if submitted_margin is not None and submitted_margin != margin:
        raise ValueError("cf_margin: metric report diverges from raw runtime scores")
    reports["cf_margin"] = margin
    status = multiple_checks_status([blind["status"], groups["status"], model_status, *metric_statuses])
    n = groups["independent_groups"]
    reports.update(g2_blind_review_pairs=derived_gate_report(
        "g2_blind_review_pairs", registered_source_sha256, n, blind["valid_pairs"], len(evidence["blind_pairs"]),
        blind["status"], {"invalid": len(blind["invalid_pairs"]), "disputed": blind["disputed"],
                          "undirected": blind["undirected"]}),
        g2_independent_groups=derived_gate_report("g2_independent_groups", registered_source_sha256, n,
                                                  n, groups["records"], groups["status"]),
        m1_head_routing=derived_gate_report("m1_head_routing", registered_source_sha256, n, len(enabled_layers),
            sum(len(head["layers"]) for head in m1["heads"].values()), model_status))
    return dict(status=status, blind_review=blind, independent_groups=groups, m1=m1,
                metric_reports=reports,
                active_prediction_layers=enabled_layers if status == "passed" else [],
                deployment_calibrations=m1["runtime_calibrations"] if status == "passed" and branch == "E4" else {})


def assess_g3(evidence, protocol, dictionary, *, registration_id):
    verify_runtime_contract(protocol, dictionary)
    source, registered_source_sha256 = load_runtime_source(evidence, registration_id, "G3")
    verify_relationship_checkpoint_scope(source)
    verify_world_scope(source, protocol)
    remaining = set(protocol["gates"]["G3"]["required_metrics"]) - {
        "g3_independent_groups", "relationship_outcome", "relationship_violations", "autonomous_initiation",
    }
    groups, reports, metric_statuses = verify_stage_metrics(
        evidence, source, dictionary, protocol, "G3", remaining, registered_source_sha256)
    authority = source["authority"]
    relationship = assess_relationships(source["relationship_events"], source["relationship_updates"],
                                        source["relationship_reloads"], protocol, authority=authority)
    autonomous = assess_autonomous_opportunities(source["opportunities"], protocol, authority=authority)
    assess_autonomous_opportunities(source["baseline_opportunities"], protocol, authority=source["baseline_authority"])
    status = multiple_checks_status([groups["status"], relationship["status"], autonomous["status"], *metric_statuses])
    n = groups["independent_groups"]
    reports.update(g3_independent_groups=derived_gate_report(
        "g3_independent_groups", registered_source_sha256, n, n, groups["records"], groups["status"]),
        relationship_outcome=derived_gate_report("relationship_outcome", registered_source_sha256, n,
                                             relationship["matched"], relationship["eligible"], relationship["status"]),
        relationship_violations=derived_gate_report("relationship_violations", registered_source_sha256, n,
            relationship["violations"], len(source["relationship_updates"]) + relationship["reload_pairs"],
            relationship["status"]),
        autonomous_initiation=derived_gate_report("autonomous_initiation", registered_source_sha256, n,
            sum(row["initiated"] for row in autonomous["families"].values()),
            sum(row["opportunities"] for row in autonomous["families"].values()), autonomous["status"]))
    return dict(status=status, independent_groups=groups, relationship=relationship, autonomy=autonomous,
                metric_reports=reports)
