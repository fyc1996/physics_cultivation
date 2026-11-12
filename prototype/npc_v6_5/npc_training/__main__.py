"""Bootstrap and contract checks for the independent NPC interaction project."""

import argparse
import json
from pathlib import Path
from random import Random
import sys
import sysconfig
from uuid import uuid4

from .contract import verification
from .domain import verification as world_verification
from .scenarios import audit_groups, load_scenarios, verification as scenario_verification
from .replays import materialize_replay
from .versioning import experiment_version, frozen_contract


PROJECT = Path(__file__).resolve().parents[1]
CONFIG = PROJECT / "configs" / "p0.json"


def run_smoke(seed, output):
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    config["seed"] = config["seed"] if seed is None else seed
    rng = Random(config["seed"])
    manifest = {
        "run_id": uuid4().hex,
        "command": "smoke",
        "configuration": config,
        "python": sys.version.split()[0],
        "platform": sysconfig.get_platform(),
        "version": experiment_version(config),
        "probe": [rng.getrandbits(32) for _ in range(4)],
    }
    data = json.dumps(manifest, indent=2) + "\n"
    if output is not None:
        run_path = output / manifest["run_id"]
        run_path.mkdir(parents=True)
        (run_path / "manifest.json").write_text(data, encoding="utf-8")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    smoke = commands.add_parser("smoke", help="verify the entry point and fixed seed")
    smoke.add_argument("--seed", type=int, help="override the seed in configs/p0.json")
    smoke.add_argument("--output", type=Path, help="directory for the run manifest")
    commands.add_parser("validate_schema", help="verify the mind schema and frozen feature manifest")
    commands.add_parser("validate_world", help="verify the P0-03 world and transaction contracts")
    commands.add_parser("validate_scenarios", help="verify the P0-04 inventory and split protocol")
    audit = commands.add_parser("audit_scenario_groups", help="audit one combined JSONL file of scenario provenance")
    audit.add_argument("--input", required=True, type=Path)
    replay = commands.add_parser("materialize_replay", help="export one P1 replay input as JSON")
    replay.add_argument("case")
    replay.add_argument("--variant")
    replay.add_argument("--branch")
    args = parser.parse_args()
    if args.command == "validate_schema":
        print(json.dumps({**verification(), "freeze_sha256": frozen_contract()["fingerprint"]["sha256"]}, indent=2))
    elif args.command == "validate_world":
        print(json.dumps(world_verification(), indent=2))
    elif args.command == "validate_scenarios":
        print(json.dumps(scenario_verification(), indent=2))
    elif args.command == "audit_scenario_groups":
        scenario_verification()
        catalog, _ = load_scenarios()
        with args.input.open(encoding="utf-8") as stream:
            print(json.dumps(audit_groups(catalog, (json.loads(line) for line in stream if line.strip())), indent=2))
    elif args.command == "materialize_replay":
        scenario_verification()
        catalog, _ = load_scenarios()
        print(json.dumps(materialize_replay(catalog, args.case, args.variant, branch=args.branch), indent=2))
    else:
        print(run_smoke(args.seed, args.output), end="")


if __name__ == "__main__":
    main()
