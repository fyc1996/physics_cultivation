# Bounded social authority v5.4

Module: `prototype.shared_world.social_v54`. Public API:

```python
SocialWorld.fixture(count=8, seed=1, **native_fixture_terms)
SocialWorld(state, native=None)
world.command(cid, actor, verb, **terms)  # existing authoritative receipt
world.observe(actor)['interactions']     # dict, personal data only
world.advance(seconds)
world.dump()                            # JSON; constructor accepts json.loads
```

Actors retain native IDs `actor.0`, etc. The fixture preserves the native
world, finite stock, maker skills and plant ownership. Additional finite clean
water and heterogeneous money are declared T0 holdings, with no fabricated
social history or assigned interaction tasks. Existing actions are delegated.

## Exact new action schema (parent runtime/policy integration)

* `social_propose(to, kind, terms, ttl)`; `ttl`: integer seconds 1..604800.
* `social_respond(proposal, version, decision, terms?)`; decision is `accept`,
  `decline`, or `counter`. `terms` is required only for counter and is a complete
  replacement, never a patch. Version must match the proposal row. Counter
  creates a new ID/version and requires fresh consent from the other party.
* `repay(obligation, amount)`; positive integer, debtor only; partial allowed.
* `service_work(obligation)`; worker only; starts actual native work.
* `inquire(to, topic)`; topic: `money`, `inventory`, `skills`, `work`.
* `inform(to, topic, inquiry?)`; authority captures sender's actual personal
  snapshot; no arbitrary assertions become verified facts.
* `claim(to, topic, value)`; bounded attributed statement. Evidence source is
  `speaker_claim`, even when its contents happen to be true. No `truth`,
  `private_intent`, or hidden correctness flag is projected to recipients.
* `refuse(to, inquiry)`; only the actual inquiry recipient can refuse it.
* `apology(to)`, `thanks(to)`, `end_contact(to)`; personal events only.
* `remind(obligation)`; either party; no automatic collection or penalties.
* `withdraw_proposal(proposal, version)`; current author, open and unexpired
  version only; status becomes `withdrawn`, emits `SocialWithdrawn`.
* `cancel_service(obligation)`; worker only, `accepted` and not yet started;
  status becomes `cancelled`, emits `SocialServiceCancelled` to both parties.
  A working service uses existing `cancel`; spent native inputs remain spent.

Proposal `kind` and complete `terms`:

| kind | terms | direction / execution |
|---|---|---|
| `gift` | `{'amount': int}` OR `{'lot': str, 'quantity': int}` | author gives; recipient consents |
| `barter` | `{'give': [{'lot': str, 'quantity': int}], 'take': [...]}` | author gives first list, recipient second; atomic |
| `loan` | `{'amount': int, 'duration': int}` | author lends; recipient accepts debt; due = acceptance + duration |
| `borrow` | `{'amount': int, 'duration': int}` | author requests funds; recipient independently lends; creditor=recipient, debtor=author |
| `extend` | `{'obligation': str, 'duration': int}` | either debt party requests; due = acceptance + duration, must increase old due |
| `service` | `{'recipe': str, 'heat': 'stove'|'controlled', 'fee': int, 'duration': int}` | author client, recipient worker; only native `proc.binder` / `proc.medium1`; worker supplies inputs; fee due only on actual successful output delivery |
| `help` | `{'recipe': str, 'heat': str, 'duration': int}` | service with zero fee |
| `permission`, `resource_use` | `{'copy': str, 'seconds': int, 'price': int, 'duration': int}` | author requests native reading access from copy owner; acceptance grants access only; user separately invokes existing `use_access` |
| `compensation`, `settlement` | `{'obligation': str, 'amount': int}` | debtor offers an agreed payment; payment reduces actual debt; never unilateral forgiveness |

Money bounds: 1..10000 (service fee and reading price may be zero). Duration:
1..31104000 seconds (360 days). Positive quantities: 1..1000000.
Barter lists: 1..8 unique lots each. Teaching, arbitrary crafting, combat,
assertion-based fact verification and global reputation remain unsupported.

Observation contains `schema`, `proposals`, `obligations`, `evidence`, `events`,
and `ended_contacts`. All are restricted to the observing participant; copies
are detached. Proposal rows include `id/author/to/kind/terms/version/status`,
`roles`, `parent`, `created/expires`, `obligation` and `result`. Obligation rows
carry `id/kind/creditor/debtor/status/due/remaining/paid`, plus service terms,
work and output links when applicable. Receipt acceptance of a request means
only that the request exists. Service acceptance means an obligation exists;
`service_work` means actual work started; `completed` requires native finished
work and delivery. Access permission does not mean teaching or learning.

