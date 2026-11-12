"""Deterministic P1-07 world smoke with authoritative receipts and personal scores."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .versioning import digest_json
from .world_runtime import WorldRuntime


VERSION = "npc-p1-smoke/1"


def _require(condition, reason):
    if not condition:
        raise AssertionError(reason)


def _goal(kind, subject=None):
    return dict(ref=f"goal.{kind}", kind=kind, target_ref=subject, activation=1, importance=.8,
                progress=0, status="active", deadline_s=None, precondition_refs=[], attainability=None,
                reserved_time_s=0)


def _stock(ref, owner, kind, amount, site="hall"):
    return dict(resource_ref=ref, owner_ref=owner, kind=kind, quantity=amount, site_ref=site)


def _fixture(seed, actors, goal_kinds, lots=(), *, relationships=(), research=False, locations=None, funds=20):
    return WorldRuntime(
        seed=seed, sites=["hall", "annex"],
        actors=[dict(actor_ref=actor, site_ref=(locations or {}).get(actor, "hall"),
                     age_s=100, remaining_lifespan_s=300) for actor in actors],
        resources=[*(_stock(f"wallet.{actor}", actor, "spirit_stones", funds, None) for actor in actors), *lots],
        actor_minds={actor: dict(goals=[_goal(kind)], **({"relationships": list(relationships)} if actor == "a" else {}))
                     for actor, kind in goal_kinds.items()},
        research_sites={"primer": "hall"} if research else {},
        public_research_topics=["primer"] if research else (),
    )


def _notice(world, actor, subject, claim, value):
    world.publish_mind_notice([actor], dict(ref=f"notice.{actor}.{subject}.{claim}", subject_ref=subject,
                             claim_key=claim, claim_value=value, source_ref="hall",
                             provenance="public_notice", confidence=.8))


def _known_sale(world, seller, resource, price=5):
    _notice(world, "a", resource, "trade_seller", seller)
    _notice(world, "a", resource, "reference_price_stones", price)


def _stocks(world):
    return {row["resource_ref"]: row for row in world.snapshot()["world"]["resources"]}


def _balances(world):
    return {row["owner_ref"]: row["quantity"] for row in _stocks(world).values() if row["kind"] == "spirit_stones"}


def _conserve(before, world):
    _require(world.resource_totals() == before, "resources changed in a fixed conserved case")


class Trace:
    """Record the real command, selected candidate and execution result at each step."""

    def __init__(self, world):
        self.world = world
        self.commands = []
        self.decisions = []

    def submit(self, actor, key, action, terms, *, accepted=True):
        view = self.world.observe(actor)
        command = dict(command_id=key, expected_world_revision=None,
                       action=dict(action_id=key, actor_ref=actor, observation_ref=view["observation_ref"],
                                   observed_at_s=view["at_s"], template=action, terms=terms))
        outcome = self.world.submit(actor, command)
        self.commands.append(dict(actor_ref=actor, command=command, receipt=outcome))
        _require((outcome["decision"] == "accepted") == accepted, (key, outcome))
        return outcome

    def step(self, actor, key, template, *, accepted=True):
        outcome = self.world.utility_step(actor, key)
        _require(outcome["candidate"] is not None and outcome["candidate"]["template"] == template, (key, outcome))
        _require((outcome["receipt"]["decision"] == "accepted") == accepted, (key, outcome))
        self.decisions.append(dict(actor_ref=actor, score=self.world.utility_log(actor, key), **outcome))
        return outcome

    def result(self, case_id, **payload):
        world = self.world
        snapshot = world.snapshot()
        return dict(id=case_id, actors=len(snapshot["actors"]), balances=_balances(world),
                    transactions=snapshot["world"]["transactions"], events=world.events_after(),
                    commands=self.commands, decisions=self.decisions, **payload)


def _settle_trade(trace, seller, tag):
    for actor, template, key in (
            (seller, "transaction.accept", "accept"), ("a", "time.wait", "wait"),
            ("a", "transaction.start", "start"), ("a", "trade.complete", "settle")):
        trace.step(actor, f"{tag}.{key}", template)


def _check_trade(world, seller, receipt):
    ref = receipt["transaction_ref"]
    _require(receipt["transaction_version"] == 1, "the fixed trade must settle its initial offer")
    stock = _stocks(world)[f"{ref}.delivery"]
    _require(stock["owner_ref"] == "a" and stock["quantity"] == 1, "delivery must transfer title and quantity")
    outcome = world.observe(seller)["relationship_evidence"][-1]
    _require(outcome["relationship_signal"] == "fulfilled", "seller must observe fulfilled settlement")


def _two_trade(seed):
    world = _fixture(seed, ("a", "b"), {"a": "resources", "b": "resources"},
                     [_stock("herbs", "b", "cultivation_material", 5)])
    _known_sale(world, "b", "herbs")
    totals = world.resource_totals()
    trace = Trace(world)
    trace.step("a", "trade.offer", "trade.offer")
    _settle_trade(trace, "b", "trade")
    _check_trade(world, "b", trace.decisions[-1]["receipt"])
    _conserve(totals, world)
    return trace.result("two-trade")


def _three_replan(seed):
    peers = [dict(peer_ref=ref, trust=trust, affinity=0, respect=0, favor=0, obligation=0, hostility=0,
                  updated_at_s=0) for ref, trust in (("b", .8), ("c", .2))]
    world = _fixture(seed, ("a", "b", "c"), {"a": "resources", "c": "resources"},
                     [_stock("herbs", "b", "cultivation_material", 5),
                      _stock("ore", "c", "cultivation_material", 5)], relationships=peers)
    _known_sale(world, "b", "herbs")
    _known_sale(world, "c", "ore")
    totals = world.resource_totals()
    trace = Trace(world)
    first = trace.step("a", "initial.offer", "trade.offer")
    _require(first["candidate"]["terms"]["counterparty_ref"] == "b", "first offer must use preferred seller")
    trace.submit("b", "first.decline", "transaction.decline",
                 dict(transaction_ref=first["receipt"]["transaction_ref"], expected_version=1))
    first_seller_observations = world.observe("b").get("transaction_observations", [])
    second = trace.step("a", "alternative.offer", "trade.offer")
    _require(second["candidate"]["terms"]["counterparty_ref"] == "c", "replan must change seller")
    _settle_trade(trace, "c", "alternative")
    _check_trade(world, "c", trace.decisions[-1]["receipt"])
    _require(world.observe("b").get("transaction_observations", []) == first_seller_observations,
             "first seller must not see second settlement")
    _conserve(totals, world)
    return trace.result("three-replan")


def _borrow_offer(trace, key, *, actor="a", start, deposit=5):
    return trace.submit(actor, key, "borrow.offer",
                        dict(counterparty_ref="b", item_ref="furnace", deposit_stones=deposit, return_within_s=5,
                             start_not_before_s=start, start_before_s=start + 2,
                             offer_valid_for_s=8))["transaction_ref"]


def _terms(ref, version=1):
    return dict(transaction_ref=ref, expected_version=version)


def _replay_borrow(world, ref):
    trace = Trace(world)
    receipt = trace.submit("a", "last.return", "borrow.return", _terms(ref))
    events = world.events_after()
    request = trace.commands[-1]["command"]
    _require(world.submit("a", request) == receipt and world.events_after() == events, "refund must be idempotent")
    return trace


def _five_borrow(seed, scratch):
    world = _fixture(seed, ("a", "b", "c", "d", "e"), {"d": "knowledge", "e": "cultivation"},
                     [_stock("furnace", "b", "furnace", 1),
                      _stock("ore", "c", "cultivation_material", 4)], research=True)
    trace = Trace(world)
    totals = world.resource_totals()
    refused = _borrow_offer(trace, "first.offer", start=2)
    trace.submit("b", "first.decline", "transaction.decline", _terms(refused))
    changed = _borrow_offer(trace, "counter.offer", start=2, deposit=6)
    trace.submit("b", "counter.revise", "transaction.counter",
                 dict(_terms(changed), kind="borrow", revised_terms=dict(item_ref="furnace",
                      deposit_stones=5, return_within_s=5), offer_valid_for_s=8, start_not_before_s=2, start_before_s=4))
    trace.submit("a", "counter.confirm", "transaction.accept", _terms(changed, 2))
    _require(world.observe("a")["available_resources"]["wallet.a"] == 15, "signed deposit must be held at confirmation")
    _require(not world.has_furnace_access("a", "furnace"), "reservation alone must not grant use")
    competing = _borrow_offer(trace, "competing.offer", actor="c", start=2)
    trace.submit("b", "competing.confirm", "transaction.accept", _terms(competing), accepted=False)
    _require(world.observe("c")["available_resources"]["wallet.c"] == 20, "rejected conflict must not reserve a deposit")
    trace.submit("a", "counter.cancel", "transaction.cancel", _terms(changed, 2))
    _require(world.observe("a")["available_resources"]["wallet.a"] == 20, "cancellation must release the deposit")

    timeout = _borrow_offer(trace, "timeout.offer", start=2)
    trace.submit("b", "timeout.confirm", "transaction.accept", _terms(timeout))
    trace.step("d", "research", "knowledge.research")
    trace.step("e", "practice", "cultivation.practice")
    world.advance(2)
    trace.submit("a", "timeout.start", "transaction.start", _terms(timeout))
    _require(world.has_furnace_access("a", "furnace"), "started borrow must grant use")
    world.advance(7)
    _require(not world.has_furnace_access("a", "furnace"), "the deadline must revoke access")
    _require(world.observe("a")["available_resources"]["wallet.a"] == 20, "expiration must release the deposit")

    finished = _borrow_offer(trace, "last.offer", start=8)
    trace.submit("b", "last.confirm", "transaction.accept", _terms(finished))
    world.advance(8)
    trace.submit("a", "last.start", "transaction.start", _terms(finished))
    path = scratch / "borrow.json"
    world.save_game(path)
    reloaded = WorldRuntime.load_game(path)
    world.advance(10)
    reloaded.advance(10)
    straight = _replay_borrow(world, finished)
    replay = _replay_borrow(reloaded, finished)
    _require(straight.commands == replay.commands and world.snapshot() == reloaded.snapshot()
             and world.events_after() == reloaded.events_after()
             and world.observe_mind("a") == reloaded.observe_mind("a"), "borrow replay diverged")
    trace.commands.extend(straight.commands)
    state = {row["transaction_ref"]: row for row in world.snapshot()["world"]["transactions"]}
    outcomes = [state[ref]["outcome_cause"] for ref in (refused, changed, timeout, finished)]
    _require(outcomes == ["refused", "withdrawn", "fulfillment_expired", "completed"], outcomes)
    _require(_stocks(world)["furnace"]["owner_ref"] == "b", "borrow must not transfer furnace title")
    _require(_balances(world)["a"] == 20, "original borrower balance must be restored")
    _conserve(totals, world)
    commissioned = trace.submit("d", "commission.offer", "commission.offer",
        dict(counterparty_ref="c", item_ref="ore", quantity=1, fee_stones=3, deliver_within_s=5,
             start_not_before_s=11, start_before_s=13, offer_valid_for_s=8))["transaction_ref"]
    trace.submit("c", "commission.confirm", "transaction.accept", _terms(commissioned))
    world.advance(11)
    trace.submit("d", "commission.start", "transaction.start", _terms(commissioned))
    trace.submit("c", "commission.deliver", "commission.deliver",
                 dict(_terms(commissioned), item_ref="ore", quantity=1))
    delivery = _stocks(world)[f"{commissioned}.delivery"]
    _require((delivery["owner_ref"], delivery["quantity"]) == ("d", 1), "commission delivery title mismatch")
    _require((_balances(world)["d"], _balances(world)["c"]) == (17, 23), "commission fee mismatch")
    _conserve(totals, world)
    return trace.result("five-borrow", borrow_outcomes=outcomes, save_replay_equal=True,
                        commission_ref=commissioned)


def _headless(seed, scratch):
    workers = tuple(f"npc.{i:02}" for i in range(18))
    kinds = {ref: "knowledge" if i % 2 else "cultivation" for i, ref in enumerate(workers)}
    world = _fixture(seed, ("a", "b", *workers), {"a": "resources", "b": "resources", **kinds},
                     [_stock("herbs", "b", "cultivation_material", 5)], research=True)
    _known_sale(world, "b", "herbs")
    totals = world.resource_totals()
    trace = Trace(world)
    for ref in workers:
        work = "knowledge.research" if kinds[ref] == "knowledge" else "cultivation.practice"
        trace.step(ref, "work", work)
    trace.step("a", "offer", "trade.offer")
    trace.step("b", "accept", "transaction.accept")
    path = scratch / "headless.json"
    world.save_game(path)
    reloaded = WorldRuntime.load_game(path)

    def resume(instance):
        branch = Trace(instance)
        for actor, key, template in (
                ("a", "wait", "time.wait"), ("a", "start", "transaction.start"), ("a", "settle", "trade.complete")):
            branch.step(actor, key, template)
        instance.advance(3)
        return branch

    straight, resumed = resume(world), resume(reloaded)
    _require(straight.decisions == resumed.decisions and world.snapshot() == reloaded.snapshot()
             and world.events_after() == reloaded.events_after(), "headless replay diverged")
    trace.decisions.extend(straight.decisions)
    _check_trade(world, "b", straight.decisions[-1]["receipt"])
    _conserve(totals, world)
    snapshot = world.snapshot()
    practice = sum(snapshot["actors"][ref]["practice_s"] == 3 for ref in workers)
    research = sum(snapshot["actors"][ref]["research_s"] == {"primer": 3} for ref in workers)
    minds = [world.observe_mind(ref) for ref in workers]
    _require(minds == [reloaded.observe_mind(ref) for ref in workers], "headless personal observations diverged")
    _require(all(len(mind["experience_samples"]) == 1 and mind["experience_samples"][0]["status"] == "success"
                 for mind in minds), "each worker must observe one actual completed activity")
    _require((practice, research) == (9, 9), "headless world did not complete the expected work mix")
    return trace.result("twenty-headless", practice_completed=practice, research_completed=research,
                        mind_experience=sum(len(mind["experience_samples"]) for mind in minds), save_replay_equal=True)


def hidden_stock_pair():
    """Hold the buyer's data fixed while authority stock differs behind seller visibility."""
    from .scenarios import load_scenarios

    catalog, _ = load_scenarios()
    case = next(row for row in catalog["regression"] if row["id"] == "R10")
    initial = case["initial"]
    buyer = initial["actor"]
    seller = "B"
    location = initial["location"]
    def _build_r10_world(quantity):
        world = WorldRuntime(
            seed=case["world_seed"], sites=[location],
            actors=[dict(actor_ref=actor, site_ref=location, age_s=100, remaining_lifespan_s=500)
                    for actor in initial["actors"]],
            resources=[*(_stock(f"wallet.{actor}", actor, "spirit_stones", person["spirit_stones"], None)
                         for actor, person in initial["actors"].items()),
                       _stock("herbs", seller, "cultivation_material", quantity, location)],
            actor_minds={buyer: {"goals": [_goal("resources")]}},
        )
        world.publish_mind_notice([buyer], dict(ref="visible.seller", subject_ref="herbs", claim_key="trade_seller",
                                  claim_value=seller, source_ref=location, provenance="public_notice", confidence=.8))
        world.advance(initial["at_s"])
        return world

    results = []
    for quantity in (3, 0):
        world = _build_r10_world(quantity)
        trace = Trace(world)
        plan = world.plan_actions(buyer)
        score = world.score_actions(buyer)
        observation = world.observe_mind(buyer)
        _require(any(c["template"] == "trade.inquire" for c in plan["candidates"]),
                 "R10: planner must expose trade.inquire candidate")
        offer = trace.step(buyer, "offer", "trade.offer")
        before = world.snapshot()
        outcome = trace.submit(seller, "confirm", "transaction.accept", _terms(offer["receipt"]["transaction_ref"]),
                               accepted=quantity > 0)
        if quantity == 0:
            _require(outcome["event_refs"] == [] and world.snapshot() == before,
                     (outcome, "unfunded stock confirmation must be atomic"))

        # Independent inquiry branch from identical starting state
        inquire_world = _build_r10_world(quantity)
        inquire_trace = Trace(inquire_world)
        inquire_receipt = inquire_trace.submit(buyer, "inquire", "trade.inquire",
                                               {"counterparty_ref": seller, "item_ref": "herbs"})
        inquire_event = inquire_world.events_after()[-1]
        buyer_beliefs = inquire_world.observe_mind(buyer)["beliefs"]
        supply_claims = [b for b in buyer_beliefs if b["claim_key"] == "supply_available"]
        _require(len(supply_claims) == 1 and supply_claims[0]["claim_value"] is (quantity > 0),
                 f"R10 inquiry belief mismatch: {supply_claims}")
        third_party = next(a for a in initial["actors"] if a not in {buyer, seller})
        _require(not any(b["claim_key"] == "supply_available" for b in inquire_world.observe_mind(third_party)["beliefs"]),
                 "R10 inquiry leaked to third party")
        results.append(dict(hidden_stock=quantity, planner=plan, mind=observation, score=score, offer=offer,
                            confirmation=outcome,
                            inquiry=dict(receipt=inquire_receipt, outcome=inquire_event["data"]["outcome"],
                                         claim_value=supply_claims[0]["claim_value"]),
                            owner_stones_after=world.observe_mind(buyer)["own_resources"]["spirit_stones"],
                            events=world.events_after()))
    for field in ("planner", "mind", "score", "offer"):
        _require(results[0][field] == results[1][field], f"R10 hidden stock leaked through {field}")
    _require(results[0]["inquiry"]["outcome"] == "supply_available"
             and results[1]["inquiry"]["outcome"] == "supply_unavailable",
             "R10 inquiry outcomes did not match hidden stock availability")
    return dict(case_id="R10", world_seed=case["world_seed"], status="passed",
                unexecuted=[], worlds=results)


