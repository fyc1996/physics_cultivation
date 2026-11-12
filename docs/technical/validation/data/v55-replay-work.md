# v55 masked neural replay helper — 2026-11-22

Implemented only `prototype/npc_policy/train_replay_v55.py`, `prototype/npc_policy/tests/test_replay_v55.py`, and this record. Frozen core and success recipe were not edited. No training, optimizer steps, servers or new checkpoint were executed in this task.

**Helper source frozen for Main's fitting run.** Recipe `masked-neural-replay/1`; SHA256 `4af8daecf6658424a4ff0fafca39f3bca28b1cccce874d4ae79e3ef28cccdb1b`. After notifying Main of this freeze, only tests/documentation may change.

Each update independently samples **8 fresh + 24 replay supervised groups, with replacement**, using separate reproducible RNG streams. Both pools use the original `base.batch_loss`; the objective is **0.25 × fresh loss + 0.75 × replay loss**. Returns, outcomes, behavior probabilities and masks are unchanged. The fresh pool's repeated exposure is not additional evidence: the default 100 updates imply 800 fresh and 2400 replay exposures, with unique-group counts recorded separately.

Actual existing `bind_dataset()`/`load_pair()` preflight succeeded for:

| Train data | Total groups | Supervised groups | Mature returns | Observed failures | Observed completions |
|---|---:|---:|---:|---:|---:|
| `mind-v55-20261122-neural-r1/train.npz` | 2026 | 4 | 2 | 2 | 2 |
| `mind-v55-20261122-r1/train.npz` | 8243 | 290 | 261 | 23 | 65 |

Fresh identity: NPZ `d4742fc7cecb5f52ae3a844dc13007328c13e82c9a49d5b2378e1c58be575251`; metadata `2d9e1fb9e1a86b05715638ae7873872e86078f32eb26f6869383ed2b271b9e11`.

Replay identity: NPZ `c10ad32d5417be648f20e18e7c4db6af6748abd4252618d242a1d3b18624e1be`; metadata `3e894eab81066c209fefcfd571068d49af77e9816662e1afac20a1fd43109aa0`.

Preflight verified **110 current source/native bindings**, initial/final trajectory execution-driver identities, actual trajectory extents, declared train-world membership, replay evidence, and matching metadata/freeze behavior provenance. Fresh trajectories additionally require the exact sampled-neural source, seed/model behavior identity, and a currently validated neural manifest/checkpoint. Fresh binds 49 artifacts including its neural producer artifacts; replay binds 251. The original **width64/seed619** Scorer loads successfully. Same data paths, copied NPZs, same-directory splits, overlapping actual trajectory identities, dev/blind inputs and drift are rejected. Reusing the reserved training world seeds across the two independently collected datasets is allowed.

The training entrypoint validates both datasets before updates and rehashes all bound NPZ, JSON, freeze, trajectory and fresh-producer artifacts before saving. It also rechecks the initial manifest/checkpoint, helper bytes and exact 110 bindings, verifies per-update parameter/gradient/optimizer residency, and checks frozen-parent equality. Device/CPU parity probes both pools' action/goal scores and value/outcome heads. Base checkpoint writing and Scorer reload are retained. The fresh dataset is the primary checkpoint identity; `replay_data` explicitly records old-data identities, artifacts, provenance and coverage. Exact helper bytes are archived as `training-recipe.py` with their hash. `accepted=False` and `default_replaced=False` remain explicit.

**CPU verification:** 5 tests pass. They check independent loss/gradient equivalence to the weighted base objectives, frozen-parent preservation, completely censored NaNs producing zero loss, exact 8/24 sampling from observed-only pools without mutating targets, same-data/split leakage rejection, drift of every artifact category, and incorrect neural trajectory provenance rejection. The actual-dataset preflight above was separate from the synthetic objective fixtures. No DirectML training/residency/parity run is claimed by these CPU checks; those guards execute during Main's fit.

Run from the project root with the existing GPU Python (the output directory must be new):

```powershell
& 'prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe' -B -m prototype.npc_policy.train_replay_v55 --dataset-path prototype/npc_policy/datasets/mind-v55-20261122-neural-r1/train.npz --replay-dataset prototype/npc_policy/datasets/mind-v55-20261122-r1/train.npz --initial-manifest prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json --output-dir prototype/npc_policy/checkpoints/mind-v55-20261122-replay-r1/width64-seed619 --updates 100
```

Default device is `directml`; CPU requires explicit `--device cpu`. This helper prepares a replay-preserving experiment and does not establish behavioral acceptance from a falling training loss.
