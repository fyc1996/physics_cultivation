# v55 Task3 neural architecture and objective

Scope: only model_v55.py, learning_v55.py, train_v55.py, tests/test_model_v55.py and this record. Shared workspace, no commits, no course collection or training run. Frozen v54 is read-only.

## Integration contract (2026-11-21)

- `Model(width=96)` loads the actual selected v54 context64/616 parent, freezes it, and starts candidate policy residuals at exactly zero. `inherit(width=96, seed=...)` additionally returns parent identity metadata.
- Input float32 `[N,504]`: old408, goal32, memory32, object32. `score_goals` accepts `[G,32]`. `Scorer(manifest, device='cpu')` exposes `score`, `score_goals`, `evaluate -> (scores, info)`; info includes `value`, `goal_value`, `outcomes`, outcome names, and route/object/terms factors. Policy/world implementation belongs to other tasks.
- Probability outcomes: `goal_completed`, `failure` (logits for loss, sigmoid for evaluation). Continuous outcomes: `net_assets`, `materials`, `theory`, `practice`, `control`, `goal_progress`, `debt_reduction`, `elapsed_days`. Labels are **raw units**. The learned continuous head predicts normalized units and multiplies by scales `(40,4,576000,1728000,100,1,40,1)` before returning raw-unit predictions; the unchanged regression divides prediction and target by those scales.
- Reusable entry point: `train(dataset_path, output_dir, seed=..., width=96, updates=..., device='auto')`. Auto chooses DirectML first, then CUDA, and fails if neither is available. CPU requires explicit `device='cpu'`. Calling/importing modules never starts training.

## Dataset v1 (producer: main integration task)

`dataset.npz` plus `dataset.json` (same stem), no pickle. JSON has `schema: mind-dataset/0.5.5`, `feature_sha256` from policy_v55, `sources: model_v55.bindings()`, `npz_sha256`, `probability_names`, `continuous_names`, `continuous_scales`, `provenance` (nonempty description and actual trajectory file hashes). Bind the final source tree, never reports or output files. This trainer does not collect trajectories or invent counterfactual labels.

Required NPZ arrays:

| Key | Shape / semantics |
| --- | --- |
| `x` | `[N,504]` finite float features, all actual offered candidates |
| `offsets` | `[B+1]` int64, starts 0, ends N, strictly increasing |
| `selected` | `[B]` int64, local chosen candidate indices |
| `returns`, `return_mask`, `behavior_logp` | `[B]`: actual utility returns, observed flags, log probability under recorded behavior (<=0) |
| `probability`, `probability_mask` | `[N,2]`: actual binary labels and independently observed flags |
| `continuous`, `continuous_mask` | `[N,8]`: raw-unit actual labels and independently observed flags |
| `goal_x` | `[M,32]` features of goals offered **before** the action |
| `goal_offsets`, `goal_selected` | `[B+1]`, `[B]`: goal grouping and chosen goal local index |
| `goal_returns`, `goal_return_mask`, `goal_behavior_logp` | `[B]`: actual goal return, observation flag, recorded behavior log probability |

Unselected candidate outcome masks MUST be false. Censored cells may contain NaN only with false masks; observed returns and labels must be finite. Return masks are supplied by the trajectory producer: a cutoff is not terminal, and a partial return must not be passed as an observed full return. No automatic all-zero negatives for unfinished outcomes. Actual observed negatives are allowed only after their outcome horizon or terminal state. Both natural and controlled preparation must be documented in provenance. Optional/unavailable supervision is represented by false masks, never fabricated labels. The behavior log probabilities support bounded importance weighting during repeated offline updates; these updates are not described as fresh on-policy learning.

## Objective rulings

- Money reward uses cash minus the actor's real debtor remaining. Unperformed service fees are excluded until completed_at is present. A creditor's outstanding loan is not a cash gain.
- Signed debt-potential differences penalize new debt and reward real reduction, so a borrow/repay cycle cannot earn a fulfillment bonus. Goals are fixed before transition and measured from personal observations, not status strings, acceptance or event counts. Goal creation itself earns nothing.
- Probability outcomes use masked class-balanced BCE; continuous outcomes use separately masked scaled regression. Masking removes censored NaN values before arithmetic and gradients.
- Parent validation checks recorded frozen files rather than re-running v54's expanding source glob. v55 identity explicitly includes policy/mind/goals/choices/world/runtime, model/objective/trainer/optimizer, and selected transitive local dependencies. Missing required files prevent final identity/training.