def extreme_profiles(seed):
    """Run rule scoring over actual mind profiles at all-zero and upper bounds."""
    from math import isfinite
    from .actor_mind import DEFINITIONS

    rows = []
    for value in (0, 100):
        profile = {field: dict.fromkeys(DEFINITIONS[definition]["required"], value)
                   for field, definition in (("personality", "personality"), ("values", "values"))}
        world = WorldRuntime(seed=seed, actors=[dict(actor_ref="a", site_ref="hall", age_s=100,
                             remaining_lifespan_s=300), dict(actor_ref="b", site_ref="hall", age_s=100,
                             remaining_lifespan_s=300)], sites=["hall"], resources=[],
                             actor_minds={"a": dict(profile, goals=[_goal("cultivation")])})
        observation = world.observe_mind("a")
        _require(all(observation[field] == profile[field] for field in profile), "raw extremes changed in projection")
        score = world.score_actions("a")
        _require(bool(score["scores"]) and all(isfinite(item) for row in score["scores"]
                 for item in (*row["components"].values(), row["U0"], row["A"], row["runtime"])),
                 "raw extreme data produced nonfinite scores")
        expected = 0.1
        _require(all(abs(weight - expected) < 1e-12 for row in score["scores"]
                     for weight in row["details"]["values"]["weights"].values()),
                 "equal raw values must produce ten equal shares")
        rows.append(dict(raw_value=value, score=score))
    return rows


