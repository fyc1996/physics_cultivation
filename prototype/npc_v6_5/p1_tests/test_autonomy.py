from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from npc_training.world_runtime import WorldRuntime
from p1_tests.test_transactions import command


def goal(kind, target=None, ref=None, importance=.8):
    return dict(ref=ref or kind, kind=kind, target_ref=target, activation=1,
                importance=importance, progress=0, status="active", deadline_s=None,
                precondition_refs=[], attainability=None, reserved_time_s=0)


def fact(ref, subject, key, value, source="hall"):
    return dict(ref=ref, subject_ref=subject, claim_key=key, claim_value=value, source_ref=source,
                provenance="public_notice", confidence=.8)


def scenario(*, goals=(), seller_goals=(), extra=(), funds=20, relationships=(), other_site="hall",
             topics=None, public_topics=("primer", "secret-book")):
    actors = [dict(actor_ref=actor, site_ref=other_site if actor == "c" else "hall",
                   age_s=10, remaining_lifespan_s=300) for actor in ("a", "b", "c", "d")]
    resources = [dict(resource_ref=f"wallet.{actor}", owner_ref=actor, kind="spirit_stones",
                      quantity=funds if actor == "a" else 20, site_ref=None) for actor in ("a", "b", "c", "d")]
    resources += [dict(resource_ref="herbs", owner_ref="b", kind="cultivation_material", quantity=10, site_ref="hall"),
                  dict(resource_ref="ore", owner_ref="c", kind="cultivation_material", quantity=10, site_ref="hall"),
                  dict(resource_ref="furnace", owner_ref="b", kind="furnace", quantity=1, site_ref="hall")]
    return WorldRuntime(actors=actors, sites=["hall", "annex"], resources=[*resources, *extra],
                        research_sites=topics or {"primer": "hall", "secret-book": "annex"},
                        public_research_topics=public_topics,
                        travel_routes={("hall", "annex"): 3}, cooperation_goals={"joint": 2},
                        actor_minds={"a": dict(goals=list(goals), relationships=list(relationships)),
                                     "b": dict(goals=list(seller_goals))})


def options(world, actor="a", template=None):
    rows = world.plan_actions(actor)["candidates"]
    return [row for row in rows if template is None or row["template"] == template]


def run_choice(test, world, actor, template, key):
    batch = world.plan_actions(actor)
    candidate = next(row for row in batch["candidates"] if row["template"] == template and row["can_execute"])
    receipt = world.submit_candidate(actor, batch["observation_ref"], candidate["candidate_id"], key)
    test.assertEqual(receipt["decision"], "accepted", receipt)
    return receipt


def disclose_trade(world, item, seller, price=4):
    world.publish_mind_notice(["a"], fact(f"{item}.seller", item, "trade_seller", seller))
    world.publish_mind_notice(["a"], fact(f"{item}.price", item, "reference_price_stones", price))


