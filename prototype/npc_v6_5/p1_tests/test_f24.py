"""Consolidated F24 subject-reference registration acceptance tests."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from npc_training.p1_f24 import run_f24_acceptance


class F24RegistrationAcceptanceTest(TestCase):
    def test_f24_all_four_groups_pass_in_one_suite(self):
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            result = run_f24_acceptance(Path(tmp))
        self.assertEqual(result["case_id"], "F24")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(
            set(result["groups"].keys()),
            {"ordinary_and_zero_asset", "system_activity_delivery",
             "resource_accounts_and_holders", "consequence_and_historical_replay"},
        )
        for name, detail in result["groups"].items():
            with self.subTest(group=name):
                self.assertEqual(detail["status"], "passed")