## Delivered APIs

`model_v55.py` exports `Model`, `Scorer`, `inherit`, `selected_parent`, `bindings`, `feature_sha`, `PROBABILITY_NAMES`, `CONTINUOUS_NAMES`, `CONTINUOUS_SCALES`, `OUTCOMES`. Tensor-level `Model.parts(x)` returns `(scores, info)` with raw `probability_logits`, raw-unit `continuous`, state/goal values and the three additive factors. `continuous_head` itself learns normalized values; `continuous_scales` is a nontrainable, nonpersistent registered buffer that follows model device/dtype transfers. Scorer returns a `[N,10]` `outcomes` matrix in `OUTCOMES` order; only the first two columns are sigmoid probabilities. Goal rankings are neural and can vary at startup, while candidate scores exactly preserve the selected parent until residual weights change.

`learning_v55.py` exports `net_assets`, `utility`, `goal_progress`, `balanced_bce`, `scaled_regression`, `outcome_loss`. `utility(before_view, after_view, before_goals, after_goals, state=None, real_costs=0, elapsed_seconds=None)` uses keyword-only optional arguments. Pass the observed views, not enclosing contexts. `state` optionally supplies personal traits/values in their existing 0..100 units. Missing still-owed debt records are rejected rather than credited as repayment. After-goal progress/status claims are not trusted. Money and debt goals do not receive a second progress bonus on top of their signed potentials, including a repayment goal created after borrowing. Cooperation requires own delivered output lot quantities still present in personal inventory; organizations use observed membership, skills use actual acquired skills, and public maps do not count as discovered knowledge. Legacy relationship acceptance/event counts earn no goal bonus. Unimplemented predicates earn none. Extra `real_costs` must be actual observed effort/harm, excluding cash already counted in net assets.

`train_v55.py` exports `train`, `load_dataset`, `validate_arrays`, `batch_loss`, `residency`, `select_device`, `write_checkpoint`. No import-time work or automatic collection. `train(...)` returns manifest metadata with an absolute `manifest` path; files are `model.pt` and `model.manifest.json` in a new output directory. Artifacts bind both dataset files, trajectory provenance hashes, exact sources, frozen parent and weight hash. Trained artifacts remain `accepted=False` and do not replace a default. It checks finite gradients and updates, real tensor residency, CPU/device score parity, parent preservation, dataset/source stability and saved reload. No training run has been invoked in this task.

Ruling: execute only Task3 architecture/objective/trainer infrastructure and tests — direct user scope supersedes the plan's course collection/training bullet. The five owned files are edited directly without worktree, commit or changes to frozen v54.

## Verification evidence

The initial 15 tests failed because the v55 implementation did not exist. Additional regression tests were observed failing before fixes for embedded-parent mutation, censored-row entropy, organization membership and unrelated-inventory cooperation credit.

Test interpreter is `prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe` (PyTorch 2.4.1+cpu plus existing torch-directml). DirectML adapter: AMD Radeon RX 6750 GRE 12GB. The GPU test uses analytic test fixtures, not a training dataset or a call to `train`. It performs forward/backward and one optimizer verification step with two ragged groups, a censored return and both outcome families. Parameters, gradients and optimizer state are all `privateuseone:0`; nonzero residual update is asserted, and CPU fallback warnings are errors.

The fused PyTorch BCE was observed failing this no-fallback test (`aten::log_sigmoid_forward`). It was replaced with stable log-sum-exp tensor arithmetic. CPU tests verify equivalence to BCE, correct zero-logit gradient and finite saturated-logit behavior. Tests also cover per-class balance, scaled regression, all-censored differentiable zero, and exact zero gradient on every censored policy row.

Actual v55 SocialWorld/MindRuntime/policy encodings were used for an untrained, source-bound Scorer save/load/choose integration test. The selected v54 score is preserved exactly across the generated candidate matrix. Temporary fixture artifacts are removed by the tests. The parent manifest SHA256 is `b983532887854c1dfcbb693484b6e3a98b306a03b4ac292007852021274e25ee`; selected weights SHA256 is `8370cdd4454b5f5c1db8fe9f425dfb305d46205d04e64b43354b8ead40e7166f`. Every recorded v54 frozen source is revalidated by model construction.

