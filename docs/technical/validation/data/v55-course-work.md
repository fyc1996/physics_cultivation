# v55 actual course producer

Scope: `prototype/npc_policy/course_v55.py`, `prototype/npc_policy/tests/test_course_v55.py`, and this record. Shared workspace edits only; no commits or frozen v54 edits. Full collection, training, servers and acceptance runs belong to the main task. Only temporary tiny fixtures/datasets and unit checks were executed here.

## API and source identity

- `initial(seed, profile='natural', count=8, scorer=None)` returns `(MindRuntime, preparation)`. Preparation records the original fixture, every actual command/advance and receipt, focus, scheduling restriction and prepared-world hash. Private K is refreshed after preparation. It assigns no fictional inventory, skill, debt, work or outcome.
- `BootstrapBehavior(seed)` samples the explicit engineering Teacher with documented exploration mixtures. `NeuralBehavior(behavior_manifest, seed)` loads the actual source-validated v55 `Scorer` and samples its `score_goals` and `score` logits with softmax, without Teacher bias or exploration mixtures. Neural provenance includes absolute manifest path, manifest SHA256 and weight SHA256.
- Both expose `begin_decision(actor, cursor)`; sampling keys include actor, saved personal `random_cursor`, seed, stage and actual input matrix. The runtime calls this before selection. `RootBehavior` forwards it to the continuation policy. There is no unsaved mutable RNG cursor. Runtime source/model identity is consistent between initial preparation and every restored branch.
- `collect_branch(saved, behavior, root_goal=..., root_verb=..., **budgets)` supports exact semantic roots. Use `root_verb='society_work'`, `'accept'` (alias for `society_respond` with decision accept), or `'wait'`. `root_action` selects an exact offered action dictionary; raw `goal_index`/`action_index` remain available. Missing semantic choices fail instead of silently choosing another action.
- `collect_pair(saved, behavior, root_goal=..., root_verb=..., **budgets)` returns wait/actual trajectories from the same complete runtime checkpoint, personal goal and offered matrices. It verifies matching root inputs and assigns a shared pair ID. Both forced root log probabilities are 0. Only that first goal/action is intervened on; every later person/decision uses the independent continuation policy. No responder script runs after the root.
- `rollout`, `pack`, `replay`, `prepare` retain the original ragged NPZ contract. `prepare(..., behavior_manifest=None)` selects bootstrap; supplying a manifest selects fresh actual neural courses. Importing or `--help` performs no collection or training.

The producer binds current `model_v55.bindings()` and `policy_v55.FEATURE_SHA` (including `mind55/4-goal-conditioned-primitives`). It writes `source-freeze.json` before collection, binds producer/source/feature hashes and behavior provenance, and rejects source or neural-artifact changes before finalizing `manifest.json`. The trainer independently validates the freeze and producer hashes. Regenerate datasets after executable changes; do not relabel an earlier course as freshly collected neural behavior.

## Actual command profiles and comparisons

`teaching_offer` and `cooperation_offer` leave a real open proposal addressed to actor.0, with no agreement or work yet. The paired root is ordinary wait versus actual accept. Subsequent consent and readiness remain independently chosen; acceptance alone is not skill/output completion.

`teaching_accepted` and `cooperation_accepted` log a real accepted agreement and actor.1's real readiness command during controlled preparation. Actor.0 is free and has not readied work. The paired root is ordinary wait versus actual `society_work`; the latter actually starts joint work. Teaching takes 1800 seconds and cooperation 600. Cooperation uses only transferred real stock and varies the proposed allocation across seeds (one, two or three initiator units out of four); output labels use own actual delivered holdings.

The older `teaching`/`cooperation` profiles remain explicitly controlled baselines with work already started before T0. Their nonwait comparison is actual exit, not another work command. Travel/gather use cancel, organization uses leave, loan uses repay, service uses cancel_service, and legacy growth uses cancel when that explicit candidate is available. If a requested goal is already completed or the appropriate candidate is absent, metadata records `pair_unavailable` and executes one independent controlled-preparation trajectory. It never substitutes an unrelated first nonwait action or a different goal.

