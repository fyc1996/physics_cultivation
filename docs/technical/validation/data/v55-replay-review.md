# v55 neural replay — independent read-only final review

2026-11-22. **No concrete P1/P2 findings in the inspected immutable `masked-neural-replay/2` source/tests and actual replay-r2 checkpoint.** This reviews masked fitting, source identity and saved-artifact correctness; it does not establish improved behavior or final acceptance.

Only this file was written. No source, draft report or inventory edits; no training call, optimizer step, service or full simulation was run by this review.

## Version and failed-run boundary

Reviewed `prototype/npc_policy/train_replay_v55.py` and `prototype/npc_policy/tests/test_replay_v55.py`, relevant frozen loader/model/objective code, both actual datasets, and `prototype/npc_policy/checkpoints/mind-v55-20261122-replay-r2/width64-seed619/`.

The preceding replay-r1 run reached100 GPU updates but failed its raw continuous-output parity guard before saving. `logs/mind-v55-replay-gpu-r1.log` records2/512 mismatches, max raw absolute error0.28320312 and max relative error0.00035002. No R1 checkpoint is counted as saved or accepted. The transient missing-`check_parity` test failure was observed while Main was installing the new guard, before the stated source freeze; it is not a finding against the final version.

Recipe2 normalizes **only continuous-head parity comparisons** by the eight declared `CONTINUOUS_SCALES`, with `atol=1e-6, rtol=3e-4`. Action/goal scores, state/goal values and probability logits retain `atol=rtol=3e-4`. Training targets, raw output units and `0.25*fresh_loss + 0.75*replay_loss` are unchanged. Synthetic tests accept the small seconds-unit discrepancy and reject0.01 goal-progress or action-score drift. Raw and normalized diagnostics are both retained.

## Masks, mixed data and actual exposure

Direct NPZ mask readback matches the saved manifest:

| Train dataset | Recorded groups | Supervised groups | Mature action/goal returns | Observed failures | Observed completions |
|---|---:|---:|---:|---:|---:|
| `mind-v55-20261122-neural-r1/train.npz` | 2026 | 4 | 2/2 | 2 | 2 |
| `mind-v55-20261122-r1/train.npz` | 8243 | 290 | 261/261 | 23 | 65 |

- The fresh supervised IDs are240,997,1253,1729.240/1253 are root `wait` decisions in controlled travel fixtures with mature returns.997/1729 are later rejected `social_respond` decisions, with observed failure masks and censored returns/continuous outcomes. All four belong to controlled-preparation/intervention trajectories. The96 natural fresh groups have no observed outcome/return supervision. These are not four natural successes or2026 mature neural experiences.
- The pool takes the union of action-return, goal-return, selected probability and selected continuous masks. Completely censored groups are excluded, not made negative. Goal-only and continuous-only supervision remain eligible. Targets and behavior probabilities are not rewritten.
- Two separate reproducible RNG streams sample8 fresh and24 replay groups per update, **with replacement**. The actual100-update manifest records800 fresh and2400 replay exposures, but only4 unique fresh groups and290 unique replay groups. Repeated exposure does not add evidence.
- `mixed_loss` evaluates each dataset with its own ragged offsets, selected indices, behavior probabilities, outcome masks and normalizations through the existing `base.batch_loss`, then weights the two losses0.25/0.75. It does not reinterpret an old index in the new data or concatenate/relabel the pools. CPU checks verify loss/gradient equivalence, inactive censored NaNs, frozen-parent gradients, sampling boundaries and unchanged input arrays.
- Train-only validation rejects dev/blind worlds, renamed dev inputs, identical/copied NPZs, same-directory split reuse and overlapping actual trajectory paths/digests. The new reserved training worlds96006/96007 also occur in original training96000..96007; this allowed training-seed reuse is not disjoint-world evidence. Their actual trajectories/dataset bytes are distinct.

## Provenance, GPU lineage and actual saved artifact

Rehashed **49 fresh +251 replay bound artifacts**, including NPZ/metadata/freeze, all44 fresh and248 replay trajectories, and the fresh behavior manifest/weight. Independently checked declared train splits, contiguous trajectory extents, recorded exact replay/checkpoint restoration, actual current initial/final execution-driver bindings and matching per-trajectory behavior provenance. This was saved-data inspection, not world reexecution.

