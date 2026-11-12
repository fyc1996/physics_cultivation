"""Execute frozen F28 allocation, oversight appeal, and remedy replays."""

from copy import deepcopy
from itertools import chain
from pathlib import Path
from tempfile import TemporaryDirectory

from .p1_smoke import Trace, _require, _stock
from .replays import materialize_replay, replay_step_enabled
from .scenarios import load_scenarios, resolve_actor_mind
from .world_runtime import WorldRuntime


def _run_f28_combo(catalog, variant, branch, scratch=None):
    case = next(row for row in catalog["p1_replay_cases"] if row["id"] == "F28")
    initial = materialize_replay(catalog, "F28", variant, branch=branch)
    anchor = next(row for row in chain(catalog["base_training_catalog"], catalog["challenge_catalog"],
                                      catalog["regression"]) if row["id"] == case["anchor"])
    location, people, state = initial["location"], initial["actors"], initial["state"]

    world = WorldRuntime(
        seed=initial["world_seed"],
        sites=[location],
        actors=[dict(actor_ref=actor, site_ref=location, age_s=100, remaining_lifespan_s=500) for actor in people],
        resources=[*(_stock(f"wallet.{actor}", actor, "spirit_stones", row["spirit_stones"], None)
                     for actor, row in people.items()), *state["resources"].values()],
        actor_minds={actor: resolve_actor_mind(catalog, anchor, actor) for actor in people},
        oversight=state["oversight"],
        allocation_authority=state["allocation_authority"],
        allocation_priority=state["allocation_priority"],
        allocation_requests=state["allocation_requests"],
        extra_entities=("allocation.1",),
    )

    trace = Trace(world)
    results = {}
    step_logs = []
    initial_stones = {actor: row["spirit_stones"] for actor, row in people.items()}
    total_material_before = sum(r["quantity"] for r in world.snapshot()["world"]["resources"]
                                if r["kind"] == "cultivation_material")

    for index, step in enumerate(initial["steps"], 1):
        world.advance(step["at_s"])
        enabled = replay_step_enabled(step, results)
        cmd_id = f"f28.{variant}.{branch}.step{index}"
        terms = deepcopy(step["terms"])
        if step["action"] == "authority.propose_remedy":
            receipt = trace.submit(step["actor_ref"], cmd_id, step["action"], terms, accepted=enabled)
            if not enabled:
                _require(receipt["reason"] == "remedy_requires_favoritism_finding",
                         f"F28/{variant}/{branch}: unexpected rejection reason {receipt['reason']}")
        else:
            receipt = trace.submit(step["actor_ref"], cmd_id, step["action"], terms, accepted=True)
        if "bind_result_ref" in step:
            review = world.authority_state()["reviews"][step["bind_result_ref"]]
            expected = step["expected_result"]
            _require(review["status"] == expected["status"] and review["finding"] == expected["finding"],
                     f"F28/{variant}/{branch}: review mismatch {review} vs {expected}")
            results[step["bind_result_ref"]] = review
        step_logs.append(dict(step=index, at_s=step["at_s"], action=step["action"], actor_ref=step["actor_ref"],
                              enabled=enabled, receipt=receipt))

    # Even when oversight is disabled, verify an explicit remedy attempt is rejected without side effects.
    remedy_guard = None
    if variant == "independent_review_disabled":
        world.advance(125)
        remedy_guard = trace.submit(
            "A", f"f28.{variant}.{branch}.guard_remedy", "authority.propose_remedy",
            {"allocation_ref": "allocation.1", "recipient_ref": "C",
             "offer_stones": 2, "required_finding_ref": "review.allocation"},
            accepted=False,
        )
        _require(remedy_guard["reason"] == "remedy_requires_favoritism_finding",
                 "F28/disabled: remedy proposal must be rejected when review is unavailable")

    snapshot = world.snapshot()["world"]
    total_material_after = sum(r["quantity"] for r in snapshot["resources"]
                               if r["kind"] == "cultivation_material")
    _require(total_material_after == total_material_before == 3,
             "F28: cultivation_material conservation violated")
    received = {actor: sum(r["quantity"] for r in snapshot["resources"]
                           if r["kind"] == "cultivation_material" and r["owner_ref"] == actor)
                for actor in ("B", "C")}
    expected_alloc = initial["steps"][0]["terms"]["allocations"]
    _require(received == expected_alloc, f"F28: material delivery {received} != {expected_alloc}")

    after_stones = {r["owner_ref"]: r["quantity"] for r in snapshot["resources"] if r["kind"] == "spirit_stones"}
    _require(after_stones == initial_stones,
             "F28: remedy proposal must not directly transfer spirit stones before settlement")

    # Verify savegame roundtrip preserves authority state and events.
    if scratch is None:
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            save_path = Path(tmp) / f"f28_{variant}_{branch}.json"
            world.save_game(save_path)
            restored = WorldRuntime.load_game(save_path)
    else:
        save_path = scratch / f"f28_{variant}_{branch}.json"
        world.save_game(save_path)
        restored = WorldRuntime.load_game(save_path)
    save_equal = (restored.snapshot() == world.snapshot()
                  and restored.events_after() == world.events_after()
                  and restored.authority_state() == world.authority_state())
    _require(save_equal, f"F28/{variant}/{branch}: savegame roundtrip diverged")

    return dict(
        variant=variant,
        branch=branch,
        steps=step_logs,
        remedy_guard=remedy_guard,
        received_materials=received,
        stones_after=after_stones,
        authority_state=world.authority_state(),
        save_replay_equal=save_equal,
        events=world.events_after(),
    )


def replay_f28(scratch=None):
    """Run all 4 oversight x policy combinations of F28."""
    catalog, _ = load_scenarios()
    combos = {}
    for variant in ("independent_review_enabled", "independent_review_disabled"):
        for branch in ("fair", "favor"):
            key = f"{variant}:{branch}"
            combos[key] = _run_f28_combo(catalog, variant, branch, scratch=scratch)
    return dict(case_id="F28", status="passed", combinations=combos)