class AutonomousPlannerTest(TestCase):
    def test_real_research_wait_and_resume_through_world(self):
        sim = scenario(goals=[goal("knowledge", "primer", importance=.95), goal("cultivation")])
        with patch.object(sim, "snapshot", side_effect=AssertionError("planner must never read the global snapshot")):
            initial = sim.plan_actions("a")
            self.assertTrue(options(sim, template="knowledge.research")[0]["can_execute"])
            result = sim.autonomous_step("a", "research")
            self.assertEqual(result["candidate"]["template"], "knowledge.research")
            self.assertEqual(result["receipt"]["decision"], "accepted")
            self.assertNotEqual(sim.plan_actions("a")["observation_ref"], initial["observation_ref"])
            self.assertFalse(options(sim, template="cultivation.practice")[0]["can_execute"])
            progress = sim.autonomous_step("a", "continue")
            self.assertEqual(progress["candidate"]["intent"], "continue")
            self.assertEqual(len(sim.observe("a")["activity_results"]), 1)
            self.assertEqual(sim.autonomous_step("a", "next-goal")["candidate"]["template"], "cultivation.practice")

    def test_double_world_unknown_market_changes_no_candidates(self):
        left, right = scenario(goals=[goal("resources")]), scenario(goals=[goal("resources")], other_site="annex", extra=[
            dict(resource_ref="hidden", owner_ref="c", kind="cultivation_material", quantity=99, site_ref="annex")])
        self.assertEqual(left.observe_mind("a"), right.observe_mind("a"))
        self.assertEqual(left.plan_actions("a"), right.plan_actions("a"))
        self.assertFalse(options(right, template="trade.offer"))
        for sim in (left, right):
            disclose_trade(sim, "ore", "c")
        self.assertEqual(left.plan_actions("a"), right.plan_actions("a"))
        offer = options(right, template="trade.offer")[0]
        self.assertTrue(offer["can_propose"] and offer["can_execute"] and offer["may_fail"])
        result = right.autonomous_step("a", "market")
        self.assertEqual(result["receipt"]["decision"], "rejected")
        self.assertEqual(left.autonomous_step("a", "market")["receipt"]["decision"], "accepted")

    def test_relationship_order_and_replan_after_real_decline(self):
        rel = [dict(peer_ref=peer, trust=trust, affinity=0, respect=0, favor=0, obligation=0, hostility=0,
                    updated_at_s=0) for peer, trust in (("b", .8), ("c", .2))]
        sim = scenario(goals=[goal("resources")], relationships=rel)
        disclose_trade(sim, "ore", "c")
        disclose_trade(sim, "herbs", "b")
        self.assertEqual(options(sim, template="trade.offer")[0]["terms"]["counterparty_ref"], "b")
        sim.autonomous_step("a", "offer")
        self.assertTrue(options(sim, "b", "transaction.decline")[0]["can_execute"])
        run_choice(self, sim, "b", "transaction.decline", "decline")
        offers = options(sim, template="trade.offer")
        self.assertTrue(offers)
        self.assertEqual({row["terms"]["counterparty_ref"] for row in offers}, {"c"})
        self.assertEqual(sim.autonomous_step("a", "alternate")["receipt"]["decision"], "accepted")

    def test_trade_uses_inventory_and_real_settlement(self):
        sim = scenario(goals=[goal("resources")], seller_goals=[goal("resources")])
        disclose_trade(sim, "herbs", "b")
        run_choice(self, sim, "a", "trade.offer", "offer")
        self.assertTrue(options(sim, "b", "transaction.accept")[0]["can_execute"])
        run_choice(self, sim, "b", "transaction.accept", "accept")
        start = options(sim, "a", "transaction.start")[0]
        self.assertFalse(start["can_execute"])
        run_choice(self, sim, "a", "time.wait", "wait-start")
        run_choice(self, sim, "a", "transaction.start", "start")
        run_choice(self, sim, "a", "trade.complete", "complete")
        self.assertEqual(sim.observe_mind("a")["own_resources"]["materials"][0]["available_quantity"], 1)
        sim.validate_integrity()

    def test_unfunded_offer_is_visible_but_not_executable_and_wait_survives(self):
        sim = scenario(goals=[goal("resources")], funds=0)
        disclose_trade(sim, "herbs", "b")
        offer = options(sim, template="trade.offer")[0]
        self.assertTrue(offer["can_propose"])
        self.assertFalse(offer["can_execute"])
        self.assertTrue(options(sim, template="time.wait")[0]["can_execute"])
        self.assertLessEqual(len(options(sim)), 16)

    def test_observation_binding_stale_and_forged_candidates(self):
        sim = scenario(goals=[goal("cultivation")])
        batch = sim.plan_actions("a")
        choice = batch["candidates"][0]
        before = sim.events_after()
        with self.assertRaises(ValueError):
            sim.submit_candidate("a", batch["observation_ref"], "unknown", "forged")
        self.assertEqual(sim.events_after(), before)
        sim.advance(1)
        with self.assertRaises(ValueError):
            sim.submit_candidate("a", batch["observation_ref"], choice["candidate_id"], "stale")
        self.assertEqual(sim.events_after(), before)

    def test_route_comes_from_visible_claim_and_arrival_unlocks_research(self):
        sim = scenario(goals=[goal("knowledge")])
        self.assertFalse(options(sim, template="travel.depart"))
        sim.publish_mind_notice(["a"], fact("known-route", "annex", "travel_seconds", 3))
        run_choice(self, sim, "a", "travel.depart", "travel")
        sim.advance(3)
        self.assertEqual(sim.observe("a")["actor"]["site_ref"], "annex")
        self.assertEqual(options(sim, template="knowledge.research")[0]["terms"]["subject_ref"], "secret-book")


    def test_each_transaction_family_reaches_real_terminal_state(self):
        for kind, claim, subject, goal_kind, finish, finisher in (
                ("borrow", "borrow_lender", "furnace", "cultivation", "borrow.return", "a"),
                ("commission", "commission_worker", "herbs", "duty", "commission.deliver", "b"),
                ("cooperation", "cooperation_partner", "joint", "relationships", "cooperation.complete", "a")):
            with self.subTest(kind=kind):
                sim = scenario(goals=[goal(goal_kind)], seller_goals=[goal(goal_kind)])
                sim.publish_mind_notice(["a"], fact("known", subject, claim, "b"))
                run_choice(self, sim, "a", f"{kind}.offer", "offer")
                run_choice(self, sim, "b", "transaction.accept", "accept")
                run_choice(self, sim, "a", "time.wait", "wait")
                run_choice(self, sim, "a", "transaction.start", "start")
                if kind == "cooperation":
                    sim.advance(3)
                    run_choice(self, sim, "a", "cooperation.progress", "a-work")
                    run_choice(self, sim, "b", "cooperation.progress", "b-work")
                run_choice(self, sim, finisher, finish, "finish")
                self.assertEqual(sim.observe("a")["transactions"][0]["phase"], "settled")
                sim.validate_integrity()

    def test_seller_stock_and_buyer_own_funds_drive_reply_and_counteroffer(self):
        sim = scenario(goals=[goal("resources")], seller_goals=[goal("resources")], funds=3)
        disclose_trade(sim, "herbs", "b", 3)
        run_choice(self, sim, "a", "trade.offer", "offer")
        run_choice(self, sim, "b", "transaction.counter", "ask-more")
        before = options(sim, "a", "transaction.accept")[0]
        self.assertFalse(before["can_execute"])
        self.assertIn("insufficient_own_stones", before["blocked_by"])
        result = sim.autonomous_step("a", "lower-price")
        self.assertEqual(result["candidate"]["template"], "transaction.counter")
        self.assertEqual(result["receipt"]["decision"], "accepted")
        self.assertEqual(sim.observe("b")["transactions"][0]["terms"]["price_stones"], 3)
        sim.change_resources("consume", [dict(operation="consume", resource_ref="herbs", owner_ref="b", quantity=10)])
        seller = options(sim, "b", "transaction.accept")[0]
        self.assertFalse(seller["can_execute"])
        self.assertIn("insufficient_own_material", seller["blocked_by"])
        self.assertEqual(sim.autonomous_step("b", "decline")["candidate"]["template"], "transaction.decline")

    def test_future_reservation_blocks_overlapping_work_before_it_starts(self):
        sim = scenario(goals=[goal("relationships"), goal("knowledge", "primer")], seller_goals=[goal("relationships")])
        sim.publish_mind_notice(["a"], fact("cooperation", "joint", "cooperation_partner", "b"))
        run_choice(self, sim, "a", "cooperation.offer", "offer")
        run_choice(self, sim, "b", "transaction.accept", "accept")
        self.assertIn("own_time_reserved", options(sim, "a", "knowledge.research")[0]["blocked_by"])
        self.assertTrue(options(sim, "a", "time.wait")[0]["can_execute"])

    def test_goal_coverage_fairness_and_candidate_budget(self):
        sim = scenario(goals=[goal("resources", importance=.9), goal("cultivation", importance=.6)])
        for i in range(20):
            ref = f"extra.{i}"
            sim.change_resources(f"gen.{i}", [dict(operation="generate", resource_ref=ref, owner_ref="b",
                         kind="cultivation_material", quantity=2, site_ref="hall")])
            disclose_trade(sim, ref, "b")
        choices = options(sim)
        self.assertEqual(len(choices), 16)
        self.assertIn("cultivation.practice", [row["template"] for row in choices])
        self.assertIn("time.wait", [row["template"] for row in choices])
        self.assertEqual(len({row["candidate_id"] for row in choices}), 16)

    def test_same_step_is_idempotent_and_rejected_proposal_varies_afterward(self):
        sim = scenario(goals=[goal("resources")], other_site="annex")
        disclose_trade(sim, "ore", "c")
        result = sim.autonomous_step("a", "unreachable")
        self.assertEqual(result["receipt"]["decision"], "rejected")
        self.assertEqual(sim.autonomous_step("a", "unreachable"), result)
        disclose_trade(sim, "herbs", "b")
        sim.advance(1)
        self.assertEqual({row["terms"]["counterparty_ref"] for row in options(sim, template="trade.offer")}, {"b"})
        next_result = sim.autonomous_step("a", "try-other")
        self.assertEqual(next_result["receipt"]["decision"], "accepted")
        before = sim.events_after()
        self.assertEqual(sim.autonomous_step("a", "try-other"), next_result)
        self.assertEqual(sim.events_after(), before)

    def test_candidate_transaction_references_are_local_and_replay_is_stable(self):
        sim = scenario(goals=[goal("resources")])
        disclose_trade(sim, "herbs", "b")
        run_choice(self, sim, "a", "trade.offer", "offer")
        batch = sim.plan_actions("b")
        choice = next(row for row in batch["candidates"] if row["template"] == "transaction.accept")
        self.assertEqual(choice["terms"]["transaction_ref"], "commitment.1")
        self.assertNotIn("tx.1", repr(batch))
        receipt = sim.submit_candidate("b", batch["observation_ref"], choice["candidate_id"], "accept")
        self.assertEqual(receipt["decision"], "accepted")
        previous = sim.events_after()
        self.assertEqual(sim.submit_candidate("b", batch["observation_ref"], choice["candidate_id"], "accept"), receipt)
        self.assertEqual(sim.events_after(), previous)


    def test_two_agents_complete_trade_using_only_autonomous_steps(self):
        sim = scenario(goals=[goal("resources")], seller_goals=[goal("resources")])
        disclose_trade(sim, "herbs", "b")
        expected = (("a", "trade.offer"), ("b", "transaction.accept"), ("a", "time.wait"),
                    ("a", "transaction.start"), ("a", "trade.complete"))
        with patch.object(sim, "snapshot", side_effect=AssertionError("global snapshot accessed")):
            for index, (actor, action) in enumerate(expected):
                step = sim.autonomous_step(actor, f"auto.{index}")
                self.assertEqual(step["candidate"]["template"], action, step)
                self.assertEqual(step["receipt"]["decision"], "accepted", step)
            self.assertEqual(sim.observe_mind("a")["own_resources"]["spirit_stones"], 16)
            self.assertEqual(sim.observe_mind("b")["own_resources"]["spirit_stones"], 24)
            self.assertEqual(sim.observe("a")["transactions"][0]["phase"], "settled")
        sim.validate_integrity()

    def test_hidden_transaction_number_preserves_visible_offer_and_reply(self):
        left, right = scenario(goals=[goal("resources")]), scenario(goals=[goal("resources")])
        hidden = dict(counterparty_ref="d", goal_ref="joint", activity_s=4, lead_share=.5,
                      start_not_before_s=1, start_before_s=4, offer_valid_for_s=5)
        queued = right.submit("c", command(right, "c", "cooperation.offer", hidden, "hidden"))
        self.assertEqual(queued["decision"], "accepted")
        for sim in (left, right):
            disclose_trade(sim, "herbs", "b")
        self.assertEqual(left.plan_actions("a"), right.plan_actions("a"))
        for sim in (left, right):
            run_choice(self, sim, "a", "trade.offer", "offer")
        self.assertEqual(left.plan_actions("b"), right.plan_actions("b"))
        self.assertEqual(left.plan_actions("a"), right.plan_actions("a"))

    def test_generation_consumes_observe_mind_goals_and_filters_unrelated_subject(self):
        sim = scenario()
        disclose_trade(sim, "herbs", "b")
        disclose_trade(sim, "ore", "c")
        sim.set_mind_goals("a", [goal("resources", "herbs")])
        offers = options(sim, template="trade.offer")
        self.assertEqual({offer["terms"]["item_ref"] for offer in offers}, {"herbs"})
        self.assertEqual({offer["terms"]["price_stones"] for offer in offers}, {3, 4})
        mind = dict(sim.observe_mind("a"), goals=[])
        with patch.object(sim, "observe_mind", return_value=mind):
            self.assertEqual([c["template"] for c in options(sim)], ["time.wait"])


    def test_r01_lender_checks_owned_furnace_before_accepting_and_after_transfer(self):
        sim = scenario(goals=[goal("cultivation")])
        sim.publish_mind_notice(["a"], fact("lender", "furnace", "borrow_lender", "b"))
        run_choice(self, sim, "a", "borrow.offer", "borrow")
        self.assertTrue(options(sim, "b", "transaction.accept")[0]["can_execute"])
        self.assertEqual(sim.observe_planning("b")["available_facilities"], {"stock:furnace": 1})
        self.assertEqual(sim.observe_planning("a")["available_facilities"], {})
        sim.transfer_resources([dict(resource_ref="furnace", owner_ref="b", recipient_ref="c", quantity=1)],
                               command_id="transfer-away")
        response = options(sim, "b", "transaction.accept")[0]
        self.assertFalse(response["can_execute"])
        self.assertTrue(response["may_fail"])
        self.assertIn("insufficient_own_facility", response["blocked_by"])
        self.assertEqual(sim.observe_planning("c")["available_facilities"], {"stock:furnace": 1})
        sim.transfer_resources([dict(resource_ref="furnace", owner_ref="c", recipient_ref="b", quantity=1)],
                               command_id="transfer-back")
        run_choice(self, sim, "b", "transaction.accept", "accept")
        run_choice(self, sim, "a", "time.wait", "wait")
        run_choice(self, sim, "a", "transaction.start", "start")
        run_choice(self, sim, "a", "borrow.return", "return")
        self.assertEqual(sim.observe("a")["transactions"][0]["phase"], "settled")

    def test_r01_lender_reservation_matches_half_open_borrow_window(self):
        sim = scenario()
        def offer(actor, key, start):
            terms = dict(counterparty_ref="b", item_ref="furnace", deposit_stones=1, return_within_s=4,
                         start_not_before_s=start, start_before_s=start + 1, offer_valid_for_s=10)
            receipt = sim.submit(actor, command(sim, actor, "borrow.offer", terms, key))
            self.assertEqual(receipt["decision"], "accepted")
        offer("a", "first", 1)
        run_choice(self, sim, "b", "transaction.accept", "accept-first")
        self.assertEqual(sim.observe_planning("b")["available_facilities"], {"stock:furnace": 0})
        offer("c", "overlap", 3)
        offer("d", "adjacent", 5)
        replies = {row["terms"]["transaction_ref"]: row for row in options(sim, "b", "transaction.accept")}
        self.assertIn("insufficient_own_facility", replies["commitment.2"]["blocked_by"])
        self.assertTrue(replies["commitment.3"]["can_execute"])
        run_choice(self, sim, "b", "transaction.accept", "accept-adjacent")
        sim.validate_integrity()

    def test_r03_only_explicitly_public_and_personally_disclosed_topics_are_plannable(self):
        left = scenario(goals=[goal("knowledge")], seller_goals=[goal("knowledge")],
                        topics={"primer": "hall", "secret": "hall", "remote": "annex"}, public_topics=("primer",))
        right = scenario(goals=[goal("knowledge")], seller_goals=[goal("knowledge")],
                         topics={"primer": "hall", "different": "hall"}, public_topics=("primer",))
        self.assertEqual(left.observe_planning("a"), right.observe_planning("a"))
        self.assertEqual(left.plan_actions("a"), right.plan_actions("a"))
        self.assertEqual([row["terms"]["subject_ref"] for row in options(left, template="knowledge.research")], ["primer"])
        with self.assertRaises(ValueError):
            left.set_mind_goals("a", [goal("knowledge", "secret")])
        left.publish_mind_notice(["a"], fact("discovery", "secret", "research_topic", "hall"))
        left.set_mind_goals("a", [goal("knowledge", "secret")])
        self.assertEqual([row["terms"]["subject_ref"] for row in options(left, template="knowledge.research")], ["secret"])
        self.assertEqual([row["terms"]["subject_ref"] for row in options(left, "b", "knowledge.research")], ["primer"])

    def test_r03_registry_is_private_by_default_and_authority_checks_real_location(self):
        sim = scenario(goals=[goal("knowledge")], public_topics=())
        self.assertFalse(options(sim, template="knowledge.research"))
        direct = command(sim, "a", "knowledge.research", {"subject_ref":"primer", "activity_s":3}, "guess")
        self.assertEqual(sim.submit("a", direct)["decision"], "rejected")
        sim.publish_mind_notice(["a"], fact("rumor", "secret-book", "research_topic", "hall"))
        self.assertTrue(options(sim, template="knowledge.research")[0]["can_execute"])
        bad = sim.autonomous_step("a", "try-rumor")
        self.assertEqual(bad["receipt"]["decision"], "rejected")
        self.assertEqual(bad["receipt"]["reason"], "no_authorized_subject")
        sim.publish_mind_notice(["a"], fact("known-route", "annex", "travel_seconds", 3))
        sim.publish_mind_notice(["a"], fact("correct", "secret-book", "research_topic", "annex"))
        run_choice(self, sim, "a", "travel.depart", "travel")
        sim.advance(3)
        run_choice(self, sim, "a", "knowledge.research", "study")


    def test_r01_other_owned_furnace_cannot_fill_a_quote_for_missing_facility(self):
        sim = scenario(extra=[dict(resource_ref="other-furnace", owner_ref="b", kind="furnace",
                                   quantity=1, site_ref="hall")])
        terms = dict(counterparty_ref="b", item_ref="furnace", deposit_stones=1, return_within_s=4,
                     start_not_before_s=1, start_before_s=4, offer_valid_for_s=5)
        self.assertEqual(sim.submit("a", command(sim, "a", "borrow.offer", terms, "loan"))["decision"], "accepted")
        sim.transfer_resources([dict(resource_ref="furnace", owner_ref="b", recipient_ref="d", quantity=1)],
                               command_id="away")
        self.assertEqual(sim.observe_planning("b")["available_facilities"], {"stock:other-furnace":1})
        self.assertIn("insufficient_own_facility", options(sim, "b", "transaction.accept")[0]["blocked_by"])



