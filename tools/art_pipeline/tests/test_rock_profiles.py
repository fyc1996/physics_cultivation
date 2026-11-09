"""Pure-Python checks for v3 rock type configuration (no Blender required)."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / "config" / "rock_profiles.json"


class RockProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(CONFIG.read_text(encoding="utf-8"))
        cls.profiles = cls.data["rock_types"]

    def test_three_distinct_roles(self):
        self.assertEqual(self.data["schema_version"], 1)
        self.assertEqual(set(self.profiles), {"flat", "block", "upright"})
        self.assertEqual(len({p["label"] for p in self.profiles.values()}), 3)

    def test_parameters_are_in_bounds(self):
        for rock_type, profile in self.profiles.items():
            with self.subTest(rock_type=rock_type):
                self.assertEqual(len(profile["axis_scale"]), 3)
                self.assertTrue(all(v > 0 for v in profile["axis_scale"]))
                self.assertEqual(len(profile["target_dimensions_cm"]), 3)
                self.assertTrue(all(v > 0 for v in profile["target_dimensions_cm"]))
                self.assertTrue(0.4 <= profile["shape_exponent"] <= 1.0)
                self.assertGreater(profile["cap_z"], profile["base_z"])
                self.assertTrue(0.0 < profile["cap_compression"] <= 1.0)
                self.assertTrue(0.0 < profile["base_compression"] <= 1.0)
                self.assertGreaterEqual(profile["mass_strength"], 0)
                self.assertGreaterEqual(profile["fracture_strength"], 0)

    def test_primary_silhouettes_are_different(self):
        flat = self.profiles["flat"]["axis_scale"]
        block = self.profiles["block"]["axis_scale"]
        upright = self.profiles["upright"]["axis_scale"]
        # Skeleton dimensions are an intentional input distinction; actual
        # mesh dimensions must still be checked with Blender after deformation.
        self.assertLess(flat[2] / max(flat[0], flat[1]), 0.6)
        self.assertGreater(block[2] / max(block[0], block[1]), 0.95)
        self.assertGreater(upright[2] / max(upright[0], upright[1]), 2.0)


if __name__ == "__main__":
    unittest.main()
