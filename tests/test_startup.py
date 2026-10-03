from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]


class StartupTests(unittest.TestCase):
    def test_invalid_configuration_refuses_startup_with_field_message(self):
        code = """
from unittest.mock import patch
from backend.data_loader import DataValidationError
with patch('backend.data_loader.load_game_data', side_effect=DataValidationError('test.bad_field: invalid')):
    import backend.main
"""
        result = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT,
                                capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Cannot start game: test.bad_field: invalid", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
