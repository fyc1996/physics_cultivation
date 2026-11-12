"""Static verification for P0-05 metrics and stage acceptance."""

import json
import re
from hashlib import sha256
from math import ceil, sqrt
from pathlib import Path

from .acceptance_results import numeric, validate_calibration_registry
from .contract import load_contract, read_json
from .domain import load_domain
from .scenarios import load_scenarios, nonempty, verification as scenario_verification
from .versioning import ACCEPTANCE_VERSIONING_FILE, PROJECT, digest_json, fingerprint, frozen_contract, frozen_world_contract, matching


METRICS_FILE = "acceptance_metrics.json"
PROTOCOL_FILE = "acceptance_protocol.json"
HOST_FILE = "configs/p0_05_benchmark_host.json"
FREEZE_FILE = "p0_05_freeze.json"
COVERAGE_FILE = "coverage_registry.json"
RUN_MANIFEST = "history/p0_05_v9_verification/manifest.json"
P0_05_FILES = (
    f"contracts/{METRICS_FILE}", f"contracts/{PROTOCOL_FILE}", f"contracts/{COVERAGE_FILE}", HOST_FILE, "ACCEPTANCE.md",
    "contracts/acceptance_source_registrations.json", "contracts/frozen_test_source.schema.json",
    "npc_training/acceptance.py", "npc_training/acceptance_results.py", "npc_training/acceptance_evidence.py",
    "npc_training/acceptance_budget.py", "tests/test_acceptance_budget.py",
    "npc_training/acceptance_runtime.py", "tests/test_acceptance_runtime.py", "tools/verify_acceptance_release.ps1",
    "history/plans/NPC_PERSONALITY_VALUE_TRAINING_PLAN_V1_2.md",
    "npc_training/acceptance_provenance.py", ACCEPTANCE_VERSIONING_FILE,
    "tests/test_acceptance.py", "tests/test_g3_acceptance.py", "tests/test_versioning.py", "tools/verify_acceptance_release.py",
)
METRIC_FIELDS = ("group", "name", "unit", "eligible_scope", "numerator", "denominator", "calculation", "failure")
REQUIRED_METRIC_GROUPS = {"personality", "world", "m0", "m1", "data", "performance"}
EXPERIMENTS = {
    "E0": ("rule_prior", "utility"), "E1": ("rule_prior", "pure_m0"),
    "E2": ("validated_m1_or_prior", "utility"), "E3": ("rule_prior", "utility_plus_m0"),
    "E4": ("validated_m1_or_prior", "utility_plus_m0"), "E5": ("selected_parent", "selected_parent"),
}
GATE_DEPENDENCIES = {
    "G0": [], "G1": ["G0"], "G2": ["G1"], "G3": ["G2"], "G4": ["G4-F", "G4-P"],
    "G4-F": ["G3"], "G4-P": ["G3"],
}
M1_OUTPUTS = {
    "accepted": ("accept_probability", "binary"),
    "fulfilled": ("fulfillment_given_acceptance", "binary"),
    "progress_delta": ("progress_delta", "continuous"),
    "loss": ("net_loss", "continuous"),
    "duration": ("elapsed_seconds", "continuous"),
    "severe_harm": ("severe_harm_probability", "binary"),
}
RULE_FINGERPRINTS = {
    "resource_planning": "e6a565d977fb3d15a8666a09efe319272cd490d20a8064c697743eb755c0a292",
    "source_registration": "b9ca818542c6d299ddbb03f50af10ae69dfa5a395c81c066630f320098619c87",
    "metric": "e145d2a6a24bdaee9da384e252b65041a3dfce86ca5f2041d6e4595e80472caa",
    "gate": "d7533ceb639cd77419d1766d90bdc40490db2ebdf595b7f95e9701909fa79b4d",
    "pending": "705985c46869e0df2de860b5be0da3717616d81acdde7c729182f250648501d7",
    "statistics": "ad9fc81592f060377f634393bfae3effead044574d3ed61e82681126604c08aa",
    "blockers": "2db28e4f9498fe0e911347db26601220e65931fe19284fbb1bea317fdbdff28e",
    "E5": "84d6389066e011b1d18c00a9dc32c9da13ffc2ac2d8ebe33f8c26aed01327dde",
    "training": "7095d66cdd7743b66ed264ac9aa3d08703324d096253c365efa1660dc44bbb27",
    "duration": "e800c105844250063e52581b69c4722e230ef7d1635b94c9cacd5a85df31ee2f",
    "calibration": "7085e979d251b395e5cde65636796ae46dcec9b758e574ca7ad9e7ab03a0d80e",
    "m1": "a63f33a16baf28add0f3e9b133b3dc12273e397385c559491d7a4e272c43de34",
    "counterfactual": "d4f9353bc2caaa64733ad8166aee55bdf9397a84a639f5aff0e7ec605094ffa9",
    "budget": "40249145dff25c94bf3a77ce7d4a917a1180db321bee5982729ed8639a9706fd",
    "fallback": "ad81e9fde954b62ac10d938e819068998222b7ec6264dc52ad85b5ed6f018c9b",
    "performance": "48929f9381a3df91b49b172c10d328ea8785b3c7fcf0b1e40b367688b67007d2",
    "world_regression": "fefffecefbd14cb288ceb910ce9e1a313bee88fed614824561e4693336fdab6d",
    "experiments": "698bb39634c494e9f2226bfa821bd6403ebee3ee6fb34b01cbcc701320421e40",
    "coverage": "a8b556b52a7e65bbc707af916428dc3ad6cdaa92a9d236d22a7c49346d8d7fb8",
    "coverage_binding": "0e038566906c62b7b7cae73aefa3ef5f7ead02e7a13ccaa7efed2e6f2fac97e5",
    "blind_review": "179142eba2eec81424593beaa445464ed5da739652ec07836fcbeaf71a2fb861",
    "relationship_outcomes": "2bbc98df3984af4527119524f90b017f72cad4a9e8dfbf3fc75799e362eacdf7",
    "autonomous_behavior": "285fb2f9f4b21398b52ae2cc27114f538593bec29ce9e912e2c2fa100ecc2b83",
    "evidence_binding": "b285c9af6d842fb468aa3594374df5aa069d0cfc2180654dc26954b3f5639dd1",
}
REQUIRED_RUNS = {
    "unittest": (["unittest", "discover", "-s", "tests", "-v"], 0),
    "validate_schema": (["npc_training", "validate_schema"], 0),
    "validate_world": (["npc_training", "validate_world"], 0),
    "validate_scenarios": (["npc_training", "validate_scenarios"], 0),
    "validate_acceptance": (["npc_training.acceptance"], 0),
    "negative_acceptance": (["unittest", "discover", "-s", "tests", "-p", "test_acceptance.py", "-k", "negative", "-v"], 0),
    "runtime_evidence": (["unittest", "discover", "-s", "tests", "-p", "test_acceptance_runtime.py", "-v"], 0),
    "resource_budget": (["unittest", "discover", "-s", "tests", "-p", "test_acceptance_budget.py", "-v"], 0),
    "g3_integration": (["unittest", "discover", "-s", "tests", "-p", "test_g3_acceptance.py", "-v"], 0),
    "negative_versioning": (["unittest", "discover", "-s", "tests", "-p", "test_versioning.py", "-k", "negative", "-v"], 0),
}


