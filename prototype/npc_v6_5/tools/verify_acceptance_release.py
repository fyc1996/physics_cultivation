"""Verify an externally pinned file manifest before importing project code."""

import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir


REQUIRED = {
    "npc_training/versioning.py", "npc_training/acceptance.py", "npc_training/acceptance_results.py",
    "npc_training/acceptance_evidence.py", "npc_training/acceptance_provenance.py",
    "contracts/acceptance_source_registrations.json", "contracts/frozen_test_source.schema.json",
    "contracts/coverage_registry.json", "tests/test_g3_acceptance.py",
    "npc_training/acceptance_runtime.py", "tools/verify_acceptance_release.ps1",
    "tests/test_acceptance_runtime.py", "tests/test_versioning.py", "tests/test_acceptance.py", "contracts/p0_05_freeze.json",
}


def verify(root, anchor, trusted_sha256):
    raw = anchor.read_bytes()
    if sha256(raw).hexdigest() != trusted_sha256:
        raise ValueError("external acceptance anchor hash mismatch")
    data = json.loads(raw)
    if data.get("schema_version") != "npc-acceptance-trust-anchor/1" or not REQUIRED <= data["files"].keys():
        raise ValueError("external anchor does not cover the acceptance core")
    verified = {}
    for name, expected in data["files"].items():
        relative = PurePosixPath(name)
        if (relative.is_absolute() or ".." in relative.parts or chr(92) in name or ":" in name
                or str(relative) != name or name == "."):
            raise ValueError("invalid anchored path")
        source = (root / name).resolve()
        if not source.is_relative_to(root):
            raise ValueError("anchored path escapes the project")
        raw = source.read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError(f"external trust mismatch: {name}")
        verified[name] = raw
    return verified


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--anchor", required=True, type=Path)
    parser.add_argument("--trusted-sha256", required=True)
    args = parser.parse_args()
    try:
        files = verify(args.root.resolve(), args.anchor, args.trusted_sha256)
        with TemporaryDirectory(prefix="npc-trusted-acceptance-") as folder:
            stage = Path(folder).resolve()
            if not stage.is_relative_to(Path(gettempdir()).resolve()):
                raise ValueError("invalid isolated verification directory")
            for name, raw in files.items():
                destination = stage / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(raw)
            commands = [["unittest", "discover", "-s", "tests"], *(
                ["npc_training", name] for name in ("validate_schema", "validate_world", "validate_scenarios")
            ), ["npc_training.acceptance"]]
            for command in commands:
                subprocess.run([sys.executable, "-E", "-B", "-X", "utf8", "-m", *command],
                               cwd=stage, check=True)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
