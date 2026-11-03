# Frozen lending scorer implementation plan

**Goal:** reproducible CPU imitation-learning → ONNX → existing C++ executor experiment.
**Architecture:** SF0-PL1 is a frozen copy of current executable core/npc rules, not W1/W2/W3. Python owns explicit personal knowledge and candidate scoring. A native DLL owns World and calls Core::submit/advance_to. A separate native ONNX Runtime session scores the same tensors.
**Spec:** user request of 2026-10-30; COMMON_CONTRACTS.md information boundary.
**Stack:** Python 3.12, PyTorch CPU, ONNX, ONNX Runtime, MSVC C++20.

## Constraints and decisions
- Existing checkout has extensive user deletions/reorganization and untracked prototype sources. Work only in this new directory; no commit, worktree reset, or formal content edits.
- Explicit user authorization to choose routine details overrides skill design approval prompts. Implement inline. Retain this plan and evidence rather than commit-based skill bookkeeping.
- Train lending response only. Borrower completion and lender work use declared deterministic drivers, not learned planning.
- Frozen 30-second processing and 10-second practice are test mechanics, never formal cultivation.
- Candidate generation uses K only, including options that conflict with preferences. No concealed crack/funds/late-return mask.
- Entity references never enter tensors; knowledge uses value + five-state one-hot + stale.
- Soft utility labels are a declared rule teacher, not human truth. Evaluation includes independent hand-written assertions.

## Review focus
Hidden-only changes preserve tensors/candidates; zero differs from unknown; candidate permutation is equivariant; split groups never overlap; failed payments and revised offers preserve assets and obligations.

## Tasks
- [x] 1. Freeze source hashes, build native reset/observe/step/debug/save adapter. First tests: real transfer/refund, hidden-only noninterference, reproducibility.
- [x] 2. Define personal schema, shared candidate encoder and soft teacher. First tests: knowledge states, ID invariance, permutation, goal/relationship contrast.
- [x] 3. Generate seed-separated scenarios and actual result records; train MLP on increasing train subsets, choose by validation only. Save data, splits, logs, weights.
- [x] 4. Export ONNX, run native ORT, compare scores/actions, evaluate held-out continuous episodes and Qwen on identical K/candidates.
- [x] 5. Benchmark independent 1/16/64/500 inputs: encode/infer/decode/execute distributions and memory; write report, commands, limitations and verify replay.

## Execution ledger
- Initial inspection: original APIs have a usable executor; legacy candidate generator filters subjective preferences and hidden crack. New generator replaces it only inside PL1.
- Initial environment: Anaconda Python 3.12.4; no torch/onnx/ort. venv ensurepip failed; use existing pip's --python to populate isolated venv.
- Task 1/2: RED import-missing then GREEN native bindings and five boundary tests. ctypes signature mismatch diagnosed from ABI arity; return-to-slot distance failure diagnosed from actual ledger, switched driver to legal face-to-face return. Added revision/consumed intent and explicit item source/sink tests; missing inventory RED then GREEN native ledger.
- Task 3: generated 9472 independent worlds with actual execution, 8192/512/768 splits. Three learning-curve sizes trained for real, selected on validation only. Training rerun after adding input tensor fingerprints produced identical metrics/weights; source-data execution logging refinements did not change feature values.
- Task 4: ONNX1.17 wheel failed Windows DLL initialization; official issue6267 corroborates environment compatibility issue. Locked working ONNX1.16.1 instead of changing system libraries. Actual native ORT max error3.8147e-6, 768/768 same actions. Qwen64 real requests (56HTTP/8PS), no technical failures.
- Task 5: benchmark measured all four requested loads, unique views per person. Removed unnecessary K deep copies without changing tensors. Final benchmark runs without torch/Python ORT binding. Verification cache loader initially decompressed an NPZ repeatedly; cached the array once and completed all9472 comparisons.
- Independent review: no Critical; three Important addressed in report/metrics: driver stopping is not learned loop avoidance; eventual own goal completion is script-assisted; urgent-self-use diagnostic fails and relationship action contrast is unproven. Minor cache mismatch in Qwen timing remains disclosed, not presented as controlled bridge speed comparison.
- Final checks: 9/9 new tests; original61/61 regression; 9472 cache matches; nine exact resource-ledger replays; 32 native candidate-permutation checks; original five source hashes unchanged. No commits or formal-world/content changes.
