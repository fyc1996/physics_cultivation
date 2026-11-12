# v55 Task 2 world/work integration contract

Status: Task 2 implemented and focused validation passed. Scope is the three v55 source/test files and this report; frozen v54 files remain untouched. No commits, services or training.

No parent `send_input` tool is exposed in this worker. This file is the early integration handoff.

## Commands (verb and exact terms)

- `society_propose(to, kind, terms, ttl)`; kinds `teaching`, `cooperation`.
- Teaching terms: `{teacher: actor_id, recipe: native_recipe_id, seconds: int, fee: int}`. Teacher must be one of the two parties. Minimum seconds: binder 1800, medium 3600; maximum 28800. Completion grants the native executable recipe and its minimum alchemy requirement. Fee is prepaid only when both explicitly start; cancellation does not refund spent tuition.
- Cooperation terms: `{recipe: 'compost', seconds: 600, materials: {initiator: [{lot, quantity}], recipient: [{lot, quantity}]}, initiator_units: int}`. Recipe consumes 4 rice + 2 clean water to produce 4 compost; each party contributes at least one unit and 600 seconds. Initiator receives 1..3 compost, recipient the remainder. This is an explicitly bounded prototype composting calibration.
- `society_respond(proposal, version, decision[, terms])`; accept / decline / counter, with complete replacement terms only for counter. Counter reverses speaker without reversing original roles.
- `society_withdraw(proposal, version)`; current author only.
- `society_work(agreement)`; each participant independently readies. First participant occupies their body waiting; productive work starts only after both ready, alive, colocated, free, and inputs/tuition still available.
- `society_exit(agreement)`; either party may cancel accepted/waiting/running work. Committed inputs/tuition stay spent; no output or skill on interrupted work.
- `travel(place)`; adjacent public place, 300 seconds, location changes only at completion.
- `gather(source, quantity)`; local finite source, 1..10 units, 300 seconds. Stock reserved at start; cancellation loses reserved stock. Sources regenerate at discrete daily boundaries up to capacity.
- `organization_join(organization)`, `organization_contribute(organization, lot, quantity)`, `organization_leave(organization)`; local public organization, finite membership, own material contribution into organization custody, no invented salary/rewards.
- Existing v54 commands remain delegated through `super()`; `cancel` also cancels own v55 occupancy.

## Personal view

`observation['society']`: `schema='society-v55/1'`, own `location`, own `skills` (native recipe list), own `jobs` (waiting/running/travel/gather), participant-only `proposals`, `agreements`, `events`, `evidence`; public map `places` with adjacent travel edges, local `sources`, local `organizations` plus own memberships, and personally visible `opportunities` (local source/org and own executable skills). No other actor inventories/skills/jobs or private terms are globally projected. Native own recipes also remain in `supply.recipes`. Top-level `active_work` is populated for v55 work for scheduler compatibility.

`choices_v55.options(context,mind)` returns v54 compatible row dictionaries: `key, goal, objective, route, target, domain, action={verb,terms}, facts` (also `facts54`, `effects`, `dependencies`, `contact` compatibility fields). New proposals use personal inventory and personally received skill/location evidence; unknown peer ability/stock never becomes fact. Refusal/withdrawal/exit and term variants remain independent choices. No world argument.

The function returns **new extension rows only**, including wait/cancel where relevant; `policy_v55` composes frozen parent rows once. Reenumerating the parent here would undo goal-first candidate limits. Own `personal_goals[].budget.money/seconds` bounds tuition and teaching durations; without those budgets, own cash and a 28800-second ceiling apply. Contacts are bounded to eight deterministic identities. Known skills/inventory come from personally delivered evidence, never authoritative peer state.

Important nested fields for runtime/model integration:

