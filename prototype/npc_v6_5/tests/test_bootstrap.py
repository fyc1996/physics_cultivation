import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PROJECT = Path(__file__).resolve().parents[1]


class BootstrapTest(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", "-m", "npc_training", "smoke", *args],
            cwd=PROJECT, capture_output=True, text=True, encoding="utf-8", check=False,
        )

    def test_default_seed_reproduces_reference_in_fresh_processes(self):
        expected = [2241903809, 1778837931, 3464710496, 1303193990]
        runs = [self.run_cli(), self.run_cli()]
        for run in runs:
            self.assertEqual(run.returncode, 0, run.stderr)
            manifest = json.loads(run.stdout)
            self.assertEqual(manifest["configuration"]["seed"], 17)
            self.assertEqual(manifest["probe"], expected)
        self.assertNotEqual(json.loads(runs[0].stdout)["run_id"], json.loads(runs[1].stdout)["run_id"])

    def test_explicit_seeds_have_frozen_reference_outputs(self):
        for seed, probe in (
            (42, [2746317213, 478163327, 107420369, 3184935163]),
            (113, [131234100, 2808315400, 3726391087, 3487078475]),
        ):
            with self.subTest(seed=seed):
                run = self.run_cli("--seed", str(seed))
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(json.loads(run.stdout)["probe"], probe)

    def test_persisted_manifest_matches_console(self):
        with tempfile.TemporaryDirectory() as folder:
            run = self.run_cli("--output", folder)
            self.assertEqual(run.returncode, 0, run.stderr)
            manifest = json.loads(run.stdout)
            saved = Path(folder) / manifest["run_id"] / "manifest.json"
            self.assertEqual(json.loads(saved.read_text(encoding="utf-8")), manifest)

    def test_invalid_seed_fails_at_cli_boundary(self):
        run = self.run_cli("--seed", "invalid")
        self.assertEqual(run.returncode, 2)
        self.assertIn("--seed", run.stderr)
        self.assertEqual(run.stdout, "")
