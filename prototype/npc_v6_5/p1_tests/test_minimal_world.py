"""WP-07A unit and integration tests for the complete 20-actor, 3-site minimal cultivation world."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from npc_training.p1_minimal_world import (
    SITES,
    build_minimal_world_checkpoint,
    continue_minimal_world,
    run_twenty_person_minimal_world,
)
from npc_training.versioning import digest_json


class TwentyPersonMinimalWorldTest(TestCase):
    def test_twenty_person_three_site_world_meets_v1_2_requirements(self):
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            result = run_twenty_person_minimal_world(seed=17, scratch=Path(tmp), cross_process=True)
        self.assertEqual(result["actors"], 20)
        self.assertEqual(result["sites"], list(SITES))
        self.assertEqual(set(result["sites_used"]), set(SITES))
        for site in SITES:
            self.assertGreater(result["site_activities"][site], 0, f"site {site} had no real activity")
        self.assertGreaterEqual(len(result["travel_records"]), 1)
        for tr in result["travel_records"]:
            self.assertIn(tr["origin"], SITES)
            self.assertIn(tr["destination"], SITES)
            self.assertNotEqual(tr["origin"], tr["destination"])
        self.assertTrue(result["traits_values_valid"])
        self.assertEqual(result["unique_personality_value_profiles"], 20)
        self.assertGreaterEqual(result["unique_morality_profiles"], 10)
        self.assertGreaterEqual(result["unique_belief_sets"], 5)
        self.assertGreaterEqual(result["min_goals_per_actor"], 2)
        self.assertTrue(result["initial_dual_goal_all_valid"])
        self.assertTrue(result["dual_goal_contrast_passed"])
        self.assertTrue(result["all_actors_decided"])
        self.assertTrue(result["resource_competition"]["material_conflict_rejected"])
        self.assertTrue(result["resource_competition"]["furnace_conflict_rejected"])
        self.assertTrue(result["resource_competition"]["cancel_released"])
        # WP-01: autonomous knowledge.investigate executed & private
        self.assertTrue(result["investigation_audit"]["inv_15_executed"])
        self.assertEqual(result["investigation_audit"]["npc15_outcome"], "verified")
        self.assertTrue(result["investigation_audit"]["npc15_belief_updated"])
        self.assertFalse(result["investigation_audit"]["private_result_leaked_to_others"])
        self.assertTrue(result["investigation_audit"]["post_investigation_score_recomputed"])
        # WP-02: npc.10 alternative furnace.alt borrow settled & completed
        self.assertEqual(result["alt_furnace_fulfillment"]["final_phase"], "settled")
        self.assertEqual(result["alt_furnace_fulfillment"]["outcome_cause"], "completed")
        self.assertTrue(result["blockage_recoveries"]["facility_conflict_alt_settled"])
        # WP-05: resource conservation
        self.assertTrue(result["resource_audit"]["totals_conserved"])
        self.assertEqual(result["resource_audit"]["dangling_reservations"], 0)
        self.assertTrue(result["save_replay_equal"])
        self.assertTrue(result["cross_process_save_replay_equal"])
        for required_action in (
            "cultivation.practice", "knowledge.investigate", "knowledge.research", "trade.inquire",
            "trade.offer", "trade.complete", "borrow.offer", "borrow.return", "cooperation.offer",
            "cooperation.complete", "transaction.accept", "transaction.counter",
            "transaction.decline", "transaction.cancel", "travel.depart", "time.wait",
        ):
            self.assertIn(required_action, result["action_templates_observed"])

    def test_private_info_mutation_and_goal_weight_sensitivity(self):
        # 1. Modifying one NPC's private belief does not alter another NPC's observation or utility score
        w_left, _ = build_minimal_world_checkpoint(seed=17)
        w_right, _ = build_minimal_world_checkpoint(seed=17)
        w_right.publish_mind_notice(["npc.00"], dict(
            ref="private.extra.00", subject_ref="valley", claim_key="rumor_note",
            claim_value="secret_only_for_00", source_ref="sect.main",
            provenance="direct_message", confidence=0.8,
        ))
        self.assertNotEqual(w_left.observe_mind("npc.00")["beliefs"], w_right.observe_mind("npc.00")["beliefs"])
        self.assertEqual(w_left.observe_mind("npc.07"), w_right.observe_mind("npc.07"))
        self.assertEqual(w_left.score_actions("npc.07"), w_right.score_actions("npc.07"))

        # 2. Different NPCs have genuinely different goal weights and personality/value/morality profiles
        goal_weight_signatures = set()
        morality_signatures = set()
        for i in range(20):
            ref = f"npc.{i:02}"
            mind = w_left.observe_mind(ref)
            self.assertEqual(len(mind["personality"]), 15)
            self.assertEqual(len(mind["values"]), 10)
            self.assertGreaterEqual(len(mind["goals"]), 2)
            morality_signatures.add(digest_json(mind["morality"]))
            score = w_left.score_actions(ref)
            if score["scores"]:
                weights = {k: round(v["weight"], 6) for k, v in score["scores"][0]["details"]["goals"].items()}
                goal_weight_signatures.add(digest_json(weights))
        self.assertGreaterEqual(len(morality_signatures), 10)
        self.assertGreaterEqual(len(goal_weight_signatures), 10)

        # 3. Advancing time changes deadline urgency and utility scores reasonably
        score_t1 = w_left.score_actions("npc.00")
        w_left.advance(w_left.time_status()["at_s"] + 40)
        score_t41 = w_left.score_actions("npc.00")
        self.assertNotEqual(score_t1["scores"][0]["details"]["goals"], score_t41["scores"][0]["details"]["goals"])
