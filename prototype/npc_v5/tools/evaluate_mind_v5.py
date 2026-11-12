"""Frozen-model natural worlds, personal-state controls and end-to-end timing."""

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import time

import numpy as np
import torch

from prototype.npc_policy.model_v5 import Scorer, sha
from prototype.npc_policy.mind_v5 import Mind
from prototype.npc_policy.policy_v5 import choose
from prototype.npc_policy.dataset_v5 import dump
from ..mind_runtime import MindRuntime
from ..open_sandbox import sandbox
from ..open_social import OpenWorld


SEEDS = (74000, 74001, 74002, 74003)


def write_rows(path, rows):
    with gzip.open(path, 'wt', encoding='utf-8') as stream:
        for row in rows:
            stream.write(json.dumps(row, separators=(',', ':')) + '\n')


def run(manifest, output):
    torch.set_num_threads(1)
    scorer = Scorer(manifest)
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    reports = []
    for seed, profile in zip(SEEDS, ('scarce', 'mixed', 'ready', 'mature')):
        runtime = MindRuntime(sandbox(seed, profile), scorer)
        start = runtime.world.state['now']
        initial = runtime.checkpoint()
        rows = runtime.run(128, 130 * 86400)
        folder = root / str(seed)
        folder.mkdir()
        dump(folder / 'initial.json', initial)
        dump(folder / 'final.json', runtime.checkpoint())
        write_rows(folder / 'trace.jsonl.gz', rows)
        elapsed = runtime.world.state['now'] - start
        timings = [row['model_ms'] for row in rows if 'model_ms' in row]
        events = Counter(event['kind'] for event in runtime.world.state['events'])
        report = dict(seed=seed, profile=profile, decisions=len(rows), elapsed=elapsed,
                      stop='time_window' if elapsed == 130 * 86400 else 'decision_cap',
                      choices=dict(Counter(row['action']['verb'] for row in rows if 'action' in row)),
                      events=dict(events), rejected=dict(Counter(row['receipt']['reason'] for row in rows
                                                                if row.get('receipt') and not row['receipt']['accepted'])),
                      p50_ms=float(np.percentile(timings, 50)), p95_ms=float(np.percentile(timings, 95)),
                      p99_ms=float(np.percentile(timings, 99)),
                      theory_seconds=sum(runtime.world.state['continuation']['theory'].values()),
                      attempts=dict(Counter(attempt['outcome'] or attempt['phase']
                                            for attempt in runtime.world.state['attempts'].values())))
        reports.append(report)
        dump(folder / 'summary.json', report)
        print(json.dumps(report), flush=True)
    probe = MindRuntime(sandbox(75001, 'scarce'), scorer)
    context = probe.context('actor.0')
    mind = probe.minds['actor.0']
    mind.observe(context)
    controls = []
    for group, dimensions in (('traits', ('caution', 'sociability', 'patience')),
                              ('values', ('wealth', 'cultivation', 'reciprocity'))):
        for dimension in dimensions:
            choices = []
            for value in (0, 100):
                person = Mind.load(mind.dump())
                person.state[group][dimension] = value
                selected, trace = choose(context, person, scorer)
                choices.append(dict(value=value, goal=selected['goal'], route=selected['route'], action=selected['action']))
            controls.append(dict(group=group, dimension=dimension, choices=choices,
                                 choice_changed=choices[0]['action'] != choices[1]['action']))
    checkpoint = probe.checkpoint()
    restored = MindRuntime.restore(checkpoint, scorer)
    left, right = probe.run(16, 86400), restored.run(16, 86400)
    for row in left + right:
        row.pop('model_ms', None)
    if left != right or probe.checkpoint() != restored.checkpoint():
        raise ValueError('actual neural continuation diverged')
    count = 500
    world = OpenWorld.fixture(count=count, seed=75002, rooms=8, practice_source=True,
                              notice_delay=300, redistribute=True)
    population = MindRuntime(world, scorer)
    started = time.perf_counter()
    rows = population.run(count, 86400)
    seconds = time.perf_counter() - started
    write_rows(root / 'population500.jsonl.gz', rows)
    benchmark = dict(count=count, actual_distinct_actors=len({row['actor'] for row in rows}),
                     neural_decisions=len(rows), wall_seconds=seconds, target_seconds=1,
                     budget_pass=seconds <= 1, bounded_cold_start_only=True,
                     p95_decision_ms=float(np.percentile([row['model_ms'] for row in rows], 95)))
    report = dict(schema='mind-behavior/0.5', manifest=str(manifest), model_manifest_sha256=sha(manifest),
                  natural=reports, personality_controls=controls, exact_resume=True,
                  population500=benchmark, behavior_worlds_not_used_for_model_selection=True,
                  full_product_acceptance=False)
    dump(root / 'report.json', report)
    print(json.dumps(benchmark), flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    run(args.model, args.output)