The fresh data is sampled from the actual R1 width64/seed619 network: behavior source `SAMPLED_NEURAL_INDIVIDUAL_MIND_V55`, saved actor/cursor sampling, exact per-world seed/model identity. Metadata/freeze/trajectory behavior agree. The replay dataset preserves its separate bootstrap Teacher provenance. The final checkpoint records both datasets/artifact maps separately and uses the fresh dataset as its primary identity.

Actual R2 output is under `prototype/npc_policy/checkpoints/mind-v55-20261122-replay-r2/width64-seed619/`:

| Artifact / binding | SHA256 |
|---|---|
| `model.manifest.json` | `6dfc0b9499b1c9977d1dbb95924dc9bcf18ff7884b548092c91c110dea3dd7e4` |
| `model.pt` | `e8f5cc4c34764cd6dde4c089347a16490de7708f2d3e93078da0f8893b06e65d` |
| Current helper and byte-identical archived `training-recipe.py` | `c1cf7c5befb0cd3602a13cea0b3c8b118828e9373d12f611c089c0d71cef93ce` |
| Unchanged110-entry core/source/native dictionary | `e218eb486edf37be648d0d6be99e26c476935f7d2e5bf3d8e642e8bdc36a37c4` |
| Fresh NPZ | `d4742fc7cecb5f52ae3a844dc13007328c13e82c9a49d5b2378e1c58be575251` |
| Fresh metadata | `2d9e1fb9e1a86b05715638ae7873872e86078f32eb26f6869383ed2b271b9e11` |
| Replay NPZ | `c10ad32d5417be648f20e18e7c4db6af6748abd4252618d242a1d3b18624e1be` |
| Replay metadata | `3e894eab81066c209fefcfd571068d49af77e9816662e1afac20a1fd43109aa0` |

Warm start is the **actual original R1 width64/seed619**, not a success-imitation artifact or a newly initialized brain: manifest `30ea4573a092c210085a3b58a7fbaa90dbf5e2ff513230250b8dfcdabfa392c7`, weight `9d1eebd55adb536cfc77b0e71105dd46c73c5d1963bc12cebf9905c96b34580f`. These match current bytes and the fresh sampler's recorded model. The helper preserves all warm-start parameters through the existing initializer, keeps the v54 ancestor frozen, and rechecks both initial artifacts before saving. Strict CPU `Scorer` loads of the initial and final checkpoints passed, including real weight/payload/core/parent checks. The independent helper is archived separately and does not change the110 frozen model bindings.

Actual R2 manifest/history/log record100 updates on AMD Radeon RX6750 GRE12GB / `privateuseone:0`. Parameter, gradient and optimizer-state device sets are each solely `privateuseone:0`; source enforces residency each update and treats fallback warnings as errors. All100 recorded losses are finite and match the declared weighted loss; recorded nonzero parameter changes range0.0000978708..0.0505419. The reviewed GPU residency evidence is the saved run metadata plus enforced code path; this review did not repeat GPU execution.

Loss update1→100 is0.8940689→0.6733311; final fresh/replay losses are0.1017884/0.8638453. Parity diagnostics: other-head max error9.536743e-7, raw continuous max0.283203125, normalized continuous max1.430511e-6. The continuous assertion uses the combined absolute-plus-relative tolerance; the normalized maximum alone is not required to be below the absolute term. Raw max remains visible in `inference_parity_error` and `inference_parity`. The final log prints the manifest after the saved Scorer score/goal reload checks. Both `accepted` and `default_replaced` remain false.

## Verification

Executed only the bounded CPU tests:

```powershell
& 'D:/AI/physics_cultivation/prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe' -B -m unittest prototype.npc_policy.tests.test_replay_v55 prototype.shared_world.tests.test_replay_memory_v55 -q
```

**7 tests passed in0.374 seconds**, exit0:6 replay tests and the real tiny round-trip personal-memory regression. The latter verifies the independently repaired evaluator; it does not modify frozen runtime/model bindings. Main's wider19-evaluator-test result was not independently rerun here. Actual artifact hashes, masked pool counts, sampler exposure/unique counts and strict checkpoint loads were separately checked read-only. Development selection, blind, population and browser acceptance remain Main's separate work; fitting four observed fresh groups does not establish those outcomes.
