"""Integration checks for the V1.2 P1-07 fixed and headless worlds."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

from npc_training.p1_smoke import run_smoke


class P1SmokeTest(TestCase):
    def test_fixed_worlds_record_settlement_and_replanning(self):
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            result = run_smoke("fixed", 17, Path(tmp))
            worlds = {case["id"]: case for case in result["worlds"]}
            self.assertEqual([row["actors"] for row in worlds.values()], [2, 3, 5])
            self.assertEqual(worlds["two-trade"]["balances"], {"a": 16, "b": 24})
            redirected = worlds["three-replan"]["transactions"]
            self.assertEqual([row["outcome_cause"] for row in redirected], ["refused", "completed"])
            self.assertEqual([row["roles"]["seller"] for row in redirected], ["b", "c"])
            borrow = worlds["five-borrow"]
            self.assertEqual(borrow["borrow_outcomes"], ["refused", "withdrawn", "fulfillment_expired", "completed"])
            self.assertTrue(borrow["save_replay_equal"])
            self.assertEqual(borrow["balances"]["a"], 20)
            commission = next(row for row in borrow["transactions"] if row["transaction_ref"] == borrow["commission_ref"])
            self.assertEqual((commission["kind"], commission["phase"]), ("commission", "settled"))
            self.assertEqual((borrow["balances"]["d"], borrow["balances"]["c"]), (17, 23))

    def test_twenty_person_smoke_replays_and_checks_personal_work(self):
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            report = run_smoke("headless", 17, Path(tmp))
            case, = report["worlds"]
            self.assertEqual(case["actors"], 20)
            self.assertEqual(case["practice_completed"], 9)
            self.assertEqual(case["research_completed"], 9)
            self.assertEqual(case["mind_experience"], 18)
            self.assertEqual(case["transactions"][0]["phase"], "settled")
            self.assertTrue(case["save_replay_equal"])
            self.assertTrue(all(log["score"]["score_mode"] == "runtime" for log in case["decisions"]))
            ids = [event["sequence"] for event in case["events"]]
            self.assertEqual(ids, list(range(1, len(ids) + 1)))

    def test_cli_same_seed_produces_identical_evidence(self):
        args = [sys.executable, "-B", "-X", "utf8", "-m", "npc_training.p1_smoke", "--suite", "fixed", "--seed", "17"]
        left = subprocess.check_output(args, encoding="utf-8", timeout=30)
        right = subprocess.check_output(args, encoding="utf-8", timeout=30)
        self.assertEqual(left, right)
        self.assertFalse(json.loads(left)["authorizes_formal_training"])

    def test_r10_hidden_stock_changes_confirmation_without_leaking_into_scores(self):
        from npc_training.p1_smoke import hidden_stock_pair

        evidence = hidden_stock_pair()
        cases = evidence["worlds"]
        self.assertEqual(evidence["case_id"], "R10")
        self.assertEqual(evidence["status"], "passed")
        self.assertEqual(evidence["unexecuted"], [])
        self.assertEqual(cases[0]["score"], cases[1]["score"])
        self.assertEqual([row["confirmation"]["decision"] for row in cases], ["accepted", "rejected"])
        self.assertEqual([row["inquiry"]["outcome"] for row in cases], ["supply_available", "supply_unavailable"])
        self.assertEqual(cases[1]["owner_stones_after"], 20)

    def test_extreme_and_zero_personality_and_values_have_finite_scores(self):
        from npc_training.p1_smoke import extreme_profiles

        rows = extreme_profiles(17)
        self.assertEqual([row["raw_value"] for row in rows], [0, 100])
        for row in rows:
            scores = row["score"]["scores"]
            self.assertTrue(scores)
            self.assertAlmostEqual(sum(scores[0]["details"]["values"]["weights"].values()), 1)

    def test_f29_real_replay_passes_all_frozen_assertions(self):
        from npc_training.p1_f29 import replay_f29

        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            result = replay_f29(Path(tmp))
        self.assertEqual(result["case_id"], "F29")
        self.assertEqual(len(result["replay_steps"]), 6)
        self.assertTrue(result["retry"]["identical"])
        goal_status = result["replay_steps"][-1]["observations"]["A"]["goals"]["goal.borrow"]["status"]
        self.assertEqual(goal_status, "completed")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["unmet_assertions"], [])
        # Step 2 (declined) must keep goal.borrow active
        self.assertEqual(result["replay_steps"][1]["observations"]["A"]["goals"]["goal.borrow"]["status"], "active")

    def test_unified_cli_verify_g0_authorizes_formal_training(self):
        args = [sys.executable, "-B", "-X", "utf8", "-m", "npc_training.cli", "verify_g0", "--seed", "17"]
        out = subprocess.check_output(args, encoding="utf-8", timeout=90)
        data = json.loads(out)
        self.assertTrue(data["authorizes_formal_training"])
        self.assertEqual(data["minimal_world_config_check"]["status"], "passed")
        self.assertIn("F34", data["g0_cases"]["pending"])
        self.assertEqual(data["g0_cases"]["pending"]["F34"]["status"], "passed")
        for cid in ("R01", "R02", "R03"):
            self.assertEqual(data["g0_cases"]["regression"][cid]["tests_run"], 1)
        for key, count in data["authority_violations"].items():
            self.assertEqual(count, 0, f"authority violation {key} was non-zero")
        for group in ("regression", "pending"):
            for cid, row in data["g0_cases"][group].items():
                with self.subTest(group=group, case_id=cid):
                    self.assertEqual(row["status"], "passed")

    def test_missing_save_replay_equal_is_not_defaulted_to_pass(self):
        from npc_training.p1_smoke import _check_smoke_save_requirements

        divergences, details = _check_smoke_save_requirements(
            [{"id": "two-trade"}, {"id": "three-replan"}, {"id": "five-borrow"}, {"id": "twenty-headless"}],
            {"save_replay_equal": True},  # missing cross_process_save_replay_equal
        )
        self.assertEqual(divergences, 3)
        self.assertEqual(details["two-trade"], "not_required")
        self.assertEqual(details["five-borrow"], "failed")
        self.assertEqual(details["twenty-headless"], "failed")
        self.assertEqual(details["twenty-minimal-world"], "failed")

    def test_authority_violation_audit_detects_real_tampered_event_and_resource_loss(self):
        from npc_training.p1_smoke import _audit_authority_violations

        tampered_event = {
            "schema_version": "npc-authority-event/2", "event_ref": "event.1", "sequence": 1,
            "at_s": 0, "kind": "investigation_result", "actor_refs": ["ghost_actor"],
            "resource_refs": [], "source": {"kind": "actor_command", "ref": "c1"},
            "result": "applied", "data": {},
        }
        minimal_bad = {
            "snapshot": {"world": {"actor_refs": ["npc.00"], "collective_owners": []}, "site_refs": ["sect"]},
            "events": [tampered_event],
            "resource_audit": {"totals_conserved": False, "dangling_reservations": 1,
                               "alt_furnace_owner": "npc.04", "shared_furnace_owner": "npc.03"},
            "investigation_audit": {"private_result_leaked_to_others": True},
        }
        viol = _audit_authority_violations(
            {"worlds": []}, minimal_bad, {"status": "passed"}, {"F27-label": {"status": "passed", "max_score_diff": 0.0}},
            {"status": "passed", "combinations": {}}, {"status": "passed", "events": []},
            {"R10": {"status": "passed", "worlds": []}}, save_divergences=0,
        )
        self.assertGreater(viol["invalid_event_count"], 0)
        self.assertGreater(viol["invalid_actor_reference_count"], 0)
        self.assertGreater(viol["resource_conservation_violation_count"], 0)
        self.assertGreater(viol["information_leak_count"], 0)
        self.assertGreater(viol["authority_violation_count"], 0)
        self.assertEqual(viol["validation_check_failures"], 0)
