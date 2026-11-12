"""Frozen source evidence and metric recomputation for G2 and G3."""

import json
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from math import ceil, fsum
from random import Random

from .acceptance_results import INSUFFICIENT, classify_comparison, numeric, sha256_ref
from .scenarios import nonempty
from .versioning import PROJECT, digest_json


SOURCE_REGISTRY_PATH = PROJECT / "contracts/acceptance_source_registrations.json"
SOURCE_REGISTRY_SHA256 = "2798cee047b2e6ff770cbf8123b33eb25389e4b1e4313c57d7ee84bbaa077a71"
SOURCE_SCHEMA = "npc-frozen-test-source/2"
REGISTRY_SCHEMA = "npc-test-source-registrations/2"
COMMON_FIELDS = {"schema_version", "stage", "split", "decisions", "samples", "primary_metric"}
ROW_FIELDS = {
    "G2": {"m1_layers"},
    "G3": {"relationship_events", "relationship_updates", "relationship_reloads", "opportunities", "baseline_opportunities"},
}
STAGE_FIELDS = {
    "G2": {"reviewer_directory", "review_export", "m1_layers", "calibration_registry"},
    "G3": {"authority", "baseline_authority", "relationship_events", "relationship_updates",
           "relationship_reloads", "relationship_checkpoints", "opportunities", "baseline_opportunities", "replan_pairs"},
}


def load_source_registry():
    raw = SOURCE_REGISTRY_PATH.read_bytes()
    if sha256(raw).hexdigest() != SOURCE_REGISTRY_SHA256:
        raise ValueError("external test source registry digest mismatch")
    registry = json.loads(raw)
    if (set(registry) != {"schema_version", "registrations"} or registry["schema_version"] != REGISTRY_SCHEMA
            or not isinstance(registry["registrations"], dict)):
        raise ValueError("invalid external test source registry schema")
    for ref, record in registry["registrations"].items():
        if not nonempty(ref) or not isinstance(record, dict):
            raise ValueError("invalid test source registration")
        stage = record.get("stage")
        fields = {"stage", "split", "source_sha256", "evidence_kind", "run_design_sha256", "run_exports_sha256"}
        if stage == "G2":
            fields |= {"reviewer_directory_sha256", "review_export_sha256"}
        if (stage not in STAGE_FIELDS or set(record) != fields or record["split"] != "test"
                
                or record["evidence_kind"] not in {"formal", "synthetic"}
                or any(not sha256_ref(record[key]) for key in fields - {"stage", "split", "evidence_kind"})):
            raise ValueError("invalid test source registration stage, partition or digest")
    return registry["registrations"]


def validate_review_artifacts(source, registration):
    directory, export = source["reviewer_directory"], source["review_export"]
    for key, artifact in (("reviewer_directory", directory), ("review_export", export)):
        if not isinstance(artifact, dict) or digest_json(artifact) != registration[key + "_sha256"]:
            raise ValueError("review artifact differs from independently registered digest")
    if (set(directory) != {"issuer_ref", "identities"} or not nonempty(directory["issuer_ref"])
            or not isinstance(directory["identities"], dict)
            or any(not nonempty(ref) or not nonempty(person) for ref, person in directory["identities"].items())
            or set(export) != {"issuer_ref", "export_ref", "records"}
            or export["issuer_ref"] != directory["issuer_ref"] or not nonempty(export["export_ref"])
            or not isinstance(export["records"], dict)):
        raise ValueError("invalid accredited reviewer directory or review export")
    for ref, ballot in export["records"].items():
        if (not sha256_ref(ref) or not isinstance(ballot, dict) or digest_json(ballot) != ref
                or set(ballot) != {"record_ref", "reviewer_ref", "source", "blind", "preference",
                                   "pair_id", "decision_id", "candidate_ids"}
                or not nonempty(ballot["record_ref"])):
            raise ValueError("invalid original review export record")
    if len({ballot["record_ref"] for ballot in export["records"].values()}) != len(export["records"]):
        raise ValueError("repeated original review export record")