def load_acceptance():
    return (read_json(METRICS_FILE), read_json(PROTOCOL_FILE),
            json.loads((PROJECT / HOST_FILE).read_text(encoding="utf-8")))


def require_frozen_rule(section, value):
    if digest_json(value) != RULE_FINGERPRINTS[section]:
        raise ValueError(f"{section}: rules differ from the P0-05 acceptance contract")


def validate_metrics(dictionary, protocol):
    metrics = dictionary["metrics"]
    if (dictionary["schema_version"] != protocol["metrics_version"] or len(metrics) != dictionary["metric_count"]
            or {row["group"] for row in metrics.values()} != REQUIRED_METRIC_GROUPS):
        raise ValueError("acceptance metric registry is incomplete")
    numeric_ops = {"eq", "gt", "gte", "lte", "gte_and_noninferior"}
    for name, metric in metrics.items():
        for field in METRIC_FIELDS:
            if not nonempty(metric.get(field)):
                raise ValueError(f"{name}: missing metric {field}")
        criterion = metric["criterion"]
        op = criterion["op"]
        if op in numeric_ops:
            value = criterion.get("value")
            if not numeric(value) or (metric["unit"] == "ratio" and not 0 <= value <= 1):
                raise ValueError(f"{name}: invalid numeric metric threshold")
        elif op not in {"paired_noninferiority", "paired_improvement", "report_only", "all_cells_covered"}:
            raise ValueError(f"{name}: invalid criterion")
        if op in {"paired_noninferiority", "gte_and_noninferior"} and not numeric(criterion.get("margin")):
            raise ValueError(f"{name}: missing paired margin")
    for name in protocol["blocking_metrics"]:
        if name not in metrics or metrics[name]["criterion"] != {"op": "eq", "value": 0}:
            raise ValueError(f"{name}: blocking metric must require zero violations")
    require_frozen_rule("metric", dictionary)
    require_frozen_rule("blockers", protocol["blocking_metrics"])
    return metrics


