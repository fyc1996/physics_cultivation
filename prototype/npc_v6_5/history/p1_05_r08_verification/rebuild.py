"""Rebuild the P1-05 R08 release evidence from the NPC project root."""

import json
import sys
import sysconfig
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from hashlib import sha256
from runpy import run_path
from zipfile import ZIP_DEFLATED, ZipFile

from npc_training.versioning import PROJECT, digest_json, fingerprint, frozen_contract

HISTORY = PROJECT / "history/p1_05_r05_verification"
OUT = PROJECT / "history/p1_05_r08_verification"
LEGACY_SCORES = HISTORY / "verify_scores.py"
CONFIG = "configs/p1_05_rules.json"
EXPECTED_CHANGES = {CONFIG, "P1_05_UTILITY.md", "history/README.md"}
SCORE_COMMAND = (
    "from pathlib import Path; from runpy import run_path; "
    "script = run_path('history/p1_05_r05_verification/verify_scores.py'); "
    "script['main'].__globals__['OUT'] = Path('history/p1_05_r08_verification'); script['main']()"
)
BIND_COMMAND = (
    "from runpy import run_path; "
    "run_path('history/p1_05_r08_verification/rebuild.py')['verify_saved_scores']()"
)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def historical_checksums():
    sums = HISTORY / "SHA256SUMS.txt"
    records = [line.split("  ", 1) for line in sums.read_text(encoding="utf-8").splitlines()]
    assert all(sha(HISTORY / name) == digest for digest, name in records)
    return sha(sums)


def check_basis_only(before, after):
    for key in before["risk_factors"]:
        before["risk_factors"][key]["basis"] = after["risk_factors"][key]["basis"]
    before["fallbacks"]["risk_factor"]["unknown"]["basis"] = after["fallbacks"]["risk_factor"]["unknown"]["basis"]
    before["aggregations"]["risk"]["basis"] = after["aggregations"]["risk"]["basis"]
    assert before == after


def verify_saved_scores():
    verifier = run_path(str(LEGACY_SCORES))
    latest = read(PROJECT / CONFIG)
    config_sha = digest_json(latest)
    decisions = read(OUT / "scored_execution_audits.json")
    assert len(decisions) == 8
    seen = set()
    candidates = 0
    for execution in decisions:
        audit = execution["audit"]
        assert audit["config_sha256"] == config_sha
        assert audit["rule_version"] == latest["rule_version"]
        # Paired investigation worlds can share the same personal decision identity.
        decision_ref = (audit["observation_ref"], audit["decision_id"], digest_json(execution.get("events", [])))
        assert decision_ref not in seen
        seen.add(decision_ref)
        independently_recalculated = verifier["check_audit"](audit)
        assert execution["verified_candidates"] == independently_recalculated
        assert all(execution["receipt"][key] == value for key, value in audit["execution"].items())
        candidates += len(independently_recalculated)
    expected = read(PROJECT / "history/p1_05_final_verification/golden_samples.json")
    archived = read(OUT / "golden_samples.json")
    assert len(expected) == len(archived) == 3
    for original, sample in zip(expected, archived, strict=True):
        assert original["ref"] == sample["ref"]
        assert sample["inputs"] == dict(zip("VDPRCBHF", original["inputs"], strict=True))
        calculated = verifier["check_components"](sample["inputs"], sample["calculated"])
        assert calculated == tuple(map(verifier["D"], original["expected"]))
        assert sample["expected"] == original["expected"]
        assert sample["independent_decimal"] == list(map(str, calculated))
    assert candidates == 22
    print(json.dumps(dict(config_sha256=config_sha, config_file_sha256=sha(PROJECT / CONFIG),
                          decisions_matched=len(seen), candidates_recalculated=candidates,
                          golden_recalculated=len(archived)), indent=2))


def main():
    start = datetime.now().astimezone()
    OUT.mkdir(exist_ok=True)
    prior = read(HISTORY / "manifest.json")
    preserved = historical_checksums()
    assert len(prior["source"]["files"]) == 87
    current = fingerprint(PROJECT, prior["source"]["files"])
    changes = {name for name, digest in current["files"].items() if prior["source"]["files"][name] != digest}
    assert changes == EXPECTED_CHANGES, changes
    config = read(PROJECT / CONFIG)
    with ZipFile(HISTORY / "source.zip") as previous_zip:
        check_basis_only(json.loads(previous_zip.read(CONFIG)), config)
    p0_02 = frozen_contract()["fingerprint"]
    assert p0_02 == prior["p0_02_fingerprint"]

    legacy = run_path(str(HISTORY / "run_verification.py"))
    run = legacy["run_check"]
    run.__globals__["OUT"] = OUT
    specs = []
    for row in prior["runs"]:
        if row["name"] != "score_recalculation":
            assert row["command"][1:4] == ["-B", "-X", "utf8"]
            specs.append((row["name"], row["command"][4:], row["expected_tests"]))
    specs.extend((
        ("p1_05_utility", ["-m", "unittest", "p1_tests.test_utility", "-v"], 27),
        ("score_recalculation", ["-c", SCORE_COMMAND], None),
    ))
    with ThreadPoolExecutor(max_workers=4) as pool:
        runs = list(pool.map(run, specs))
    if all(row["status"] == "passed" for row in runs):
        runs.append(run(("score_config_binding", ["-c", BIND_COMMAND], None)))
    for row in runs:
        print(row["name"], row["status"], row["discovered_tests"], row["exit_code"], flush=True)
    assert len(runs) == 21 and all(row["status"] == "passed" for row in runs)
    assert read(OUT / "frozen_contract.json")["fingerprint"] == p0_02
    assert fingerprint(PROJECT, current["files"]) == current
    assert historical_checksums() == preserved

    archive = OUT / "source.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as output:
        for name in current["files"]:
            output.write(PROJECT / name, name)
    with ZipFile(archive) as output:
        members = output.namelist()
        assert len(members) == 87
        assert {name: sha256(output.read(name)).hexdigest() for name in members} == current["files"]

    manifest = dict(
        stage="P1-05", revision="R07-R08", status="passed",
        tasks={task: "passed" for task in ("R07", "R08-01", "R08-02", "R08-03", "R08-04")},
        started_at=start.isoformat(), finished_at=datetime.now().astimezone().isoformat(),
        environment=dict(python=sys.version, platform=sysconfig.get_platform(), executable=sys.executable),
        previous_manifest_sha256=sha(HISTORY / "manifest.json"), previous_checksums_sha256=preserved,
        previous_source_archive_sha256=prior["source_archive"]["sha256"],
        parent_output_source_changes=sorted(changes), p0_02_fingerprint=p0_02, source=current,
        config_sha256=digest_json(config), config_file_sha256=current["files"][CONFIG],
        source_archive=dict(path=archive.name, sha256=sha(archive)),
        derived_artifacts_sha256={name: sha(OUT / name) for name in
                                  ("scored_execution_audits.json", "golden_samples.json")},
        archive_tool_sha256={"rebuild.py": sha(OUT / "rebuild.py")}, runs=runs,
    )
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "SOURCE_SHA256SUMS.txt").write_text(
        "".join(f"{digest}  {name}\n" for name, digest in current["files"].items()), encoding="utf-8")
    print("source", current["sha256"])
    print("archive", manifest["source_archive"]["sha256"])


if __name__ == "__main__":
    main()
