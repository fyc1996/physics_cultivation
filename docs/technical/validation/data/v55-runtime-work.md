# v55 runtime / 2D integration work

2026-11-21. Scope is the assigned Task6 runtime/observer slice (Task4 in the checked-in plan). Shared workspace, disjoint files, no commits, no training and no server launch by this worker.

## Files

- `prototype/shared_world/mind_runtime_v55.py`
- `prototype/shared_world/observer/play_v55.py`
- `prototype/shared_world/observer/mind55.html`
- `prototype/shared_world/observer/mind55.js`
- `prototype/shared_world/observer/mind55.css`
- `prototype/shared_world/tests/test_runtime_v55.py`
- `prototype/shared_world/tests/test_observer_v55.py`
- `docs/technical/validation/data/v55-runtime-work.md`

Old v54 sources, defaults and running services at 6764/6765 were not changed. Other workers own policy, mind, model and world implementations.

## Runtime contract

`MindRuntime(world, scorer, player=None, new_interactions=True, boundary_budget=4096, ...)` uses Mind55 and `policy_v55.choose/options`; the scorer is explicit. `run/iter_run(turns, seconds)` permits 1–1000 decisions and 1 second–365 days. Ordering remains `(review time, actor id)` with private event wakes. Every decision yields before recomputing the next authority boundary, delivery, review or requested end. The separate advance budget stops honestly at the actual clock; `last_run.boundary_budget_exhausted` reports an incomplete window. No hidden skills, stock, counterpart knowledge or willingness are used to construct policy input.

The complete personal `society` projection is copied independently into both `observation` and `personal_view`. Legacy work/stock sections are also available in observation for typed choice consumers. The legacy top-level personal event list is limited to its last 12 entries instead of duplicating the full log in every decision. The society projection, including its events and responsibilities, is preserved in full.

New society jobs extend `current_work(view)` using their observed IDs, verbs and deadlines. Messages wake participants and never issue a cancel command. New verbs use the ordinary world command path, without passing through the frozen `_action` parser; the authority, including its `_busy` checks, enforces physical occupancy and consent. There is no silent alternative action on rejection.

Decision records retain the pre-existing `goal_id`, real goal-stage and final candidate scores, selected route, actual receipt, visible work before/after and emitted events. Timings distinguish `observe`, `context`, `choice`, `command_submit`, `after_observe`, `record`, `finish`, `total` and policy-provided subsegments. Non-reproducible policy timings are moved from traces into `profile_ms`.

`checkpoint()` / `MindRuntime.restore(saved, scorer)` use `mind-runtime/0.5.5`, explicitly reconstruct SocialWorld55 and Mind55, preserve world dictionary insertion order, and restore pending stimuli, review/notice cursors, command counter, preferences, memory and pursuits. Wrong runtime/world schema, scorer identity/source, driver source, actor ownership and malformed scheduler are rejected. There is no v54 restore fallback. Explicit test Teachers must be assigned a nonempty identity before saving. Driver binding hashes executable files only; this report and other reports cannot change it. Trained-model manifest/source validation remains the model module's responsibility.

## Observer

`python -B -m prototype.shared_world.observer.play_v55 --model <actual-v55-trained.manifest.json> --port 6766 --count 8 --seed 55008` is the independent entry point. The main coordinator will start it only after actual new trained weights and stable sources exist. This worker has not started it.

Session uses options55, a single lock, revision-checked candidate keys and dynamic `type(runtime).restore`. Developer reads restore the actor's K afterward. Download/upload saves bind the model/source/driver and observer implementation; malformed load leaves the live session intact. Endpoints are `/api/state`, `/api/step`, `/api/action`, `/api/save`, `/api/load`; POST requires JSON and same loopback origin. Limits are 64 decisions per request, 16 MiB requests/checkpoints and 2000 compact history rows / 4 MiB. The visible timeline shows the latest 200 rows/events, top eight actual plan scores plus the chosen plan, with candidate omission counts and source audits. Full matrices belong in offline traces.

The independent page shows personal goals and basis, retrieved episodes, relation facets, goal selection/plan scores, real proposals/replies/receipts/work/outcomes, known places/edges, skills, teaching/cooperation agreements, resource sources and organizations. Place connections and the actor circle explicitly identify themselves as diagrams, not geographic coordinates or co-location. Player actions come from the player's current personal candidates. Auto advance can pause; in-flight bounded requests finish before saving. There is no generated cognitive monologue.

## Verification

Command, from the project root:

```powershell
.\prototype\policy_learning\round2\.venv-gpu\Scripts\python.exe -B -m unittest prototype.shared_world.tests.test_runtime_v55 prototype.shared_world.tests.test_observer_v55
```

15 tests pass. Coverage includes full society projection without aliasing, pre-existing goals and measured timing segments, strict identities/schema/ownership, exact JSON roundtrip and deterministic continuation, recomputing new deadlines after every decision, private participant-only wakes, budget truncation, real teaching/travel occupancy surviving a review and midwork restore, actual player travel and stale menus, atomic session load, K-preserving views, independent static assets/CLI, and Node renderer checks for actual goal/route/score/result fields and HTML escaping. Test choices that force waiting are explicitly injected only in the busy-work continuity test. No mock HTTP server is counted as browser validation, and this suite starts no listening server.

## Actual browser handoff and limits

Read-only discovery confirmed:

- Node: `D:\nodejs\node.exe`.
- Playwright 1.62.1: `C:\Users\23124\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules\playwright`.
- Edge executable exists: `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`.
- Playwright's default bundled Chromium executable does not exist; use the explicit Edge path, without installing another browser.

For a `.cjs` browser harness, require Playwright by the absolute directory above and launch `chromium.launch({executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true})`. Navigate to `http://127.0.0.1:6766` only after the main coordinator launches the real manifest. Await actual `/api/state` revision/clock/rows, exercise `#step`, `#auto` (start then pause), `#choice` + `#action-form`, `#save` (download event) and `#load` (upload the downloaded file), then compare downloaded checkpoints with timing fields excluded for replay. Capture a real screenshot and browser errors; distinguish a submitted/rejected/accepted action from actual world completion. Do not use the old `observer/smoke.cjs` unchanged: it targets the old page's selectors.

Actual trained-model browser execution, visual QA/screenshot, 500-person neural load, actual cross-process trained-model continuation and broader world/model acceptance are assigned to the main coordinator and other workers. The present tests are engineering verification with explicit Teacher scores; they establish integration behavior, not learned ability or product acceptance. Long world logs and full personal society history can still grow; only observer history and scheduler/request budgets are capped. Scheduler `last_run` is diagnostic and is recomputed on the next run, rather than persisted as authoritative state.
