"""Pure-Python contracts for the new scene-first Hero Shot art workflow.

The scene builder itself requires Windows Blender 5.2.3. These tests can
validate its syntax, reference camera, P0 ID conservation, construction
components, export targets and non-destructive review contract offline.
No test claims the actual preview resembles the reference until rendered.
"""
from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "blender" / "valley_hero_shot.py"
RUNNER = ROOT / "run_valley_hero_shot.ps1"
MANIFEST = ROOT / "config" / "p0_remaining_assets.json"
STYLE = ROOT.parents[1] / "docs" / "art" / "STYLE_GUIDE.md"


class ValleyHeroSceneContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8")
        cls.ps1 = RUNNER.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source, filename=str(SCRIPT))
        cls.manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    def test_blender_scene_code_compiles_without_importing_bpy(self):
        compile(self.source, str(SCRIPT), "exec")
        self.assertGreater(len(self.source.splitlines()), 500)

    def test_same_locked_camera_used_in_both_stages(self):
        main = next(n for n in self.tree.body
                    if isinstance(n, ast.FunctionDef) and n.name == "main")
        labels = [node.func.id for node in ast.walk(main)
                  if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)]
        self.assertEqual(labels.count("render_setup"), 2)
        self.assertEqual(labels.count("reset"), 2)
        self.assertEqual(labels.count("blockout_scene"), 1)
        self.assertEqual(labels.count("build_hero_scene"), 1)
        self.assertEqual(labels.count("render_image"), 2)
        self.assertLess(labels.index("blockout_scene"), labels.index("build_hero_scene"))
        self.assertIn('A001_REFERENCE_CAMERA_LOCKED', self.source)
        self.assertIn('camera.data.lens = 32', self.source)
        self.assertIn("01_blockout.png", self.source)
        self.assertIn("02_hero.png", self.source)

    def test_every_replacement_candidate_reuses_existing_p0_id(self):
        assignment = next(node for node in self.tree.body
                          if isinstance(node, ast.Assign)
                          and any(isinstance(target, ast.Name)
                                  and target.id == "HERO_IDS"
                                  for target in node.targets))
        hero_ids = ast.literal_eval(assignment.value)
        self.assertEqual(len(hero_ids), 15)
        self.assertEqual(len(set(hero_ids)), len(hero_ids))
        p0 = {
            *self.manifest["scope"]["existing_visual_prototypes"],
            *(item["asset_id"] for item in self.manifest["specs"])
        }
        self.assertEqual(len(p0), 40)
        self.assertTrue(set(hero_ids).issubset(p0))
        self.assertIn('if asset_id not in HERO_IDS:', self.source)
        self.assertIn('"added_new_p0_ids": []', self.source)
        self.assertIn('"_HERO_CANDIDATE.fbx"', self.source)
        self.assertIn('if set(export_qa) != expected:', self.source)
        self.assertIn('"ART_TARGET_NOT_APPROVED"', self.source)
        self.assertIn('"dimension_matched_drop_in": False', self.source)
        self.assertIn('"scene_assembly_dimensions_m": extent', self.source)
        self.assertIn("def ensure_uv(", self.source)

    def test_gable_slope_always_lower_than_center_ridge(self):
        fn = next(node for node in self.tree.body
                  if isinstance(node, ast.FunctionDef)
                  and node.name == "gable_z")
        module = ast.Module(body=[fn], type_ignores=[])
        ast.fix_missing_locations(module)
        namespace = {}
        exec(compile(module, str(SCRIPT), "exec"), namespace)
        gable = namespace["gable_z"]
        self.assertAlmostEqual(gable(0, 5.5, 7.7), 7.7)
        self.assertLess(gable(-4.2, 5.5, 7.7), 7.7)
        self.assertLess(gable(4.2, 5.5, 7.7), 7.7)
        self.assertEqual(gable(-4.2, 5.5, 7.7),
                         gable(4.2, 5.5, 7.7))

    def test_detail_was_not_just_relighting_old_boxes(self):
        expected = [
            "Hundreds_of_separate_clay_barrel_tiles",
            "Scalloped_eave_bracket", "Lattice_fine_vertical",
            "Door_carved_lintel", "Soft_daylight_large_source",
            "Old_staggered_roadstone", "Moss_in_stone_joint",
            "Wet_boulders_on_creek_bank", "Flowing_creek_water",
            "Bridge_mortised_vertical_post",
            "Cave_rugged_rock_jamb", "Long_spreading_pine_branch",
            "Long_tapered_pine_needle_spray",
            "Layered_faceted_valley_cliff",
            "Window_dark_recess",
            "Fine_jointed_bamboo_culm",
            "Fine_weathered_sagging_canvas_awning",
            "Aged_ceramic_market_jar",
        ]
        for part in expected:
            with self.subTest(part=part):
                self.assertIn(part, self.source)
        self.assertIn("ShaderNodeTexNoise", self.source)
        self.assertIn("ShaderNodeBump", self.source)
        self.assertIn("ShaderNodeValToRGB", self.source)
        self.assertIn("ENV_BRIDGE_WOOD_A001", self.source)

    def test_semi_realistic_style_profile_and_surface_contracts(self):
        assignments = {
            target.id: node.value
            for node in self.tree.body
            if isinstance(node, ast.Assign)
            for target in node.targets
            if isinstance(target, ast.Name)
        }
        style = ast.literal_eval(assignments["STYLE_PROFILE"])
        colors = ast.literal_eval(assignments["MATERIAL_COLORS"])
        profiles = ast.literal_eval(assignments["SURFACE_PROFILES"])
        self.assertEqual(style["name"], "SEMI_REALISTIC_CHINESE_FANTASY")
        self.assertEqual(style["approval"], "ART_TARGET_NOT_APPROVED")
        self.assertEqual(set(colors), set(profiles))
        self.assertIn("pine_tip", colors)
        self.assertIn("water", profiles)
        material_fn = next(
            node for node in self.tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "mat"
        )
        material_calls = [
            node.func.attr for node in ast.walk(material_fn)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        ]
        self.assertGreaterEqual(material_calls.count("new"), 7)
        self.assertIn("Broad_color_variation", self.source)
        self.assertIn("Medium_scale_wear", self.source)
        self.assertIn("Fine_surface_grain", self.source)
        self.assertIn("Warm_morning_directional_sun", self.source)
        self.assertIn("半写实国风样板 v1", self.source)
        self.assertIn("SEMI_REALISTIC_CHINESE_FANTASY", self.source)
        self.assertIn("[A001 STYLE 08/08]", self.source)
        self.assertIn("def plaster_facade_with_openings(", self.source)
        self.assertIn("Plaster_facade_panel_with_real_opening", self.source)
        self.assertIn("facade_holes", self.source)
        self.assertNotIn('box("Weathered_main_facade_plaster"', self.source)
        self.assertNotIn("Broad_staggered_pine_needle_pad", self.source)

    def test_review_and_output_evidence_gates(self):
        for key in (
            "scene_hero.blend", "run_summary.json", "review.html",
            "hero_replacements", "write_review(", "render_image(",
            "bpy.ops.export_scene.fbx(", "bpy.ops.wm.save_as_mainfile",
            '"blender.stdout.log", "blender.stderr.log",',
            "bpy.ops.render.render(write_still=True)",
            "No P0 ID not in the existing asset budget",
        ):
            # Different error phrasings are deliberately not a contract.
            if key.startswith("No P0"):
                key = "New P0 ID not in the existing asset budget"
            with self.subTest(key=key):
                self.assertIn(key, self.source)
        self.assertNotIn('status = "HUMAN_APPROVED"', self.source)
        self.assertNotIn("asset_registry.jsonl", self.source)

    def test_unittest_stderr_is_safe_under_powershell_stop_preference(self):
        # unittest -v writes successful test progress to stderr. The runner
        # must not invoke python as a native PowerShell pipeline command.
        for item in (
            "Start-Process @startTest",
            "RedirectStandardOutput = $stdoutLog",
            "RedirectStandardError = $stderrLog",
            "$testProcess.ExitCode",
            "contracts.stdout.log",
            "contracts.stderr.log",
            "NativeCommandError",
        ):
            with self.subTest(item=item):
                self.assertIn(item, self.ps1)
        self.assertNotIn(
            '& $python.Source -m unittest discover',
            self.ps1,
        )

    def test_blender_stderr_is_captured_without_native_powershell_adapter(self):
        # Blender prints Python tracebacks to stderr. The runner must capture
        # both streams and inspect the real child-process exit code.
        for item in (
            "Start-Process @startBlender",
            "RedirectStandardOutput = $blenderStdoutLog",
            "RedirectStandardError = $blenderStderrLog",
            "$blenderProcess.ExitCode -ne 0",
            "blender.stdout.log",
            "blender.stderr.log",
            "Blender exited $($blenderProcess.ExitCode)",
            "blender.stdout.log",
            "blender.stderr.log",
            "while ($true)",
            "Start-Sleep -Seconds 2",
            "Blender still active",
            "Blender process started (PID",
            "CPU {1}s; RAM {2} MB",
        ):
            with self.subTest(item=item):
                self.assertIn(item, self.ps1)
        self.assertNotIn("& $BlenderPath @cmd", self.ps1)

    def test_windows_entrypoint_is_ascii_and_keeps_art_runs_isolated(self):
        self.assertTrue(self.ps1.isascii())
        for item in (
            "valley_hero_shot.py", "test_valley_hero_shot.py",
            "valley_hero_shot_a001", "NewGuid",
            "blender.log", "--python-exit-code",
            "01_blockout.png", "02_hero.png",
            "scene_hero.blend", "review.html",
            "--reference-image", "--skip-export",
            "Start-Process -FilePath $review",
        ):
            with self.subTest(item=item):
                self.assertIn(item, self.ps1)
        self.assertNotIn("run_p0_remaining_batch.ps1", self.ps1)


if __name__ == "__main__":
    unittest.main()
