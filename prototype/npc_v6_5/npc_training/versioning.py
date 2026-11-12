"""Content fingerprints for reproducible experiments and the P0-02 freeze."""

from hashlib import sha256
import json
from pathlib import Path
from subprocess import TimeoutExpired, run


PROJECT = Path(__file__).resolve().parents[1]
# This list is also protected by the detached, externally pinned release anchor.
ACCEPTANCE_VERSIONING_FILE = "npc_training/versioning.py"
P0_02_FILES = (
    "contracts/mind_schema.json", "contracts/feature_manifest.json",
    "npc_training/contract.py", "npc_training/projection.py", "npc_training/schema_rules.py",
    "tests/test_contract.py", "tests/test_schema_conditions.py", "CONTRACTS.md", "FEATURE_SEMANTICS.md",
)
P0_03_FILES = (
    "contracts/world_schema.json", "contracts/world_contract.json", "contracts/p0_02_freeze.json",
    "npc_training/domain.py", "npc_training/world_semantics.py", "npc_training/verify_p0_03.py",
    "tests/test_domain.py", "tests/test_world_semantics.py", "WORLD_CONTRACT.md",
)


def digest_json(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                             allow_nan=False).encode("utf-8")).hexdigest()


def fingerprint(root, files):
    hashes = {name: sha256((root / name).read_bytes()).hexdigest() for name in sorted(set(files))}
    return {"sha256": digest_json(hashes), "files": hashes}


def matching(root, pattern):
    return [file.relative_to(root).as_posix() for file in root.glob(pattern) if file.is_file()]


def git_revision(root):
    try:
        result = run(["git", "-C", str(root), "rev-parse", "--verify", "HEAD"],
                     capture_output=True, text=True, timeout=5, check=False)
        return result.stdout.strip() if result.returncode == 0 else None
    except (OSError, TimeoutExpired):
        return None


def experiment_version(configuration, root=PROJECT):
    groups = {
        "source": fingerprint(root, matching(root, "npc_training/**/*.py")),
        "contracts": fingerprint(root, matching(root, "contracts/*.json")),
        "config_files": fingerprint(root, matching(root, "configs/*.json")),
        "dependency_locks": fingerprint(root, matching(root, "requirements-*.lock") + [".python-version"]),
        "effective_configuration_sha256": digest_json(configuration),
    }
    return {**groups, "git_revision": git_revision(root), "content_sha256": digest_json(groups)}


def frozen_contract(root=PROJECT):
    data = json.loads((root / "contracts/p0_02_freeze.json").read_text(encoding="utf-8"))
    if data["fingerprint"] != fingerprint(root, P0_02_FILES):
        raise ValueError("P0-02 frozen sources or contracts have changed")
    return data


def frozen_world_contract(root=PROJECT):
    data = json.loads((root / "contracts/p0_03_freeze.json").read_text(encoding="utf-8"))
    if data["fingerprint"] != fingerprint(root, P0_03_FILES):
        raise ValueError("P0-03 frozen sources or contracts have changed")
    return data
