"""Evidence checks used before accepting model training and evaluation results."""

import re
from collections import Counter
from math import ceil, fsum, isfinite
from random import Random

from .versioning import digest_json


INSUFFICIENT = "insufficient_evidence"
OUTPUT_UNITS = {
    "accept_probability": ("probability", 1),
    "fulfillment_given_acceptance": ("probability", 1),
    "severe_harm_probability": ("probability", 1),
    "progress_delta": ("normalized_delta", 2),
    "net_loss": ("budget_fraction", 1),
    "elapsed_seconds": ("simulation_second", 2**63 - 1),
}


def numeric(value):
    return type(value) in (int, float) and isfinite(value)


def sha256_ref(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def classify_comparison(score, threshold, interval95, *, direction="higher", margin=0):
    if direction not in {"higher", "lower"} or not numeric(margin) or margin < 0:
        raise ValueError("invalid comparison direction or noninferiority margin")
    sign = 1 if direction == "higher" else -1
    if score is not None and not numeric(score) or threshold is not None and not numeric(threshold):
        raise ValueError("point estimate and threshold must be finite")
    absolute = (INSUFFICIENT if score is None else "not_required" if threshold is None
                else "passed" if sign * score >= sign * threshold else "failed")
    result = dict(absolute=absolute, noninferiority=INSUFFICIENT, improvement=INSUFFICIENT)
    if interval95 is None or score is None:
        return result
    if (len(interval95) != 2 or not all(map(numeric, interval95)) or interval95[0] > interval95[1]):
        raise ValueError("invalid paired 95% confidence interval")
    lower, upper = interval95 if sign == 1 else (-interval95[1], -interval95[0])
    result["noninferiority"] = "passed" if lower >= -margin else "failed" if upper < -margin else INSUFFICIENT
    result["improvement"] = "passed" if lower > 0 else "failed" if upper <= 0 else INSUFFICIENT
    return result


def select_e5_parent(rows, validation_sha256, protocol):
    if not sha256_ref(validation_sha256):
        raise ValueError("invalid frozen validation manifest reference")
    rules = protocol["experiments"]["E5"]["parent_selection"]
    eligible = []
    parent_hashes = set()
    for row in rows:
        if row.get("split") != "validation" or row.get("validation_sha256") != validation_sha256:
            raise ValueError("E5 selection must use the same frozen validation set")
        if row.get("branch") not in rules["allowed_branches"] or row.get("eligible") is not True or row.get("gate") != "passed":
            continue
        checkpoints = row["m0_checkpoints"]
        m1 = row["m1_checkpoint_sha256"]
        if (checkpoints.keys() != {str(seed) for seed in protocol["statistics"]["training_seeds"]}
                or not all(map(sha256_ref, checkpoints.values()))
                or not sha256_ref(row.get("validation_gate_sha256"))
                or (row["branch"] == "E3" and m1 is not None)
                or (row["branch"] == "E4" and not sha256_ref(m1))):
            raise ValueError("E5 parent requires the exact frozen checkpoints")
        by_seed = row.get("validation_seed_scores", {})
        if by_seed.keys() != checkpoints.keys() or any(
                not all(numeric(scores.get(metric)) and 0 <= scores[metric] <= 1 for metric in rules["metric_priority"])
                for scores in by_seed.values()):
            continue
        scores = [fsum(row[metric] for row in by_seed.values()) / len(by_seed)
                  for metric in rules["metric_priority"]]
        parent = dict(branch=row["branch"], m0_checkpoints=dict(checkpoints), m1_checkpoint_sha256=m1)
        parent_hash = digest_json(parent)
        if parent_hash in parent_hashes:
            raise ValueError("E5 parent bundle appears more than once in validation results")
        parent_hashes.add(parent_hash)
        order = (*(-score for score in scores), rules["allowed_branches"].index(row["branch"]), parent_hash)
        eligible.append((order, {**parent, "parent_model_sha256": parent_hash, "validation_sha256": validation_sha256,
                                 "validation_gate_sha256": row["validation_gate_sha256"],
                                 "validation_metrics": dict(zip(rules["metric_priority"], scores))}))
    return min(eligible, key=lambda item: item[0])[1] if eligible else None


def duration_summary(rows):
    errors = []
    counts = dict(observed=0, right_censored=0, unknown=0, not_applicable=0, under_bound=0)
    for row in rows:
        status = row["status"]
        elapsed, bound = row.get("elapsed_seconds"), row.get("observed_lower_bound_s")
        prediction = row.get("prediction")
        if status == "observed":
            if bound is not None or any(not numeric(value) or value < 0 for value in (elapsed, prediction)):
                raise ValueError("observed duration requires an exact duration and prediction")
            errors.append(abs(prediction - elapsed))
        elif status == "right_censored":
            if elapsed is not None or any(not numeric(value) or value < 0 for value in (bound, prediction)):
                raise ValueError("right-censored duration requires a lower bound, not an exact duration")
            counts["under_bound"] += int(prediction < bound)
        elif status not in {"unknown", "not_applicable"} or elapsed is not None or bound is not None:
            raise ValueError("invalid unavailable duration label")
        counts[status] += 1
    return {**counts, "mae_s": sum(errors) / len(errors) if errors else None,
            "under_bound_rate": counts["under_bound"] / counts["right_censored"] if counts["right_censored"] else None}


def validate_calibration_registry(registry, features, *, required=(), enabled_only=False):
    keys = set()
    enabled = set()
    validation_ids, checkpoint_ids = set(), set()
    binary = {"accept_probability", "fulfillment_given_acceptance", "severe_harm_probability"}
    fields = {"output", "subtype", "validation_sha256", "tolerance", "risk_threshold", "confidence_floor",
              "checkpoint_sha256", "status"}
    for row in registry["entries"]:
        output, subtype = row["output"], row["subtype"]
        key = output, subtype
        if (row.keys() != fields or subtype not in features["action_subtypes"] or output not in OUTPUT_UNITS
                or key in keys or not sha256_ref(row["validation_sha256"])):
            raise ValueError("invalid or repeated output/subtype calibration registration")
        tolerance, risk = row["tolerance"], row["risk_threshold"]
        if not numeric(tolerance) or not 0 < tolerance <= OUTPUT_UNITS[output][1]:
            raise ValueError("out-of-range calibration tolerance")
        if ((output in binary and (not numeric(risk) or not 0 < risk < 1))
                or output not in binary and risk is not None):
            raise ValueError("invalid calibration risk threshold")
        floor, checkpoint = row["confidence_floor"], row["checkpoint_sha256"]
        if row["status"] == "enabled":
            if not sha256_ref(checkpoint) or not numeric(floor) or not 0 <= floor <= 1:
                raise ValueError("enabled calibration requires an exact checkpoint and confidence floor")
            checkpoint_ids.add(checkpoint)
            enabled.add(key)
        elif row["status"] != "planned" or floor is not None or checkpoint is not None:
            raise ValueError("invalid preregistration state")
        keys.add(key)
        validation_ids.add(row["validation_sha256"])
    if len(validation_ids) > 1 or len(checkpoint_ids) > 1:
        raise ValueError("calibration registry must bind one validation manifest and checkpoint release")
    missing = set(required) - (enabled if enabled_only else keys)
    if missing:
        raise ValueError(f"missing preregistered M1 calibration entries: {sorted(missing)}")
    return keys


def assess_training_health(runs, reviews, protocol):
    health = protocol["training_health"]
    seeds = protocol["statistics"]["training_seeds"]
    by_seed = {run["seed"]: run for run in runs}
    if len(by_seed) != len(runs) or set(by_seed) - set(seeds):
        raise ValueError("invalid or duplicated training seed")
    failures = []
    missing = [seed for seed in seeds if seed not in by_seed]
    for seed, run in by_seed.items():
        losses = run.get("losses", [])
        if (len(losses) < 2 or not all(numeric(x) and x >= 0 for x in losses)
                or type(run.get("nonfinite_training_steps")) is not int or run["nonfinite_training_steps"] != 0
                or losses[-1] >= losses[0] or not sha256_ref(run.get("probe_sha256"))):
            failures.append(f"{seed}: invalid or non-improving probe loss")
        error = run.get("reload_max_abs_error")
        if (not sha256_ref(run.get("checkpoint_sha256")) or run["checkpoint_sha256"] != run.get("reload_sha256")
                or run.get("reload_process_isolated") is not True or run.get("reload_probe_sha256") != run.get("probe_sha256")
                or not numeric(error) or not 0 <= error <= health["reload_max_abs_error"]):
            failures.append(f"{seed}: checkpoint reload mismatch")
    probes = {run.get("probe_sha256") for run in runs if sha256_ref(run.get("probe_sha256"))}
    if len(probes) > 1:
        failures.append("training seeds must use the same frozen probe")
    reviewed = {row["decision_id"] for row in reviews
                if row.get("source") == "human" and isinstance(row.get("reviewer_ref"), str)
                and sha256_ref(row.get("evidence_sha256"))
                and row["reviewer_ref"].strip() and isinstance(row.get("decision_id"), str) and row["decision_id"].strip()}
    required = health["min_unique_human_reviews"]
    status = "failed" if failures else INSUFFICIENT if missing or len(reviewed) < required else "passed"
    return dict(status=status, missing_seeds=missing, failures=failures, unique_human_reviews=len(reviewed),
                required_human_reviews=required)


def assess_blind_review(rows, protocol, source, source_sha256):
    """Count complete double-blind pairs separately from directional decisions."""
    rows = list(rows)
    identities = source["reviewer_directory"]["identities"]
    records = source["review_export"]["records"]
    ids = Counter(row["pair_id"] for row in rows if isinstance(row.get("pair_id"), str))
    signatures = Counter(
        (row["decision_id"], frozenset(row["candidate_ids"]))
        for row in rows
        if isinstance(row.get("decision_id"), str) and isinstance(row.get("candidate_ids"), list)
        and all(isinstance(ref, str) for ref in row["candidate_ids"])
    )
    invalid = []
    accepted_directions = {}
    hashes = Counter(review.get("evidence_sha256") for row in rows
                     for review in (row.get("reviews") if isinstance(row.get("reviews"), list) else [])
                     if isinstance(review, dict) and sha256_ref(review.get("evidence_sha256")))
    accepted = disputed = directional = undirected = 0
    for row in rows:
        pair = row.get("pair_id")
        decision = row.get("decision_id")
        candidates = row.get("candidate_ids")
        reviews = row.get("reviews")
        frozen = source["decisions"].get(decision, {}) if isinstance(decision, str) else {}
        if (not isinstance(pair, str) or not pair.strip() or ids[pair] != 1
                or not isinstance(decision, str) or not decision.strip()
                or not isinstance(candidates, list) or len(candidates) != 2
                or not all(isinstance(ref, str) and ref.strip() and ref != "no_direction" for ref in candidates)
                or len(set(candidates)) != 2 or signatures[decision, frozenset(candidates)] != 1
                or row.get("dataset_sha256") != source_sha256 or source.get("split") != "test"
                or not all(frozen.get("candidates", {}).get(candidate) is True for candidate in candidates)
                or not isinstance(reviews, list) or len(reviews) != 2
                or any(not isinstance(review, dict) or review.get("source") != "human"
                       or review.get("blind") is not True
                       or not sha256_ref(review.get("evidence_sha256")) or hashes[review["evidence_sha256"]] != 1
                       or not isinstance(review.get("reviewer_ref"), str) or review["reviewer_ref"] not in identities
                       or review.get("preference") not in (*candidates, "no_direction")
                       or records.get(review["evidence_sha256"]) != {
                           "pair_id": pair, "decision_id": decision, "candidate_ids": candidates,
                           **{key: value for key, value in review.items() if key != "evidence_sha256"}}
                       or digest_json(records.get(review["evidence_sha256"])) != review["evidence_sha256"]
                       for review in reviews)
                or identities[reviews[0]["reviewer_ref"]] == identities[reviews[1]["reviewer_ref"]]):
            invalid.append(pair)
            continue
        accepted += 1
        left, right = (review["preference"] for review in reviews)
        if left != right:
            disputed += 1
        elif left == "no_direction":
            undirected += 1
        else:
            directional += 1
            accepted_directions[pair] = (decision, tuple(candidates), left)
    rules = protocol["blind_review"]
    minimum, directional_minimum = rules["min_valid_pairs"], rules["min_directional_pairs"]
    return dict(status="passed" if accepted >= minimum and directional >= directional_minimum else INSUFFICIENT,
                minimum=minimum, directional_minimum=directional_minimum,
                valid_pairs=accepted, directional=directional, disputed=disputed, undirected=undirected,
                invalid_pairs=invalid, accepted_directions=accepted_directions)


def assess_risk(output, samples, threshold, policy):
    target = policy["critical_label"][output]
    critical = missed = new_misses = 0
    seen = set()
    for row in samples:
        ref = row["sample_id"]
        if (not isinstance(ref, str) or not ref.strip() or ref in seen or type(row["label"]) is not int
                or row["label"] not in {0, 1}
                or not all(numeric(row[field]) and 0 <= row[field] <= 1 for field in ("prediction", "prior"))):
            raise ValueError("invalid or duplicate M1 risk sample")
        seen.add(ref)
        if row["label"] != target:
            continue
        critical += 1
        p, prior = row["prediction"], row["prior"]
        if target == 0:
            p, prior = 1 - p, 1 - prior
        missed += int(p < threshold)
        new_misses += int(p < threshold <= prior)
    recall = (critical - missed) / critical if critical else None
    status = (INSUFFICIENT if not critical else "failed"
              if new_misses or recall < policy["minimum_critical_recall"] else "passed")
    return dict(status=status, critical=critical, missed=missed, new_misses=new_misses, recall=recall)


def assess_forecast_quality(output, samples, binding, protocol):
    binary = OUTPUT_UNITS[output][0] == "probability"
    low = -1 if output == "progress_delta" else 0
    high = 1 if output == "progress_delta" else OUTPUT_UNITS[output][1]
    groups, used = {}, set()
    for row in samples:
        ref, group = row["sample_id"], row["group_ref"]
        label, prediction, prior, confidence = (row[key] for key in ("label", "prediction", "prior", "confidence"))
        if (not isinstance(ref, str) or not ref.strip() or ref in used
                or not isinstance(group, str) or not group.strip()
                or not all(numeric(value) and low <= value <= high for value in (label, prediction, prior))
                or not numeric(confidence) or not 0 <= confidence <= 1
                or binary and (type(label) is not int or label not in {0, 1})):
            raise ValueError("invalid raw forecast evaluation sample")
        used.add(ref)
        stats = groups.setdefault(group, [0.0] * 32)
        stats[0] += 1
        stats[1] += ((prediction - label) ** 2 - (prior - label) ** 2 if binary
                     else abs(prediction - label) - abs(prior - label))
        if binary:
            stats[2 + min(9, int(prediction * 10))] += prediction - label
            stats[12 + min(9, int(prior * 10))] += prior - label
        stats[22 + min(9, int(confidence * 10))] += confidence - int(abs(prediction - label) <= binding["tolerance"])
    if len(groups) < 2:
        return {"status": INSUFFICIENT}

    def differences(vector):
        count = vector[0]
        loss = vector[1] / count
        ece = (fsum(abs(value) for value in vector[2:12]) - fsum(abs(value) for value in vector[12:22])) / count
        return (loss, ece) if binary else (loss,)

    stats = list(groups.values())
    total = [fsum(column) for column in zip(*stats)]
    confidence_ece = fsum(abs(value) for value in total[22:32]) / total[0]
    bootstrap = protocol["statistics"]["bootstrap"]
    if all(item == stats[0] for item in stats):
        upper = differences(total)
    else:
        rng = Random(bootstrap["seed"])
        draws = []
        for _ in range(bootstrap["iterations"]):
            sample = rng.choices(stats, k=len(stats))
            draws.append(differences([fsum(column) for column in zip(*sample)]))
        rank = min(len(draws) - 1, ceil((1 + bootstrap["confidence"]) / 2 * len(draws)) - 1)
        upper = tuple(sorted(column)[rank] for column in zip(*draws))
    ok = confidence_ece <= protocol["m1"]["gate_policy"]["confidence_ece_max"] and all(x < 0 for x in upper)
    return dict(status="passed" if ok else "failed", confidence_ece=confidence_ece, paired_upper95=list(upper))


def assess_m1_outputs(rows, registry, features, protocol):
    validate_calibration_registry(registry, features)
    registered = {(row["output"], row["subtype"]): row for row in registry["entries"]}
    layers = {}
    risk_results = {}
    quality_results = {}
    policy = protocol["m1"]
    for row in rows:
        key = row["output"], row["subtype"]
        output, subtype = key
        if key in layers or subtype not in features["action_subtypes"] or output not in features["action_subtypes"][subtype]["outcomes"]:
            raise ValueError("duplicate or inapplicable M1 output layer")
        total, positive, negative = (row[field] for field in ("labels", "positive", "negative"))
        binary = OUTPUT_UNITS[output][0] == "probability"
        if (any(type(value) is not int or value < 0 for value in (total, positive, negative))
                or (positive + negative != total if binary else positive + negative != 0)):
            raise ValueError("invalid M1 label counts")
        binding = registered.get(key)
        if (total < policy["min_labels_per_layer"] or binary and (
                positive < policy["min_binary_positive"] or negative < policy["min_binary_negative"])):
            status = INSUFFICIENT
        elif (binding is None or binding["status"] != "enabled"
              or any(row.get(key) != binding[key] for key in ("validation_sha256", "checkpoint_sha256"))):
            status = "unregistered"
        else:
            samples = row.get("evaluation_samples", [])
            if not samples:
                layers[key] = INSUFFICIENT
                continue
            if (len(samples) != total or binary and sum(sample["label"] for sample in samples) != positive):
                raise ValueError("M1 label totals do not match raw evaluation rows")
            quality = assess_forecast_quality(output, samples, binding, protocol)
            quality_results[f"{output}/{subtype}"] = quality
            risk = (assess_risk(output, samples, binding["risk_threshold"],
                                policy["gate_policy"]["risk"]) if binary else {"status": "passed"})
            if binary:
                risk_results[f"{output}/{subtype}"] = risk
            if quality["status"] == INSUFFICIENT or risk["status"] == INSUFFICIENT:
                status = INSUFFICIENT
            elif quality["status"] != "passed" or risk["status"] != "passed":
                status = "calibration_failed"
            else:
                status = "enabled"
        layers[key] = status
    enabled = []
    heads = {}
    for output in OUTPUT_UNITS:
        applicable = [subtype for subtype, spec in features["action_subtypes"].items() if output in spec["outcomes"]]
        entries = {subtype: layers.get((output, subtype), INSUFFICIENT) for subtype in applicable}
        enabled.extend(dict(output=output, subtype=subtype) for subtype, status in entries.items() if status == "enabled")
        heads[output] = {"layers": entries, "prediction": "m1_for_enabled_layers_only"
                         if "enabled" in entries.values() else "rule_prior"}
    thresholds = {}
    risk_thresholds = {}
    for layer in enabled:
        output, subtype = layer["output"], layer["subtype"]
        binding = registered[output, subtype]
        thresholds.setdefault(subtype, {})[output] = binding["confidence_floor"]
        if binding["risk_threshold"] is not None:
            risk_thresholds.setdefault(subtype, {})[output] = binding["risk_threshold"]
    calibrations = {}
    if enabled:
        first = registered[enabled[0]["output"], enabled[0]["subtype"]]
        descriptor = dict(checkpoint_sha256=first["checkpoint_sha256"], thresholds=thresholds,
                          risk_thresholds=risk_thresholds)
        calibration_id = digest_json({**descriptor, "validation_sha256": first["validation_sha256"]})
        calibrations[calibration_id] = descriptor
    return {"heads": heads, "enabled_layers": enabled, "runtime_calibrations": calibrations, "risk_results": risk_results,
            "quality_results": quality_results,
            "default_prediction": "rule_prior"}
