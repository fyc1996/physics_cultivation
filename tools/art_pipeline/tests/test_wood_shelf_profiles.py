"""Blender-free contract checks for the P0 wooden market display shelf.

These tests validate configuration, geometric bounds, material routing and
strict runner gates; they do not claim Blender, FBX or UE5 execution.
"""
import ast
import json
import math
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "wood_shelf_profiles.json"
GENERATOR = ROOT / "blender" / "generate_wood_shelf.py"
CRATE_GENERATOR = ROOT / "blender" / "generate_wood_crate.py"
PROCESSOR = ROOT / "blender" / "process_static_asset.py"
WOOD = ROOT / "blender" / "wood_pbr.py"
RUNNER = ROOT / "run_shelf_pilot.ps1"
REPAIR = ROOT / "repair_shelf_review.ps1"
CRATE_RUNNER = ROOT / "run_crate_pilot.ps1"


class WoodShelfContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = json.loads(CONFIG.read_text(encoding="utf-8"))
        cls.profile = cls.payload["profiles"]["market_display"]
        cls.generator = GENERATOR.read_text(encoding="utf-8")
        cls.crate_generator = CRATE_GENERATOR.read_text(encoding="utf-8")
        cls.processor = PROCESSOR.read_text(encoding="utf-8")
        cls.wood = WOOD.read_text(encoding="utf-8")
        cls.runner = RUNNER.read_text(encoding="utf-8")
        cls.crate_runner = CRATE_RUNNER.read_text(encoding="utf-8")

    def test_p0_shelf_uses_existing_single_asset_budget(self):
        p = self.profile
        self.assertEqual(self.payload["schema_version"], 1)
        self.assertTrue(p["enabled_for_pilot"])
        self.assertEqual(p["asset_id"], "ENV_SHELF_MARKET_A001")
        self.assertEqual(p["target_dimensions_cm"], [120, 45, 165])
        self.assertEqual(p["shelf_levels_cm"], [34, 84, 134])
        self.assertEqual(p["boards_per_shelf"], 3)
        self.assertEqual(len(self.payload["profiles"]), 1)

    def test_shelf_parts_and_braces_fit_target_bounds(self):
        p = self.profile
        width, depth, height = (v / 100 for v in p["target_dimensions_cm"])
        post = p["corner_post_cm"] / 100
        shelf_t = p["shelf_thickness_cm"] / 100
        rail_h = p["support_rail_height_cm"] / 100
        gap = p["shelf_gap_cm"] / 100
        levels = [v / 100 for v in p["shelf_levels_cm"]]
        board_count = p["boards_per_shelf"]
        inner_depth = depth - 2 * post
        board_depth = (inner_depth - (board_count - 1) * gap) / board_count
        self.assertGreater(board_depth, shelf_t)
        self.assertTrue(all(level > shelf_t + rail_h for level in levels))
        self.assertTrue(all(level < height - rail_h for level in levels))
        self.assertEqual(4 + 4 * len(levels) + len(levels) * board_count + 4 + 4, 33)

        brace_width = p["brace_width_cm"] / 100
        back_rise = (p["back_brace_top_cm"] - p["back_brace_bottom_cm"]) / 100
        back_half = (width - post) / 2
        back_angle = math.atan2(back_rise, 2 * back_half)
        back_outer_x = back_half + brace_width / 2 * math.sin(back_angle)
        self.assertLess(back_outer_x, width / 2)
        self.assertGreater(p["back_brace_bottom_cm"] / 100 - brace_width / 2, 0)
        self.assertLess(p["back_brace_top_cm"] / 100 + brace_width / 2, height)

        side_rise = (p["side_brace_top_cm"] - p["side_brace_bottom_cm"]) / 100
        side_half = (depth - post) / 2
        side_angle = math.atan2(side_rise, 2 * side_half)
        side_outer_y = side_half + brace_width / 2 * math.sin(side_angle)
        self.assertLess(side_outer_y, depth / 2)
        self.assertGreater(p["side_brace_bottom_cm"] / 100 - brace_width / 2, 0)

    def test_blender_python_sources_are_syntax_valid(self):
        for path in (GENERATOR, CRATE_GENERATOR, PROCESSOR, WOOD):
            with self.subTest(script=path.name):
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

    def test_generator_reuses_closed_timber_and_longitudinal_uv_helpers(self):
        for signature in (
            "from generate_wood_crate import add_diagonal_brace, add_timber",
            "Corner_Upright", "Top_Frame_Front_Back", "Shelf_Support_Front_Back",
            "Shelf_Support_Sides", "Shelf_Deck_Board", "Rear_X_Brace",
            "Side_Knee_Brace", "bpy.ops.object.join()", "non_manifold_edges",
            "uv_layers", "blender_procedural_wood_shelf_v1",
            "GENERATION_REPORT_WRITTEN", "OBJ_EXPORT_DONE",
        ):
            with self.subTest(signature=signature):
                self.assertIn(signature, self.generator)
        self.assertNotIn("bpy.ops.uv.smart_project", self.generator)
        self.assertIn("U axis follows each timber's longitudinal direction", self.generator)

    def test_shared_processor_routes_wood_prop_material_without_welding(self):
        self.assertIn("'--wood-crate-pbr', '--wood-pbr'", self.processor)
        self.assertIn("'--wood-surface-preset', choices=('wood_crate', 'wood_prop')", self.processor)
        self.assertIn("surface_preset=a.wood_surface_preset", self.processor)
        self.assertIn("'--preview-back-view'", self.processor)
        self.assertIn("back_view=True", self.processor)
        self.assertIn("preview_back", self.processor)
        self.assertIn("weld_shared_vertices=not (a.wood_crate_pbr or a.p0_multi_pbr)", self.processor)
        self.assertIn("pbr_preview=(a.rock_pbr or a.stone_step_pbr or a.wood_crate_pbr or a.p0_multi_pbr)", self.processor)
        self.assertIn('surface_preset: str = "wood_crate"', self.wood)
        self.assertIn('"surface_preset": surface_preset', self.wood)
        self.assertIn('"generator": "procedural_wood_uv_atlas_v2"', self.wood)
        self.assertIn('"normal_strength": 0.55', self.wood)

    def test_runner_checks_outputs_topology_dimensions_and_registry_read_only(self):
        for signature in (
            "ENV_SHELF_MARKET_A001", "blender_procedural_wood_shelf_v1",
            '"--shelf-type", "market_display"', '"--wood-pbr"',
            '"--wood-surface-preset", "wood_prop"',
            "Assert-NonEmptyFile", "run_summary.json", "review.html",
            "preview_back_path", "$previewBack", "Rear three-quarter view",
            "generation.stage.log", "processing.stage.log",
            "non_manifold_edges", "collision_generated", "uv_layers",
            "materials", "mesh_cleanup", "merge_by_distance_applied",
            "procedural_wood_uv_atlas_v2", '"wood_prop"',
            "Normal_OpenGL.png", "registry_status",
            "No asset registry state changed",
        ):
            with self.subTest(signature=signature):
                self.assertIn(signature, self.runner)
        self.assertIn("Wood shelf assembly count mismatch", self.runner)
        self.assertIn("Generated shelf dimension mismatch axis", self.runner)
        self.assertIn("Processed shelf dimension drift exceeds 7 percent", self.runner)
        self.assertIn("READY_FOR_REVIEW", self.runner)
        self.assertNotIn("cli.py", self.runner)

    def test_wood_prop_material_does_not_change_crate_default(self):
        self.assertIn("default='wood_crate'", self.processor)
        self.assertIn('surface_preset: str = "wood_crate"', self.wood)
        self.assertIn('"surface_preset": surface_preset', self.wood)
        self.assertIn('"--wood-crate-pbr"', self.crate_runner)
        self.assertIn('"wood_crate"', self.crate_runner)

    def test_windows_ps51_review_html_is_ascii_safe(self):
        # Windows PowerShell 5.1 treats UTF-8 scripts without a BOM as ANSI.
        # The old Chinese punctuation immediately after $dimensionText caused
        # a VariableIsUndefined failure after all asset QA had passed.
        runner = RUNNER.read_text(encoding="utf-8")
        repair = REPAIR.read_text(encoding="utf-8")
        for label, script in (("pilot", runner), ("review-only", repair)):
            with self.subTest(script=label):
                self.assertTrue(script.isascii())
                self.assertIn("$($dimensionText)", script)
                self.assertIn("&#", script)
                # HTML advertises UTF-8 via meta charset, while PowerShell
                # itself writes output using [System.Text.Encoding]::UTF8.
                # "encoding=..." was never a real PS1 contract.
                self.assertIn('<meta charset="utf-8">', script)
                self.assertIn('[System.Text.Encoding]::UTF8', script)
        self.assertIn("WriteAllText($review", runner)
        self.assertIn("WriteAllText($reviewPath", repair)

    def test_review_only_repair_requires_existing_verified_batch(self):
        repair = REPAIR.read_text(encoding="utf-8")
        for signature in (
            "RunDir", "run_summary.json", "READY_FOR_REVIEW",
            "blender_procedural_wood_shelf_v1", "parts -ne 33",
            "non_manifold_edges", "collision_generated",
            "mesh_cleanup.non_manifold_after_cleanup",
            "surface_preset -ne \"wood_prop\"",
            "previewBack", "Normal_OpenGL.png",
            "refusing to overwrite", "WriteAllText",
            "Front three-quarter view", "Rear three-quarter view",
        ):
            with self.subTest(signature=signature):
                self.assertIn(signature, repair)
        self.assertNotIn("Invoke-LoggedCommand", repair)
        self.assertNotIn("blender.exe", repair)
        self.assertNotIn("Start-Process", repair)
        self.assertNotIn("cli.py", repair)

    def test_no_blender_5_deprecated_use_nodes_writes(self):
        for path in (GENERATOR, CRATE_GENERATOR, PROCESSOR, WOOD):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                    self.assertFalse(any(isinstance(t, ast.Attribute) and
                                         t.attr == "use_nodes" for t in targets))


if __name__ == "__main__":
    unittest.main()