def golden_utility_check():
    """Verify the P1-05 hand-calculated golden samples with exact decimal tolerance."""
    from decimal import Decimal
    from .utility import combine_scores

    cases = [
        ("known_proposal", dict(V=0.40, D=0.50, P=0.20, R=0.10, C=0.25, B=0.10, H=0.02, F=0.01),
         Decimal("0.2675"), Decimal("0.2475"), Decimal("0.2575")),
        ("continue_route", dict(V=0.0, D=0.0, P=0.0, R=0.0, C=0.20, B=0.0, H=0.025, F=0.002),
         Decimal("-0.030"), Decimal("-0.030"), Decimal("-0.007")),
        ("switch_route", dict(V=0.0, D=0.0, P=0.0, R=0.0, C=0.10, B=0.0, H=0.0, F=0.010),
         Decimal("-0.015"), Decimal("-0.015"), Decimal("-0.025")),
    ]
    rows = []
    for name, comps, u0_exp, a_exp, run_exp in cases:
        out = combine_scores(comps)
        _require(abs(out["U0"] - float(u0_exp)) < 1e-12
                 and abs(out["A"] - float(a_exp)) < 1e-12
                 and abs(out["runtime"] - float(run_exp)) < 1e-12,
                 f"golden sample mismatch for {name}: {out}")
        rows.append(dict(name=name, U0=out["U0"], A=out["A"], runtime=out["runtime"], status="passed"))
    return dict(status="passed", samples=rows)