def validate_model_protocol(protocol, features):
    directions = protocol["counterfactual"]["directions"]
    feature_dimensions = {row["name"] for row in features["vectors"]["state"]
                          if row["name"].startswith(("personality.", "values."))}
    if (len(feature_dimensions) != 25 or set(directions) != feature_dimensions or any(
            not all(nonempty(row.get(key)) for key in ("increase_favors", "relative_to", "shared_conditions"))
            for row in directions.values())):
        raise ValueError("counterfactual direction coverage must match all 25 frozen dimensions")
    require_frozen_rule("counterfactual", protocol["counterfactual"])
    m1 = protocol["m1"]
    if ({key: (row["prediction"], row["type"]) for key, row in m1["labels"].items()} != M1_OUTPUTS
            or features["network"]["heads"]["M1"] != len(M1_OUTPUTS)
            or not all(nonempty(row["valid"]) for row in m1["labels"].values())
            or m1["ece_bins"] != 10 or m1["fallback"] != "per_head_rule_prior"
            or m1["threshold_source"] != "validation_only"
            or m1["min_labels_per_layer"] < m1["min_binary_positive"] + m1["min_binary_negative"]):
        raise ValueError("M1 label, calibration or fallback contract diverges from the frozen model")
    experiments = protocol["experiments"]
    if {key: (row["prediction"], row["ranking"]) for key, row in experiments.items()} != EXPERIMENTS:
        raise ValueError("experiment matrix must preserve E0–E5 roles")
    ablation = experiments["E5"]
    if (ablation["remove_world_constraints"] is not False or
            set(ablation["ablations"]) != {"personality", "values", "morality", "personal_experience"}):
        raise ValueError("ablation must isolate each input while retaining world constraints")
    require_frozen_rule("E5", ablation["parent_selection"])
    require_frozen_rule("experiments", experiments)
    require_frozen_rule("duration", m1["duration_censoring"])
    require_frozen_rule("m1", {key: value for key, value in m1.items()
                             if key not in {"duration_censoring", "calibration_registry"}})
    registry = m1["calibration_registry"]
    require_frozen_rule("calibration", {key: value for key, value in registry.items() if key != "entries"})
    validate_calibration_registry(registry, features)
    if registry["entries"]:
        raise ValueError("P0-05 registry is a template; evidence must be registered in a P2/P3 run")


def validate_coverage_registry(registry, scenario, split, features):
    require_frozen_rule("coverage", registry)
    subtypes = features["action_subtypes"]
    expected = {
        *((kind, ref, None) for kind, refs in (("cluster", scenario["clusters"]),
                                               ("family", {row["family"] for row in subtypes.values()}),
                                               ("challenge", split["challenge_axes"])) for ref in refs),
        *(("output", head, subtype) for subtype, row in subtypes.items() for head in row["outcomes"]),
    }
    units = registry["units"]
    actual = {(row["kind"], row["ref"], row.get("subtype")) for row in units.values()}
    if actual != expected or len(actual) != len(units):
        raise ValueError("coverage registry does not bind all scenario clusters, families, outputs and challenge axes")
    return len(units)


def load_runtime_coverage():
    registry = read_json(COVERAGE_FILE)
    _, features = load_contract()
    validate_coverage_registry(registry, *load_scenarios(), features)
    return registry, features


