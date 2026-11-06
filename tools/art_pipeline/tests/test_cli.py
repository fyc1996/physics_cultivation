from __future__ import annotations
import argparse
import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "cli.py"
SPEC = importlib.util.spec_from_file_location("art_pipeline_cli", MODULE_PATH)
assert SPEC and SPEC.loader
cli = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cli)

class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.registry = Path(self.temp_dir.name) / "asset_registry.jsonl"
        self.args = argparse.Namespace(
            asset_id="ENV_ROCK_LARGE_A001", name="山谷大型岩石 A",
            category="environment", asset_type="rock",
            style_version="PC-XIANXIA-SEMI-REALISTIC-V1",
            dimensions_cm=[240.0, 180.0, 210.0],
            reference=["art/references/master/overall_style.png"],
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_create_and_latest_snapshot(self):
        created = cli.create_asset(self.args, self.registry)
        self.assertEqual(created["status"], "REQUESTED")
        self.assertEqual(created["revision"], 1)
        self.assertEqual(cli.latest_records(self.registry)[created["asset_id"]]["name"], "山谷大型岩石 A")

    def test_transition_appends_snapshot_and_history(self):
        cli.create_asset(self.args, self.registry)
        cli.transition_asset(self.args.asset_id, "CONCEPT_READY", "concept generated", self.registry)
        approved = cli.transition_asset(self.args.asset_id, "CONCEPT_APPROVED", "looks good", self.registry)
        self.assertEqual(approved["revision"], 3)
        self.assertEqual(approved["status"], "CONCEPT_APPROVED")
        self.assertEqual(len(approved["history"]), 3)
        self.assertEqual(len(cli.read_snapshots(self.registry)), 3)

    def test_invalid_transition_is_rejected(self):
        cli.create_asset(self.args, self.registry)
        with self.assertRaises(cli.PipelineError):
            cli.transition_asset(self.args.asset_id, "HUMAN_APPROVED", "skip gates", self.registry)

    def test_duplicate_asset_is_rejected(self):
        cli.create_asset(self.args, self.registry)
        with self.assertRaises(cli.PipelineError):
            cli.create_asset(self.args, self.registry)

    def test_asset_id_validation(self):
        for invalid in ("a", "lower_case", "HAS SPACE", "../BAD"):
            with self.subTest(invalid=invalid), self.assertRaises(cli.PipelineError):
                cli.validate_asset_id(invalid)

    def test_manual_approval_sets_review_flag(self):
        cli.create_asset(self.args, self.registry)
        for status in ("CONCEPT_READY", "CONCEPT_APPROVED", "MODEL_READY", "PROCESSING", "QA_PASSED"):
            cli.transition_asset(self.args.asset_id, status, "test", self.registry)
        approved = cli.transition_asset(self.args.asset_id, "HUMAN_APPROVED", "approved by reviewer", self.registry)
        self.assertTrue(approved["review"]["approved"])
        self.assertEqual(approved["review"]["notes"], "approved by reviewer")

if __name__ == "__main__":
    unittest.main()
