import json
import re
import subprocess
import sys
import sysconfig
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from hashlib import sha256
from zipfile import ZIP_DEFLATED, ZipFile

from npc_training.versioning import PROJECT, fingerprint, frozen_contract, matching


OUT = PROJECT / "history/p1_05_r05_verification"
PREVIOUS = PROJECT / "history/p1_05_final_verification"
UTILITY = "p1_tests.test_utility"
TESTS = (
    ("utility_original_17", [f"{UTILITY}.{name}" for name in
                             ("UtilityGoldenTest", "UtilityRuntimeTest", "UtilityEvidenceTest")], 17),
    ("r01_missing", [f"{UTILITY}.UtilityEvidenceTest", "-k", "test_r01_"], 2),
    ("r02_provenance", [f"{UTILITY}.UtilityEvidenceTest", "-k", "test_r02_"], 2),
    ("r03_investigation", ["p1_tests.test_autonomy.InvestigationTest",
                          "p1_tests.test_organization.OrganizationContextTest."
                          "test_investigation_does_not_disclose_protected_topic_location"], 7),
    ("r05_evidence", [f"{UTILITY}.SevereRiskEvidenceTest"], 10),
    ("p1_01", ["discover", "-s", "p1_tests", "-p", "test_world*.py"], 36),
    ("p1_02", ["discover", "-s", "p1_tests", "-p", "test_transaction*.py"], 65),
    ("p1_03", ["p1_tests.test_actor_mind"], 43),
    ("p1_04", ["p1_tests.test_autonomy.AutonomousPlannerTest",
               "p1_tests.test_autonomy.ResearchLocationRiskTest"], 31),
    ("organization", ["p1_tests.test_organization"], 11),
    ("p1_full", ["discover", "-s", "p1_tests"], 220),
    ("p0_full", ["discover", "-s", "tests"], 154),
)
SMOKE = """import json
from unittest.mock import patch
from npc_training.world_runtime import WorldRuntime
from p1_tests.test_autonomy_smoke import smoke
with patch.object(WorldRuntime, 'autonomous_step', WorldRuntime.utility_step):
    print(json.dumps(smoke(), indent=2))
"""
SCORE = "from runpy import run_path; run_path('history/p1_05_r05_verification/verify_scores.py', run_name='__main__')"
FREEZE = "import json; from npc_training.versioning import frozen_contract; print(json.dumps(frozen_contract(), indent=2))"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def run_check(spec):
    name, args, expected = spec
    argv = [sys.executable, "-B", "-X", "utf8", *args]
    result = subprocess.run(argv, cwd=PROJECT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            check=False, timeout=180)
    has_json = name in {"utility_headless_20", "frozen_contract", "score_recalculation"}
    log = OUT / (name + (".json" if has_json and result.returncode == 0 else ".txt"))
    log.write_bytes(result.stdout)
    out = result.stdout.decode("utf-8", errors="replace")
    match = re.search(r"^Ran (\d+) tests?", out, re.MULTILINE)
    count = int(match[1]) if match else None
    ok = result.returncode == 0
    if expected is not None:
        ok = ok and expected == count and bool(re.search(r"^OK\s*$", out, re.MULTILINE))
    if ok and name == "utility_headless_20":
        measured = json.loads(out)
        required = dict(actors=20, accepted=20, completed=20, governed_research=10, practice_actions=10)
        ok = all(measured[key] == value for key, value in required.items())
    if ok and name == "score_recalculation":
        measured = json.loads(out)
        ok = (measured["decisions"], measured["candidate_rows"], measured["golden"]) == (8, 22, 3)
    return dict(name=name, status="passed" if ok else "failed", command=argv,
                exit_code=result.returncode, expected_exit_code=0, expected_tests=expected,
                discovered_tests=count, passed=(count if count is not None else 1) if ok else None,
                failed=0 if ok else None, log=log.name, log_sha256=digest(log))