- `society.known_places`: own actually visited places, initially `['valley']`; public map metadata in `places` is separate. Arrival adds a visit only on completed travel.
- Proposal fields: `id, author, to, roles={initiator,recipient}, kind, terms, created, expires, status, version, parent, agreement` and response time when applicable. IDs `society-proposal.N`.
- Agreement fields: `id, proposal, kind, terms, roles, created, status, ready=[actor...], started, due, ended, work_s, contributions={actor: productive_seconds}, inputs={actor:[{lot:{id,item,owner},quantity}]}, outputs=[{owner,lot,quantity}], tuition`. Full input physical snapshots remain internal for validation; even participants do not receive hidden efficacy, potency, expiry, lineage, dates or unrelated lot quantities. Statuses accepted/waiting/working/completed/cancelled/death; one participant waiting earns zero productive contribution. IDs `society-agreement.N`.
- Jobs: `id, actor, verb, terms, started, due, agreement, ended, outcome`; waiting jobs have `due=None`; running jobs have the agreement due time. IDs `society-job.N`. `society.jobs` contains only the actor's live job. Native active-work projection does not know v55; runtime should check society.jobs first (the separately implemented v55 runtime already does this).
- `society.evidence`: participant-only actual work events with `subject, to, domain, source, at, agreement, outcome`. Domain learning or cooperation; no global reputation value is invented.
- Local source `rice_fields`: initial 20, capacity 40, 10/day regeneration relative to T0, maximum gather 10; public local stock, withdrawn, regenerated and overflow counters. Withdrawal is reserved on start; cancelled/dead gathering produces nothing.
- Organization `valley_guild`: capacity 32, public local vacancies, own member flag and own cumulative contribution. Organization lots stay physically conserved under sealed custody backed by an existing actor ID because frozen native inventories require actor owners. Custodians cannot disclose, sell, gift, use in explicit breakthrough input selection, or consume these lots as personal stock. Leaving does not reclaim communal property. No distribution/governance is implemented.
- New events use `Society*`, delivered through personal event visibility to participants; no public responsive notice broadcasts are created. Native tuition transfers use `Traded` with `society_settlement` so inherited money reconstruction still applies. Cooperation/gather use a separate additional production ledger combined by `_resource_produced()`, preserving the frozen native production provenance validator.

The command authority enforces valley locality for existing industrial/training facilities. A caller composing frozen legacy candidates outside the valley should retain its own legality filtering; this extension does not change frozen choice modules.

## Decisions

- Use separate v55 proposals/agreements, so v54 consent validation and frozen terms stay unchanged.
- Use native resource consumption and native conservation via a versioned additional production ledger; do not falsify native production jobs.
- Initial cooperation is exactly two people. Public geography has valley, fields, and guild; existing native actions are valley-local. Travel exposes source and organization opportunities.

## Validation evidence

Python: `prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe` (existing environment).

Initial RED: 13 meaningful tests failed because the v55 authority did not exist. Subsequent RED checks exposed missing contribution accounting, source replay validation, input/output tampering checks, numeric proposal ordering after JSON restore, sealed inventory disclosure/explicit-input consumption, and own visit evidence. Those checks were implemented and rerun.

Focused command:

```
prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe -m unittest prototype.shared_world.tests.test_social_v55 -q
```

Latest focused result: **60 tests passed** (24 new v55 checks + the 36 frozen v54 test methods inherited against the actual v55 authority), 5.261 seconds. The combined focused command including `prototype.shared_world.tests.test_social_v54` also passed **96 tests in 8.170 seconds**. The teaching test completes tuition-free instruction, transfers actual native ingredients/fuel through accepted gifts, runs the student's native `make(proc.binder,stove)`, advances its full 1800 seconds, and verifies real binder output. Cooperation tests verify spent rice/water, no early output, 600 productive seconds per person, four conserved compost units, agreed ownership, cancellation loss, and restore without repeat output. Resource tests exhaust the finite field stock and recover exactly ten units at the next day. Organization tests verify custody and denied personal reuse. Receipt replay, death interruption, participant material-quality privacy, and segmented mid-work JSON restore are covered.

Source SHA256 at completion:

- `prototype/shared_world/social_v55.py`: `bb1fbc554f533cbaaa9a7ea52ea7659066ec6682c17d67488daabbd13861d2ad`
- `prototype/npc_policy/choices_v55.py`: `b219cb6299ae9089f00ecf76e13c652e5b1a3526fd8e52e76f93885257371a6b`
- `prototype/shared_world/tests/test_social_v55.py`: `6e4f5ee2e6fdff0d44ad34949bba832c89eaf130bd08b8c67f5edfee0720d9c2`

## Support boundaries and review

- Deliberately bounded content: two native teachable recipes; one simple two-person compost production recipe; three places; one finite renewable field source; one open membership organization. This is not a complete cultivation/social product.
- Composting conversion and work duration are explicit prototype calibration, not a claim to realistic agronomy. Cooperative outputs are ordinary compost accepted by existing sow/care mechanics.
- Tuition is prepaid at productive start and nonrefundable after interruption; accepted proposals alone transfer nothing. There is no general deferred tuition debt; v54 loan/service obligations remain available separately.
- Organization governance, shared withdrawals, multi-person projects, skill proficiency curves, remote facilities, combat and combat teaching are not implemented.
- Source regeneration is time driven and capped; reserved gathering stock lost on cancellation is explicit loss, not a phantom completed gather.
- Full validation still reconstructs history; this Task 2 does not claim a 500-person throughput result. The runtime/performance and actual learning acceptance belong to the parent tasks.
- Shared workspace, direct edits, no commits per the task. No parent messaging tool was available; this report is the integration handoff. Self-review plus focused native-on-v55 regression performed; no separate reviewer tool was exposed.
