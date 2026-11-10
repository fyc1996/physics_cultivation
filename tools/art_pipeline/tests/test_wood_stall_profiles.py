"""Blender-free configuration and contract tests for one P0 wooden stall A001.

Python source is syntax-checked; pure canopy geometry is executed directly.
These checks do not replace Blender 5.2.3 on the user's Windows workstation,
real QA JSON, visual review, FBX import or UE5 testing.
"""
import ast
import json
import math
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "wood_stall_profiles.json"
GENERATOR = ROOT / "blender" / "generate_wood_stall.py"
CRATE_GENERATOR = ROOT / "blender" / "generate_wood_crate.py"
PROCESSOR = ROOT / "blender" / "process_static_asset.py"
WOOD = ROOT / "blender" / "wood_pbr.py"
RUNNER = ROOT / "run_stall_pilot.ps1"
CRATE_RUNNER = ROOT / "run_crate_pilot.ps1"
SHELF_RUNNER = ROOT / "run_shelf_pilot.ps1"


class MarketStallContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads(CONFIG.read_text(encoding="utf-8"))
        cls.profile = cls.config["profiles"]["wooden_counter"]
        cls.generator = GENERATOR.read_text(encoding="utf-8")
        cls.processor = PROCESSOR.read_text(encoding="utf-8")
        cls.runner = RUNNER.read_text(encoding="utf-8")
        cls.wood = WOOD.read_text(encoding="utf-8")

    def test_unchanged_two_stall_p0_budget(self):
        self.assertEqual(self.config["schema_version"], 1)
        self.assertEqual(set(self.config["profiles"]),
                         {"wooden_counter", "cloth_awning_reserved"})
        self.assertTrue(self.profile["enabled_for_pilot"])
        self.assertEqual(self.profile["asset_id"], "ENV_STALL_MARKET_A001")
        self.assertEqual(self.profile["target_dimensions_cm"], [230, 140, 230])
        self.assertFalse(self.config["profiles"]["cloth_awning_reserved"]["enabled_for_pilot"])
        self.assertEqual(self.config["profiles"]["cloth_awning_reserved"]["asset_id"],
                         "ENV_STALL_MARKET_A002")
        # Budget and pilot isolation are encoded by actual profile slots,
        # not by editable English prose in the human-readable scope note.
        self.assertEqual(len(self.config["profiles"]), 2)
        self.assertEqual(
            [name for name, value in self.config["profiles"].items()
             if value["enabled_for_pilot"]],
            ["wooden_counter"],
        )

    def test_canopy_bounds_from_real_pure_generator_function(self):
        source = ast.parse(self.generator)
        func = next(node for node in source.body
                    if isinstance(node, ast.FunctionDef) and node.name == "canopy_geometry")
        body = ast.Module(body=[func], type_ignores=[])
        ast.fix_missing_locations(body)
        scope = {"math": math}
        exec(compile(body, str(GENERATOR), "exec"), scope)
        w, d, h = (v / 100.0 for v in self.profile["target_dimensions_cm"])
        post = self.profile["corner_post_cm"] / 100.0
        drop = self.profile["roof_drop_cm"] / 100.0
        thickness = self.profile["roof_thickness_cm"] / 100.0
        eave_y = self.profile["eave_overhang_y_cm"] / 100.0
        angle, span, z_center, y_extent, max_z = scope["canopy_geometry"](
            w, d, h, post, drop, thickness, eave_y
        )
        self.assertLess(angle, 0)
        self.assertAlmostEqual(y_extent, d / 2, places=6)
        self.assertAlmostEqual(max_z, h, places=6)
        self.assertGreater(z_center, h - drop)
        self.assertAlmostEqual(span * math.cos(angle) +
                               thickness * abs(math.sin(angle)), d, places=6)
        self.assertAlmostEqual(
            (d - 2 * eave_y - post) * abs(math.tan(angle)), drop, places=6
        )
        # The support posts follow the canopy underside without extending
        # through it or compromising the merchant's usable standing space.
        helper = next(n for n in source.body if isinstance(n, ast.FunctionDef)
                      and n.name == "canopy_underside_height")
        helper_module = ast.Module(body=[helper], type_ignores=[])
        ast.fix_missing_locations(helper_module)
        exec(compile(helper_module, str(GENERATOR), "exec"), scope)
        post_y = (d - 2 * eave_y - post) / 2
        front_h = scope["canopy_underside_height"](-post_y, angle, z_center, thickness)
        rear_h = scope["canopy_underside_height"](post_y, angle, z_center, thickness)
        self.assertLess(front_h, h)
        self.assertGreater(rear_h, self.profile["counter_top_cm"] / 100.0 + 0.90)
        self.assertAlmostEqual(front_h - rear_h, drop, places=6)

    def test_stall_has_single_counter_not_another_tall_shelf(self):
        p = self.profile
        self.assertEqual(p["counter_board_count"], 6)
        self.assertEqual(p["lower_board_count"], 4)
        self.assertEqual(p["roof_board_count"], 10)
        self.assertEqual(p["roof_drop_cm"], 18)
        expected_parts = (4 + 8 + p["counter_board_count"] +
                          p["lower_board_count"] + 1 + 2 + 2 +
                          p["roof_board_count"] + 2)
        self.assertEqual(expected_parts, 39)
        self.assertEqual(p["fascia_height_cm"], 24)
        self.assertEqual(p["eave_overhang_x_cm"], 9)
        self.assertEqual(p["eave_overhang_y_cm"], 9)
        self.assertEqual(p["canopy_front_fascia_height_cm"], 14)
        self.assertEqual(p["canopy_rear_edge_height_cm"], 6)
        width, depth, _ = p["target_dimensions_cm"]
        interior_depth = depth - 2 * p["eave_overhang_y_cm"] - 2 * p["corner_post_cm"]
        for count in (p["counter_board_count"], p["lower_board_count"]):
            board_depth = (interior_depth - (count - 1) * p["deck_gap_cm"]) / count
            self.assertGreater(board_depth, p["deck_thickness_cm"])
        roof_board_width = (width - (p["roof_board_count"] - 1) * p["deck_gap_cm"]) / p["roof_board_count"]
        self.assertGreater(roof_board_width, p["deck_thickness_cm"])

    def test_generator_and_processor_sources_compile(self):
        for path in (GENERATOR, CRATE_GENERATOR, PROCESSOR, WOOD):
            with self.subTest(path=path.name):
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

    def test_generator_has_watertight_wood_shaping_contract(self):
        for fragment in (
            "from generate_wood_crate import add_timber",
            "def canopy_geometry(", "def generate_stall(",
            '"Front_Upright"', '"Rear_Upright"', '"Counter"',
            '"Lower_Storage"', 'level_name + "_Board"', '"Front_Counter_Fascia"',
            '"Canopy_Side_Rafter"', '"Sloped_Canopy_Plank"',
            '"Canopy_Front_Valance"', '"Canopy_Rear_Drip_Edge"',
            '"canopy_edge_boards"', "canopy_underside_height",
            "rotation_euler.x = angle",
            "roof_drop_cm", "roof_y_extent_cm", "roof_upper_z_cm",
            "blender_procedural_wood_stall_v1", "WOOD_STALL_GENERATION_FAILED",
            "bmesh.new()", "non_manifold_edges", "uv_layers",
            "abs(got - expected) > 0.1", "bpy.ops.wm.obj_export",
            "GENERATION_REPORT_WRITTEN", "ROOF_PLANKS_DONE",
        ):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, self.generator)
        self.assertNotIn("smart_project", self.generator)
        self.assertNotIn("remove_doubles", self.generator)

    def test_runner_checks_actual_outputs_and_qa_fields(self):
        for fragment in (
            'ENV_STALL_MARKET_A001', 'generate_wood_stall.py',
            '"--stall-type", "wooden_counter"',
            '"--wood-pbr", "--wood-surface-preset", "wood_prop"',
            '"--preview-back-view"', "preview_back_path",
            "blender_procedural_wood_stall_v1",
            "run_summary.json", "review.html",
            "generation.stage.log", "processing.stage.log",
            "Wood stall assembly count mismatch",
            "roof_drop_cm", "non_manifold_edges must be 0",
            "collision_generated must be true", "uv_layers must be >= 1",
            "materials must be >= 1", "mesh_cleanup",
            "merge_by_distance_applied", "procedural_wood_uv_atlas_v2",
            '"wood_prop"', "normal_strength - 0.55",
            "BaseColor.png", "Roughness.png", "Normal_OpenGL.png",
            "READY_FOR_REVIEW", "registry_status",
            "No asset registry state changed",
        ):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, self.runner)
        self.assertIn('$expectedParts = 4 + 8 + $expectedCounterBoards', self.runner)
        self.assertIn('$generation.metrics.roof_side_rafters -ne 2', self.runner)
        self.assertIn('$generation.metrics.roof_boards -ne $expectedRoofBoards', self.runner)
        self.assertIn('$generation.metrics.canopy_edge_boards -ne 2', self.runner)
        self.assertIn('Stall canopy roof peak lies outside the configured height', self.runner)
        self.assertIn('Stall canopy does not match the configured outer roof depth', self.runner)
        self.assertIn('Stall A001 front apron/eave provenance mismatch', self.runner)
        self.assertIn("Processed stall dimension drift exceeds 7 percent", self.runner)
        self.assertNotIn("cli.py", self.runner)

    def test_windows_powershell_51_ascii_compatible_html(self):
        # A previous P0 shelf run passed QA then failed on corrupted Chinese
        # punctuation after $dimensionText in a PowerShell here-string.
        self.assertTrue(self.runner.isascii())
        self.assertIn("&#", self.runner)
        self.assertIn("$($dimensionText)", self.runner)
        self.assertIn("WriteAllText($review", self.runner)
        self.assertIn("Front view of wooden serving counter", self.runner)
        self.assertIn("Rear view of wooden market stall", self.runner)
        self.assertIn('$($assetId)_Back.png', self.runner)

    def test_wood_material_and_prior_runners_are_unchanged(self):
        self.assertIn("'--wood-crate-pbr', '--wood-pbr'", self.processor)
        self.assertIn("'--wood-surface-preset', choices=('wood_crate', 'wood_prop')", self.processor)
        self.assertIn("weld_shared_vertices=not (a.wood_crate_pbr or a.p0_multi_pbr)", self.processor)
        self.assertIn('"generator": "procedural_wood_uv_atlas_v2"', self.wood)
        self.assertIn('"normal_strength": 0.55', self.wood)
        self.assertIn('"--wood-crate-pbr"', CRATE_RUNNER.read_text(encoding="utf-8"))
        self.assertIn('"--wood-pbr"', SHELF_RUNNER.read_text(encoding="utf-8"))

    def test_no_blender_deprecated_node_mutation(self):
        for path in (GENERATOR, CRATE_GENERATOR):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                    self.assertFalse(any(isinstance(t, ast.Attribute) and
                                         t.attr == "use_nodes" for t in targets))


if __name__ == "__main__":
    unittest.main()