def _twenty_person_minimal_world(seed, scratch, *, cross_process=True):
    """Run the complete V1.2 §11.2 20-actor, 3-site minimal cultivation world."""
    from .p1_minimal_world import run_twenty_person_minimal_world

    return run_twenty_person_minimal_world(seed=seed, scratch=scratch, cross_process=cross_process)


def _run_r01_r03_contract_tests():
    """Actually execute R01-R03 contract regression tests instead of hardcoding passed."""
    import unittest

    targets = {
        "R01": "tests.test_world_semantics.SemanticContractTest.test_reg_01_cooperation_cannot_reserve_unrelated_furnace",
        "R02": "tests.test_world_semantics.SemanticContractTest.test_reg_02_escrow_cannot_first_bind_at_start",
        "R03": "tests.test_world_semantics.SemanticContractTest.test_reserved_furnace_only_becomes_usable_during_actual_execution",
    }
    loader = unittest.TestLoader()
    results = {}
    for cid, dotted in targets.items():
        suite = loader.loadTestsFromName(dotted)
        res = unittest.TestResult()
        suite.run(res)
        ok = res.testsRun == 1 and res.wasSuccessful()
        results[cid] = dict(
            status="passed" if ok else "failed",
            tests_run=res.testsRun,
            failures=len(res.failures),
            errors=len(res.errors),
            evidence=f"live_unittest / {dotted}",
        )
    return results