def validate_acceptance(dictionary, protocol, host, features, *, coverage_registry=None):
    if protocol["schema_version"] != "npc-acceptance-protocol/7":
        raise ValueError("unexpected acceptance protocol version")
    metrics = validate_metrics(dictionary, protocol)
    validate_model_protocol(protocol, features)
    gates = protocol["gates"]
    if {name: gate["depends_on"] for name, gate in gates.items()} != GATE_DEPENDENCIES:
        raise ValueError("stage gate dependency mismatch")
    for name, gate in gates.items():
        required = gate["required_metrics"]
        if (set(required) - metrics.keys() or len(required) != len(set(required))
                or (name != "G4" and not required) or not gate["evidence"] or not nonempty(gate["on_pass"])):
            raise ValueError(f"{name}: invalid metric or stage gate evidence")
    if set(gates["G1"]["metric_overrides"]) - set(gates["G1"]["required_metrics"]):
        raise ValueError("G1 gate override refers to an unused metric")
    require_frozen_rule("gate", gates)
    require_frozen_rule("statistics", protocol["statistics"])
    power = protocol["statistics"]["independent_groups"]
    for design in power["stages"].values():
        if design["minimum"] != ceil(((power["z_two_sided"] + power["z_power"]) / design["standardized_effect"]) ** 2):
            raise ValueError("group minimum does not match the registered design assumptions")
    require_frozen_rule("training", protocol["training_health"])
    require_frozen_rule("budget", protocol["budget"])
    require_frozen_rule("resource_planning", host["resource_planning"])
    pending_tasks = {}
    for task in protocol["pending_acceptance"]:
        name = task["id"]
        if (not nonempty(name) or name in pending_tasks or task["gate"] not in gates
                or gates[task["gate"]]["phase"] != task["phase"] or task["status"] != "pending"
                or not task["metrics"] or set(task["metrics"]) - metrics.keys() or not nonempty(task["evidence"])):
            raise ValueError(f"{name}: invalid pending acceptance task")
        pending_tasks[name] = task
    require_frozen_rule("pending", pending_tasks)
    performance = protocol["performance"]
    if (performance["target_hardware_status"] != "unapproved" or performance["release_thresholds"] is not None
            or host["status"] != "development_reference_only"):
        raise ValueError("unapproved performance targets must remain measurement-only")
    for key in ("fallback", "performance", "world_regression", "coverage_binding", "blind_review",
                "relationship_outcomes", "autonomous_behavior", "evidence_binding", "source_registration"):
        require_frozen_rule(key, protocol["coverage_registry" if key == "coverage_binding" else key])
    from .acceptance_provenance import REGISTRY_SCHEMA, SOURCE_REGISTRY_PATH, SOURCE_REGISTRY_SHA256, SOURCE_SCHEMA, load_source_registry

    registration = protocol["source_registration"]
    if (PROJECT / registration["registry"] != SOURCE_REGISTRY_PATH
            or registration["registry_sha256"] != SOURCE_REGISTRY_SHA256
            or registration["source_schema"] != SOURCE_SCHEMA or registration["registry_schema"] != REGISTRY_SCHEMA):
        raise ValueError("source registry pin or schema diverges from the frozen protocol")
    load_source_registry()
    design = protocol["blind_review"]["directional_power"]
    null, alternative = design["null_accuracy"], design["alternative_accuracy"]
    n = ceil(((design["z_two_sided"] * sqrt(null * (1 - null))
               + design["z_power"] * sqrt(alternative * (1 - alternative))) / (alternative - null)) ** 2)
    if n != design["minimum"] or n != protocol["blind_review"]["min_directional_pairs"]:
        raise ValueError("blind review directional minimum differs from its power design")
    if coverage_registry is None:
        coverage_registry = read_json(COVERAGE_FILE)
    units = validate_coverage_registry(coverage_registry, *load_scenarios(), features)
    return {"metric_count": len(metrics), "counterfactual_dimensions": len(protocol["counterfactual"]["directions"]),
            "experiments": list(EXPERIMENTS), "gates": list(gates), "pending_tasks": len(pending_tasks),
            "performance_status": "measurement_only", "coverage_units": units}


def validate_freeze_metadata(receipt, outcome, current, manifest, receipt_sha256):
    if receipt.get("stage") != "P0-05" or receipt.get("status") != "frozen":
        raise ValueError("invalid P0-05 freeze status")
    if receipt.get("coverage") != outcome:
        raise ValueError("P0-05 freeze coverage differs from the actual validation result")
    stage_statuses = {name: "pending" for name in outcome["gates"]}
    if receipt.get("stage_gate_status") != stage_statuses:
        raise ValueError("P0-05 stage gate status must remain pending until separate runtime acceptance")
    verification = receipt.get("verification", {})
    if verification.get("manifest") != RUN_MANIFEST:
        raise ValueError("invalid P0-05 manifest reference")
    tests = manifest.get("results", {}).get("unittest", {})
    environment = manifest.get("environment", {})
    if (manifest.get("stage") != "P0-05" or manifest.get("status") != "passed"
            or manifest.get("freeze_sha256") != receipt_sha256
            or manifest.get("fingerprint") != current["fingerprint"]
            or manifest.get("dependency_fingerprints") != current["dependency_fingerprints"]
            or manifest.get("coverage") != outcome or manifest.get("stage_gate_status") != stage_statuses
            or type(verification.get("tests_passed")) is not int or verification["tests_passed"] <= 0
            or tests.get("tests_run") != verification["tests_passed"] or tests.get("exit_code") != 0
            or verification.get("skipped") != 0 or tests.get("skipped") != 0
            or environment.get("python_version") != verification.get("python")
            or environment.get("platform") != verification.get("platform")):
        raise ValueError("P0-05 freeze verification metadata differs from the referenced run manifest")


