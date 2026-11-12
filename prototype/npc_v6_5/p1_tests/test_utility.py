"""P1-05 hand calculations and runtime integration tests."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from npc_training.autonomy import candidate
from npc_training.world_runtime import WorldRuntime
from p1_tests.test_autonomy import disclose_trade, fact, goal, scenario


class UtilityGoldenTest(TestCase):
    def test_handoff_arithmetic(self):
        from npc_training.utility import combine_scores

        for inputs, expected in [
                ((.40,.50,.20,.10,.25,.10,.02,.01),(.2675,.2475,.2575)),
                ((0,0,0,0,.20,0,.025,.002),(-.030,-.030,-.007)),
                ((0,0,0,0,.10,0,0,.010),(-.015,-.015,-.025))]:
            with self.subTest(inputs=inputs):
                output = combine_scores(dict(zip("VDPRCBHF", inputs, strict=True)))
                for key, value in zip(("U0","A","runtime"), expected, strict=True):
                    self.assertAlmostEqual(output[key], value, places=12)


class UtilityRuntimeTest(TestCase):
    def test_runtime_scores_and_replay_audit_bind_before_world_execution(self):
        sim = scenario(goals=[goal("cultivation")])
        with patch.object(sim, "snapshot", side_effect=AssertionError("global snapshot must not be read")):
            scored = sim.score_actions("a")
            practice = next(row for row in scored["scores"] if row["template"] == "cultivation.practice")
            self.assertTrue(practice["selectable"])
            self.assertGreater(practice["components"]["D"], 0)
            self.assertGreater(practice["components"]["V"], 0)
            self.assertGreater(practice["components"]["C"], 0)
            self.assertEqual(len(practice["details"]["personality"]["coefficients"]), 15)
            self.assertEqual(len(practice["details"]["values"]["weights"]), 10)
            self.assertIsNone(practice["prior"]["severe_harm_probability"]["value"])
            result = sim.utility_step("a", "score-work")
            self.assertEqual(result["candidate"]["template"], "cultivation.practice")
            self.assertEqual(result["receipt"]["decision"], "accepted")
            audit = sim.utility_log("a", "score-work")
            self.assertEqual(audit["observation_ref"], scored["observation_ref"])
            self.assertEqual(audit["scores"], scored["scores"])
            self.assertEqual(audit["selected_candidate_id"], result["candidate"]["candidate_id"])
            self.assertEqual(audit["execution"]["decision"], "accepted")
            before = sim.events_after()
            self.assertEqual(sim.utility_step("a", "score-work"), result)
            self.assertEqual(sim.events_after(), before)
            with self.assertRaises(ValueError):
                sim.utility_step("a", "score-work", mode="A")
            with self.assertRaises(ValueError):
                sim.utility_log("b", "score-work")

    def test_baseline_a_and_runtime_scores_use_the_same_candidates(self):
        sim = scenario(goals=[goal("resources")], seller_goals=[goal("resources")])
        disclose_trade(sim, "herbs", "b")
        first = sim.score_actions("a", mode="A")
        second = sim.score_actions("a", mode="runtime")
        self.assertEqual(first["scores"], second["scores"])
        self.assertEqual(first["observation_ref"], sim.plan_actions("a")["observation_ref"])
        self.assertEqual(sim.utility_step("a", "A-trade", mode="A")["receipt"]["decision"], "accepted")

    def test_same_personal_view_gives_same_ranking_with_hidden_location_and_stock(self):
        goals = [goal("resources")]
        left = scenario(goals=goals)
        right = scenario(goals=goals, other_site="annex", extra=[
            dict(resource_ref="private", owner_ref="c", kind="cultivation_material", quantity=90, site_ref="annex")])
        for sim in (left, right):
            disclose_trade(sim, "ore", "c")
        self.assertEqual(left.score_actions("a"), right.score_actions("a"))

    def test_stability_rewards_current_action_and_records_rejected_attempt(self):
        sim = scenario(goals=[goal("cultivation")])
        sim.utility_step("a", "practice")
        continuing = next(r for r in sim.score_actions("a")["scores"] if r["template"]=="time.wait")
        self.assertGreater(continuing["components"]["H"], 0)
        foreign = scenario(goals=[goal("resources")], other_site="annex")
        disclose_trade(foreign, "ore", "c")
        result = foreign.utility_step("a", "try-unreachable")
        self.assertEqual(result["receipt"]["decision"], "rejected")
        foreign.advance(30)
        attempted = next(r for r in foreign.score_actions("a")["scores"] if r["template"] == "trade.offer")
        self.assertGreater(attempted["components"]["F"], 0)

    def test_blocked_rows_and_ties_are_explicit_and_order_independent(self):
        from npc_training.utility import score_candidates

        sim = scenario(goals=[goal("resources")], funds=0)
        disclose_trade(sim, "herbs", "b")
        context = sim.observe_planning("a")
        batch = sim.plan_actions("a")
        self.assertEqual(score_candidates(context, batch["candidates"]),
                         score_candidates(context, list(reversed(batch["candidates"]))))
        blocked = next(r for r in sim.score_actions("a")["scores"] if r["template"]=="trade.offer")
        self.assertFalse(blocked["selectable"])
        self.assertIn("insufficient_own_stones", blocked["blocked_by"])
        self.assertEqual(sim.utility_step("a", "wait")["candidate"]["template"], "time.wait")

    def test_moral_absolute_and_conditional_gates_require_personal_evidence(self):
        from npc_training.utility import score_candidates

        sim = scenario()
        context = sim.observe_planning("a")
        betrayal = candidate("transaction.deliberate_breach", {"transaction_ref":"commitment.1"}, "withdraw")
        withdrawal = candidate("transaction.cancel", {"transaction_ref":"commitment.1"}, "withdraw")
        rules = context["mind"]["morality"]["principles"]
        rules.append(dict(method="breach", mode="absolute", exception_evidence_refs=[]))
        rows = {r["template"]:r for r in score_candidates(context, [betrayal,withdrawal])["scores"]}
        self.assertFalse(rows[betrayal["template"]]["selectable"])
        self.assertTrue(rows[withdrawal["template"]]["selectable"])
        rules[0].update(mode="conditional", exception_evidence_refs=["proof"])
        self.assertFalse(score_candidates(context, [betrayal])["scores"][0]["selectable"])
        context["mind"]["beliefs"].append(dict(fact("proof", "hall", "mitigation", True),
            stance="supported", independently_confirmed=True, visible_to_self=True, learned_at_s=0))
        row = score_candidates(context, [betrayal])["scores"][0]
        self.assertTrue(row["selectable"])
        self.assertGreater(row["components"]["B"], 0)
        context["mind"]["observed_at_s"] = 86401
        expired = score_candidates(context, [betrayal])["scores"][0]
        self.assertFalse(expired["selectable"])
        self.assertIn("proof", expired["details"]["morality"]["rules"]["breach"]["missing_evidence_refs"])


    def test_scored_runtime_completes_trade_end_to_end(self):
        sim = scenario(goals=[goal("resources")], seller_goals=[goal("resources")])
        disclose_trade(sim, "herbs", "b")
        path = (("a","trade.offer"),("b","transaction.accept"),("a","time.wait"),
                ("a","transaction.start"),("a","trade.complete"))
        for index,(actor,template) in enumerate(path):
            action = sim.utility_step(actor, f"trade.{index}")
            self.assertEqual(action["candidate"]["template"], template, action)
            self.assertEqual(action["receipt"]["decision"], "accepted", action)
        self.assertEqual(sim.observe("a")["transactions"][0]["phase"], "settled")
        sim.validate_integrity()

    def test_stability_switch_penalty_is_bounded_and_emergency_bypasses_it(self):
        from npc_training.utility import score_candidates

        sim = scenario(goals=[goal("cultivation")])
        sim.utility_step("a", "practice")
        context = sim.observe_planning("a")
        original = sim.utility_log("a", "practice")
        row = next(option for option in original["scores"] if option["candidate_id"] == original["selected_candidate_id"])
        history = [dict(template=row["template"],decision_id="practice",decision="accepted",
                        at_s=original["observed_at_s"],route=row["route"],attempt=row["attempt"])]
        travel = candidate("travel.depart", {"destination_ref":"annex"}, "alternative")
        switch = score_candidates(context,[travel], history=history)["scores"][0]
        self.assertGreater(switch["components"]["F"],0)
        self.assertEqual(switch["details"]["stability"]["switching_from"],"practice")
        context["mind"]["own_resources"]["lifespan_remaining_s"] = 1
        urgent = score_candidates(context,[travel], history=history)["scores"][0]
        self.assertTrue(urgent["details"]["stability"]["emergency"])
        self.assertEqual(urgent["components"]["F"],0)
        self.assertEqual(urgent["components"]["H"],0)

    def test_raw_value_personality_and_relationship_inputs_change_the_correct_components(self):
        from npc_training.utility import score_candidates

        sim = scenario(goals=[goal("resources")])
        disclose_trade(sim, "herbs", "b")
        context = sim.observe_planning("a")
        options = [c for c in sim.plan_actions("a")["candidates"] if c["template"]=="trade.offer"]
        baseline = score_candidates(context, options)["scores"][0]
        modified = deepcopy(context)
        modified["mind"]["values"] = dict.fromkeys(modified["mind"]["values"],0)
        modified["mind"]["values"]["achievement"] = 100
        modified["mind"]["personality"]["assertiveness"] = 95
        modified["mind"]["relationships"] = [dict(peer_ref="b",trust=.8,affinity=.3,respect=None,favor=None,
                                                obligation=None,hostility=None,updated_at_s=0)]
        modified["mind"]["emotions"]["gratitude"] = .8
        measured = score_candidates(modified, options)["scores"][0]
        self.assertGreater(measured["components"]["V"],baseline["components"]["V"])
        self.assertGreater(measured["components"]["P"],baseline["components"]["P"])
        self.assertGreater(measured["details"]["relationships"]["L"],0)
        self.assertGreater(measured["details"]["relationships"]["E"],0)
        self.assertEqual(measured["components"]["C"],baseline["components"]["C"])
        modified["mind"]["values"]["achievement"] = 0
        uniform = score_candidates(modified, options)["scores"][0]
        self.assertEqual(set(uniform["details"]["values"]["weights"].values()),{.1})

    def test_memory_uses_past_personal_results_and_rules_preserve_unknown_masks(self):
        from npc_training.utility import score_candidates

        sim = scenario(goals=[goal("cultivation")])
        work = next(row for row in sim.plan_actions("a")["candidates"] if row["template"] == "cultivation.practice")
        context = sim.observe_planning("a")
        mind = context["mind"]
        mind["experience_samples"] = [
            dict(event_ref="seen", occurred_at_s=0, observed_at_s=0, category="practice", status="success",
                 peer_ref=None, observed_progress_delta=None, observed_loss=None, observation_confidence=.8),
            dict(event_ref="future", occurred_at_s=5, observed_at_s=5, category="practice", status="failure",
                 peer_ref=None, observed_progress_delta=None, observed_loss=None, observation_confidence=1)]
        row = score_candidates(context, [work])["scores"][0]
        self.assertAlmostEqual(row["details"]["relationships"]["M"], .2)
        self.assertEqual(set(row["details"]["relationships"]["memory_contributions"]), {"seen"})
        self.assertFalse(row["prior"]["accept_probability"]["applicable"])
        self.assertFalse(row["prior"]["severe_harm_probability"]["known"])
        mind["beliefs"].append(dict(fact("hazard", "hall", "severe_harm_probability", .4),
                                    stance="supported", visible_to_self=True, learned_at_s=0))
        hazard = score_candidates(context, [work])["scores"][0]
        self.assertEqual(hazard["prior"]["severe_harm_probability"]["value"], .4)
        self.assertGreater(hazard["components"]["C"], row["components"]["C"])


    def test_twenty_actor_smoke_runs_with_utility_as_the_decision_entry_point(self):
        from p1_tests.test_autonomy_smoke import smoke

        with patch.object(WorldRuntime, "autonomous_step", WorldRuntime.utility_step):
            self.assertEqual(smoke(), dict(actors=20, accepted=20, completed=20, governed_research=10,
                                          practice_actions=10, authority_events=61, at_s=3))


    def test_goal_progress_uses_all_active_goals_and_does_not_reward_completed_ones(self):
        from npc_training.utility import score_candidates

        sim = scenario(goals=[goal("cultivation", importance=.5), goal("security", importance=.5),
                              dict(goal("cultivation", ref="done"), status="completed", progress=1)])
        context = sim.observe_planning("a")
        work = next(row for row in sim.plan_actions("a")["candidates"] if row["template"] == "cultivation.practice")
        row = score_candidates(context, [work])["scores"][0]
        self.assertEqual(set(row["details"]["goals"]), {"cultivation", "security"})
        self.assertAlmostEqual(row["details"]["goals"]["cultivation"]["impact"], .48*.88)
        self.assertAlmostEqual(row["details"]["goals"]["security"]["impact"], .08*.88)
        self.assertAlmostEqual(row["components"]["D"], .5*(.48+.08)*.88)



class UtilityEvidenceTest(TestCase):
    @staticmethod
    def scored(context, row):
        from npc_training.utility import score_candidates
        return score_candidates(context, [row])["scores"][0]

    def test_r01_resource_and_time_known_unknown_and_inapplicable(self):
        sim = scenario(goals=[goal("resources")])
        disclose_trade(sim, "herbs", "b")
        context = sim.observe_planning("a")
        offer = next(row for row in sim.plan_actions("a")["candidates"] if row["template"] == "trade.offer")
        known = self.scored(context, offer)["details"]["costs"]
        self.assertEqual(known["inputs"]["Q"]["state"], "known")
        self.assertAlmostEqual(known["Q"], offer["terms"]["price_stones"] / context["available_stones"])
        self.assertEqual(known["inputs"]["Tc"]["state"], "unknown")
        self.assertGreater(known["Tc"], 0)
        context["available_stones"] = None
        unknown = self.scored(context, offer)["details"]["costs"]["inputs"]["Q"]
        self.assertEqual(unknown["state"], "unknown")
        self.assertIsNone(unknown["value"])
        self.assertGreater(unknown["effective_value"], 0)
        idle = self.scored(context, candidate("time.wait", {"seconds": 3}, "wait"))["details"]["costs"]
        self.assertEqual(idle["inputs"]["Q"]["state"], "not_applicable")
        self.assertEqual(idle["Q"], 0)
        self.assertEqual(idle["inputs"]["Tc"]["state"], "known")
        self.assertAlmostEqual(idle["Tc"], .1)

    def test_r01_missing_losses_hazards_and_confidence_have_logged_fallbacks(self):
        sim = scenario(goals=[goal("cultivation")])
        context = sim.observe_planning("a")
        context["mind"]["experience_samples"].append(dict(
            event_ref="local-result", occurred_at_s=0, observed_at_s=0, category="practice",
            status="success", peer_ref=None, observed_progress_delta=None, observed_loss=None,
            observation_confidence=None))
        practice = candidate("cultivation.practice", {"activity_s":3}, "pursue", goal_ref="cultivation")
        row = self.scored(context, practice)
        for key in ("net_loss", "severe_harm_probability"):
            prior = row["prior"][key]
            self.assertEqual(prior["state"], "unknown")
            self.assertFalse(prior["known"])
            self.assertIsNone(prior["value"])
            self.assertGreater(prior["effective_value"], 0)
            self.assertTrue(prior["fallback"]["config_ref"])
        self.assertGreater(row["details"]["costs"]["K"], 0)
        memory = row["details"]["relationships"]["memory_confidence"]["local-result"]
        self.assertEqual(memory["state"], "unknown")
        self.assertLess(memory["effective_value"], 1)
        self.assertAlmostEqual(row["details"]["relationships"]["M"], .25 * memory["effective_value"])
        idle = self.scored(context, candidate("time.wait", {"seconds":1}, "wait"))
        self.assertEqual(idle["prior"]["net_loss"]["state"], "not_applicable")
        self.assertEqual(idle["details"]["costs"]["inputs"]["K"]["state"], "not_applicable")

    def test_r02_config_version_coverage_and_aggregation(self):
        from npc_training.utility import _contracts, load_rule_configuration, score_candidates
        from npc_training.versioning import digest_json

        context = scenario(goals=[goal("cultivation")]).observe_planning("a")
        source = _contracts()[3]
        profiles = deepcopy(source)
        profiles["profiles"].pop("inspect")
        with self.assertRaises(ValueError):
            load_rule_configuration(profiles)
        revised = deepcopy(source)
        revised["rule_version"] = "test-config"
        revised["profiles"]["practice"]["success"]["value"] = None
        row = candidate("cultivation.practice", {"activity_s":3}, "pursue", risks=("one_unknown", "route_may_have_changed"))
        built = load_rule_configuration(revised)
        self.assertNotEqual(digest_json(source), digest_json(revised))
        with patch("npc_training.utility._contracts", return_value=built):
            output = score_candidates(context, [row])
            self.assertEqual(output, score_candidates(context, [row]))
        self.assertEqual(output["rule_version"], "test-config")
        self.assertEqual(output["config_sha256"], digest_json(revised))
        result = output["scores"][0]
        prior = result["details"]["values"]["success_prior"]
        self.assertEqual(prior["state"], "unknown")
        self.assertLess(prior["effective_value"], 1)
        self.assertTrue(prior["fallback"]["config_ref"])
        risks = result["details"]["costs"]
        self.assertEqual(risks["risk_aggregation"]["method"], "max")
        self.assertEqual(risks["risk_aggregation"]["value"], max(r["effective_value"] for r in risks["risk_inputs"].values()))
        self.assertEqual(risks["risk_inputs"]["one_unknown"]["state"], "unknown")
        self.assertTrue(risks["risk_inputs"]["route_may_have_changed"]["evidence"]["basis"])
        moral = candidate("transaction.deliberate_breach", {"transaction_ref":"commitment.1"}, "withdraw")
        moral["estimated_transferred_harm"] = .4
        summary = context["mind"]["morality"]["summary"]
        summary["accountability_contract"] = .6
        summary["means_shifting_harm_aversion"] = .7
        result = self.scored(context, moral)
        self.assertEqual(result["components"]["B"], .7)
        self.assertEqual(result["details"]["morality"]["aggregation"], "max")

    def test_r02_unknown_accept_and_fulfillment_keep_separate_fallbacks(self):
        from npc_training.utility import _contracts, load_rule_configuration, score_candidates

        sim = scenario(goals=[goal("resources")])
        disclose_trade(sim, "herbs", "b")
        row = next(c for c in sim.plan_actions("a")["candidates"] if c["template"] == "trade.offer")
        rules = deepcopy(_contracts()[3])
        for key in ("accept", "fulfill"):
            rules["profiles"]["open_trade"][key]["value"] = None
        built = load_rule_configuration(rules)
        with patch("npc_training.utility._contracts", return_value=built):
            result = score_candidates(sim.observe_planning("a"), [row])["scores"][0]
        for field in ("accept_probability", "fulfillment_given_acceptance"):
            prior = result["prior"][field]
            self.assertEqual(prior["state"], "unknown")
            self.assertTrue(prior["fallback"]["config_ref"])
            self.assertLess(prior["effective_value"], 1)
        self.assertTrue(result["prior"]["accept_probability"]["definition"]["basis"])
        expected = result["prior"]["accept_probability"]["effective_value"] * result["prior"]["fulfillment_given_acceptance"]["effective_value"]
        self.assertAlmostEqual(result["details"]["values"]["success_assumption"], expected)



class SevereRiskEvidenceTest(TestCase):
    @staticmethod
    def evidence(probability, *, ref="notice", source="b", confidence=.8, provenance="public_notice",
                 stance="supported", confirmed=False, at=0, visible=True):
        return dict(fact(ref, "hall", "severe_harm_probability", probability, source=source),
                    confidence=confidence, provenance=provenance, stance=stance,
                    independently_confirmed=confirmed, learned_at_s=at, visible_to_self=visible)

    @staticmethod
    def score(*evidence, now=0, context=None):
        from npc_training.utility import score_candidates

        if context is None:
            context = scenario(goals=[goal("cultivation")]).observe_planning("a")
        context = deepcopy(context)
        context["mind"]["observed_at_s"] = now
        context["mind"]["beliefs"].extend(evidence)
        action = candidate("cultivation.practice", {"activity_s": 3}, "pursue")
        row = score_candidates(context, [action])["scores"][0]
        return row["prior"]["severe_harm_probability"], row["details"]["costs"]["K"]

    def test_r05_confidence_scales_risk_and_can_raise_k(self):
        low, low_k = self.score(self.evidence(.6, confidence=.25))
        high, high_k = self.score(self.evidence(.6, confidence=.75))
        self.assertAlmostEqual(low["aggregation"]["evidence"][0]["effective_credibility"], .2)
        self.assertAlmostEqual(high["effective_value"], .08 + .6 * (.6 - .08))
        self.assertGreater(high_k, low_k)
        self.assertGreater(low_k, self.score()[1])

    def test_r05_null_confidence_and_low_rumor_preserve_reserve(self):
        risk, k = self.score(self.evidence(.01, confidence=None, provenance="relay"))
        audit = risk["aggregation"]
        self.assertEqual(audit["policy"]["missing_confidence"], .45)
        self.assertAlmostEqual(audit["evidence"][0]["effective_credibility"], .225)
        self.assertEqual(audit["evidence"][0]["downward_adjustment_blocked"], True)
        self.assertEqual(risk["effective_value"], self.score()[0]["effective_value"])
        self.assertEqual(k, self.score()[1])

    def test_r05_conflict_is_independent_of_message_refs_and_input_order(self):
        severe = self.evidence(.8, ref="first", source="b")
        mild = self.evidence(.03, ref="last", source="c")
        risk, k = self.score(severe, mild, now=1)
        self.assertTrue(risk["aggregation"]["conflicting_reports"])
        self.assertAlmostEqual(risk["effective_value"], .08 + .64 * (.8 - .08))
        for evidence in ((mild, severe), (dict(severe, ref="zz"), dict(mild, ref="aa"))):
            comparison, compare_k = self.score(*evidence, now=1)
            self.assertEqual(risk["value"], comparison["value"])
            self.assertEqual(risk["effective_value"], comparison["effective_value"])
            self.assertEqual(k, compare_k)

    def test_r05_latest_claim_per_source_and_same_time_ties(self):
        high = self.evidence(.9, ref="old")
        newer = self.evidence(.2, ref="new", at=1)
        risk, _ = self.score(high, newer, now=1)
        self.assertEqual(risk["value"], .2)
        self.assertEqual({r["ref"]: r["exclusion_reason"] for r in risk["aggregation"]["evidence"]},
                         {"old": "superseded", "new": None})
        tied = dict(newer, learned_at_s=0)
        self.assertEqual(self.score(high, tied)[0]["effective_value"],
                         self.score(dict(tied, ref="zz"), dict(high, ref="aa"))[0]["effective_value"])
        self.assertEqual(self.score(high, tied)[0]["value"], .9)
        self.assertEqual(self.score(high, tied, dict(high, ref="duplicate"))[0]["value"], .9)

    def test_r05_latest_refuted_retires_prior_and_unresolved_cannot_reduce_risk(self):
        high = self.evidence(.9, ref="old")
        refuted = self.evidence(.9, ref="correction", stance="refuted", at=1)
        risk, _ = self.score(high, refuted, now=1)
        self.assertEqual(risk["state"], "unknown")
        self.assertEqual({r["ref"]: r["exclusion_reason"] for r in risk["aggregation"]["evidence"]},
                         {"old": "superseded", "correction": "refuted"})
        self.assertEqual(self.score(high, dict(refuted, learned_at_s=0))[0]["state"], "unknown")
        unresolved = self.evidence(.6, confidence=1, provenance="firsthand", stance="unresolved")
        self.assertAlmostEqual(self.score(unresolved)[0]["effective_value"], .08 + .5 * (.6 - .08))
        self.assertEqual(self.score(dict(unresolved, claim_value=0))[0]["effective_value"], .08)

    def test_r05_independent_confirmation_changes_weight_and_can_lower_reserve(self):
        claim = self.evidence(.01, confidence=.9, provenance="direct_message")
        self.assertEqual(self.score(claim)[0]["effective_value"], .08)
        confirmed = dict(claim, independently_confirmed=True)
        risk, _ = self.score(confirmed)
        weight = .765 + .25 * (1 - .765)
        self.assertAlmostEqual(risk["effective_value"], .08 + weight * (.01 - .08))

    def test_r05_expiry_invalid_probability_and_future_visibility(self):
        base = self.evidence(.9)
        self.assertEqual(self.score(base, now=86400)[0]["state"], "known")
        expired = self.score(base, now=86401)[0]
        self.assertEqual(expired["state"], "unknown")
        self.assertEqual(expired["aggregation"]["evidence"][0]["exclusion_reason"], "expired")
        for value in (True, "0.2", -1, 2, None):
            result = self.score(dict(base, claim_value=value))[0]
            self.assertEqual(result["aggregation"]["evidence"][0]["exclusion_reason"], "invalid_probability")
        for hidden in (dict(base, visible_to_self=False), dict(base, learned_at_s=1)):
            self.assertEqual(self.score(hidden), self.score())

    def test_r05_trace_is_complete_and_recomputes_k(self):
        claim = self.evidence(.6, confirmed=True)
        risk, k = self.score(claim)
        trace = risk["aggregation"]
        self.assertEqual(trace["rule_version"], "p1-05-rule-prior/3")
        self.assertEqual(trace["method"], "max_source_adjusted_probability")
        for field in ("claim_value", "confidence", "provenance", "independently_confirmed",
                      "stance", "learned_at_s", "source_ref"):
            self.assertEqual(trace["evidence"][0][field], claim[field])
        self.assertTrue(trace["evidence"][0]["valid"])
        self.assertEqual(trace["unknown_prior"]["config_ref"], "fallbacks.severe_harm_probability.unknown")
        self.assertAlmostEqual(trace["effective_severe_harm_probability"], .08 + .73 * (.6 - .08))
        self.assertAlmostEqual(k, .10 + .25 * trace["effective_severe_harm_probability"])

    def test_r05_hidden_location_and_private_risk_evidence_do_not_change_scores(self):
        sims = [scenario(goals=[goal("cultivation")], other_site=site,
                         topics={"primer": "hall", "sealed-manuscript": site}, public_topics=("primer",))
                for site in ("hall", "annex")]
        for sim, probability in zip(sims, (.02, .9), strict=True):
            sim.publish_mind_notice(["c"], fact("private-risk", "hall", "severe_harm_probability", probability))
            sim.publish_mind_notice(["a"], fact("shared-risk", "hall", "severe_harm_probability", .6))
        self.assertEqual(sims[0].observe_planning("a"), sims[1].observe_planning("a"))
        self.assertEqual(sims[0].score_actions("a"), sims[1].score_actions("a"))

    def test_r05_evidence_configuration_requires_complete_bounded_parameters(self):
        from npc_training.utility import _contracts, load_rule_configuration

        rules = _contracts()[3]
        for key, value in (("missing_confidence", 1), ("max_age_s", 0),
                           ("provenance_weights", {"relay": .5}), ("unresolved_weight", 1)):
            bad = deepcopy(rules)
            bad["severe_risk_evidence"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                load_rule_configuration(bad)
