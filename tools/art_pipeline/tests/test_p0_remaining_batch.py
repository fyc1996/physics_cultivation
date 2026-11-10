"""Offline contract tests for the remaining 31 P0 asset batch.

No Blender/UE5 required. Budget, source mapping, Python syntax, renderer,
review grouping, resumability and strict QA evidence validation are checked.
Never claims actual procedural output or final visual/engine approval.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "config" / "p0_remaining_assets.json"
GENERATOR = ROOT / "blender" / "generate_p0_remaining.py"
MULTI_PBR = ROOT / "blender" / "p0_multi_pbr.py"
PROCESSOR = ROOT / "blender" / "process_static_asset.py"
BATCH = ROOT / "run_p0_batch.py"
POWERSHELL = ROOT / "run_p0_remaining_batch.ps1"


def import_batch():
    spec = importlib.util.spec_from_file_location("p0_batch_for_tests", BATCH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class P0RemainingBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        cls.batch = import_batch()
        cls.generator_text = GENERATOR.read_text(encoding="utf-8")
        cls.pbr_text = MULTI_PBR.read_text(encoding="utf-8")
        cls.processor_text = PROCESSOR.read_text(encoding="utf-8")
        cls.script = POWERSHELL.read_text(encoding="utf-8")

    def test_exact_40_budget_with_nine_frozen_and_31_new(self):
        specs = self.batch.validate_budget(self.data)
        self.assertEqual(len(specs), 31)
        self.assertEqual(len(self.data["scope"]["existing_visual_prototypes"]), 9)
        self.assertEqual(len(set(s["asset_id"] for s in specs)), 31)
        self.assertEqual(len(set(s["asset_id"] for s in specs).intersection(
            self.data["scope"]["existing_visual_prototypes"])), 0)
        self.assertEqual(sum(self.data["counts"].values()), 31)
        expected = {
            "small_rock": 3, "pine": 2, "bamboo": 1,
            "shrub": 3, "grass": 3, "wall": 3, "roof": 2,
            "opening": 2, "structure": 2, "road": 3, "bridge": 1,
            "stall": 1, "sign": 1, "cave": 1, "platform": 1, "herb": 2,
        }
        self.assertEqual(self.data["counts"], expected)
        self.assertEqual(len(self.batch.LABELS), 16)

    def test_budget_rejects_duplicate_frozen_id(self):
        copy = json.loads(json.dumps(self.data))
        copy["specs"][0]["asset_id"] = copy["scope"]["existing_visual_prototypes"][0]
        with self.assertRaises(RuntimeError):
            self.batch.validate_budget(copy)

    def test_all_python_sources_compile_without_blender(self):
        for path in (GENERATOR, MULTI_PBR, PROCESSOR, BATCH):
            with self.subTest(path=str(path)):
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

    def test_all_16_families_have_real_mesh_generator_functions(self):
        for snippet in (
            "def rocks(", "def tree(", "def bamboo(", "def shrub(",
            "def grass(", "def wall(", "def roof(", "def opening(",
            "def structure(", "def road(", "def bridge(", "def cloth_stall(",
            "def sign(", "def cave(", "def platform(", "def herb(",
            "def finalise(", "def lookup(", "SURFACE_COLORS",
            "bmesh.new()", "non_manifold", "len(obj.data.polygons) > MAX_POLYGONS",
            "export_materials=True", "MTL with surface tags not saved",
            "from generate_wood_crate import add_timber",
        ):
            with self.subTest(snippet=snippet):
                self.assertIn(snippet, self.generator_text)
        self.assertIn("len(matches) != 1", self.generator_text)
        self.assertIn("Refusing to regenerate a frozen visual prototype",
                      self.generator_text)

    def test_material_tagging_and_pbr_channels_are_strict(self):
        for snippet in (
            "P0_SURFACE_", "def surface_from_material_name(",
            "def apply_p0_multi_pbr(", "Duplicate surface slots",
            "from wood_pbr import make_wood_maps",
            "p0_surface_pbr_v1", "Normal_OpenGL", "BaseColor",
            "Roughness", "obj.data.materials[index] = pbr",
            "Missing P0 material tag after OBJ import",
        ):
            with self.subTest(snippet=snippet):
                self.assertIn(snippet, self.pbr_text)
        self.assertIn("'--p0-multi-pbr'", self.processor_text)
        self.assertIn("apply_p0_multi_pbr", self.processor_text)
        self.assertIn("weld_shared_vertices=not (a.wood_crate_pbr or a.p0_multi_pbr)",
                      self.processor_text)
        # Original public entry points are preserved.
        self.assertIn("'--wood-crate-pbr', '--wood-pbr'", self.processor_text)
        self.assertIn("'--rock-pbr'", self.processor_text)
        self.assertIn("'--stone-step-pbr'", self.processor_text)

    def test_batch_enforces_qa_and_resumes_only_valid_successes(self):
        code = BATCH.read_text(encoding="utf-8")
        for snippet in (
            "def validate_attempt(", "non_manifold_edges",
            "collision_generated", "surface_tags", "nonempty(required)",
            "merge_by_distance_applied", "dimensions_cm",
            "p0_surface_pbr_v1", "preview_back_view",
            "def next_attempt(", "pipeline_fingerprint",
            "validate_attempt(spec, attempt)",
            "write_json(asset_dir / \"latest.json\", state)",
            "run_summary.json", "review.html", "contract-tests.log",
        ):
            if snippet == "preview_back_view":
                snippet = "--preview-back-view"
            with self.subTest(snippet=snippet):
                self.assertIn(snippet, code)
        self.assertIn("if failed or len(results) != len(specs):", code)
        self.assertIn("build_review_bundle(", code)
        self.assertIn("p0_remaining_review_bundle.zip", code)
        self.assertNotIn("HUMAN_APPROVED = True", code)
        self.assertNotIn("cli.py transition", code)

    def test_powershell_one_command_and_no_unsafe_encoding(self):
        self.assertTrue(self.script.isascii())
        self.assertIn("run_p0_batch.py", self.script)
        self.assertIn("--run-tests", self.script)
        self.assertIn("--blender", self.script)
        self.assertIn("Start-Process -FilePath $review", self.script)
        self.assertIn("if ($exitCode -ne 0)", self.script)
        self.assertNotIn("run_stall_pilot.ps1", self.script)
        self.assertNotIn("run_crate_pilot.ps1", self.script)

    def test_offline_review_contains_each_family_and_failure_evidence(self):
        entries = [
            {
                "asset_id": spec["asset_id"],
                "family": spec["family"],
                "variant": spec["variant"],
                "attempt": "attempt_001",
                "status": "FAILED",
                "error": "simulated failure",
            }
            for spec in self.data["specs"]
        ]
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "review.html"
            self.batch.review_html(self.data, entries, dest)
            page = dest.read_text(encoding="utf-8")
        self.assertEqual(page.count("simulated failure"), 31)
        for family, label in self.batch.LABELS.items():
            with self.subTest(family=family):
                self.assertIn(label, page)
        self.assertIn("FAILED: 31 / 31", page)
        self.assertIn("HUMAN_APPROVED", page)
        self.assertIn("UE5", page)

    def test_bad_qa_evidence_cannot_pass(self):
        spec = self.data["specs"][0]
        aid = spec["asset_id"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "raw"
            qa_path = root / "processed" / "reports"
            raw.mkdir(parents=True)
            qa_path.mkdir(parents=True)
            (raw / f"{aid}.generation.json").write_text(
                json.dumps({
                    "asset_id": aid, "generator": "blender_p0_remaining_v1",
                    "family": spec["family"], "variant": spec["variant"],
                    "seed": spec["seed"],
                    "metrics": {
                        "non_manifold_edges": 0, "uv_layers": 1,
                        "parts": 1, "faces": 100,
                        "dimensions_cm": spec["target_dimensions_cm"],
                        "surface_tags": ["stone"],
                    },
                }), encoding="utf-8"
            )
            (qa_path / f"{aid}.json").write_text(
                json.dumps({
                    "asset_id": aid, "quality_status": "REVIEW_REQUIRED",
                    "metrics": {
                        "non_manifold_edges": 12, "uv_layers": 1,
                        "materials": 1, "faces": 100,
                        "collision_generated": True,
                        "mesh_cleanup": {
                            "merge_by_distance_applied": False,
                            "non_manifold_after_cleanup": 12,
                        },
                        "dimensions_cm": spec["target_dimensions_cm"],
                    },
                    "pbr": {"generator": "p0_surface_pbr_v1",
                            "surface_tags": ["stone"], "files": {}},
                }), encoding="utf-8"
            )
            with self.assertRaisesRegex(RuntimeError, "mesh/collision/material"):
                self.batch.validate_attempt(spec, root)

    def test_dry_run_does_not_require_blender_or_write_outputs(self):
        with mock.patch.object(self.batch, "REPORT_DIR") as ignored:
            status = self.batch.main([
                "--blender", "C:/this/blender/does/not/exist.exe",
                "--dry-run",
            ])
        self.assertEqual(status, 0)


if __name__ == "__main__":
    unittest.main()
