# v55 success recipe — independent final read-only review

2026-11-22. **No concrete P1/P2 findings in the inspected recipe, tests, or the two actual trained artifacts.** The earlier work-linkage P1 is addressed in `observed-linked-success/2`; it was not reproduced in the current focused tests or saved-training-trajectory audit. This is a bounded correctness/provenance review, not behavioral or product acceptance.

Only this review file was written. Inspected `prototype/npc_policy/train_success_v55.py`, `prototype/npc_policy/tests/test_success_v55.py`, the relevant frozen loader/objective/model code, actual R1 training trajectories, and both trained success checkpoints. No code changes, training call, optimizer step, service, full simulation, or changes to the draft training report/inventory.

## Actual checks

- Re-ran `prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe -B -m unittest prototype.npc_policy.tests.test_success_v55 -q`: **12 tests passed in1.014 seconds**, exit0. Includes cancelled-X/completed-Y, unrelated work/goal, future-start rejection, own-output holdings, missing personal-event windows and censor masks.
- Read and rehashed the248 actual training trajectories, without executing their worlds. Recomputed the current linkage filter: **74 positives,23 observed negatives,3 preferences**, with no positive/negative overlap. Positives: wait54, society_work14, repay3, travel2, organization_join1. Every actual negative is tied to an explicitly rejected command receipt; no censored outcome was converted to a negative.
- Linkage inspection checks same command/job/agreement or native attempt, observed completion/milestone and improvement of the fixed selected predicate. Teaching must add this student's recipe; cooperation requires matching owned output still held; travel requires a newly visited destination. Saved authority events are audit evidence only and are not inserted into neural inputs.
- All three preference roots have observed returns and matching saved action/goal input digests. Preferred/rejected group indices are `[3776,3774]`, `[7172,7170]`, `[7435,7440]`. The recipe additionally requires exact action-matrix equality before fitting. It uses actual return ordering, not predictions or unfinished returns.
- Sampling is explicitly goal-balanced positive imitation:24 draws from six positive-goal strata plus up to8 draws from observed groups, with replacement. The actual observed pool is290 groups; the261 mature returns are retained and no continuous-supervised-only group is accidentally excluded in this dataset. This is the declared corrective offline objective, not an unbiased on-policy claim.
- Separate CPU analytical backward confirmed positive chosen logits are encouraged, observed-negative chosen logits are discouraged, and an unlabelled row has exactly zero imitation gradient. Existing masked base losses clean censored NaNs before arithmetic; unselected outcome masks and observed return masks remain intact. No optimizer was executed by this probe.
- Both actual success manifests loaded through the strict CPU `Scorer`, including checkpoint/payload hashes, current source bindings and frozen-parent equality. The recorded warm-start R1 manifests and weights match current bytes. Dataset NPZ/JSON, producer, source-freeze and provenance identities match; both history arrays contain finite updates1..300.
- Each manifest records parameter/gradient/optimizer devices solely `privateuseone:0`, positive route-head parameter changes and finite CPU/device parity error. The recipe enforces GPU residency each update, treats fallback warnings as errors, checks finite loss/gradients and frozen-parent equality, archives its exact bytes, rechecks source/data/initial-manifest identity and reloads the saved Scorer. GPU execution/residency was inspected from saved evidence and code, not repeated here.

## Pinned artifacts

Both artifacts are under `prototype/npc_policy/checkpoints/mind-v55-20261122-success-r1/`; each subdirectory contains `model.manifest.json`, `model.pt`, and `training-recipe.py`.

| Artifact | Manifest SHA256 | Weight SHA256 |
|---|---|---|
| width64-seed619 | `9999236cd71aa2f689c877623bf14f03be41c9752046d8aa9aee7799bb555c74` | `988f737fafc2b7aab608524242731069d2a6a1904d6c0eee24a8b370f3c81136` |
| width96-seed618 | `11952d0c4f44f5cecd1829b578d574060be56fc954750ad3943739a6b1233166` | `39ba2f7d7701cf7d19656850cb2a5c0e0a08ed38cd6c9a4f45d0f84b59a55bd3` |

- Current recipe and **both archived recipes**, byte-identical: `0da1635bd0db2f7072215aa9505172aaac2ffe019efe1e1582442d56afa2bded`.
- Both manifests' **110-entry frozen core binding** matches current files; canonical digest: `e218eb486edf37be648d0d6be99e26c476935f7d2e5bf3d8e642e8bdc36a37c4`. The additional corrective recipe is separately archived, rather than changing that frozen core identity.
- Training NPZ: `c10ad32d5417be648f20e18e7c4db6af6748abd4252618d242a1d3b18624e1be`; metadata: `3e894eab81066c209fefcfd571068d49af77e9816662e1afac20a1fd43109aa0`.
- 64/619 warm start is actual R1 manifest `30ea4573a092c210085a3b58a7fbaa90dbf5e2ff513230250b8dfcdabfa392c7`, weight `9d1eebd55adb536cfc77b0e71105dd46c73c5d1963bc12cebf9905c96b34580f`.
- 96/618 warm start is actual R1 manifest `1aac2e6b4c4d46ef8c2fc91738e586f2462a4644af5ecd6eaa2d3631fa21368d`, weight `bead4a1196fa3b9d37085d1982f1c72975718e101fca43fd6a3550d451eca409`.

Both record300 corrective updates and the74/23/3 feedback counts.64/619 loss14.646875→1.681070, parity error1.907349e-6, route-head change0.0836520;96/618 loss14.596405→1.060336, parity error2.861023e-6, route-head change0.0719649. These are training/artifact diagnostics. Both remain `accepted=false`, `default_replaced=false`; development/blind/population/browser outcomes are outside this review.