Final verification command:

```powershell
& prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe -m unittest prototype.npc_policy.tests.test_model_v55 prototype.npc_policy.tests.test_mind_v54 prototype.npc_policy.tests.test_mind_v55
```

Final result: 50 tests passed (24 Task3 tests, 17 frozen v54 mind regressions, 9 v55 mind integration regressions). The final rerun, including finite-gradient and CPU/GPU parity assertions in the GPU unit test, completed with exit code 0 in 8.596 seconds.

## Pre-freeze review correction: continuous normalization

Review confirmed that directly learning raw theory/practice units and then dividing by 576000/1728000 in regression suppressed head-parameter gradients. The continuous head now learns normalized values and returns `continuous_head(hidden) * continuous_scales`. Dataset keys, labels, raw-unit Scorer outputs and masked regression are unchanged; parent weights and policy scores are unaffected. Source identity changes with the model code and must be bound after this correction. Only model_v55.py, tests/test_model_v55.py and this record were changed for this review.

The new analytic test was observed failing on the previous implementation, as was the strengthened Scorer save/load test. With a zero head, a target of one normalized unit for each observed head, and a second censored NaN row, all eight bias gradients must equal -0.25 and the weight-gradient rows must agree. The same assertion runs on CPU and DirectML, so theory/practice cannot silently receive tiny gradients. A head value of 0.5 must publicly produce 288000 theory seconds and 864000 practice seconds, including after a checkpoint roundtrip. DirectML checks retain fallback-as-error, finite gradients, optimizer residency and CPU/GPU parity.

Cooperation integration contract remains **actual own cooperative output holding units**, not completed-agreement counts: for each unique real output lot referenced by a personally observed cooperative agreement and owned by this actor, count `min(delivered_quantity, current_personal_inventory_quantity)`; missing lots count zero, repeated references are deduplicated, unrelated/other-owned lots contribute nothing. Goal baselines, desired targets and utility must use these same quantity units. The added test asserts exact progress 0.75 then 0.25 then 0 for a four-unit target as holdings fall from three to one to zero. Main owns alignment of goals_v55.py; this task did not modify it.

Post-review full-suite result: the command above passed all 53 tests in the current shared workspace (exit code 0, 8.765 seconds), including CPU/DirectML head-scaling gradients, raw-unit checkpoint outputs and cooperative-output quantity progress. No course collection or training entry point was run.

## Limits and next integration work

- The dataset producer, actual training run, learned behavior/retention/calibration, full-world evaluation and final acceptance remain with the main task. The training orchestration has not been exercised as a complete run, in accordance with the instruction not to train yet; its loss/backward/residency, validators and artifact loader have been tested independently.
- Offline repeated updates use capped importance weights and the supplied behavior probabilities. They are not fresh on-policy updates or unbiased counterfactual evaluation. Unknown returns remain masked; this trainer does not fabricate bootstraps at cutoff.
- Goal utility uses observation predicates rather than trusting goal completion counters. The producer should use this same `goal_progress` helper when creating the continuous goal-progress target, and record real preparation versus natural choices. Cooperation target/baseline units must represent delivered quantities, not completed-agreement counts. No relationship event-count progress is rewarded.
- On this existing torch 2.4 / DirectML build, registering the backend after prior CPU backwards in the same process triggered an internal autograd device-queue assertion. The GPU unit test runs in a fresh subprocess with DirectML registered first; use a fresh training process as the CLI does. No environment or dependencies were changed.
- No subagent/reviewer tool is exposed in this chat. Contract review and regression checks were performed locally; no independent review is claimed.

## Independent review finding 3: producer/freeze provenance (2026-11-22)

This followup owns only `model_v55.py`, `train_v55.py`, `tests/test_model_v55.py` and this appended record. Existing normalized continuous heads, raw-unit outputs and DirectML checks are preserved. No frozen v54 files, other workers' sources, environments or dependencies were changed; no commits were made.