def load_registered_source(bundle, registration_id, stage):
    registered = load_source_registry()
    if not nonempty(registration_id) or registration_id not in registered:
        raise ValueError("test source registration is unknown")
    approval = registered[registration_id]
    if (approval["stage"] != stage or not isinstance(bundle, dict)
            or bundle.get("stage") != stage or bundle.get("split") != approval["split"]):
        raise ValueError("stage metrics require the registered frozen test partition")
    if bundle.get("schema_version") != SOURCE_SCHEMA or set(bundle) != COMMON_FIELDS | STAGE_FIELDS[stage]:
        raise ValueError("invalid frozen test source manifest schema")
    registered_sha256 = approval["source_sha256"]
    if digest_json(bundle) != registered_sha256:
        raise ValueError("frozen source manifest does not match its registered hash")
    if (not isinstance(bundle["decisions"], dict) or not isinstance(bundle["samples"], dict)
            or not nonempty(bundle["primary_metric"])):
        raise ValueError("invalid frozen source decisions, samples or primary metric")
    for field in ROW_FIELDS[stage]:
        if not isinstance(bundle[field], list) or any(not isinstance(row, dict) for row in bundle[field]):
            raise ValueError(f"invalid frozen source row collection: {field}")
    for field in STAGE_FIELDS[stage] - ROW_FIELDS[stage]:
        if not isinstance(bundle[field], dict):
            raise ValueError(f"invalid frozen source record collection: {field}")
    for ref, row in bundle["samples"].items():
        if (not nonempty(ref) or not isinstance(row, dict) or not nonempty(row.get("metric_id"))
                or not nonempty(row.get("decision_id")) or row["decision_id"] not in bundle["decisions"]):
            raise ValueError("invalid frozen metric sample or decision reference")
    if stage == "G2":
        validate_review_artifacts(bundle, approval)
    else:
        for field in ("authority", "baseline_authority"):
            world = bundle[field]
            keys = {"events", "observations", "opportunities", "snapshots"}
            if (world.keys() != keys or any(not isinstance(world[key], dict)
                    or any(not nonempty(ref) or not isinstance(row, dict) for ref, row in world[key].items())
                    for key in keys)):
                raise ValueError("invalid frozen world evidence log")
        for ref, row in bundle["replan_pairs"].items():
            if (not nonempty(ref) or not isinstance(row, dict)
                    or any(not nonempty(row.get(key)) for key in ("decision_id", "opportunity_id", "baseline_opportunity_id"))
                    or row.get("exclusion") not in (None, "censored")):
                raise ValueError("invalid frozen replan pair")
    source = deepcopy(bundle)
    for ref, decision in source["decisions"].items():
        if (not nonempty(ref) or not isinstance(decision, dict)
                or type(decision.get("world_seed")) is not int or decision["world_seed"] < 0
                or not nonempty(decision.get("episode_group"))
                or "counterfactual_group" not in decision
                or decision["counterfactual_group"] is not None and not nonempty(decision["counterfactual_group"])
                or not isinstance(decision.get("candidates"), dict)
                or any(not nonempty(candidate) or type(valid) is not bool
                       for candidate, valid in decision["candidates"].items())):
            raise ValueError("invalid frozen decision or lineage")
    return source, registered_sha256, approval


def registered_record(records, ref, label):
    record = records.get(ref)
    if record is None:
        raise ValueError(f"unregistered {label}: {ref}")
    return record


def paired_interval(groups, settings):
    if len(groups) < 2:
        return None
    differences = [group[0] - group[1] for group in groups]
    weights = [group[2] for group in groups]
    rates = [d / w for d, w in zip(differences, weights)]
    if len(set(rates)) == 1:
        return [rates[0], rates[0]]
    rng = Random(settings["seed"])
    indices = range(len(groups))
    draws = []
    for _ in range(settings["iterations"]):
        sample = rng.choices(indices, k=len(groups))
        draws.append(fsum(differences[i] for i in sample) / fsum(weights[i] for i in sample))
    draws.sort()
    tail = (1 - settings["confidence"]) / 2
    return [draws[max(0, ceil(q * len(draws)) - 1)] for q in (tail, 1 - tail)]