def main():
    start = datetime.now().astimezone()
    prior = read_json(PREVIOUS / "manifest.json")
    assert digest(PREVIOUS / "source.zip") == prior["source_archive"]["sha256"]
    for run in prior["runs"]:
        assert digest(PREVIOUS / run["log"]) == run["log_sha256"], run["name"]
    for name, h in prior["unchanged_contract_and_runtime_files"].items():
        assert digest(PROJECT / name) == h, name
    p0_02 = frozen_contract()["fingerprint"]
    assert p0_02 == prior["p0_02_fingerprint"]
    with ZipFile(PREVIOUS / "source.zip") as archive:
        old_rules = json.loads(archive.read("configs/p1_05_rules.json"))
    new_rules = read_json(PROJECT / "configs/p1_05_rules.json")
    assert {k: v for k, v in new_rules.items() if k not in {"rule_version", "severe_risk_evidence"}} == {
        k: v for k, v in old_rules.items() if k != "rule_version"}

    specs = [(name, ["-m", "unittest", *args, "-v"], expected) for name, args, expected in TESTS]
    specs += [
        ("schema", ["-m", "npc_training", "validate_schema"], None),
        ("world", ["-m", "npc_training", "validate_world"], None),
        ("scenario", ["-m", "npc_training", "validate_scenarios"], None),
        ("acceptance", ["-m", "npc_training.acceptance"], None),
        ("utility_headless_20", ["-c", SMOKE], None),
        ("score_recalculation", ["-c", SCORE], None),
        ("frozen_contract", ["-c", FREEZE], None),
    ]
    with ThreadPoolExecutor(max_workers=4) as pool:
        runs = list(pool.map(run_check, specs))
    assert all(run["status"] == "passed" for run in runs), [
        (run["name"], run["exit_code"], run["discovered_tests"])
        for run in runs if run["status"] != "passed"]
    assert read_json(OUT / "frozen_contract.json")["fingerprint"] == p0_02

    files = set(prior["source"]["files"])
    for pattern in ("npc_training/**/*.py", "tests/**/*.py", "p1_tests/**/*.py", "configs/*.json",
                    "contracts/*.json", "requirements-*.lock"):
        files.update(matching(PROJECT, pattern))
    files.update(("history/README.md", "history/p1_05_r05_verification/run_verification.py",
                  "history/p1_05_r05_verification/verify_scores.py"))
    source = fingerprint(PROJECT, files)
    changed = {name for name, old in prior["source"]["files"].items() if source["files"][name] != old}
    assert changed == {"npc_training/utility.py", "p1_tests/test_utility.py",
                       "configs/p1_05_rules.json", "P1_05_UTILITY.md", "history/README.md"}, changed
    with ZipFile(OUT / "source.zip", "w", ZIP_DEFLATED) as archive:
        for name in sorted(source["files"]):
            archive.write(PROJECT / name, name)
    with ZipFile(OUT / "source.zip") as archive:
        assert {name: sha256(archive.read(name)).hexdigest() for name in archive.namelist()} == source["files"]
    manifest = dict(stage="P1-05", revision="R05-R06", status="passed", tasks=dict(R05="passed", R06="passed"),
                    started_at=start.isoformat(), finished_at=datetime.now().astimezone().isoformat(),
                    environment=dict(python=sys.version, platform=sysconfig.get_platform(), executable=sys.executable),
                    previous_manifest_sha256=digest(PREVIOUS / "manifest.json"),
                    previous_source_archive_sha256=prior["source_archive"]["sha256"],
                    parent_output_source_changes=sorted(changed), p0_02_fingerprint=p0_02, source=source,
                    source_archive=dict(path="source.zip", sha256=digest(OUT / "source.zip")),
                    derived_artifacts_sha256={n: digest(OUT / n) for n in
                                              ("golden_samples.json", "scored_execution_audits.json")}, runs=runs)
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for run in runs:
        print(run["name"], run["passed"], run["failed"])
    print("source", source["sha256"])
    print("archive", digest(OUT / "source.zip"))


if __name__ == "__main__":
    main()
