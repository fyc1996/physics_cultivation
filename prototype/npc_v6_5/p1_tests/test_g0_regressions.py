"""Frozen parameter-exact regression tests for R04-R17."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from npc_training.p1_regressions import run_frozen_regressions


class G0FrozenRegressionsTest(TestCase):
    def test_all_frozen_regressions_r04_to_r17_pass(self):
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            results = run_frozen_regressions(Path(tmp))
        expected = [f"R{i:02d}" for i in range(4, 18)]
        self.assertEqual(sorted(results.keys()), expected)
        for case_id in expected:
            with self.subTest(case_id=case_id):
                self.assertEqual(results[case_id]["status"], "passed")
