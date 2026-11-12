# v55 independent parallel development runner

Scope: only `prototype/shared_world/tools/parallel_dev_v55.py`, its dedicated
`tests/test_parallel_dev_v55.py`, and this record. Edit the shared workspace
directly; no commits, training, services, or frozen source/evaluator edits.

Implementation plan (user supplied execution method and requirements):

- [x] Pin tiny actual Scorer/world execution, Windows spawn, resume, interrupted
  attempts, configuration/source/artifact tamper rejection, and eligibility in tests.
- [x] Implement a small standalone process-pool runner using the existing
  evaluator's `_save_run` and `matched_metrics`. Bind configuration, actual model
  files, model sources, evaluator, and runner independently. Atomically persist
  each case before notifying the parent; reconstruct progress from those reports.
- [x] Preserve incomplete attempts and use a new retry directory. Reuse only
  validated finished cases; a finished capped run remains a truncated diagnostic.
- [x] Replay all finished models at each seed's minimum reached time for common
  diagnostics. Rank only models completing every requested world, using actual
  replay at the full requested horizon, irrespective of shorter diagnostic peers.
- [x] Run only focused small tests and CLI help, review the three owned files,
  and record results and invocation. Do not run full development evaluation.

Defaults: 2..8 arbitrary actual manifests, dev seeds97000..97003, 8 NPCs,
86400 simulated seconds, 6000 decisions and120 wall seconds per case, 4 spawned
processes, one torch CPU thread per process. Smaller explicit budgets and dev seed
subsets support integration checks; blind/train seeds are rejected. No automatic
budget expansion or blind evaluation.

Ruling: use one config-bound report per finished attempt, including capped runs;
`full_horizon` alone controls selection eligibility. Interrupted attempts never
acquire a completed report. This separates execution completion from simulated
horizon completion without discarding truncated evidence.

Ruling: use independent full-horizon replay for eligible-model ranking; common
elapsed diagnostics across all models must not shorten the selection horizon.

## CLI and recovery

Run from `D:/AI/physics_cultivation` with the existing Python environment.
`$models` is an ordered array of **2..8 real corrective candidate manifest paths**;
there is no width/seed grid restriction. This example is an invocation template,
not an executed evaluation:

```powershell
$py = 'D:/AI/physics_cultivation/prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe'
# Set $models to the actual corrective manifests before invoking this command.
& $py -B -m prototype.shared_world.tools.parallel_dev_v55 --models $models --output 'D:/AI/physics_cultivation/runs/v55-corrective-parallel-dev' --seeds 97000 97001 97002 97003 --population 8 --seconds 86400 --decisions 6000 --wall-seconds 120 --jobs 4
```

Repeat the exact command/output directory after an external interruption to
resume. No separate resume flag is needed. `develop(models, output, *, seeds,
population, decisions, seconds, wall_seconds, jobs)` is also available as a
function API with those defaults. `--help` does not execute worlds.

`run-config.json` binds the ordered manifest paths/hashes, checkpoint bytes,
model source audit, evaluator hash, runner hash, seeds, and all budgets. Both
independent tools remain excluded from trained-model source binding. A different
configuration, moved/changed manifest, modified checkpoint/source/evaluator/runner,
or damaged completed report/artifact is refused; use a new output for a different
configuration. No configuration migration or automatic budget expansion occurs.

Each model/world uses `cases/<model-index>-<world-seed>/retry-0000/`, then a
new numbered retry directory for an incomplete attempt. Workers atomically write
`case-report.json` after the existing `_save_run` has closed the compressed trace
and saved the actual initial/final checkpoints. Reports bind every artifact and
their own payload. Resume verifies these hashes, checkpoint model/digests,
endpoint elapsed time, full-horizon flag, trace row count and model/source binding.
Missing/incomplete reports cannot be promoted from partial trace files. Failed
attempts retain their original error/PID and partial files; nothing is recursively
deleted. The parent rebuilds from case reports even when interrupted before its
own progress write. Each received case immediately updates atomic `progress.json`.

Final `report.json` and `progress.json` contain raw cases, every finished model's
world measurements, common elapsed time per seed, actual `same_horizon` replays,
and separate `full_horizon_metrics` for eligible models. Eligibility requires all
requested worlds at the full requested time. Ranking uses full-horizon utility,
then goal progress, then width/training seed/model digest for deterministic ties.
Shorter candidates retain diagnostic metrics and never participate in ranking.
`selection.selected` is explicitly `null` if no model qualifies.

`complete` / case `status: complete` mean execution and artifacts finished, even
for a capped case; they do not imply `full_horizon` or acceptance. Failed cases
leave final `complete: false`; CLI exits1, while a finished set of capped cases
exits0 and still selects `null`. No blind evaluation, default replacement, or
acceptance claim is triggered. The wall-budget scope and atomic-decision/final
validation overshoot follow the existing evaluator and remain in raw diagnostics;
model/fixture setup, artifact saves, and final replay are outside that loop cap.

## Verification evidence

The initial dedicated test failed because the runner module did not exist.
The first actual atomic-write check then reproduced sandbox WinError650 in the
virtual system Temp; the same operation succeeded in the project workspace.
Test-only temporary directories now use the workspace and are cleaned up by the
test fixture. Production atomic replacement remains unchanged. A subsequent
test observed the loss of an incomplete worker's original error on retry; the
runner now preserves that error and its partial trace in the old attempt.

Final focused verification:

```powershell
& 'D:/AI/physics_cultivation/prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe' -B -m unittest prototype.shared_world.tests.test_parallel_dev_v55 prototype.shared_world.tests.test_evaluate_v55 prototype.shared_world.tests.test_runtime_v55 -q
```

Result: **39 tests passed in89.415 seconds, exit0**, including **12 new runner
tests**,18 existing evaluator tests and9 runtime tests. The runner tests construct
untrained, source-bound width16/24 checkpoints without optimizer/training calls;
execute tiny actual two-NPC, one-second worlds under Windows spawn; and verify
real saves/replays, resume without parent progress, isolated retries, config,
model/weight/source/evaluator/runner/report/trace/save tampering, missing-world
ineligibility, explicit no-winner for actual capped runs, full-horizon ranking,
and invalid input rejection before output creation. Public module `--help` also
returned exit0 with the documented flags.

Self-review checked the ownership boundary, source exclusion, atomic report
ordering, incomplete-versus-capped semantics, artifact validation, and separation
of common-time diagnostics from full-time ranking. No independent reviewer tool
was exposed, so no independent review is claimed. Runner implementation is about
210 lines. No root-wide test suite, full trained-candidate evaluation, training,
service startup, frozen-core/evaluator edit, or commit was performed.
