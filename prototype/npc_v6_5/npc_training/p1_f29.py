"""Execute the frozen F29 command replay against the real world and savegame."""

from copy import deepcopy
from itertools import chain

from .p1_smoke import Trace, _require, _stock, _terms
from .replays import check_observations, materialize_replay
from .scenarios import load_scenarios, resolve_actor_mind
from .world_runtime import WorldRuntime


def _observation(world, actors, aliases):
    observations = {}
    for actor in actors:
        mind = world.observe_mind(actor)
        view = world.observe(actor)
        relationships = {peer: [] for peer in actors if peer != actor}
        for row in view.get("relationship_evidence", ()):
            relationships[row["peer_ref"]].append(
                dict(transaction_ref=aliases[row["transaction_ref"]], kind=row["cause"]))
        experience = [
            dict(transaction_ref=aliases[row["payload"]["subject_ref"]], cause=row["payload"]["cause"],
                 kind=row["kind"])
            for row in view.get("transaction_observations", ())
            if row["kind"] == "transaction_result" and row["experience_eligible"]
        ]
        observations[actor] = dict(personality=mind["personality"], values=mind["values"],
                                   goals={row["ref"]: row for row in mind["goals"]},
                                   relationships=relationships, experience=experience)
    return observations


def _read_path(root, path):
    for name in path:
        root = root[name]
    return root


def replay_f29(scratch):
    """Replay declared commands and retain any unmet frozen assertion as evidence."""
    catalog, _ = load_scenarios()
    case = next(row for row in catalog["p1_replay_cases"] if row["id"] == "F29")
    initial = materialize_replay(catalog, "F29")
    anchor = next(row for row in chain(catalog["base_training_catalog"], catalog["challenge_catalog"],
                                      catalog["regression"]) if row["id"] == case["anchor"])
    location, people, state = initial["location"], initial["actors"], initial["state"]
    world = WorldRuntime(
        seed=initial["world_seed"], sites=[location],
        actors=[dict(actor_ref=actor, site_ref=location, age_s=100, remaining_lifespan_s=500) for actor in people],
        resources=[*(_stock(f"wallet.{actor}", actor, "spirit_stones", row["spirit_stones"], None)
                     for actor, row in people.items()), *state["resources"].values()],
        actor_minds={actor: resolve_actor_mind(catalog, anchor, actor) for actor in people},
    )
    for ref, known in state["known_facilities"].items():
        world.publish_mind_notice(known, dict(ref=f"notice.{ref}", subject_ref=ref, claim_key="borrow_lender",
                                  claim_value=state["resources"][ref]["owner_ref"], source_ref=location,
                                  provenance="public_notice", confidence=.8))
    trace = Trace(world)
    prior, = state["transactions"].values()
    parties = prior["roles"]
    window = {key: prior[key] for key in ("start_not_before_s", "start_before_s")}
    world.advance(prior["created_at_s"])
    ref = trace.submit(parties["borrower"], "setup.offer", "borrow.offer", dict(
        prior["terms"], **window, counterparty_ref=parties["lender"],
        offer_valid_for_s=prior["offer_issued_at_s"] - prior["created_at_s"] + 1))["transaction_ref"]
    world.advance(prior["offer_issued_at_s"])
    trace.submit(prior["offer_author_ref"], "setup.counter", "transaction.counter", dict(
        _terms(ref), **window, kind="borrow", revised_terms=prior["terms"],
        offer_valid_for_s=prior["offer_expires_at_s"] - prior["offer_issued_at_s"]))
    world.advance(initial["at_s"])
    restored_prior, = world.snapshot()["world"]["transactions"]
    _require(dict(restored_prior, transaction_ref=prior["transaction_ref"]) == prior, "frozen F29 starting record diverged")

    refs = {prior["transaction_ref"]: ref}
    aliases = {ref: prior["transaction_ref"]}
    result_steps = []
    failures = []
    for step in initial["steps"]:
        world.advance(step["at_s"])
        before = _observation(world, people, aliases)
        terms = deepcopy(step["terms"])
        if "transaction_ref" in terms:
            terms["transaction_ref"] = refs[terms["transaction_ref"]]
        actor = step["actor_ref"]
        plan = world.plan_actions(actor)
        receipt = trace.submit(actor, step["command_id"], step["action"], terms)
        if alias := step.get("bind_transaction_ref"):
            refs[alias] = receipt["transaction_ref"]
            aliases[receipt["transaction_ref"]] = alias
        snapshot = world.snapshot()["world"]
        assertion_state = dict(
            transactions={aliases[row["transaction_ref"]]: row for row in snapshot["transactions"]},
            resources={row["resource_ref"]: row for row in snapshot["resources"]},
        )
        for assertion in step["assertions"]:
            _require(_read_path(assertion_state, assertion["path"]) == assertion["equals"],
                     f"F29 world assertion failed at {step['command_id']}: {assertion['path']}")
        after = _observation(world, people, aliases)
        for assertion in step["observation_assertions"]:
            try:
                check_observations([assertion], before, after)
            except ValueError as error:
                failed = dict(command_id=step["command_id"], path=assertion["path"],
                              operation=assertion["op"], error=str(error))
                if assertion["op"] == "equals":
                    failed.update(expected=assertion["value"], actual=_read_path(after, assertion["path"]))
                failures.append(failed)
        result_steps.append(dict(at_s=step["at_s"], planner=plan, observations=after, **trace.commands[-1]))

    continuation = initial["after_replay"]
    _require(world.time_status()["at_s"] == continuation["retry_step_s"], "F29 retry clock mismatch")
    target = next(row for row in trace.commands if row["command"]["command_id"] == continuation["retry_command_id"])
    full_minds = {actor: world.observe_mind(actor) for actor in people}
    before_retry = _observation(world, people, aliases)
    final_state, events = world.snapshot(), world.events_after()
    save = scratch / "f29.json"
    world.save_game(save)
    restored = WorldRuntime.load_game(save)
    result = restored.submit(target["actor_ref"], target["command"])
    same = (result == target["receipt"] and restored.snapshot() == final_state and restored.events_after() == events
            and {actor: restored.observe_mind(actor) for actor in people} == full_minds)
    _require(same, "F29 save/reload/retry diverged")
    check_observations(continuation["assertions"], before_retry, _observation(restored, people, aliases))
    _require(_read_path(full_minds, ("A", "own_resources", "reserved_spirit_stones")) == 0
             and _read_path(full_minds, ("A", "own_resources", "spirit_stones")) == people["A"]["spirit_stones"],
             "F29 deposit was not released in full")
    return dict(case_id="F29", status="failed" if failures else "passed", setup=trace.commands[:2],
                replay_steps=result_steps, retry=dict(identical=same, receipt=result),
                unmet_assertions=failures, events=events)