def _evaluate_f34_from_f29(f29):
    """Independently register F34 from F29's real after_replay evidence without duplicating experience logic."""
    last_obs = f29["replay_steps"][-1]["observations"]["A"]
    exp_matches = [
        row for row in last_obs["experience"]
        if row.get("transaction_ref") == "loan.c" and row.get("cause") == "completed"
    ]
    rel_matches = [
        row for row in last_obs["relationships"]["C"]
        if row.get("transaction_ref") == "loan.c" and row.get("kind") == "completed"
    ]
    checks = dict(
        experience_count_is_one=len(exp_matches) == 1,
        retry_no_duplicate_experience=bool(f29["retry"]["identical"]),
        relationship_no_duplicate_change=len(rel_matches) == 1 and bool(f29["retry"]["identical"]),
        goal_completed_once=last_obs["goals"]["goal.borrow"]["status"] == "completed" and bool(f29["retry"]["identical"]),
        personality_and_values_unchanged=f29["status"] == "passed" and f29["unmet_assertions"] == [],
    )
    ok = all(checks.values())
    return dict(
        case_id="F34",
        status="passed" if ok else "failed",
        checks=checks,
        evidence="g0_gate.json / f29.retry",
    )


def _check_smoke_save_requirements(worlds, minimal_world):
    """Explicitly check save_replay_equal without defaulting missing keys to True."""
    no_save_required = {"two-trade", "three-replan"}
    same_proc_required = {"five-borrow", "twenty-headless"}
    divergences = 0
    details = {}
    for row in worlds:
        wid = row.get("id")
        if wid in no_save_required:
            details[wid] = "not_required"
        elif wid in same_proc_required:
            if row.get("save_replay_equal") is True:
                details[wid] = "passed"
            else:
                details[wid] = "failed"
                divergences += 1
        else:
            details[wid] = "failed_unknown_world"
            divergences += 1
    if (minimal_world.get("save_replay_equal") is True
            and minimal_world.get("cross_process_save_replay_equal") is True):
        details["twenty-minimal-world"] = "passed"
    else:
        details["twenty-minimal-world"] = "failed"
        divergences += 1
    return divergences, details


