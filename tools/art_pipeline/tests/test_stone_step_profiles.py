"""Standard-library stone-step profile and pipeline contract checks.

These tests run in system Python (no Blender installed). Real mesh, UV, material
and FBX validation still requires the user's Blender 5.0 installation.
"""
from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "stone_step_profiles.json"
GENERATOR = ROOT / "blender" / "generate_stone_step.py"
PROCESSOR = ROOT / "blender" / "process_static_asset.py"
PBR = ROOT / "blender" / "rock_pbr.py"
RUNNER = ROOT / "run_step_pilot.ps1"


class StoneStepProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads(CONFIG.read_text(encoding="utf-8"))
        cls.profiles = cls.config["step_types"]

    def test_three_prototype_types(self):
        self.assertEqual(self.config["schema_version"], 1)
        self.assertEqual(
            list(self.profiles), ["flat_step", "block_step", "broken_slab"]
        )
        self.assertEqual(
            {tuple(profile["target_dimensions_cm"]) for profile in self.profiles.values()},
            {(140, 80, 22), (160, 90, 38), (150, 85, 18)},
        )

    def test_walkable_top_geometry_parameters(self):
        for name, profile in self.profiles.items():
            with self.subTest(step_type=name):
                width, depth, height = profile["target_dimensions_cm"]
                self.assertGreater(width, 0)
                self.assertGreater(depth, 0)
                self.assertGreater(height, 0)
                self.assertLess(profile["top_inset_cm"], min(width, depth) / 4)
                self.assertGreater(profile["top_edge_drop_cm"], 0)
                self.assertLess(profile["top_edge_drop_cm"], height * 0.55)
                self.assertGreater(profile["corner_cut_fraction"], 0)
                self.assertLess(profile["corner_cut_fraction"], 0.4)
                self.assertGreaterEqual(profile["wear_cm"], 0)
                self.assertGreaterEqual(profile["base_inset_cm"], 0)
        self.assertTrue(self.profiles["flat_step"]["walkable_target"])
        self.assertFalse(self.profiles["block_step"]["walkable_target"])
        self.assertTrue(self.profiles["broken_slab"]["broken_corner"])

    def test_python_scripts_parse(self):
        for path in (GENERATOR, PROCESSOR, PBR):
            with self.subTest(script=path.name):
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

    def test_generator_requires_horizontal_top_and_manifold(self):
        source = GENERATOR.read_text(encoding="utf-8")
        self.assertIn("top.normal.z < 0.999", source)
        self.assertIn("walkable_top_area_m2", source)
        self.assertIn("non_manifold_edges", source)
        self.assertIn("export_uv=True", source)
        self.assertIn("STONE_STEP_GENERATION_FAILED", source)

    def test_broken_slab_outline_is_distinct_and_non_self_intersecting(self):
        # Execute only the pure outline() function from the Blender script.
        # This verifies its shape without importing bpy on a Windows test run.
        module = ast.parse(GENERATOR.read_text(encoding="utf-8"))
        fn = next(
            node for node in module.body
            if isinstance(node, ast.FunctionDef) and node.name == "outline"
        )
        isolated = ast.Module(body=[fn], type_ignores=[])
        ast.fix_missing_locations(isolated)
        scope = {}
        exec(compile(isolated, str(GENERATOR), "exec"), scope)
        regular = scope["outline"](0.21, False)
        broken = scope["outline"](0.21, True)
        self.assertEqual(len(regular), 16)
        self.assertEqual(len(broken), 20)
        self.assertNotEqual(regular, broken)
        self.assertEqual(broken[2][1], -0.79)  # inward front notch
        self.assertEqual(broken[4][1], -1.0)
        self.assertTrue(all(-1.0 <= x <= 1.0 and -1.0 <= y <= 1.0
                            for x, y in broken))

        twice_area = sum(
            x * broken[(i + 1) % len(broken)][1]
            - y * broken[(i + 1) % len(broken)][0]
            for i, (x, y) in enumerate(broken)
        )
        self.assertGreater(twice_area, 6.0)  # >= 75% of uncut rectangle

        def turn(a, b, c):
            return ((b[0] - a[0]) * (c[1] - a[1])
                    - (b[1] - a[1]) * (c[0] - a[0]))

        for i in range(len(broken)):
            for j in range(i + 2, len(broken)):
                if i == 0 and j == len(broken) - 1:
                    continue  # closing neighbors share an endpoint
                a, b = broken[i], broken[(i + 1) % len(broken)]
                c, d = broken[j], broken[(j + 1) % len(broken)]
                crosses = (turn(a, b, c) * turn(a, b, d) < 0
                           and turn(c, d, a) * turn(c, d, b) < 0)
                self.assertFalse(crosses, f"outline edges {i}/{j} intersect")

    def test_shared_material_has_explicit_step_preset(self):
        processor = PROCESSOR.read_text(encoding="utf-8")
        pbr = PBR.read_text(encoding="utf-8")
        self.assertIn("'--stone-step-pbr'", processor)
        self.assertIn("surface_preset='stone_step' if a.stone_step_pbr else 'rock'", processor)
        self.assertIn('surface_preset: str = "rock"', pbr)
        self.assertIn('moss_strength = 0.28 if surface_preset == "stone_step" else 1.0', pbr)
        self.assertIn('surface_preset', pbr)

    def test_blender_5_avoids_deprecated_material_nodes_assignment(self):
        # Blender 5.0 automatically creates material node trees.
        # Writing material.use_nodes is deprecated and occurred at both
        # native-crash locations in the first three-step Windows batch.
        sources = (
            GENERATOR,
            PROCESSOR,
            PBR,
            ROOT / "blender" / "generate_rock.py",
        )
        for path in sources:
            with self.subTest(script=path.name):
                tree = ast.parse(path.read_text(encoding="utf-8"))
                written_attributes = []
                for node in ast.walk(tree):
                    if isinstance(node, ast.Assign):
                        written_attributes.extend(node.targets)
                    elif isinstance(node, ast.AnnAssign):
                        written_attributes.append(node.target)
                    elif isinstance(node, ast.AugAssign):
                        written_attributes.append(node.target)
                self.assertFalse(
                    any(
                        isinstance(t, ast.Attribute) and t.attr == "use_nodes"
                        for t in written_attributes
                    ),
                    "Blender 5 materials should not write deprecated use_nodes",
                )

    def test_runner_can_retry_only_failed_types(self):
        runner = RUNNER.read_text(encoding="utf-8")
        self.assertIn("[string[]]$OnlyTypes", runner)
        self.assertIn('foreach ($i in $runIndices)', runner)
        self.assertIn("$Seed + $i - 1", runner)
        self.assertIn('$runIndices.Count', runner)
        self.assertIn('No selected step types', runner)

    def test_native_crash_stage_markers_are_wired(self):
        generator = GENERATOR.read_text(encoding="utf-8")
        processor = PROCESSOR.read_text(encoding="utf-8")
        runner = RUNNER.read_text(encoding="utf-8")
        for value in (
            "GENERATOR_SCRIPT_READY", "MESH_CREATE_BEGIN",
            "UV_SMART_PROJECT_BEGIN", "OBJ_EXPORT_BEGIN", "OBJ_EXPORT_DONE",
        ):
            with self.subTest(stage=value):
                self.assertIn(value, generator)
        for value in (
            "SOURCE_IMPORT_BEGIN", "PBR_BEGIN", "PREVIEW_RENDER_BEGIN",
            "FBX_EXPORT_BEGIN", "QA_REPORT_WRITTEN",
        ):
            with self.subTest(stage=value):
                self.assertIn(value, processor)
        self.assertEqual(runner.count('"--checkpoint-file"'), 2)
        self.assertIn("blender.crash.txt", runner)
        self.assertIn("last_stage", runner)

    def test_old_runs_can_be_diagnosed_without_blender(self):
        diagnosis = (ROOT / "diagnose_step_failure.ps1").read_text(encoding="utf-8")
        self.assertIn('run_summary.json', diagnosis)
        self.assertIn('($phase + ".log")', diagnosis)
        self.assertIn('diagnostic_summary.txt', diagnosis)
        self.assertNotIn('--python', diagnosis)

    def test_windows_runners_prefer_blender_52(self):
        for script in ("run_step_pilot.ps1", "run_rock_pilot.ps1"):
            with self.subTest(script=script):
                source = (ROOT / script).read_text(encoding="utf-8")
                self.assertIn("Blender 5.2", source)
                self.assertIn('D:\\Blender Foundation\\Blender 5.2\\blender.exe', source)
                self.assertLess(
                    source.index('D:\\Blender Foundation\\Blender 5.2\\blender.exe'),
                    source.index('C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe'),
                )
                self.assertIn('Using Blender: $blenderExe', source)
                self.assertIn('$env:BLENDER_EXE', source)
                self.assertLess(source.index('Blender 5.2'), source.index('Get-Command "blender.exe"'))

    def test_step_generator_fits_dimensions_before_export(self):
        generator = GENERATOR.read_text(encoding="utf-8")
        runner = RUNNER.read_text(encoding="utf-8")
        self.assertIn("def fit_mesh_dimensions(", generator)
        self.assertIn('fit_info = fit_mesh_dimensions(obj, p["target_dimensions_cm"])', generator)
        self.assertIn("stamp('DIMENSION_FIT_DONE')", generator)
        self.assertIn('"dimension_fit": fit_info', generator)
        self.assertIn("vertex.co.z = (vertex.co.z - minimum[2]) * scales[2]", generator)
        self.assertIn("Step generator output dimension mismatch", runner)
        self.assertIn("Step dimension drift exceeds 7 percent", runner)

    def test_runner_asserts_generated_files_and_dimensions(self):
        runner = RUNNER.read_text(encoding="utf-8")
        self.assertIn('"--step-type"', runner)
        self.assertIn('"--stone-step-pbr"', runner)
        self.assertIn('"blender_procedural_stone_step_v1"', runner)
        self.assertIn('"procedural_uv_maps_v3"', runner)
        self.assertIn("Step dimension drift exceeds 7 percent", runner)
        self.assertIn("walkable_top_normal_z", runner)
        self.assertIn("Missing required PBR texture", runner)
        self.assertIn("review.html", runner)
        self.assertIn("$stepType = $item.step_type", runner)


if __name__ == "__main__":
    unittest.main()
