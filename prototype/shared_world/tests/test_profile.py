import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ProfileTests(unittest.TestCase):
    def test_profile_compiler_rejects_unfunded_inventory_and_wrong_recipe(self):
        profile = json.loads((ROOT / 'profile.json').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory(dir=ROOT / 'build') as folder:
            path = Path(folder) / 'profile.json'
            for change in ({'stock_origin': ''}, {'recipe_id': 'proc.aid'}):
                path.write_text(json.dumps({**profile, **change}), encoding='utf-8')
                r = subprocess.run([sys.executable, str(ROOT / 'compile_profile.py'),
                                    '--profile', str(path), '--output', str(Path(folder) / 'manifest.json')],
                                   capture_output=True, text=True)
                self.assertNotEqual(r.returncode, 0)
                self.assertFalse((Path(folder) / 'manifest.json').exists())


if __name__ == '__main__':
    unittest.main()