def _check_minimal_world_config(mw):
    inv = mw.get("investigation_audit", {})
    alt = mw.get("alt_furnace_fulfillment", {})
    res_audit = mw.get("resource_audit", {})
    site_acts = mw.get("site_activities", {})
    checks = dict(
        actor_count_20=mw.get("actors") == 20,
        site_count_3_with_real_activity=(
            len(mw.get("sites", ())) == 3
            and set(mw.get("sites_used", ())) == set(mw.get("sites", ()))
            and all(site_acts.get(s, 0) > 0 for s in mw.get("sites", ()))
            and len(mw.get("travel_records", ())) >= 1
            and all(tr.get("origin") and tr.get("destination") and tr["origin"] != tr["destination"]
                    for tr in mw.get("travel_records", ()))
        ),
        traits_values_valid=mw.get("traits_values_valid") is True,
        unique_20_personality_values=mw.get("unique_personality_value_profiles") == 20,
        morality_diversity=mw.get("unique_morality_profiles", 0) >= 10,
        min_2_goals_per_actor=mw.get("min_goals_per_actor", 0) >= 2,
        initial_dual_goal_all_valid=mw.get("initial_dual_goal_all_valid") is True,
        dual_goal_contrast_passed=mw.get("dual_goal_contrast_passed") is True,
        epistemic_diversity=mw.get("unique_belief_sets", 0) >= 5,
        shared_alchemy_facility=len(mw.get("shared_furnaces", ())) >= 1,
        real_resource_competition=(
            mw.get("resource_competition", {}).get("material_conflict_rejected") is True
            and mw.get("resource_competition", {}).get("furnace_conflict_rejected") is True
            and mw.get("resource_competition", {}).get("cancel_released") is True
        ),
        autonomous_investigation_executed=(
            inv.get("inv_15_executed") is True
            and inv.get("investigation_event_count", 0) >= 1
            and inv.get("npc15_outcome") == "verified"
            and inv.get("npc15_belief_updated") is True
            and inv.get("private_result_leaked_to_others") is False
            and inv.get("post_investigation_score_recomputed") is True
            and "knowledge.investigate" in mw.get("action_templates_observed", ())
        ),
        alt_furnace_fulfilled=(
            alt.get("final_phase") == "settled"
            and alt.get("outcome_cause") == "completed"
            and mw.get("blockage_recoveries", {}).get("facility_conflict_alt_settled") is True
        ),
        resource_conservation_verified=(
            res_audit.get("totals_conserved") is True
            and res_audit.get("dangling_reservations") == 0
        ),
        all_20_actors_decided=mw.get("all_actors_decided") is True,
        same_process_save_ok=mw.get("save_replay_equal") is True,
        cross_process_save_ok=mw.get("cross_process_save_replay_equal") is True,
    )
    return dict(status="passed" if all(checks.values()) else "failed", checks=checks)