def metric_rows(source, metric, partitioner, protocol):
    """Select a metric's own frozen rows and derive its connected group totals."""
    rows = [(ref, row) for ref, row in source["samples"].items() if row["metric_id"] == metric]
    used = []
    exclusions = Counter()
    decisions = set()
    for ref, row in rows:
        decision_id = row["decision_id"]
        decision = registered_record(source["decisions"], decision_id, "decision")
        identity = (decision_id, row.get("pair_id")) if metric == "m0_human_pairwise" else decision_id
        if not nonempty(ref) or identity in decisions:
            raise ValueError("metric repeats a decision under another sample ID")
        decisions.add(identity)
        if any(key in row and row[key] != decision[key]
               for key in protocol["statistics"]["independent_groups"]["lineage_keys"]):
            raise ValueError("metric sample lineage diverges from its frozen decision")
        if row.get("exclusion") is not None:
            if row["exclusion"] not in protocol["evidence_binding"]["exclusions"]:
                raise ValueError("unregistered metric exclusion")
            exclusions[row["exclusion"]] += 1
            continue
        if (not numeric(row["denominator"]) or row["denominator"] <= 0
                or not all(numeric(row[key]) for key in ("numerator", "baseline_numerator"))):
            raise ValueError("metric row must have a finite numerator and nonzero denominator")
        used.append((ref, row, decision))
    components = partitioner([decision for _, _, decision in used], protocol)
    grouped = []
    for component in components:
        grouped.append(tuple(fsum(used[i][1][field] for i in component)
                             for field in ("numerator", "baseline_numerator", "denominator")))
    return used, grouped, dict(exclusions)


def behavior_coverage(used):
    from .acceptance import load_runtime_coverage

    registry, features = load_runtime_coverage()
    required = {ref: unit for ref, unit in registry["units"].items() if "G3" in unit.get("runtime", {})}
    counts = Counter()
    for _, row, decision in used:
        ref, outcome = row.get("unit_id"), row.get("outcome")
        unit = required.get(ref)
        if (unit is None or row.get("split") != unit["runtime"]["G3"]["split"]
                or outcome not in {"positive", "negative"}
                or row["denominator"] != 1 or row["numerator"] != 1
                or (unit["kind"] == "cluster" and decision.get("cluster") != unit["ref"])
                or (unit["kind"] == "family"
                    and features["action_subtypes"].get(decision.get("action_subtype"), {}).get("family") != unit["ref"])):
            raise ValueError("behavior coverage row conflicts with its frozen unit, split or provenance")
        counts[ref, outcome] += 1
    missing = [ref for ref, unit in required.items()
               if any(counts[ref, outcome] < minimum
                      for outcome, minimum in unit["runtime"]["G3"]["minimum"].items())]
    return {"required": len(required), "missing": sorted(missing)}


def counterfactual_dimensions(used, protocol, partitioner):
    axes = {axis: [] for axis in protocol["counterfactual"]["directions"]}
    for _, row, decision in used:
        axis = row.get("dimension")
        if axis not in axes or row["denominator"] != 1 or row["numerator"] not in {0, 1}:
            raise ValueError("invalid counterfactual dimension result")
        axes[axis].append((row["numerator"], decision))
    return {axis: dict(valid_pairs=len(rows), independent_groups=len(partitioner(
                [decision for _, decision in rows], protocol)), correct_pairs=sum(good for good, _ in rows))
            for axis, rows in axes.items()}


def counterfactual_status(dimensions, policy, threshold):
    if any(row["valid_pairs"] < policy["frozen_minimum_pairs_per_dimension_g2"]
           or row["independent_groups"] < policy["frozen_minimum_independent_groups_per_dimension_g2"]
           for row in dimensions.values()):
        return INSUFFICIENT
    return "passed" if all(row["correct_pairs"] / row["valid_pairs"] >= threshold
                           for row in dimensions.values()) else "failed"