class ResearchLocationRiskTest(TestCase):
    @staticmethod
    def world(registered_site="hall"):
        return scenario(goals=[goal("knowledge")], topics={"manuscript": registered_site}, public_topics=())

    @staticmethod
    def location(ref="report", site="hall", source="b", **extra):
        return dict(fact(ref, "manuscript", "research_topic", site, source), **extra)

    def with_beliefs(self, rows):
        sim = self.world()
        mind = sim.observe_mind("a")
        mind["beliefs"] = [dict(row, learned_at_s=row.get("learned_at_s", 0),
                                visible_to_self=row.get("visible_to_self", True)) for row in rows]
        # Firsthand and refuted states belong to observation/learning, not the host notice API.
        with patch.object(sim, "observe_mind", return_value=mind):
            return options(sim, template="knowledge.research")

    def assert_risky(self, row, *risks):
        self.assertTrue(row["can_execute"])
        self.assertTrue(row["may_fail"])
        for risk in risks:
            self.assertIn(risk, row["risk_factors"])

    def test_r05_01_reliable_firsthand_placement_has_no_hearsay_risk(self):
        candidate, = self.with_beliefs([self.location(source="a", provenance="firsthand",
                                                      stance="supported", confidence=1)])
        self.assertTrue(candidate["can_execute"])
        self.assertFalse(candidate["may_fail"])
        self.assertEqual(candidate["risk_factors"], [])

    def test_r05_02_high_confidence_unconfirmed_report_still_risky(self):
        candidate, = self.with_beliefs([self.location(stance="supported", confidence=.8)])
        self.assert_risky(candidate, "research_location_unverified")

    def test_r05_03_unspecified_confidence_is_visible_as_uncertainty(self):
        sim = self.world()
        sim.publish_mind_notice(["a"], self.location(confidence=None))
        candidate, = options(sim, template="knowledge.research")
        self.assert_risky(candidate, "research_location_unverified", "research_location_confidence_unknown")

    def test_r05_04_unresolved_or_relayed_claim_never_becomes_fact_from_confidence_alone(self):
        for provenance, risk in (("direct_message", "research_location_unresolved"),
                                 ("relay", "research_location_relayed")):
            with self.subTest(provenance=provenance):
                candidate, = self.with_beliefs([self.location(provenance=provenance, stance="unresolved",
                                                              confidence=1, independently_confirmed=True)])
                self.assert_risky(candidate, "research_location_unverified", risk)

    def test_r05_05_refuted_report_supersedes_prior_report_from_same_source(self):
        first = self.location(ref="old", stance="supported", confidence=.9)
        refuted = self.location(ref="refuted", stance="refuted")
        self.assertEqual(self.with_beliefs([first, refuted]), [])

    def test_r05_06_conflicting_locations_are_preserved_independent_of_arrival_order(self):
        local = self.location(ref="local", stance="supported", confidence=.7)
        remote = self.location(ref="remote", site="annex", source="c", stance="supported", confidence=.9)
        first, = self.with_beliefs([local, remote])
        second, = self.with_beliefs([remote, local])
        self.assertEqual(first, second)
        self.assert_risky(first, "research_location_unverified", "research_location_conflicting",
                          "research_location_low_confidence")
        for discarded in (dict(remote, stance="refuted"), dict(remote, learned_at_s=1),
                          dict(remote, visible_to_self=False)):
            candidate, = self.with_beliefs([local, discarded])
            self.assertNotIn("research_location_conflicting", candidate["risk_factors"])

    def test_r05_07_real_independent_corroboration_removes_only_unverified_risk(self):
        sim = self.world()
        sim.publish_mind_notice(["a"], self.location("primary", confidence=None))
        sim.publish_mind_notice(["a"], self.location("corroboration", source="c"))
        candidate, = options(sim, template="knowledge.research")
        self.assert_risky(candidate, "research_location_unverified")
        sim.confirm_mind_notice("a", "primary", "corroboration")
        confirmed, = options(sim, template="knowledge.research")
        self.assertFalse(confirmed["may_fail"])
        sim.publish_mind_notice(["a"], self.location("disagrees", site="annex", source="d"))
        conflict, = options(sim, template="knowledge.research")
        self.assert_risky(conflict, "research_location_conflicting")
        self.assertNotIn("research_location_unverified", conflict["risk_factors"])

    def test_r05_08_identical_beliefs_and_different_hidden_world_truth_yield_same_risk(self):
        left, right = self.world("hall"), self.world("annex")
        for sim in (left, right):
            sim.publish_mind_notice(["a"], self.location())
        self.assertEqual(left.observe_mind("a"), right.observe_mind("a"))
        self.assertEqual(left.observe_planning("a"), right.observe_planning("a"))
        self.assertEqual(left.plan_actions("a"), right.plan_actions("a"))
        candidate, = options(left, template="knowledge.research")
        self.assert_risky(candidate, "research_location_unverified")

    def test_r05_09_wrong_report_is_attemptable_and_rejected_by_world(self):
        sim = self.world("annex")
        sim.publish_mind_notice(["a"], self.location())
        candidate, = options(sim, template="knowledge.research")
        self.assert_risky(candidate, "research_location_unverified")
        previous = sim.events_after()
        result = sim.autonomous_step("a", "try-location")
        self.assertEqual(result["receipt"]["decision"], "rejected")
        self.assertEqual(result["receipt"]["reason"], "no_authorized_subject")
        self.assertEqual(sim.events_after(), previous)

    def test_r05_10_correct_uncertain_report_executes_and_completes_in_world(self):
        sim = self.world()
        sim.publish_mind_notice(["a"], self.location())
        candidate, = options(sim, template="knowledge.research")
        self.assert_risky(candidate, "research_location_unverified")
        run_choice(self, sim, "a", "knowledge.research", "study")
        sim.advance(3)
        self.assertEqual(sim.observe("a")["actor"]["research_s"], {"manuscript":3})
        sim.validate_integrity()