`model_v55.SOURCE_FILES` now explicitly includes `course_v55.py`, so `bindings()` includes the actual course/label producer and its local import closure. `load_dataset` requires the actual `source-freeze.json` beside the split NPZ/JSON, hashes and parses the same file bytes, and checks `mind-source-freeze/0.5.5`, sources and feature identity against the already validated current dataset bindings. Both freeze `producer_sha256` and `provenance.producer_sha256` must equal the current course file hash. Missing/changed freezes, invalid freeze contents even after updating the recorded hash, and stale producers are rejected independently of valid NPZ and trajectory hashes. The existing end-of-training `load_dataset` recheck automatically uses these stronger checks.

Fixtures now write a proper freeze with the producer's existing metadata keys (`provenance.source_freeze_sha256` and `provenance.producer_sha256`). Per the main task's clarification, loader unit fixtures snapshot explicit source-file hashes and mock the binding/producer identities during each test, keeping concurrent worker edits from hiding the intended tamper rejection. Freeze, metadata, trajectory and NPZ reads/hashes remain real. A separate test checks real `bindings()` contains the current course hash. Producer-change tests independently reject stale freeze and provenance producer fields even when the generic source bindings and freeze-file hash have been refreshed. The new rejection tests were observed failing before the production checks were added.

## Optional v55 stage-2 initialization

`train(..., initial_manifest=None)` and CLI `--initial-manifest` are now available. `initialize_model(width=96, seed=618, initial_manifest=None)` exposes initialization independently of fitting: the default still uses actual selected v54 inheritance; the optional path loads `Scorer(initial_manifest)` with exact current source binding, requires the same hidden width, and copies the entire model state into the inherited model. New encoders and heads retain the selected initial v55 weights. The selected v54 parent remains exact and frozen. Optimizer state is initialized for the new stage rather than restored.

Followup manifests record absolute `initial_manifest` and `initial_checkpoint` paths plus `initial_manifest_sha256` and `initial_checkpoint_sha256`; those artifact hashes are rechecked before saving the followup result. Tests compare every copied state tensor, verify the real parent and its frozen parameters, confirm independent tensor storage and saved identity fields, and reject width mismatch and stale source binding. No test calls `train()`. CLI `--help` successfully exposes the new option without collecting or fitting data. Both stages must use the same final source binding; fresh actual neural courses and the eventual stage-2 fit remain with the main task.

## Followup verification and handoff

Final focused verification used the existing GPU-environment Python:

```powershell
& prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe -B -m unittest prototype.npc_policy.tests.test_model_v55
```

**33 tests passed in 12.144 seconds, exit code 0.** This includes all provenance/warm-start tests and the preserved normalized-head CPU/DirectML gradient, raw-output, finite-gradient, optimizer-residency and CPU/device-parity assertions. DirectML runs in a fresh subprocess, now also with `-B`.

An earlier expanded run included `test_model_v55`, `test_mind_v54`, `test_mind_v55`, `test_course_v55`, and shared-world `test_runtime_v55`, `test_social_v55`, `test_observer_v55`: **150 tests, 149 passed, one error**, in 50.030 seconds. `Course55Tests.test_probability_and_continuous_metrics_include_zero_baseline` failed on an `IndentationError` at `prototype/shared_world/tools/evaluate_mind_v55.py:28`; an isolated rerun reproduced it. That file is outside this task's ownership and was not edited here. This is historical integration evidence, not a claim that the main task's current tree has the same error.

Before isolating loader fixtures, concurrent source edits also interrupted intermediate focused runs: `test_actual_policy_encoding_and_source_bound_scorer_choose` reported changed sources; `test_sources_bind_behavior_but_exclude_outputs`, `test_course_change_invalidates_dataset_even_if_other_bindings_are_refreshed`, `test_dataset_provenance_requires_current_course_producer`, `test_dataset_requires_actual_unchanged_source_freeze` and `test_npz_json_provenance_and_source_hashes_are_checked` encountered a transient source-closure indentation error. `test_dataset_requires_actual_unchanged_source_freeze` and `test_rehashed_source_freeze_still_requires_schema_sources_feature_and_producer` also encountered a generic source/hash rejection before reaching their intended freeze checks. These failures were not suppressed by weakening production validation; all these named tests pass in the final 33-test run with isolated loader identities.

Ready for the main task's final combined verification after the course worker finishes. No `prepare()` or `train()` entry point, final source freeze, persistent course dataset, fit or trained checkpoint was produced here. Small in-memory branch tests and temporary analytic artifacts were used only for verification; temporary files were cleaned up. Main owns freezing final sources before actual collection and any later training.