def counterfactual_margins(used, protocol, partitioner):
    policy = protocol["counterfactual"]
    rows_by_axis = {axis: [] for axis in policy["directions"]}
    for _, row, decision in used:
        axis = row.get("dimension")
        if axis not in rows_by_axis or row["denominator"] != 1:
            raise ValueError("invalid counterfactual margin sample")
        rows_by_axis[axis].append((row["numerator"], decision))

    def quantile(ordered, percentile):
        index, remainder = divmod((len(ordered) - 1) * percentile, 100)
        if not remainder or ordered[index] == ordered[index + 1]:
            return ordered[index]
        weight = remainder / 100
        return fsum((ordered[index] * (1 - weight), ordered[index + 1] * weight))

    report = {}
    for axis, rows in rows_by_axis.items():
        values = sorted(value for value, _ in rows)
        count = len(values)
        groups = len(partitioner([decision for _, decision in rows], protocol))
        sufficient = (count >= policy["frozen_minimum_pairs_per_dimension_g2"]
                      and groups >= policy["frozen_minimum_independent_groups_per_dimension_g2"])
        above = sum(value >= policy["direction_margin_diagnostic"] for value in values)
        quantiles = {f"p{p:02}": quantile(values, p) if count else None
                     for p in policy["margin_percentiles"]}
        report[axis] = dict(valid_pairs=count, independent_groups=groups, mean=fsum(values) / count if count else None,
                            median=quantiles["p50"], quantiles=quantiles, at_or_above_margin=above,
                            margin_pass_rate=above / count if count else None,
                            status="reported" if sufficient else INSUFFICIENT)
    return report


def derive_metric(source, source_sha256, metric, spec, protocol, partitioner):
    used, grouped, exclusions = metric_rows(source, metric, partitioner, protocol)
    numerator, baseline, denominator = (fsum(group[i] for group in grouped) for i in range(3))
    if spec["unit"] == "ratio" and any(not (0 <= row[key] <= row["denominator"])
            for _, row, _ in used for key in ("numerator", "baseline_numerator")):
        raise ValueError("ratio numerator is out of range")
    rule = spec["criterion"]
    op = rule["op"]
    if op == "eq" and any(row["numerator"] < 0 or not float(row["numerator"]).is_integer()
                           for _, row, _ in used):
        raise ValueError("violation counters must be nonnegative integers")
    interval = paired_interval(grouped, protocol["statistics"]["bootstrap"]) if "paired" in op or op == "gte_and_noninferior" else None
    comparison = classify_comparison(numerator / denominator if denominator else None, rule.get("value"), interval,
                                     direction=rule.get("direction", "higher"), margin=rule.get("margin", 0))
    status = INSUFFICIENT
    coverage = behavior_coverage(used) if op == "all_cells_covered" else None
    dimensions = counterfactual_dimensions(used, protocol, partitioner) if metric == "cf_direction" else None
    if used:
        if op == "eq":
            status = "passed" if numerator == rule["value"] else "failed"
        elif op == "gte" and metric == "cf_direction":
            status = counterfactual_status(dimensions, protocol["counterfactual"], rule["value"])
        elif op == "gte":
            status = comparison["absolute"]
        elif op == "all_cells_covered":
            status = INSUFFICIENT if coverage["missing"] else "passed"
        elif op in {"paired_noninferiority", "gte_and_noninferior"}:
            checks = [comparison["noninferiority"]]
            if op == "gte_and_noninferior":
                checks.append(comparison["absolute"])
            status = "failed" if "failed" in checks else "passed" if all(x == "passed" for x in checks) else INSUFFICIENT
    report = dict(metric_id=metric, dataset_sha256=source_sha256, numerator=numerator, denominator=denominator,
                  baseline_numerator=baseline, exclusions=exclusions, statistical_groups=len(grouped),
                  sample_ids=[ref for ref, _, _ in used], interval95=interval, status=status,
                  improvement=comparison["improvement"])
    if metric == "cf_margin":
        dimensions = counterfactual_margins(used, protocol, partitioner)
        report["status"] = INSUFFICIENT if any(row["status"] == INSUFFICIENT for row in dimensions.values()) else "reported"
    if dimensions is not None:
        report["dimensions"] = dimensions
    if coverage is not None:
        report["coverage"] = coverage
    return {**report, "result_sha256": digest_json(report)}