No escrow is created for services: failed payment leaves a real unpaid debt;
completion cannot silently debit a client. The client explicitly `repay`s it.
Deadlines generate personal overdue evidence without taking money. Ending
contact blocks fresh approaches, without deleting existing obligations.

`interactions.work` is a list of the observing worker's running native jobs,
each with `obligation/id/started/due/work_s`. Existing `supply.ongoing` remains
available to the original `current_work` scheduler. New private events use
the `Social` prefix and the actual actor/other participants.

Exact claim values:

* money: integer 0..1000000, excluding bool.
* inventory: list of at most 32 `{item: known_resource_id, quantity: int}`
  records, quantity 0..1000000; optional nonempty `id` string <=128 chars.
* skills: `{recipes: [known_native_recipe_id, ...], role: 'consumer'|'grower'|'maker'}`,
  at most two recipes.
* work: list of at most eight `{verb, started, due}` records; optional `id`
  <=128 chars. `started` and `due` are integer world seconds, due > started.
  Verbs: make/tend/harvest/sow/draw_water/reading/cultivate/train_control/breathe/
  read_label/practice_foundation.

Evidence rows always use `id/subject/to/topic/value/at/source`. Verified inform
uses `verified_personal_snapshot`; claim uses `speaker_claim`. A statement
cannot transfer money, reveal hidden quality or complete another operation.

Native money reconstruction consumes `Traded` events. Money-only social
settlements therefore emit an explicitly typed `Traded` with `offer=None`,
`item=None`, `quantity=0`, `money=amount`, and `social_settlement=reference`.
No goods or offers are fabricated. A separate `SocialPaid` / `SocialRepaid`
event delivers private semantic feedback; saves cross-check these settlements
against accepted contracts and repayment command receipts.

The native permission resource is an access grant, not a completed lesson.
Its ID is hidden from unrelated actors and only the agreed requester may
invoke `use_access` with the agreed seconds. Native learning prerequisites,
capacity, fees, ownership and actual reading duration still apply. Permission
does not reserve the book or promise that a learner is already eligible.
Grant/revoke and private reading-completion notices are addressed only to the
two participants. Temporary reading offers remain private, and private grants
never mark a copy as publicly advertised for future release broadcasts.
Existing explicitly public native access grants still broadcast normally.
Restore v5.4 state directly with `SocialWorld`, including runtime checkpoints;
the frozen `OpenWorld` replay expects public grants and cannot validate these
private notice targets. Early experimental saves made before this privacy
fix must not be used as the final training source.

The new fixture retains native stock totals, source bodies and skills, funds
20 finite clean-water units for the maker before T0, pairs 6..8 and 72..74 money
holdings while conserving the total, and gives nonprofessional material pairs
0/8 medium units instead of 4/4. These are declared initial circumstances,
not generated events or interaction assignments.

Verification uses the existing GPU environment's Python with bytecode disabled.
The new tests cover conservation and atomic failure, recipient consent and
versioned counters, privacy, evidence provenance, partial debt payments,
explicit extensions, claims, borrowing, withdrawal/cancellation, native work
duration/output/cancellation, unsupported crafts, and mid-work restore.
At freeze, 36 new backend tests and six v5.4 policy/mind integration tests pass.
The final post-privacy-fix complete shared-world suite passes all 358 tests on
the host (92.076 seconds), using:

```powershell
& ./prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe -B -m unittest discover -s prototype/shared_world/tests -q
```

Backend freeze SHA256:
`b7e7f9ed9460a11a35f4c44f59482e3c94edaa8f25dce0eecf0abf8f219bddc9`.
Test SHA256:
`f5d21252abe9a3c865c34cc244feb37f6df6fe9e82f7d6209e8cc4ac8eeac021`.

Limits: only the existing two native recipes are executable services. Binder
can be made immediately from fixture inputs. Medium production also requires
real herb/binder inputs and controlled heat; stove heat produces real waste.
The fixture does not assign these ingredients or social requests on demand.
Reading permission supplies access to a finite copy, not complete teaching.
There is no arbitrary asset use, craft invention, combat, legal enforcement,
automatic debt collection, service escrow, interest, global reputation or
unilateral debt forgiveness. A successful service is delivered before explicit
fee repayment, so nonpayment remains an actual debt and a personal experience.
Training and sustained 500-person policy simulation belong to the parent task.
