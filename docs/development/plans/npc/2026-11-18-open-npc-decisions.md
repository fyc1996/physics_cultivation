# Open NPC Decisions Implementation Plan

> Execute inline with focused red/green tests. Keep the existing 511 scorer, feature protocol, and replay code unchanged.

**Goal:** Let actors propose and execute their own actions from personal observations in a headless local world, without a prescribed interaction or required outcome.

**Architecture:** Reuse shared-world time, resources, observation and settlement. Add actor-local feedback and a separate open controller. The controller proposes action arguments, but only the world executes them. A local language model is an optional decision transport, not a replacement for world rules.

## Task 1: Learn From Execution Feedback

- Add focused tests in `prototype/shared_world/tests/test_open_decision_memory.py`: record the resource and reason from the actor's own receipt; resolve equivalent routes onto the same copy; defer a repeat until new observed release evidence or bounded retry time; preserve alternatives.
- Implement `prototype/shared_world/open_decision_memory.py` without changing archived policy interfaces.

## Task 2: Open Proposals and World Execution

- Add tests in `prototype/shared_world/tests/test_open_autonomy.py` for private messages, versioned proposals, consent, counteroffers, expiry, idempotent settlement and failures without transfers.
- Implement `prototype/shared_world/open_social.py` over existing projection and settlement. Add `prototype/shared_world/open_autonomy.py` for personal inputs, actions, wake-ups, receipts and a bounded headless entry point.
- Exercise the controller with an injected policy and the existing local inference server. Do not train or substitute a scripted decision when a model call fails.

## Task 3: Evidence and Handoff

- Apply the feedback rules to archived copy-contention traces. Label shadow replay separately from world re-simulation.
- Verify no-player activity, mutual consent, actor visibility, delivered information and explicit model failure handling. Run focused and neighboring regression tests. Document how to run the headless prototype and which behaviors remain unverified.
- Keep UE, Blender and 2D presentation out of this patch. Do not edit historical manifests or checkpoints or change branches.

## Task 4: Put Known Facts Before the Next Decision

- Add tests for actor-local label verification, current stock, sent proposal validity and the continued ability to choose a recheck or ignore an offer. Observe the new tests fail before patching the controller.
- Add a compact facts section to the open controller and explain it to the planner. Do not change candidates, negotiation, world validation, or historical 511 sources.
- Rerun the registered private-offer pairs and 48-decision autonomous case with the same model and sampling setting. Report repeated verified checks, known rejection conditions, and changes in action separately. Keep these traces as development evidence; do not train on them as labels.
