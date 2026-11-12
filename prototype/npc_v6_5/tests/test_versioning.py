from pathlib import Path
from hashlib import sha256
import json
import os
from subprocess import run
import sys
import shutil
import tempfile
import unittest

from npc_training.versioning import experiment_version


class VersioningTest(unittest.TestCase):
    def test_fingerprints_distinguish_source_contract_and_effective_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, value in {
                "npc_training/__main__.py": "1", "npc_training/projection.py": "2",
                "contracts/feature_manifest.json": "{}", "configs/p0.json": "{}",
                ".python-version": "3.12.4", "requirements-cpu.lock": "lock",
            }.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(value, encoding="utf-8")
            original = experiment_version({"seed": 17}, root)
            self.assertEqual(original, experiment_version({"seed": 17}, root))
            self.assertNotEqual(original["content_sha256"], experiment_version({"seed": 42}, root)["content_sha256"])
            for name, group in (("npc_training/projection.py", "source"), ("contracts/feature_manifest.json", "contracts"),
                                ("configs/p0.json", "config_files")):
                with self.subTest(group=group):
                    path = root / name
                    saved = path.read_text(encoding="utf-8")
                    path.write_text(saved + "\n", encoding="utf-8")
                    changed = experiment_version({"seed": 17}, root)
                    self.assertNotEqual(changed[group], original[group])
                    self.assertNotEqual(changed["content_sha256"], original["content_sha256"])
                    path.write_text(saved, encoding="utf-8")

    def test_negative_independent_root_blocks_three_versioning_mutations_before_execution(self):
        verifier = Path(__file__).resolve().parents[1] / "tools/verify_acceptance_release.py"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = (
                "npc_training/versioning.py", "npc_training/acceptance.py", "npc_training/acceptance_results.py",
                "npc_training/acceptance_evidence.py", "npc_training/acceptance_provenance.py",
                "contracts/acceptance_source_registrations.json", "contracts/frozen_test_source.schema.json",
                "contracts/coverage_registry.json", "tests/test_g3_acceptance.py",
                "npc_training/acceptance_runtime.py", "tools/verify_acceptance_release.ps1",
                "tests/test_acceptance_runtime.py", "tests/test_versioning.py", "tests/test_acceptance.py", "contracts/p0_05_freeze.json",
            )
            original = b"def fingerprint(*args): return {}\ndef frozen_contract(): return {}\n"
            for name in files:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(original if name.endswith("/versioning.py") else b"evidence")
            manifest = {"schema_version": "npc-acceptance-trust-anchor/1",
                        "files": {name: sha256((root / name).read_bytes()).hexdigest() for name in files}}
            anchor = root / "anchor.json"
            anchor.write_text(json.dumps(manifest), encoding="utf-8")
            pinned = sha256(anchor.read_bytes()).hexdigest()
            command = [sys.executable, "-I", "-B", str(verifier), "--root", str(root),
                       "--anchor", str(anchor), "--trusted-sha256", pinned]
            for edit in (b"\ndef fingerprint(*args): return 'fake'\n",
                         b"\ndef frozen_contract(): return 'forged'\n",
                         b"\ndef verification(): return True\n"):
                with self.subTest(edit=edit):
                    (root / "npc_training/versioning.py").write_bytes(original + edit)
                    result = run(command, capture_output=True, check=False)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn(b"external trust mismatch: npc_training/versioning.py", result.stderr)
            manifest["files"]["npc_training/versioning.py"] = sha256((root / "npc_training/versioning.py").read_bytes()).hexdigest()
            anchor.write_text(json.dumps(manifest), encoding="utf-8")
            self.assertIn(b"external acceptance anchor hash mismatch", run(command, capture_output=True).stderr)

    def test_negative_release_bootstrap_rejects_replaced_verifier_and_anchor(self):
        powershell = shutil.which("pwsh") or shutil.which("powershell")
        self.assertIsNotNone(powershell)
        bootstrap = Path(__file__).resolve().parents[1] / "tools/verify_acceptance_release.ps1"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            verifier = root / "verify.py"
            anchor = root / "anchor.json"
            verifier_bytes = b"raise SystemExit(9)"
            anchor_bytes = b"{}"
            command = [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(bootstrap),
                       "-Root", str(root), "-Verifier", str(verifier), "-Anchor", str(anchor),
                       "-VerifierSha256", sha256(verifier_bytes).hexdigest(),
                       "-AnchorSha256", sha256(anchor_bytes).hexdigest(), "-Python", sys.executable]
            for path, error in ((verifier, b"External verifier SHA-256 mismatch"),
                                (anchor, b"External anchor SHA-256 mismatch")):
                with self.subTest(replaced=path.name):
                    verifier.write_bytes(verifier_bytes)
                    anchor.write_bytes(anchor_bytes)
                    path.write_bytes(path.read_bytes() + b"[modified")
                    result = run(command, capture_output=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(error, result.stderr)

    def test_negative_unapproved_registry_change_breaks_release_anchor(self):
        verifier = Path(__file__).resolve().parents[1] / "tools/verify_acceptance_release.py"
        from runpy import run_path
        code = run_path(str(verifier))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            names = code["REQUIRED"]
            for name in names:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"prior trusted content")
            anchor = root / "anchor.json"
            anchor.write_text(json.dumps({"schema_version": "npc-acceptance-trust-anchor/1",
                                          "files": {name: sha256((root / name).read_bytes()).hexdigest()
                                                    for name in names}}), encoding="utf-8")
            pin = sha256(anchor.read_bytes()).hexdigest()
            target = root / "contracts/acceptance_source_registrations.json"
            target.write_bytes(b'{"registrations":{"unapproved":{}}}')
            with self.assertRaisesRegex(ValueError, "external trust mismatch: contracts/acceptance_source_registrations"):
                code["verify"](root.resolve(), anchor, pin)

    def test_negative_replaced_powershell_launcher_fails_external_preflight(self):
        powershell = shutil.which("pwsh") or shutil.which("powershell")
        self.assertIsNotNone(powershell)
        original = Path(__file__).resolve().parents[1] / "tools/verify_acceptance_release.ps1"
        with tempfile.TemporaryDirectory() as folder:
            launcher = Path(folder) / "launcher.ps1"
            launcher.write_bytes(b"exit 0")
            environment = dict(os.environ, NPC_LAUNCHER_TEST_FILE=str(launcher),
                               NPC_LAUNCHER_TEST_PIN=sha256(original.read_bytes()).hexdigest())
            command = (
                'if ((Get-FileHash -LiteralPath $env:NPC_LAUNCHER_TEST_FILE -Algorithm SHA256).Hash '
                '-ne $env:NPC_LAUNCHER_TEST_PIN) { [Console]::Error.WriteLine("Untrusted launcher"); exit 37 }; '
                '& $env:NPC_LAUNCHER_TEST_FILE'
            )
            result = run([powershell, "-NoProfile", "-Command", command], env=environment, capture_output=True)
            self.assertEqual(result.returncode, 37)
            self.assertIn(b"Untrusted launcher", result.stderr)