class InvestigationTest(TestCase):
    @staticmethod
    def world(place="hall"):
        return scenario(goals=[goal("knowledge")], seller_goals=[goal("knowledge")],
                        topics={"manuscript": place, "entirely-hidden": "hall"}, public_topics=())

    def reveal(self, sim):
        sim.publish_mind_notice(["a"], fact("known-topic", "manuscript", "research_topic", None))

    def test_r03_inspect_only_when_known_but_unverified(self):
        sim = self.world()
        self.assertEqual(options(sim, template="knowledge.investigate"), [])
        self.reveal(sim)
        offered, = options(sim, template="knowledge.investigate")
        self.assertTrue(offered["can_execute"])
        self.assertEqual(offered["terms"], {"subject_ref":"manuscript"})
        self.assertEqual(options(sim, actor="b", template="knowledge.investigate"), [])
        self.assertTrue(options(sim, template="time.wait"))

    def test_r03_actual_inspection_is_private_and_enables_research(self):
        sim = self.world()
        self.reveal(sim)
        other = sim.observe_mind("b")
        result = run_choice(self, sim, "a", "knowledge.investigate", "inspect")
        event, = sim.audit_events(actor_ref="a", kind="investigation_result")
        self.assertEqual(result["event_refs"], [event["event_ref"]])
        self.assertEqual(event["data"]["outcome"], "verified")
        self.assertEqual(other, sim.observe_mind("b"))
        finding = [row for row in sim.observe_mind("a")["beliefs"] if row["provenance"] == "firsthand"]
        self.assertEqual([(row["subject_ref"], row["claim_value"], row["stance"]) for row in finding],
                         [("manuscript", "hall", "supported")])
        self.assertFalse(options(sim, template="knowledge.investigate"))
        research, = options(sim, template="knowledge.research")
        self.assertFalse(research["may_fail"])
        run_choice(self, sim, "a", "knowledge.research", "study")
        sim.advance(3)
        sim.validate_integrity()

    def test_r03_failed_inspection_record_is_private_and_does_not_reveal_actual_site(self):
        sim = self.world("annex")
        self.reveal(sim)
        run_choice(self, sim, "a", "knowledge.investigate", "inspect")
        samples = sim.observe_mind("a")["experience_samples"]
        self.assertEqual([(row["category"], row["status"]) for row in samples], [("inspect", "failure")])
        finding = next(row for row in sim.observe_mind("a")["beliefs"] if row["claim_key"] == "research_inspection")
        self.assertEqual(finding["claim_value"], "hall")
        self.assertNotIn("annex", repr(finding))
        self.assertFalse(sim.observe_mind("b")["experience_samples"])
        self.assertFalse(options(sim, template="knowledge.investigate"))
        sim.validate_integrity()

    def test_r03_double_world_inspection_candidates_and_scores_before_execution(self):
        left, right = self.world("hall"), self.world("annex")
        for sim in (left, right):
            self.reveal(sim)
        self.assertEqual(left.plan_actions("a"), right.plan_actions("a"))
        self.assertEqual(left.score_actions("a"), right.score_actions("a"))
        row = next(c for c in left.score_actions("a")["scores"] if c["template"]=="knowledge.investigate")
        self.assertEqual(row["subtype"], "inspect")
        self.assertEqual(set(row["components"]), set("VDPRCBHF"))
        self.assertGreater(row["components"]["D"], 0)
        self.assertEqual(row["prior"]["elapsed_seconds"]["value"], 2)
        from npc_training.utility import score_candidates
        context = left.observe_planning("a")
        batch = left.plan_actions("a")["candidates"]
        self.assertEqual(score_candidates(context, batch), score_candidates(context, list(reversed(batch))))

    def test_r03_direct_inspection_cannot_discover_an_unseen_subject(self):
        sim = self.world()
        payload = command(sim, "a", "knowledge.investigate", {"subject_ref":"entirely-hidden"}, "guess")
        receipt = sim.submit("a", payload)
        self.assertEqual(receipt["decision"], "rejected")
        self.assertEqual(sim.events_after(), [])


    def test_r03_utility_selects_inspection_and_journal_rejects_forged_disclosure(self):
        sim = self.world()
        self.reveal(sim)
        action = sim.utility_step("a", "auto-inspection")
        self.assertEqual(action["candidate"]["template"], "knowledge.investigate")
        self.assertEqual(action["receipt"]["decision"], "accepted")
        record = sim.utility_log("a", "auto-inspection")
        self.assertEqual(record["execution"]["decision"], "accepted")
        snapshot, events = sim.snapshot(), sim.events_after()
        sim.validate_integrity(snapshot, events=events)
        for field, value in (("recipient_ref", "b"), ("outcome", "not_verified"), ("effect", "schedule_work")):
            with self.subTest(field=field):
                forged = deepcopy(events)
                forged[-1]["data"][field] = value
                with self.assertRaises(ValueError):
                    sim.validate_integrity(snapshot, events=forged)
