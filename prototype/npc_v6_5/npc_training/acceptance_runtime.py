"""Adapt independently approved run artifacts into formal gate metric rows."""

from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from math import isfinite

from .versioning import digest_json


ARMS = ("candidate", "baseline")
WORLD_COLLECTIONS = ("events", "observations", "opportunities", "snapshots")


def _digest(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _shape(value, keys, name):
    if not isinstance(value, dict) or value.keys() != set(keys.split()):
        raise ValueError(f"invalid {name}")


def _number(value):
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError("invalid raw runtime measurement")
    return value


def _boolean(value):
    if type(value) is not bool:
        raise ValueError("raw runtime audit must have a boolean outcome")
    return value


def _choice(scores, legal, *, tie_break):
    if not isinstance(scores, dict) or scores.keys() != legal:
        raise ValueError("runtime scores do not cover the same legal candidates")
    if not scores:
        return None
    ordered = sorted(scores, key=lambda ref: (-_number(scores[ref]), ref))
    if not tie_break and len(ordered) > 1 and scores[ordered[0]] - scores[ordered[1]] <= 1e-6:
        return None
    return ordered[0]


def _contrast_increment(row, decision, metadata):
    _shape(row, "lower_scores higher_scores", "matched contrast scores")
    a, b = metadata["candidate_ids"]
    sign = metadata.get("direction_sign", 1)
    if a == b or any(decision["candidates"].get(ref) is not True for ref in (a, b)):
        raise ValueError("contrast scores use illegal candidates")
    if type(sign) is not int or sign not in (-1, 1):
        raise ValueError("contrast direction sign must be -1 or 1")
    def gap(scores):
        _choice(scores, {a, b}, tie_break=True)
        return Decimal(str(scores[a])) - Decimal(str(scores[b]))
    return _number(float(sign * (gap(row["higher_scores"]) - gap(row["lower_scores"]))))


def _raw_count(metric, row, decision, metadata):
    if metric == "m0_human_pairwise":
        _shape(row, "scores", "blind-review score row")
        candidates = set(metadata["candidate_ids"])
        if len(candidates) != 2 or any(decision["candidates"].get(ref) is not True for ref in candidates):
            raise ValueError("blind score comparison uses illegal candidates")
        choice = _choice(row["scores"], candidates, tie_break=False)
        return int(choice == metadata["preferred"]), 1, choice
    if metric == "m0_top1_acceptable":
        _shape(row, "scores", "teacher score row")
        legal = {ref for ref, valid in decision["candidates"].items() if valid}
        labels = set(metadata["acceptable"])
        if not labels or not labels <= legal:
            raise ValueError("missing or illegal preregistered teacher label")
        return int(_choice(row["scores"], legal, tie_break=True) in labels), 1, None
    if metric in {"cf_direction", "cf_margin", "npc_distinction"}:
        difference = _contrast_increment(row, decision, metadata)
        return (difference if metric == "cf_margin" else int(difference > 1e-6)), 1, difference
    if metric == "replan_success":
        _shape(row, "outcome", "replan outcome row")
        if row["outcome"] not in {"replanned_after_refusal", "available_not_initiated", "pending"}:
            raise ValueError("invalid raw replan outcome")
        return int(row["outcome"] == "replanned_after_refusal"), 1, None
    if metric == "behavior_coverage":
        _shape(row, "event_ref", "behavior outcome row")
        return 1, 1, row["event_ref"]
    if metric in {"goal_progress", "plan_switch"}:
        _shape(row, "before after active_s" if metric == "goal_progress" else "unjustified_switch_refs active_s",
               "goal or plan time series row")
        active_s = _number(row["active_s"])
        if active_s <= 0:
            raise ValueError("raw runtime duration must be positive")
        if metric == "goal_progress":
            count = _number(row["after"]) - _number(row["before"])
        else:
            refs = row["unjustified_switch_refs"]
            if not isinstance(refs, list) or len(refs) != len(set(refs)):
                raise ValueError("plan switches require unique event references")
            count = len(refs)
        return count, active_s / 86400, None
    if metric in {"goal_tradeoff", "route_success", "experience_attribution"}:
        _shape(row, "observed hard_constraints_satisfied", "authority outcome row")
        valid = _boolean(row["hard_constraints_satisfied"])
        return int(valid and row["observed"] in metadata["acceptable"]), 1, None
    if metric in {"trait_drift", "save_divergence", "label_order_violations"}:
        _shape(row, "expected observed", "runtime comparison row")
        return int(row["expected"] != row["observed"]), 1, None
    if metric in {"m0_mask_violations", "fallback_error", "experience_violations", "terminal_violations"}:
        _shape(row, "violations", "runtime invariant audit row")
        violations = row["violations"]
        if not isinstance(violations, list) or len(violations) != len(set(violations)):
            raise ValueError("invariant violations require unique raw audit references")
        return len(violations), 1, None
    raise ValueError(f"no raw runtime adapter for metric {metric}")


def prepare_runtime_design(stage, model_files, paired_inputs, samples, *, branch=None):
    """Freeze the planned evaluation scope against the actual model and initial-state values."""
    if stage not in {"G2", "G3"} or ((stage == "G2") != (branch is not None)):
        raise ValueError("G2 requires its registered experiment branch; G3 uses paired run arms")
    _shape(model_files, "candidate baseline", "model artifacts")
    models = {arm: sha256(Path(file).read_bytes()).hexdigest() for arm, file in model_files.items()}
    pairs = {}
    for cohort, inputs in paired_inputs.items():
        _shape(inputs, "world_seed initial_state window_s", "paired input state")
        pairs[cohort] = dict(world_seed=inputs["world_seed"], window_s=list(inputs["window_s"]),
                             initial_state_sha256=digest_json(inputs["initial_state"]))
    if not pairs or not samples:
        raise ValueError("runtime preregistration requires paired inputs and an evaluation roster")
    design = dict(schema_version="npc-run-design/2", stage=stage, origin="recorded_runtime",
                  models=models, pairs=pairs, samples=deepcopy(samples))
    if stage == "G2":
        design["branch"] = branch
    return design


def capture_run_export(design, cohort, arm, model_file, initial_state, run_id, runner):
    """Run an instrumented backend with checked model bytes and the registered start state."""
    pair = design["pairs"][cohort]
    checkpoint = Path(model_file).read_bytes()
    model_sha256 = sha256(checkpoint).hexdigest()
    if model_sha256 != design["models"][arm] or digest_json(initial_state) != pair["initial_state_sha256"]:
        raise ValueError("model artifact or actual initial state differs from preregistration")
    captured = runner(checkpoint=checkpoint, initial_state=deepcopy(initial_state),
                      world_seed=pair["world_seed"], window_s=tuple(pair["window_s"]))
    _shape(captured, "observations world projections", "instrumented backend export")
    return dict(deepcopy(captured), manifest=dict(pair, run_id=run_id, model_sha256=model_sha256))


def registration_proposal(source, runtime):
    """Prepare immutable digests for an independent reviewer without modifying the registry."""
    proposal = dict(stage=source["stage"], split=source["split"], source_sha256=digest_json(source),
                    run_design_sha256=digest_json(runtime["design"]), run_exports_sha256=digest_json(runtime["exports"]))
    if source["stage"] == "G2":
        for artifact in ("reviewer_directory", "review_export"):
            proposal[f"{artifact}_sha256"] = digest_json(source[artifact])
    return proposal


def _info_leaks(facts, at_s, world, metadata):
    _shape(facts, "reads", "raw information-access trace")
    reads = facts["reads"]
    actor = metadata["actor_ref"]
    if not isinstance(reads, list) or not isinstance(actor, str) or not actor:
        raise ValueError("invalid information-access trace or decision actor")
    violations = 0
    for read in reads:
        _shape(read, "observation_ref field", "decision information read")
        observation = world["observations"].get(read["observation_ref"], {})
        event = world["events"].get(observation.get("event_ref"), {})
        if (not event or observation.get("recipient_ref") != actor or observation["observed_at_s"] > at_s
                or event["event_at_s"] > observation["observed_at_s"]
                or read["field"] not in observation.get("visible_fields", [])):
            violations += 1
    return int(violations > 0), 1, None


def verify_runtime_evidence(source, runtime, approval, stage):
    """Verify full raw runs and replace precomputed rows with independently derived rows."""
    if approval["evidence_kind"] != "formal":
        raise ValueError("formal acceptance rejects synthetic evidence")
    _shape(runtime, "design exports", "raw runtime evidence")
    design, exports = runtime["design"], runtime["exports"]
    if digest_json(design) != approval["run_design_sha256"] or digest_json(exports) != approval["run_exports_sha256"]:
        raise ValueError("raw runtime files differ from independent registration")
    design_fields = "schema_version stage origin models pairs samples"
    if stage == "G2":
        design_fields += " branch"
    _shape(design, design_fields, "preregistered run design")
    if (design["schema_version"] != "npc-run-design/2" or design["stage"] != stage
            or design["origin"] != "recorded_runtime"):
        raise ValueError("formal acceptance requires recorded runtime provenance")
    models = design["models"]
    _shape(models, "candidate baseline", "approved model versions")
    if not all(_digest(model) for model in models.values()):
        raise ValueError("invalid approved model digest")
    if not design["pairs"] or design["pairs"].keys() != exports.keys():
        raise ValueError("raw runtime exports must cover all preregistered paired runs")
    evidence_by_arm = {arm: {} for arm in ARMS}
    world_by_arm = {arm: {collection: {} for collection in WORLD_COLLECTIONS} for arm in ARMS}
    seen_runs = set()
    recorded_inputs = []
    for cohort, pair in design["pairs"].items():
        _shape(pair, "world_seed initial_state_sha256 window_s", "paired initial conditions")
        start, stop = pair["window_s"]
        if (type(start) is not int or type(stop) is not int or not 0 <= start < stop
                or type(pair["world_seed"]) is not int or pair["world_seed"] < 0
                or not _digest(pair["initial_state_sha256"])):
            raise ValueError("invalid paired starting state, world seed or evaluation window")
        _shape(exports[cohort], "candidate baseline", "paired run exports")
        for arm in ARMS:
            run = exports[cohort][arm]
            _shape(run, "manifest observations world projections", "original run export")
            projections = run["projections"]
            if stage == "G2" and arm == "candidate":
                _shape(projections, "m1_layers", "original model routing inputs")
                recorded_inputs.extend(projections["m1_layers"])
            elif stage == "G3" and arm == "candidate":
                _shape(projections, "relationship_updates", "original personal relationship updates")
                recorded_inputs.extend(projections["relationship_updates"])
            else:
                _shape(projections, "", "baseline runtime projection")
            manifest = run["manifest"]
            _shape(manifest, "run_id model_sha256 world_seed initial_state_sha256 window_s", "raw run manifest")
            if (not isinstance(manifest["run_id"], str) or not manifest["run_id"].strip()
                    or manifest["run_id"] in seen_runs or manifest["model_sha256"] != models[arm]
                    or any(manifest[key] != pair[key] for key in pair)):
                raise ValueError("raw run has a wrong model, world seed, initial state or evaluation window")
            seen_runs.add(manifest["run_id"])
            _shape(run["world"], " ".join(WORLD_COLLECTIONS), "authority export")
            for collection in WORLD_COLLECTIONS:
                rows = run["world"][collection]
                existing = world_by_arm[arm][collection]
                if not isinstance(rows, dict) or existing.keys() & rows.keys():
                    raise ValueError("duplicate or invalid authorities across runtime exports")
                time_field = {"events": "event_at_s", "observations": "observed_at_s",
                              "opportunities": "at_s", "snapshots": "at_s"}[collection]
                if any(type(row.get(time_field)) is not int or not start <= row[time_field] <= stop
                       for row in rows.values()):
                    raise ValueError("authority evidence lies outside the registered evaluation window")
                existing.update(rows)
            for ref, observation in run["observations"].items():
                _shape(observation, "at_s facts", "raw metric observation")
                if (ref in evidence_by_arm[arm] or type(observation["at_s"]) is not int
                        or not start <= observation["at_s"] <= stop):
                    raise ValueError("runtime observation is duplicated or outside the registered evaluation window")
                evidence_by_arm[arm][ref] = (cohort, observation["facts"], observation["at_s"])
    if stage == "G3" and (source["authority"] != world_by_arm["candidate"]
                          or source["baseline_authority"] != world_by_arm["baseline"]):
        raise ValueError("frozen world events and observations differ from raw runtime exports")
    projected = source["relationship_updates"] if stage == "G3" else source["m1_layers"]
    if sorted(map(digest_json, recorded_inputs)) != sorted(map(digest_json, projected)):
        raise ValueError("projected acceptance inputs differ from original runtime exports")
    required = design["samples"]
    if (not required or source["samples"].keys() != required.keys()
            or any(rows.keys() != required.keys() for rows in evidence_by_arm.values())):
        raise ValueError("missing or unexpected original runtime metric evidence")
    derived = {}
    direction_margins = {}
    for ref, sample in required.items():
        _shape(sample, "metric_id decision_id cohort exclusion metadata", "preregistered metric sample")
        metric, cohort, decision_id, exclusion, metadata = (
            sample[key] for key in ("metric_id", "cohort", "decision_id", "exclusion", "metadata"))
        decision = source["decisions"].get(decision_id)
        if (decision is None or cohort not in design["pairs"] or decision["world_seed"] != design["pairs"][cohort]["world_seed"]
                or any(rows[ref][0] != cohort for rows in evidence_by_arm.values())):
            raise ValueError("metric sample does not bind the registered paired run and world seed")
        raw = [evidence_by_arm[arm][ref][1] for arm in ARMS]
        fields = dict(metric_id=metric, decision_id=decision_id)
        if exclusion is not None:
            if exclusion not in {"censored", "unknown", "not_applicable", "invalid_fixture"} or raw != [{"exclusion": exclusion}] * 2:
                raise ValueError("runtime exclusion must match preregistration and both raw exports")
            fields["exclusion"] = exclusion
        else:
            if metric == "info_leak":
                a, b = (_info_leaks(row, evidence_by_arm[arm][ref][2], exports[cohort][arm]["world"], metadata)
                        for arm, row in zip(ARMS, raw, strict=True))
            else:
                a, b = (_raw_count(metric, row, decision, metadata) for row in raw)
            if a[1] != b[1]:
                raise ValueError("runtime metric denominators differ between paired runs")
            fields.update(numerator=a[0], baseline_numerator=b[0], denominator=a[1])
            if metric == "m0_human_pairwise":
                fields.update(model_choice=a[2], baseline_choice=b[2])
            if metric == "behavior_coverage":
                observed = []
                for arm, value in zip(ARMS, (a, b), strict=True):
                    event = world_by_arm[arm]["events"].get(value[2], {})
                    if event.get("coverage_unit") != metadata["unit_id"]:
                        raise ValueError("behavior coverage must bind an authoritative result")
                    observed.append(event.get("coverage_outcome"))
                if observed[0] != metadata["outcome"] or observed[1] not in {"positive", "negative"}:
                    raise ValueError("behavior coverage polarity differs from the authority event")
        for key in {"pair_id", "dimension", "opportunity_id", "baseline_opportunity_id", "unit_id", "split", "outcome"} & metadata.keys():
            fields[key] = metadata[key]
        recorded = {key: value for key, value in source["samples"][ref].items()
                    if key != "exclusion" or value is not None}
        if exclusion is not None:
            recorded = {key: value for key, value in recorded.items()
                        if key not in {"numerator", "baseline_numerator", "denominator"}}
        if recorded != fields:
            raise ValueError(f"{ref}: frozen metric row diverges from raw runtime facts")
        derived[ref] = fields
        if stage == "G2" and metric == "cf_direction":
            margin = dict(fields, metric_id="cf_margin")
            if exclusion is None:
                margin.update(numerator=a[2], baseline_numerator=b[2])
            direction_margins[decision_id, fields["dimension"]] = (ref, margin)
    if stage == "G2":
        explicit = {}
        for fields in derived.values():
            if fields["metric_id"] == "cf_margin":
                key = (fields["decision_id"], fields["dimension"])
                if key in explicit or key not in direction_margins or fields != direction_margins[key][1]:
                    raise ValueError("cf_margin must match the raw direction pair")
                explicit[key] = fields
        for key, (ref, fields) in direction_margins.items():
            if key not in explicit:
                diagnostic_ref = f"cf_margin:{ref}"
                if diagnostic_ref in derived:
                    raise ValueError("conflicting derived counterfactual sample reference")
                derived[diagnostic_ref] = fields
    return derived
