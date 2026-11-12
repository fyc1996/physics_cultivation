"""Run the 16-root v6.4 acceptance collection with resumable case outputs."""
import argparse
from hashlib import sha256
import json
import subprocess
import sys
from pathlib import Path


FAMILIES = ('known-teacher', 'evidence-loan', 'commission', 'open')
ROOTS = {family: tuple(range(198640 + 4*i, 198644 + 4*i))
         for i, family in enumerate(FAMILIES)}


def case_status(path, name, commissioned):
    report = json.loads((path / 'report.json').read_text(encoding='utf-8'))[name]
    arms = ('v64-initial', 'v64-trained') if commissioned else ('v63', 'v64-initial', 'v64-trained')
    if set(report) != set(arms):
        raise ValueError(f'case report lacks a required comparison arm: {path}')
    return {label: dict(full_horizon=bool(report[label]['full_horizon']),
                        continuation_equal=bool(report[label]['continuation'].get('equal')))
            for label in arms}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--weights', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--family', choices=FAMILIES, action='append')
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    weights = args.weights.resolve()
    config = dict(weights=str(weights), checkpoint_manifest_sha256=sha256(weights.read_bytes()).hexdigest(),
                  count=8, seconds=21600,
                  roots={key: list(seeds) for key, seeds in ROOTS.items()})
    manifest = args.output / 'suite.json'
    if manifest.exists():
        if json.loads(manifest.read_text(encoding='utf-8')) != config:
            raise ValueError('existing suite was created with a different checkpoint or world set')
    else:
        manifest.write_text(json.dumps(config, indent=2), encoding='utf-8')
    cases = {}
    for family in args.family or FAMILIES:
        for seed in ROOTS[family]:
            result = args.output / f'{family}-{seed}'
            commissioned = family == 'commission'
            if not (result / 'report.json').is_file():
                if result.exists() and not args.resume:
                    raise ValueError(f'incomplete case at {result}; preserve it before retrying')
                case = ['--commission', 'known-stock'] if commissioned else ['--case', family]
                command = [sys.executable, '-B', '-m', 'prototype.shared_world.tools.evaluate_interactions_v64',
                           '--weights', str(weights), '--output', str(result), '--seed', str(seed),
                           '--count', '8', '--seconds', '21600', *case]
                if args.resume:
                    command.append('--resume')
                completed = subprocess.run(command, check=False)
                if completed.returncode and not (result / 'report.json').is_file():
                    completed.check_returncode()
            cases[result.name] = case_status(result, 'known-stock' if commissioned else family, commissioned)
    return int(not all(all(outcome.values()) for case in cases.values() for outcome in case.values()))


if __name__ == '__main__':
    raise SystemExit(main())
