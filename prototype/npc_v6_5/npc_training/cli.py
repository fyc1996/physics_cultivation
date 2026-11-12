"""Unified P1+ CLI entry point without modifying the P0-04 frozen __main__.py."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .contract import verification as schema_verification
from .domain import verification as world_verification
from .p1_smoke import run_g0_gate, run_smoke as run_world_smoke
from .replays import materialize_replay
from .scenarios import load_scenarios, verification as scenario_verification
from .versioning import frozen_contract


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate_schema", help="verify the mind schema and frozen feature manifest")
    commands.add_parser("validate_world", help="verify the P0-03 world and transaction contracts")
    commands.add_parser("validate_scenarios", help="verify the P0-04 inventory and split protocol")
    replay = commands.add_parser("materialize_replay", help="export one P1 replay input as JSON")
    replay.add_argument("case")
    replay.add_argument("--variant")
    replay.add_argument("--branch")
    tw = commands.add_parser("test_world", help="run P1-07 fixed and headless world checks")
    tw.add_argument("--suite", choices=("fixed", "headless", "all", "g0"), default="all")
    tw.add_argument("--seed", type=int, default=17)
    sim = commands.add_parser("simulate", help="run the 20-actor headless world simulation")
    sim.add_argument("--seed", type=int, default=17)
    g0 = commands.add_parser("verify_g0", help="run the complete G0 gate verification suite")
    g0.add_argument("--seed", type=int, default=17)
    g0.add_argument("--output", type=Path, help="optional JSON output file for G0 gate evidence")
    p2s = commands.add_parser("audit_p2_scenarios", help="audit the P2-01 40-scenario library and coverage manifest")
    p2s.add_argument("--variants", type=int, default=5, help="variants per base scenario to sample and audit")
    p2s.add_argument("--output", type=Path, help="optional JSON output file for the coverage manifest")
    args = parser.parse_args()

    if args.command == "validate_schema":
        print(json.dumps({**schema_verification(), "freeze_sha256": frozen_contract()["fingerprint"]["sha256"]}, indent=2))
    elif args.command == "validate_world":
        print(json.dumps(world_verification(), indent=2))
    elif args.command == "validate_scenarios":
        print(json.dumps(scenario_verification(), indent=2))
    elif args.command == "materialize_replay":
        scenario_verification()
        catalog, _ = load_scenarios()
        print(json.dumps(materialize_replay(catalog, args.case, args.variant, branch=args.branch), indent=2))
    elif args.command == "test_world":
        with TemporaryDirectory(dir=Path.cwd(), prefix="p1-world-") as tmp:
            print(json.dumps(run_world_smoke(args.suite, args.seed, Path(tmp)), ensure_ascii=False, indent=2))
    elif args.command == "simulate":
        with TemporaryDirectory(dir=Path.cwd(), prefix="p1-sim-") as tmp:
            print(json.dumps(run_world_smoke("headless", args.seed, Path(tmp)), ensure_ascii=False, indent=2))
    elif args.command == "verify_g0":
        with TemporaryDirectory(dir=Path.cwd(), prefix="p1-g0-") as tmp:
            result = run_g0_gate(args.seed, Path(tmp))
        payload = json.dumps(result, ensure_ascii=False, indent=2)
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(payload + "\n", encoding="utf-8")
        print(payload)
    elif args.command == "audit_p2_scenarios":
        from .p2_scenarios import ScenarioLibrary
        lib = ScenarioLibrary()
        result = dict(
            templates=lib.template_manifest(),
            coverage=lib.build_coverage_manifest(variants_per_scenario=args.variants),
        )
        payload = json.dumps(result, ensure_ascii=False, indent=2)
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(payload + "\n", encoding="utf-8")
        print(payload)


if __name__ == "__main__":
    main()