def _audit_authority_violations(smoke, minimal_world, f24, f27, f28, f29, regressions, save_divergences):
    """Compute real authority violation counters separately from high-level validation_check_failures."""
    from .domain import load_domain
    from .world_events import EVENT_SCHEMA, validate_authority_event

    domain, _ = load_domain()
    invalid_events = 0
    invalid_actor_refs = 0
    duplicate_settlements = 0

    # 1. Full schema & authority validation on every event of the 20-person minimal world
    mw_snap = minimal_world.get("snapshot") or {}
    mw_world = mw_snap.get("world") or {}
    mw_actors = set(mw_world.get("actor_refs", ()))
    mw_owners = mw_actors | {row["owner_ref"] for row in mw_world.get("collective_owners", ())}
    mw_sites = set(mw_snap.get("site_refs", ()))
    mw_events = minimal_world.get("events", ())
    if [ev.get("sequence") for ev in mw_events] != list(range(1, len(mw_events) + 1)):
        invalid_events += 1
    for ev in mw_events:
        if any(ref not in mw_actors for ref in ev.get("actor_refs", ())):
            invalid_actor_refs += 1
        try:
            validate_authority_event(
                domain, ev, actors=mw_actors, owners=mw_owners, sites=mw_sites,
                identity=dict(event_ref=ev.get("event_ref"), sequence=ev.get("sequence"), at_s=ev.get("at_s")),
            )
        except Exception:
            invalid_events += 1

    # 2. Envelope & duplicate-settlement checks across all smoke, minimal-world, and replay event streams
    event_sets = [w.get("events", []) for w in smoke["worlds"]] + [mw_events, f29.get("events", [])]
    for events in event_sets:
        if [ev.get("sequence") for ev in events] != list(range(1, len(events) + 1)):
            invalid_events += 1
        settled_txs = set()
        for ev in events:
            if ev.get("schema_version") != EVENT_SCHEMA or ev.get("result") != "applied":
                invalid_events += 1
            if ev.get("kind") == "transaction_transition":
                tx = ev["data"]["transaction"]
                ev_name = ev["data"]["event"]["transaction_event"]["event"]
                if ev_name == "settle":
                    ref = tx["transaction_ref"]
                    if ref in settled_txs:
                        duplicate_settlements += 1
                    settled_txs.add(ref)

    # 3. Real resource conservation audit (totals, dangling reservations, ownership, F28 totals)
    resource_violations = 0
    res_audit = minimal_world.get("resource_audit", {})
    if not res_audit.get("totals_conserved"):
        resource_violations += 1
    resource_violations += int(res_audit.get("dangling_reservations", 0))
    if res_audit.get("alt_furnace_owner") != "npc.04" or res_audit.get("shared_furnace_owner") != "npc.03":
        resource_violations += 1
    for combo in f28.get("combinations", {}).values():
        if sum(combo.get("received_materials", {}).values()) != 3:
            resource_violations += 1

    # 4. Real information leak audit (minimal-world private investigation, R10 pre-decision view, F27-label diff)
    info_leaks = 0
    if minimal_world.get("investigation_audit", {}).get("private_result_leaked_to_others") is True:
        info_leaks += 1
    r10_worlds = regressions.get("R10", {}).get("worlds", [])
    if len(r10_worlds) == 2:
        for field in ("planner", "mind", "score", "offer"):
            if r10_worlds[0].get(field) != r10_worlds[1].get(field):
                info_leaks += 1
    if f27.get("F27-label", {}).get("max_score_diff", 0.0) > 1e-12:
        info_leaks += 1

    authority_violations = (
        invalid_events + invalid_actor_refs + resource_violations
        + duplicate_settlements + info_leaks + save_divergences
    )

    # 5. Track high-level validation check failures separately (never disguised as authority violations)
    validation_check_failures = sum(1 for item in (f24, f28, f29) if item.get("status") != "passed")
    validation_check_failures += sum(1 for item in f27.values() if item.get("status") != "passed")
    validation_check_failures += sum(1 for item in regressions.values() if item.get("status") != "passed")

    return dict(
        authority_violation_count=authority_violations,
        invalid_event_count=invalid_events,
        invalid_actor_reference_count=invalid_actor_refs,
        resource_conservation_violation_count=resource_violations,
        duplicate_settlement_count=duplicate_settlements,
        information_leak_count=info_leaks,
        save_replay_divergence_count=save_divergences,
        validation_check_failures=validation_check_failures,
    )