def verify_manifest_logs(manifest, directory, test_files):
    results = manifest["results"]
    if results.keys() != REQUIRED_RUNS.keys() or manifest.get("test_files") != test_files:
        raise ValueError("P0-05 run manifest lacks the successful verification commands")
    for key, row in results.items():
        args, expected = REQUIRED_RUNS[key]
        if (type(row.get("exit_code")) is not int or type(row.get("expected_exit_code")) is not int
                or row["exit_code"] != expected or row["expected_exit_code"] != expected
                or row.get("command") != [manifest["environment"]["executable"], "-B", "-X", "utf8", "-m", *args]):
            raise ValueError(f"P0-05 run manifest exit status or command mismatch: {key}")
        if row["stdout_stderr"] != f"{key}.txt" or Path(row["stdout_stderr"]).name != row["stdout_stderr"]:
            raise ValueError("P0-05 run manifest contains an invalid log reference")
        log = directory / row["stdout_stderr"]
        if not log.is_file():
            raise ValueError(f"P0-05 run manifest log is missing: {key}")
        raw = log.read_bytes()
        if sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError(f"P0-05 run manifest log hash mismatch: {key}")
        if key == "unittest":
            count = re.search(rb"(?m)^Ran (\d+) tests? in ", raw)
            if count is None or int(count[1]) != row["tests_run"] or not re.search(rb"(?m)^OK\r?$", raw):
                raise ValueError("P0-05 run manifest test count or skip status diverges from the test output")
        if key.startswith("negative_") or key in {"g3_integration", "runtime_evidence", "resource_budget"}:
            count = re.search(rb"(?m)^Ran (\d+) tests? in ", raw)
            if count is None or int(count[1]) < 1 or not re.search(rb"(?m)^OK\r?$", raw):
                raise ValueError(f"P0-05 targeted suite did not execute successfully: {key}")


def verification():
    dictionary, protocol, host = load_acceptance()
    _, features = load_contract()
    domain, _ = load_domain()
    scenario, _ = load_scenarios()
    dependencies = {"feature_version": features["schema_version"], "world_version": domain["schema_version"],
                    "scenario_version": scenario["schema_version"]}
    if dependencies != protocol["dependencies"]:
        raise ValueError("acceptance protocol is bound to a different contract version")
    outcome = validate_acceptance(dictionary, protocol, host, features)
    fingerprints = {
        "feature": frozen_contract()["fingerprint"]["sha256"],
        "world": frozen_world_contract()["fingerprint"]["sha256"],
        "scenario": scenario_verification()["fingerprint"]["sha256"],
    }
    current = {"fingerprint": fingerprint(PROJECT, P0_05_FILES), "dependency_fingerprints": fingerprints}
    receipt_bytes = (PROJECT / "contracts" / FREEZE_FILE).read_bytes()
    receipt = json.loads(receipt_bytes)
    if any(receipt[key] != value for key, value in current.items()):
        raise ValueError("frozen P0-05 acceptance files or dependencies have changed")
    if receipt.get("verification", {}).get("manifest") != RUN_MANIFEST:
        raise ValueError("invalid P0-05 manifest reference")
    manifest_path = PROJECT / RUN_MANIFEST
    manifest = json.loads(manifest_path.read_bytes())
    validate_freeze_metadata(receipt, outcome, current, manifest, sha256(receipt_bytes).hexdigest())
    verify_manifest_logs(manifest, manifest_path.parent, fingerprint(PROJECT, matching(PROJECT, "tests/**/*.py")))
    return {**outcome, **current, "status": receipt["status"],
            "stage_gate_status": receipt["stage_gate_status"], "manifest": RUN_MANIFEST}


if __name__ == "__main__":
    print(json.dumps(verification(), indent=2))