`natural` always executes one untouched branch per world, even when `branches=3`. Controlled profiles execute up to the requested branch count: with 1, the explicit actual action; with 2, same-goal ordinary wait and actual action; with 3, an independent baseline followed by that pair. With 4, another distinct explicit action variant is included when available. The independent baseline from a prepared fixture is still controlled preparation. No forced/prepared branch is counted as natural. The other controlled fixtures retain deferred nonfocus reviews; real messages can still wake participants. Preparation and scheduling restrictions remain in each trajectory.

Default windows: old teaching/service 1801 seconds, old cooperation 601, travel/gather/organization 301, loan 3602; new teaching stages 3601, new cooperation stages 1201. Legacy growth uses at least 86401 seconds, extended through the observed current native work due plus one second (30 days + 1 for the reserved fixtures' initial settling phase). `initial` records `window_seconds`; legacy growth also records `focus_work` and its explicit current-phase scope. `prepare` uses that recorded dynamic window, capped by requested `seconds`. Natural uses the requested simulation window. Decision/wall/boundary caps stop actual execution and do not fill a passive tail.

## Labels, effective coverage and replay

Each group labels the selected real action against its pre-action desired predicate and final fresh personal observation. A related actual work due time overrides a declared horizon, including work that starts later than the root. `censor.work_due` is the absolute authority time; `horizon_seconds` is relative to that group's observation. A short window/chat count does not turn unfinished work into an observed negative or full return. Without actual work, the declared outcome window remains explicit. Observed completion/failure may unmask its probability cell before the horizon; continuous and finite-horizon return targets remain censored until maturity/terminal state. Unselected rows always have false outcome masks.

`effective_coverage` exists per trajectory, per seed/profile/branch in metadata coverage, and aggregated separately under `natural`/`controlled` in split provenance and the final manifest. It records groups, selected objectives and actual verbs, accepted command counts, observed and positive probability cells (goal completion/failure), observed/nonzero continuous cells in model order, and observed/nonzero returns. Masked values never contribute to effective counts. Event occurrences count only newly executed events after T0, excluding preparation events even when they share the same timestamp. Coverage is evidence of observations, not a learned-capability claim.

`replay` restores the complete runtime (world/K, personal minds/cursors, scheduler/stimuli, memory, pursuits, model and execution-driver identity), reexecutes each actual event-runtime call, checks offered goal/action matrices and selected rows, personal input/state, actual goals/work, commands/receipts, endviews and final checkpoint. It independently recomputes factual labels/masks and rejects forged labels. CLI verify reattaches hash-bound NPZ matrices to each compressed trajectory before exact replay.

## CLI for the main task (not run here)

Finite reserved seed partitions: train **96000..96007**, dev **97000..97003**, blind evaluation **98000..98005**. Only nonempty unique subsets of the declared train/dev ranges are accepted; blind seeds cannot enter this producer.

Run in `D:/AI/physics_cultivation` using the existing GPU environment. These commands describe the main task's later collection; they are not records of completed runs.

```powershell
$python = 'D:/AI/physics_cultivation/prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe'
& $python -m prototype.npc_policy.course_v55 prepare --output prototype/npc_policy/courses/mind-v55-bootstrap --profiles natural teaching_offer teaching_accepted cooperation_offer cooperation_accepted --branches 3 --count 8 --decisions 96 --seconds 2592000 --wall-seconds 60
& $python -m prototype.npc_policy.course_v55 verify --dataset prototype/npc_policy/courses/mind-v55-bootstrap/train.npz
& $python -m prototype.npc_policy.course_v55 verify --dataset prototype/npc_policy/courses/mind-v55-bootstrap/dev.npz

# After the main task trains a source-matching phase-one model:
& $python -m prototype.npc_policy.course_v55 prepare --output prototype/npc_policy/courses/mind-v55-neural --behavior-manifest PATH_TO_PHASE_ONE/model.manifest.json --profiles natural teaching_offer teaching_accepted cooperation_offer cooperation_accepted --branches 3 --count 8 --decisions 96 --seconds 2592000 --wall-seconds 60
& $python -m prototype.npc_policy.course_v55 verify --dataset prototype/npc_policy/courses/mind-v55-neural/train.npz
& $python -m prototype.npc_policy.course_v55 verify --dataset prototype/npc_policy/courses/mind-v55-neural/dev.npz
```

Omitting `--profiles` includes all existing legacy/control profiles as well as the four new stages. Omitting seed flags uses the full train/dev ranges above. Output must be a new directory. Read effective coverage and censoring before deciding whether a bounded course contains useful supervision; larger candidate counts or submitted tasks do not establish completed work.

## Verification record

Tiny tests cover actual preparations, same-goal paired roots, true completed teaching/cooperative production and allocation, deadline censoring, selected-only masks, debt-aware returns, actor/cursor sampling, actual neural-logit distributions, neural and bootstrap temporary train/dev serialization, freeze-aware loader, CLI exact replay and forged-label rejection. Temporary neural checkpoints are untrained fixture artifacts; tests do not run training.

Current `SOURCE_STABLE` after the explicitly authorized legacy-growth preflight fix: producer SHA256 `dbd1235d4b690f73d11cdd1a9cfb71a75dfa7b2b69f9302f3bd0ee2a7e2eead1`. This supersedes the memory-fix producer `4a09579bfc87ceac44a695f6def11b565635e61b3c8eda5508a3ebbd157f8bce` and original `a50a7a4fdc60f027d22e1d65d0aab0c05f3d3190705a5baa2bad3ff460f336b9` bindings. Tests/report are outside the model source binding. Earlier results below are historical checks of their stated producer versions.

The frozen producer's 18-test course run completed in 13.288 seconds: 17 passed; the pre-existing `test_probability_and_continuous_metrics_include_zero_baseline` was blocked by independently owned `evaluate_mind_v55.py` being absent during its replacement (earlier it had a line-28 indentation error). A broader provisional v55 run executed 138 tests in 31.835 seconds with that same course error and `Evaluation55Tests.setUpClass` blocked by the absent evaluator. This task did not edit the evaluator or bypass these tests. Full-suite verification awaits the evaluator's availability; these failures are not reported as a green suite.

Final frozen-source core run: **139 tests passed in 31.293 seconds**, exit 0. Modules: `test_course_v55`, `test_mind_v55`, `test_model_v55`, `test_social_v55`, `test_runtime_v55`, `test_observer_v55`. The runner explicitly excluded only the absent-evaluator course metric test named above; the evaluator suite was not loaded. Thus all 17 course core tests passed, including the final `branches=3` temporary train/dev loader/CLI verification and private-K freshness check (observing increments only the projection version). No production edits followed `SOURCE_STABLE`; its SHA256 was rechecked unchanged after this run.

Effective bootstrap start coverage in tiny tests: one actual teaching root and one actual cooperative root started through `society_work`, completed their real 1800/600-second durations under independent continuation, and had observed positive root completion labels and mature returns. Teaching actually added `proc.binder`; cooperation actually produced four conserved units, with two held by the tested focus actor. These are controlled fixture checks, not natural occurrence rates or a final dataset. The main task still owns final collection/training and the evaluator-dependent full suite.

Precollection memory correction: only the stored numeric groups' `x` and `goal_x` are converted to NumPy float32 at `groups.extend`. Trajectory lists remain intact until the existing hash/pop path, and `pack` concatenates float32 arrays under the unchanged NPZ contract. Decisions, receipts, labels and sampling are unchanged. The extended tiny end-to-end test first failed on retained Python lists, then passed (5.537 seconds) while checking retained array dtypes, loaded NPZ dtypes, normal gzip/JSON writing, source-aware loader and CLI exact replay. Main owns the proposed one-train/one-dev all-profile 24-decision preflight and subsequent full collection; neither was run here.

Post-memory-correction verification: all **18 course tests passed in 13.308 seconds**, exit 0, including the now-available evaluator metric test. Producer SHA256 was rechecked unchanged at the new `4a09579b...` binding. Command: `prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe -m unittest prototype.npc_policy.tests.test_course_v55 -q`.

## Legacy-growth preflight correction and final source validation

Main's retained all-profile preflight failed at seed 96000 because actor.0 already had progress 10000 and the producer incorrectly requested `cultivate(DAY)`, rejected as `bottleneck_full`. That log (`logs/mind-v55-20261122-preflight.log`) and partial artifacts retain their old source binding. They were not deleted, rewritten or used for training by this task; main owns a new preflight2/r2 output.

At a full bottleneck, preparation now obtains native prerequisites and owned medium lots from `open_routes.opportunities(view, world)`, selects the required quantity with `allocations`, and executes actual `start_with_lots`. Below the bottleneck it retains actual cultivate. It never changes body state, inventory or progress directly. The command/receipt, original world, actual material selection and native events remain in preparation/world provenance; focus remains explicitly recorded as actor.0. The source's actual float32 retention fix is preserved.

The reserved fixtures begin in native settling, whose observed due is 30 days after start. Preparation records the actual focus work and a 30-day-plus-one-second window; nonfocus review deferral uses that same window. `prepare` caps it with the requested simulation seconds. This covers the first native phase only: at the 30-day boundary, settling actually changes to condensing, with another five-day due; success still requires the actual remaining protocol (including stabilization where applicable). No one-day/full-foundation success is claimed.

The three new regression tests first reproduced the illegal cultivate rejection. After the correction they passed in 9.077 seconds. Final validation-only rerun, with no further producer edits: **all 21 course tests passed in 21.381 seconds**, exit 0. Source SHA256 `dbd1235d4b690f73d11cdd1a9cfb71a75dfa7b2b69f9302f3bd0ee2a7e2eead1` was checked before and after the run.

- All 13 profiles initialize at seeds 96000, 97000, 96007 and 97003 (52 cases, population 8). Every preparation command/advance is reexecuted from its declared original world; receipts, timestamps, event logs, resource consumption and native `information.input_commits` agree, and both worlds validate.
- Legacy growth initializes at all 12 reserved train/dev seeds, using held material quantities and an actual work due, with native validation. No blind worlds are collected.
- A real native boundary test advances to one second before settling due, verifies settling is still active, then advances the last second and verifies actual condensing. The observed growth predicate changes from .15 to .45, yields real positive progress supervision at the finite first-phase horizon, and labels full goal completion false.

Verification command: `prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe -m unittest prototype.npc_policy.tests.test_course_v55 -q`. This run includes retained matrix dtype, bootstrap/neural temporary dataset serialization, loader, CLI replay, deterministic root and label/censor tests. Main continues all-profile preflight2 and final broader/evaluator-dependent acceptance. No production collection, training or service was started by this validation task.

## Final immutable producer handoff

Final direct filesystem SHA256 readback: `dbd1235d4b690f73d11cdd1a9cfb71a75dfa7b2b69f9302f3bd0ee2a7e2eead1`, unchanged. `SOURCE_STABLE`; no further production changes. This handoff appends only this report and stops producer work.

Main reports preflight2 completed with exit 0 across all 13 profiles, one train world and one dev world, 24 decisions and three branches; main also reports 143 combined tests green. These are main-provided results, distinct from this task's directly executed 21-test course run above. Natural trajectories at the 24-decision cap are known to have fully censored outcome/return labels; they do not establish observed natural performance. Controlled effective coverage must be assessed from actual metadata and masks, without assuming that completed collection implies adequate supervision.

Main owns the upcoming formal collection and training on this immutable producer, choosing 48 or 96 decisions based on actual matrix memory and coverage. No formal run or outcome is claimed here; this task performs no additional collection or training.
