"""Run and archive P0-03 verification on the pinned Windows interpreter."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import re
from subprocess import PIPE, STDOUT, run
import sys
import sysconfig
from time import perf_counter
from uuid import uuid4

from .versioning import PROJECT, experiment_version, fingerprint, matching


CHECKS = {
    "unittest": ["-m", "unittest", "discover", "-s", "tests", "-v"],
    "validate_schema": ["-m", "npc_training", "validate_schema"],
    "validate_world": ["-m", "npc_training", "validate_world"],
    "validate_scenarios": ["-m", "npc_training", "validate_scenarios"],
}


def verify(output):
    target = (PROJECT / ".python-version").read_text(encoding="utf-8").strip()
    if (os.name != "nt" or sys.implementation.name != "cpython"
            or ".".join(map(str, sys.version_info[:3])) != target or sysconfig.get_platform() != "win-amd64"):
        raise ValueError(f"P0-03 verification requires Windows x64 CPython {target}")
    try:
        schema_version = version("jsonschema")
    except PackageNotFoundError as error:
        raise ValueError("P0-03 verification requires the development jsonschema package") from error

    configuration = {"stage": "P0-03", "checks": CHECKS}
    manifest = {
        "schema_version": "npc-p0-03-verification/1", "run_id": uuid4().hex, "command": "verify_p0_03",
        "configuration": configuration, "started_at": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "implementation": sys.implementation.name, "python": sys.version.split()[0],
            "version_details": sys.version, "executable": sys.executable,
            "platform": sysconfig.get_platform(), "jsonschema": schema_version,
        },
        "version": experiment_version(configuration),
        "test_files": fingerprint(PROJECT, matching(PROJECT, "tests/**/*.py")), "results": {},
    }
    output.mkdir(parents=True, exist_ok=False)
    for name, args in CHECKS.items():
        command = [sys.executable, "-B", "-X", "utf8", *args]
        start = perf_counter()
        result = run(command, cwd=PROJECT, stdout=PIPE, stderr=STDOUT, check=False)
        log = result.stdout
        filename = f"{name}.txt"
        (output / filename).write_bytes(log)
        entry = {
            "command": command, "exit_code": result.returncode, "elapsed_s": round(perf_counter() - start, 3),
            "log": filename, "log_sha256": sha256(log).hexdigest(), "passed": result.returncode == 0,
        }
        if name == "unittest":
            total = re.search(rb"(?m)^Ran (\d+) tests? in ", log)
            skipped = re.search(rb"(?m)^(?:FAILED|OK) \([^\r\n]*\bskipped=(\d+)", log)
            entry.update(tests_run=int(total[1]) if total else 0, skipped=int(skipped[1]) if skipped else 0)
            entry["passed"] = entry["passed"] and entry["tests_run"] > 0 and not entry["skipped"]
        manifest["results"][name] = entry

    manifest["finished_at"] = datetime.now(timezone.utc).isoformat()
    manifest["status"] = "passed" if all(row["passed"] for row in manifest["results"].values()) else "failed"
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="new directory for checks and manifest")
    args = parser.parse_args()
    result = verify(args.output)
    print(f"{result['status']}: {args.output / 'manifest.json'}")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
