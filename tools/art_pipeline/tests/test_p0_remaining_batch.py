"""Offline contract tests for the remaining 31 P0 asset batch.

No Blender/UE5 required. Budget, source mapping, Python syntax, renderer,
review grouping, resumability and strict QA evidence validation are checked.
Never claims actual procedural output or final visual/engine approval.
"""
from __future__ import annotations

import ast
import importlib.util
import json
from contextlib import ExitStack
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
        # Use a reviewed V1-retained item so the test reaches topology QA,
        # rather than being rejected earlier by the new V2 visual-revision gate.
        spec = next(item for item in self.data["specs"]
                    if item["visual_revision"] == 1)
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

    def test_reviewed_v1_v2_reuse_and_v3_five_target_split(self):
        specs = self.batch.validate_budget(self.data)
        retained_v1 = {s["asset_id"] for s in specs if s["visual_revision"] == 1}
        retained_v2 = {s["asset_id"] for s in specs if s["visual_revision"] == 2}
        revise_v3 = {s["asset_id"] for s in specs if s["visual_revision"] == 3}
        self.assertEqual(retained_v1, self.batch.RETAINED_V1)
        self.assertEqual(retained_v2, self.batch.RETAINED_V2)
        self.assertEqual(revise_v3, self.batch.REVISE_V3)
        self.assertEqual((len(retained_v1), len(retained_v2), len(revise_v3)),
                         (12, 14, 5))
        self.assertEqual(len(retained_v1 | retained_v2 | revise_v3), 31)
        self.assertFalse(retained_v1 & retained_v2)
        self.assertFalse(retained_v2 & revise_v3)
        self.assertTrue(self.batch.may_reuse_retained_v1(
            "ENV_WALL_A001", self.batch.BASELINE_V1_FINGERPRINT, True
        ))
        self.assertFalse(self.batch.may_reuse_retained_v1(
            "ENV_CAVE_ENTRANCE_A001", self.batch.BASELINE_V1_FINGERPRINT, True
        ))
        self.assertTrue(self.batch.may_reuse_retained_v2(
            "ENV_CAVE_ENTRANCE_A001", self.batch.BASELINE_V2_FINGERPRINT, True
        ))
        self.assertFalse(self.batch.may_reuse_retained_v2(
            "ENV_PINE_A001", self.batch.BASELINE_V2_FINGERPRINT, True
        ))
        self.assertFalse(self.batch.may_reuse_retained_v2(
            "ENV_CAVE_ENTRANCE_A001", "stale", True
        ))
        self.assertFalse(self.batch.may_reuse_retained_v2(
            "ENV_CAVE_ENTRANCE_A001", self.batch.BASELINE_V2_FINGERPRINT, False
        ))

    def test_crlf_safe_reviewed_v1_dependency_lock(self):
        # Git for Windows commonly checks out files as CRLF. Reuse remains
        # safe if only line separators differ; any source-byte change
        # beyond CRLF normalization must disable the 12-item exception.
        keys = ("PROCESSOR", "MULTI_PBR", "WOOD_PBR", "STONE_PBR",
                "CRATE_HELPER")
        with tempfile.TemporaryDirectory() as tmp:
            baseline = {}
            paths = {}
            for key in keys:
                original = getattr(self.batch, key)
                path = Path(tmp) / original.name
                lf = ("# identical baseline " + key + "\n").encode("ascii")
                path.write_bytes(lf.replace(b"\n", b"\r\n"))
                baseline[path.name] = self.batch.git_blob_sha_bytes(lf)
                paths[key] = path
            with ExitStack() as stack:
                for key, path in paths.items():
                    stack.enter_context(mock.patch.object(self.batch, key, path))
                stack.enter_context(mock.patch.object(
                    self.batch, "BASELINE_SUPPORT_BLOBS", baseline
                ))
                self.assertTrue(self.batch.supports_legacy_reuse())
                paths["PROCESSOR"].write_bytes(
                    paths["PROCESSOR"].read_bytes() + b"# changed\r\n"
                )
                self.assertFalse(self.batch.supports_legacy_reuse())

    def test_new_semantic_qa_rejects_old_gable_and_blocked_cave(self):
        roof = next(s for s in self.data["specs"]
                    if s["asset_id"] == "ENV_ROOF_A001")
        good_roof = {
            "visual_revision": 2,
            "metrics": {
                "part_counts": {"Gable_Ridge": 1},
                "design_checks": {"gable_side_pitch_rad": [[-1, .36], [1, -.36]]},
            },
        }
        self.batch.validate_visual_revision(roof, good_roof)
        bad_roof = json.loads(json.dumps(good_roof))
        bad_roof["metrics"]["design_checks"]["gable_side_pitch_rad"] = [
            [-1, -.36], [1, .36]
        ]
        with self.assertRaisesRegex(RuntimeError, "Gable roof pitch"):
            self.batch.validate_visual_revision(roof, bad_roof)

        cave = next(s for s in self.data["specs"]
                    if s["asset_id"] == "ENV_CAVE_ENTRANCE_A001")
        blocked = {
            "visual_revision": 2,
            "metrics": {
                "part_counts": {
                    "Recessed_Cave_Return": 2, "Stone_Threshold": 1,
                    "Cave_Dark_Opening": 1,
                }
            },
        }
        with self.assertRaisesRegex(RuntimeError, "black plane"):
            self.batch.validate_visual_revision(cave, blocked)
        del blocked["metrics"]["part_counts"]["Cave_Dark_Opening"]
        self.batch.validate_visual_revision(cave, blocked)

    def test_v3_semantic_gates_reject_old_pine_bamboo_and_potted_herbs(self):
        specimens = {s["asset_id"]: s for s in self.data["specs"]}
        cases = (
            ("ENV_PINE_A001",
             {"Pine_Lateral_Bough": 9,
              "Pine_Secondary_Bough": 54,
              "Flat_Pine_Needle_Spray": 54, "Pine_Crown_Fan": 36},
             "Pine_Crown_Fan"),
            ("ENV_BAMBOO_A001",
             {"Jointed_Bamboo_Culm": 8, "Bamboo_Node_Collar": 48,
              "Lanceolate_Bamboo_Leaf": 240},
             "Lanceolate_Bamboo_Leaf"),
            ("ENV_SPIRIT_HERB_A001",
             {"Herb_Root_Knot": 3, "Moonleaf_Low_Rosette_Blade": 6,
              "Rounded_Moonleaf": 12, "Moonleaf_Jade_Bud": 3},
             "Moonleaf_Low_Rosette_Blade"),
            ("ENV_SPIRIT_HERB_A002",
             {"Herb_Root_Knot": 3, "Jade_Fern_Arching_Rachis": 18,
              "Jade_Fern_Pinna": 108},
             "Jade_Fern_Pinna"),
        )
        for aid, expected, crucial in cases:
            spec = specimens[aid]
            valid = {"visual_revision": 3,
                     "metrics": {"part_counts": dict(expected)}}
            with self.subTest(asset=aid):
                self.batch.validate_visual_revision(spec, valid)
                changed = json.loads(json.dumps(valid))
                changed["metrics"]["part_counts"].pop(crucial)
                with self.assertRaisesRegex(RuntimeError, "visual revision component missing"):
                    self.batch.validate_visual_revision(spec, changed)
        bad_soil = {"visual_revision": 3,
                    "metrics": {"part_counts": dict(cases[2][1],
                              Herb_Loose_Soil=1)}}
        with self.assertRaisesRegex(RuntimeError, "soil display disc"):
            self.batch.validate_visual_revision(
                specimens["ENV_SPIRIT_HERB_A001"], bad_soil
            )

    def test_new_closed_blade_and_cloth_mesh_topology(self):
        # Execute only the two pure face-index helpers from the actual
        # generator AST. The topological invariant is two incident faces
        # per undirected edge; no Blender is required to detect regressions.
        from collections import Counter
        source = ast.parse(self.generator_text)
        names = {"closed_ring_faces", "closed_sheet_faces"}
        funcs = [n for n in source.body
                 if isinstance(n, ast.FunctionDef) and n.name in names]
        self.assertEqual({n.name for n in funcs}, names)
        node = ast.Module(body=funcs, type_ignores=[])
        ast.fix_missing_locations(node)
        namespace = {}
        exec(compile(node, str(GENERATOR), "exec"), namespace)
        for label, faces in (
            ("leaf", namespace["closed_ring_faces"](4)),
            ("cloth", namespace["closed_sheet_faces"](4, 13)),
        ):
            with self.subTest(label=label):
                edges = Counter()
                for face in faces:
                    self.assertEqual(len(set(face)), len(face))
                    for a, b in zip(face, face[1:] + face[:1]):
                        self.assertNotEqual(a, b)
                        edges[tuple(sorted((a, b)))] += 1
                self.assertTrue(edges)
                self.assertEqual(set(edges.values()), {2})

    def test_natural_family_shape_and_cultural_sign_contracts(self):
        for text in (
            "def leaf(", "def branch(", "def cloth_panel(",
            "closed_ring_faces", "closed_sheet_faces",
            "Pine_Lateral_Bough", "Flat_Pine_Needle_Spray",
            "Pine_Secondary_Bough", "Pine_Crown_Fan",
            "Bamboo_Node_Collar", "Lanceolate_Bamboo_Leaf",
            "Grounded_Shrub_Branch", "Shrub_Individual_Leaf",
            "Curved_Grass_Blade", "Rounded_Moonleaf", "Jade_Fern_Pinna",
            "deck.rotation_euler.x = -side * .36",
            "Recessed_Cave_Return",
            "Muted_Woven_Cloth_Panel",
            "Road_Transition_Pebble",
            "Small_Octagonal_Seal",
        ):
            with self.subTest(text=text):
                self.assertIn(text, self.generator_text)
        for stale in ("Cave_Dark_Opening", '"Sign_Emblem_Cross"',
                      "Pine_Needle_Cluster", '"Grass_Blade"'):
            with self.subTest(stale=stale):
                self.assertNotIn(stale, self.generator_text)

    def test_dry_run_does_not_require_blender_or_write_outputs(self):
        with mock.patch.object(self.batch, "REPORT_DIR") as ignored:
            status = self.batch.main([
                "--blender", "C:/this/blender/does/not/exist.exe",
                "--dry-run",
            ])
        self.assertEqual(status, 0)


if __name__ == "__main__":
    unittest.main()
