"""Static contract tests for optional PBR pipeline wiring.

These run under ordinary Python without Blender. Actual PNG generation and
Blender shader evaluation require a separate Blender 5.0 smoke test.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "blender" / "rock_pbr.py"
PROCESSOR = ROOT / "blender" / "process_static_asset.py"
RUNNER = ROOT / "run_rock_pilot.ps1"


class PbrContractTests(unittest.TestCase):
    def test_blender_sources_are_valid_python(self):
        for filename in (GENERATOR, PROCESSOR):
            with self.subTest(filename=filename.name):
                ast.parse(filename.read_text(encoding="utf-8"), filename=str(filename))

    def test_six_independent_maps_are_declared(self):
        text = GENERATOR.read_text(encoding="utf-8")
        for key in (
            "stone_base_color", "moss_base_color", "roughness",
            "normal_opengl", "moss_mask", "combined_base_color",
        ):
            with self.subTest(map=key):
                self.assertIn('"' + key + '"', text)
        self.assertIn("rock_pbr_continuous_moss_v3", text)
        # The mask call now accepts moss_strength for stone steps. Inspect the
        # Python syntax tree instead of matching an obsolete exact string.
        tree = ast.parse(text, filename=str(GENERATOR))
        calls = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "make_surface_moss_mask"
        ]
        self.assertTrue(calls, "PBR generator must call the UV moss-mask function")
        self.assertTrue(
            any(
                keyword.arg == "moss_strength"
                for call in calls for keyword in call.keywords
            ),
            "PBR generator must pass the adjustable moss coverage",
        )
        self.assertIn("mesh.calc_loop_triangles()", text)
        self.assertIn("noise3d", text)
        self.assertIn("moss_uv_pixel_fraction", text)
        self.assertIn('images["combined_base_color"]', text)
        self.assertNotIn("face.material_index = 1 if is_moss else 0", text)
        self.assertIn("sediment", text)
        self.assertIn("0.44 + variation", text)
        self.assertIn("ShaderNodeNormalMap", text)
        self.assertIn('name = "Non-Color" if noncolor else "sRGB"', text)

    def test_processor_has_explicit_pbr_opt_in(self):
        text = PROCESSOR.read_text(encoding="utf-8")
        self.assertIn("'--rock-pbr'", text)
        self.assertIn("'--texture-size'", text)
        self.assertIn("'--texture-seed'", text)
        self.assertIn("apply_rock_pbr(", text)
        self.assertIn("'textures':pbr_info['files'] if pbr_info else {}", text)

    def test_runner_checks_outputs_before_reporting_success(self):
        text = RUNNER.read_text(encoding="utf-8")
        self.assertIn('"--rock-pbr"', text)
        for suffix in (
            "_Stone_BaseColor.png",
            "_Moss_BaseColor.png",
            "_MossMask.png",
            "_BaseColor.png",
            "_Roughness.png",
            "_Normal_OpenGL.png",
        ):
            with self.subTest(suffix=suffix):
                self.assertIn(suffix, text)
        self.assertIn("Missing required PBR texture", text)
        self.assertIn("procedural_uv_maps_v3", text)


if __name__ == "__main__":
    unittest.main()
