"""Blender-free contract checks for P0 ordinary wooden-crate pilot.

These tests do NOT claim a successful Blender/FBX/UE5 execution; actual PNG
and QA reports must come from the user's local Windows installation.
"""
import ast
import json
import unittest
from types import SimpleNamespace
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "wood_crate_profiles.json"
GENERATOR = ROOT / "blender" / "generate_wood_crate.py"
WOOD = ROOT / "blender" / "wood_pbr.py"
PROCESSOR = ROOT / "blender" / "process_static_asset.py"
RUNNER = ROOT / "run_crate_pilot.ps1"
DIAGNOSTIC = ROOT / "diagnose_crate_failure.ps1"


class WoodCrateContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = json.loads(CONFIG.read_text(encoding="utf-8"))
        cls.generator = GENERATOR.read_text(encoding="utf-8")
        cls.wood = WOOD.read_text(encoding="utf-8")
        cls.processor = PROCESSOR.read_text(encoding="utf-8")
        cls.runner = RUNNER.read_text(encoding="utf-8")

    def test_two_p0_slots_only_first_is_enabled(self):
        self.assertEqual(self.payload["schema_version"], 1)
        types = self.payload["crate_types"]
        self.assertEqual(set(types), {"ordinary", "reinforced"})
        self.assertEqual(types["ordinary"]["asset_id"], "ENV_CRATE_WOOD_A001")
        self.assertEqual(types["reinforced"]["asset_id"], "ENV_CRATE_WOOD_A002")
        self.assertTrue(types["ordinary"]["enabled_for_pilot"])
        self.assertFalse(types["reinforced"]["enabled_for_pilot"])
        self.assertEqual(types["ordinary"]["target_dimensions_cm"], [92, 68, 72])

    def test_plank_dimensions_are_constructible(self):
        for name, p in self.payload["crate_types"].items():
            with self.subTest(crate=name):
                w, d, h = p["target_dimensions_cm"]
                post, wall = p["corner_post_cm"], p["wall_thickness_cm"]
                bottom, lid = p["bottom_thickness_cm"], p["lid_thickness_cm"]
                gap, rows = p["seam_gap_cm"], p["wall_rows"]
                self.assertLess(2 * post, min(w, d))
                self.assertLess(wall, post)
                self.assertGreater((h - lid - bottom - (rows - 1) * gap) / rows, wall)
                for n in (p["lid_planks"], p["bottom_planks"]):
                    self.assertGreater((d - (n - 1) * gap) / n, wall)
                self.assertGreater(p["edge_bevel_cm"], 0)

    def test_blender_python_sources_are_syntax_valid(self):
        for path in (GENERATOR, WOOD, PROCESSOR):
            with self.subTest(script=path.name):
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

    def test_grain_uv_aligned_with_longitudinal_timbers(self):
        # Extract only the pure UV function; importing bpy isn't required.
        tree = ast.parse(self.generator)
        func = next(node for node in tree.body
                    if isinstance(node, ast.FunctionDef) and node.name == "uv_for_face")
        isolated = ast.Module(body=[func], type_ignores=[])
        ast.fix_missing_locations(isolated)
        context = {}
        exec(compile(isolated, str(GENERATOR), "exec"), context)
        uv = context["uv_for_face"]
        for grain, normal_axis, left, right in (
            ("X", 1, (-0.5, 0, 0), (0.5, 0, 0)),
            ("Y", 0, (0, -0.5, 0), (0, 0.5, 0)),
            ("Z", 0, (0, 0, -0.5), (0, 0, 0.5)),
        ):
            with self.subTest(grain=grain):
                a = uv(left, (1, 1, 1), grain, normal_axis, 1)
                b = uv(right, (1, 1, 1), grain, normal_axis, 1)
                self.assertLess(a[0], b[0])
                self.assertAlmostEqual(a[1], b[1])
                for component in a + b:
                    self.assertGreaterEqual(component, 0.0)
                    self.assertLessEqual(component, 1.0)
        self.assertNotEqual(uv((0, 0, 0), (1, 1, 1), "X", 1, 0),
                            uv((0, 0, 0), (1, 1, 1), "X", 1, 3))

    def test_generator_uses_real_planks_and_manifold_gate(self):
        for signature in (
            "Corner_Post", "Front_Back_Board", "Side_Board", "Lid",
            "Bottom", "bpy.ops.object.join()", "modifier_apply",
            "non_manifold_edges", "OBJ_EXPORT_DONE", "GENERATION_REPORT_WRITTEN",
            "blender_procedural_wood_crate_v1", "uv_for_face",
            "export_uv=True", "enabled_for_pilot",
        ):
            with self.subTest(signature=signature):
                self.assertIn(signature, self.generator)
        self.assertIn('choices=("ordinary",)', self.generator)
        self.assertNotIn('bpy.ops.uv.smart_project', self.generator)

    def test_wood_material_is_separate_from_stone(self):
        for signature in (
            "def make_wood_maps(", "rng = np.random.default_rng(seed)",
            "grain =", "roughness", "normal_opengl", "base_color",
            "procedural_wood_uv_atlas_v2", "variation_tiles",
            "normal_convention", "T_{asset_id}_BaseColor.png",
        ):
            with self.subTest(signature=signature):
                self.assertIn(signature, self.wood)
        self.assertNotIn("apply_rock_pbr(", self.wood)
        self.assertIn("from rock_pbr import _save_image, _pbr_material", self.wood)

    def test_wood_review_v2_is_less_wavy_and_less_embossed(self):
        # The visual review found v1 grain too ripple-like and pale. Keep the
        # first art adjustment modest and the runner's actual PBR version gate
        # in sync; no geometry, rock or step adjustments.
        self.assertIn("matte_aged_wood_review_v2", self.wood)
        self.assertIn("normal_strength", self.wood)
        self.assertIn('default_value = 0.55', self.wood)
        self.assertIn("0.010 * np.sin", self.wood)
        self.assertIn("band_arg * 18", self.wood)
        self.assertIn("0.085 * grain", self.wood)
        self.assertIn("((0.435, 1.00), (0.333, 0.91), (0.250, 0.78))", self.wood)
        self.assertIn('normal_strength - 0.55', self.runner)
        self.assertNotIn("procedural_wood_uv_atlas_v1", self.runner)

    def test_processor_selects_exclusive_wood_pbr(self):
        self.assertIn("'--wood-crate-pbr'", self.processor)
        self.assertIn("a.wood_crate_pbr, a.prototype_rock_material", self.processor)
        self.assertIn("from wood_pbr import apply_wood_pbr", self.processor)
        self.assertIn("pbr_preview=(a.rock_pbr or a.stone_step_pbr or a.wood_crate_pbr)", self.processor)
        self.assertIn("pbr_info['files']", self.processor)

    def test_runner_is_single_asset_and_checks_real_outputs(self):
        for signature in (
            "ENV_CRATE_WOOD_A001", "D:\\Blender Foundation\\Blender 5.2\\blender.exe",
            "Using Blender: $blenderExe", "$env:BLENDER_EXE",
            '"--crate-type", "ordinary"', '"--wood-crate-pbr"',
            "Assert-NonEmptyFile", "run_summary.json", "review.html",
            "blender.crash.txt", "generation.stage.log",
            "processing.stage.log", "generation.log", "processing.log",
            "non_manifold_edges", "collision_generated", "uv_layers",
            "dimension drift exceeds 7 percent", "procedural_wood_uv_atlas_v2",
            "T_${assetId}_Normal_OpenGL.png", "READY_FOR_REVIEW",
        ):
            with self.subTest(signature=signature):
                self.assertIn(signature, self.runner)
        self.assertEqual(self.runner.count('"--checkpoint-file"'), 2)
        self.assertNotIn("ENV_CRATE_WOOD_A002", self.runner)

    def test_existing_failed_batch_can_be_diagnosed_without_blender(self):
        diagnostic = DIAGNOSTIC.read_text(encoding="utf-8")
        self.assertIn("run_summary.json", diagnostic)
        self.assertIn("processed", diagnostic)
        self.assertIn("non_manifold_edges", diagnostic)
        self.assertIn("collision_generated", diagnostic)
        self.assertIn("uv_layers", diagnostic)
        self.assertIn("materials", diagnostic)
        self.assertIn("diagnostic_summary.txt", diagnostic)
        self.assertIn("Get-ChildItem", diagnostic)
        self.assertNotIn('"--python"', diagnostic)
        for specific in (
            "Crate QA non_manifold_edges must be 0",
            "Crate QA collision_generated must be true",
            "Crate QA uv_layers must be >= 1",
            "Crate QA materials must be >= 1",
        ):
            with self.subTest(specific=specific):
                self.assertIn(specific, self.runner)

    def test_cleanup_preserves_timber_shells_but_rock_can_weld(self):
        # Execute the real clean_mesh implementation with a tiny bmesh stub.
        # This catches accidental reintroduction of a global crate weld without
        # requiring bpy on a developer or CI machine.
        tree = ast.parse(self.processor)
        fn = next(node for node in tree.body
                  if isinstance(node, ast.FunctionDef) and node.name == "clean_mesh")
        module = ast.Module(body=[fn], type_ignores=[])
        ast.fix_missing_locations(module)
        calls = []

        class FakeBM:
            def __init__(self):
                self.verts = [object(), object()]
                self.faces = [object()]
                self.edges = [SimpleNamespace(is_manifold=True)]

            def from_mesh(self, mesh):
                pass

            def to_mesh(self, mesh):
                pass

            def free(self):
                pass

        def weld(bm, verts, dist):
            calls.append("remove_doubles")
            bm.edges[0].is_manifold = False  # simulated touching shells

        def recalc(bm, faces):
            calls.append("recalc_normals")

        fake_bmesh = SimpleNamespace(
            new=FakeBM, ops=SimpleNamespace(
                remove_doubles=weld, recalc_face_normals=recalc
            )
        )
        scope = {"bmesh": fake_bmesh}
        exec(compile(module, str(PROCESSOR), "exec"), scope)
        mesh = SimpleNamespace(update=lambda: None)
        obj = SimpleNamespace(data=mesh)

        count, details = scope["clean_mesh"](obj, weld_shared_vertices=False)
        self.assertEqual(count, 0)
        self.assertFalse(details["merge_by_distance_applied"])
        self.assertEqual(details["non_manifold_before_cleanup"], 0)
        self.assertEqual(details["non_manifold_after_cleanup"], 0)
        self.assertNotIn("remove_doubles", calls)
        self.assertIn("recalc_normals", calls)

        calls.clear()
        count, details = scope["clean_mesh"](obj)
        self.assertEqual(count, 1)
        self.assertTrue(details["merge_by_distance_applied"])
        self.assertEqual(calls, ["remove_doubles", "recalc_normals"])

    def test_reuse_mode_skips_generator_but_keeps_strict_gates(self):
        self.assertIn('[string]$ReuseRawRunDir = ""', self.runner)
        self.assertIn("if ($ReuseRawRunDir)", self.runner)
        self.assertIn("Copy-Item -LiteralPath $oldObj -Destination $rawObj", self.runner)
        self.assertIn("Get-FileHash -LiteralPath $oldObj -Algorithm SHA256", self.runner)
        self.assertIn("Generation intentionally skipped", self.runner)
        self.assertIn("Refusing to reuse raw OBJ", self.runner)
        self.assertIn("if ($sourceGeneration.asset_id -ne $assetId", self.runner)
        self.assertIn("if ($qa.metrics.mesh_cleanup.non_manifold_after_cleanup -ne 0)", self.runner)
        self.assertIn("mesh_cleanup = clean_mesh(", self.processor)
        self.assertIn("weld_shared_vertices=not a.wood_crate_pbr", self.processor)
        self.assertIn("'merge_by_distance_applied': bool(weld_shared_vertices)", self.processor)

    def test_no_blender_5_deprecated_use_nodes_writes(self):
        for path in (GENERATOR, WOOD):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                    self.assertFalse(any(isinstance(t, ast.Attribute) and
                                         t.attr == "use_nodes" for t in targets))


if __name__ == "__main__":
    unittest.main()