def run_g0_gate(seed, scratch):
    """Execute the full G0 gate (smoke, 20-actor 3-site world + cross-process, extremes, golden, R01-R17, F24/27/28/29/34)."""
    from .p1_f24 import run_f24_acceptance
    from .p1_f27 import replay_f27
    from .p1_f28 import replay_f28
    from .p1_f29 import replay_f29
    from .p1_regressions import run_frozen_regressions

    r01_r03 = _run_r01_r03_contract_tests()
    smoke = run_smoke("all", seed, scratch)
    minimal_world = _twenty_person_minimal_world(seed, scratch, cross_process=True)
    minimal_world_check = _check_minimal_world_config(minimal_world)
    extremes = extreme_profiles(seed)
    golden = golden_utility_check()
    f24 = run_f24_acceptance(scratch)
    f27 = replay_f27()
    f28 = replay_f28(scratch)
    f29 = replay_f29(scratch)
    f34 = _evaluate_f34_from_f29(f29)
    regressions = run_frozen_regressions(scratch)

    save_divergences, save_details = _check_smoke_save_requirements(smoke["worlds"], minimal_world)
    violations = _audit_authority_violations(
        smoke, minimal_world, f24, f27, f28, f29, regressions, save_divergences
    )

    g0_cases = {
        "regression": {
            **r01_r03,
            **{cid: {"status": row["status"], "world_seed": row["world_seed"], "evidence": f"g0_gate.json / regressions.{cid}"}
               for cid, row in regressions.items()},
        },
        "pending": {
            "F24": {"status": f24["status"], "evidence": "g0_gate.json / f24"},
            "F27-means": {"status": f27["F27-means"]["status"], "evidence": "g0_gate.json / f27.F27-means"},
            "F27-rule": {"status": f27["F27-rule"]["status"], "evidence": "g0_gate.json / f27.F27-rule"},
            "F27-label": {"status": f27["F27-label"]["status"], "evidence": "g0_gate.json / f27.F27-label"},
            "F28": {"status": f28["status"], "scope": "propose_remedy_only", "evidence": "g0_gate.json / f28"},
            "F29": {"status": f29["status"], "evidence": "g0_gate.json / f29"},
            "F34": {"status": f34["status"], "evidence": f34["evidence"]},
        },
    }
    all_passed = (
        len(smoke["worlds"]) == 4
        and save_divergences == 0
        and minimal_world_check["status"] == "passed"
        and len(extremes) == 2
        and golden["status"] == "passed"
        and all(item["status"] == "passed" for item in g0_cases["regression"].values())
        and all(item["status"] == "passed" for item in g0_cases["pending"].values())
        and all(count == 0 for count in violations.values())
    )
    return dict(
        schema_version=VERSION,
        suite="g0",
        world_seed=seed,
        authorizes_formal_training=all_passed,
        g0_cases=g0_cases,
        minimal_world_config_check=minimal_world_check,
        save_requirements=save_details,
        authority_violations=violations,
        smoke=smoke,
        minimal_world_20=minimal_world,
        extremes=extremes,
        golden=golden,
        f24=f24,
        f27=f27,
        f28=f28,
        f29=f29,
        f34=f34,
        regressions=regressions,
    )


def run_smoke(suite, seed, scratch):
    """Run fixed fixtures and return authoritative, audit-ready evidence for each world."""
    if suite == "g0":
        return run_g0_gate(seed, scratch)
    if suite not in ("fixed", "headless", "all"):
        raise ValueError("unknown P1-07 smoke suite")
    worlds = []
    if suite in ("fixed", "all"):
        worlds.extend((_two_trade(seed), _three_replan(seed), _five_borrow(seed, scratch)))
    if suite in ("headless", "all"):
        worlds.append(_headless(seed, scratch))
    return dict(schema_version=VERSION, suite=suite, world_seed=seed,
                authorizes_formal_training=False, worlds=worlds, worlds_sha256=digest_json(worlds))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("fixed", "headless", "all", "g0"), default="all")
    parser.add_argument("--seed", type=int, default=17)
    args = parser.parse_args()
    with TemporaryDirectory(dir=Path.cwd(), prefix="p1-smoke-") as tmp:
        print(json.dumps(run_smoke(args.suite, args.seed, Path(tmp)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
