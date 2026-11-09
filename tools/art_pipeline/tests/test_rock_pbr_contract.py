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

    def test_four_independent_maps_are_declared(self):
        text = GENERATOR.read_text(encoding="utf-8")
        for key in ("stone_base_color", "moss_base_color", "roughness", "normal_opengl"):
            with self.subTest(map=key):
                self.assertIn('"' + key + '"', text)
        self.assertIn("rock_pbr_brightness_strata_v2", text)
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
            "_Roughness.png",
            "_Normal_OpenGL.png",
        ):
            with self.subTest(suffix=suffix):
                self.assertIn(suffix, text)
        self.assertIn("Missing required PBR texture", text)
        self.assertIn("procedural_uv_maps_v2", text)


if __name__ == "__main__":
    unittest.main()
