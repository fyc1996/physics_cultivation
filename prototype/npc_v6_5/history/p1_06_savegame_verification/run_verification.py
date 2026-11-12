"""Run the Windows P1-06 acceptance from the NPC project root."""

import json
import re
import subprocess
import sys
import sysconfig
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from npc_training.versioning import fingerprint, frozen_contract


OUT = Path("history/p1_06_savegame_verification")
PRIOR = Path("history/p1_05_r08_verification")
CHECKS = {
    "savegame": (9, ["-m", "unittest", "p1_tests.test_savegame", "-v"]),
    "p1": (229, ["-m", "unittest", "discover", "-s", "p1_tests", "-v"]),
    "p0": (154, ["-m", "unittest", "discover", "-s", "tests", "-v"]),
    "schema": (None, ["-m", "npc_training", "validate_schema"]),
    "world": (None, ["-m", "npc_training", "validate_world"]),
    "scenario": (None, ["-m", "npc_training", "validate_scenarios"]),
    "acceptance": (None, ["-m", "npc_training.acceptance"]),
    "freeze": (None, ["-c", "import json; from npc_training.versioning import frozen_contract; "
                            "print(json.dumps(frozen_contract()['fingerprint'],indent=2))"]),
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def run(entry):
    name, (expected, argv) = entry
    command = [sys.executable, "-B", "-X", "utf8", *argv]
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    log = OUT / f"{name}.txt"
    log.write_bytes(result.stdout)
    decoded = result.stdout.decode("utf-8", errors="replace")
    match = re.search(r"^Ran (\d+) tests?", decoded, re.M)
    count = int(match[1]) if match else None
    passed = result.returncode == 0 and (expected is None or
             expected == count and bool(re.search(r"^OK\s*$", decoded, re.M)))
    return dict(name=name, command=command, exit_code=result.returncode, expected_tests=expected,
                actual_tests=count, status="passed" if passed else "failed", log=log.name, log_sha256=digest(log))


def main():
    parent = read(PRIOR / "manifest.json")
    with ThreadPoolExecutor(max_workers=4) as workers:
        results = list(workers.map(run, CHECKS.items()))
    for record in results:
        print(record["name"], record["status"], record["actual_tests"], record["exit_code"], flush=True)
    assert all(r["status"] == "passed" for r in results)
    frozen = frozen_contract()["fingerprint"]
    assert frozen == parent["p0_02_fingerprint"] == read(OUT / "freeze.txt")
    assert digest(PRIOR / "source.zip") == parent["source_archive"]["sha256"]
    for line in (PRIOR / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        h, n = line.split("  ", 1)
        assert digest(PRIOR / n) == h
    files = set(parent["source"]["files"])
    files.update(("npc_training/savegame.py", "p1_tests/test_savegame.py", "P1_06_SAVEGAME.md"))
    current = fingerprint(Path.cwd(), files)
    expected_edits = {"history/README.md", "npc_training/world_runtime.py"}
    assert {name for name, h in parent["source"]["files"].items() if current["files"][name] != h} == expected_edits
    archive = OUT / "source.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as z:
        for name in current["files"]:
            z.write(name, name)
    with ZipFile(archive) as z:
        assert len(z.namelist()) == len(current["files"])
        assert {n: sha256(z.read(n)).hexdigest() for n in z.namelist()} == current["files"]
    manifest = dict(stage="P1-06", revision="initial", status="passed",
                    environment=dict(python=sys.version, platform=sysconfig.get_platform(), executable=sys.executable),
                    previous_manifest_sha256=digest(PRIOR / "manifest.json"), p0_02_fingerprint=frozen,
                    source=current, source_archive=dict(path=archive.name, sha256=digest(archive)), runs=results)
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("source", current["sha256"], "zip", digest(archive), flush=True)


if __name__ == "__main__":
    main()
