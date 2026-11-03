import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from native import NativeWorld
from validation import check_world
from inspect_run import inspect


class ValidationTests(unittest.TestCase):
    def test_replay_rejects_different_binary_with_windows_manifest_paths(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root / 'build') as temp:
            folder = Path(temp) / 'case'
            subprocess.run([sys.executable, str(root / 'run.py'), '--mode', 'rule', '--count', '4',
                            '--rounds', '0', '--output', str(folder)], check=True, capture_output=True)
            path = folder / 'report.json'
            report = json.loads(path.read_text(encoding='utf-8'))
            report['source_hashes_at_start']['build\\shared_world.dll'] = '0' * 64
            path.write_text(json.dumps(report), encoding='utf-8')
            with self.assertRaises(ValueError):
                inspect(folder)

    def test_independent_checker_detects_asset_creation_and_double_booking(self):
        w = NativeWorld(8, 7, 1)
        self.addCleanup(w.close)
        state = w.state()
        self.assertEqual(check_world(state), [])
        bad = copy.deepcopy(state)
        bad['actors'][0]['inventory'][0] += 1
        self.assertIn('inventory_conservation', check_world(bad))
        bad = copy.deepcopy(state)
        bad['actors'][0]['money'] += 1
        self.assertIn('money_conservation', check_world(bad))
        bad = copy.deepcopy(state)
        job = {'actor': 0, 'owner': 0, 'kind': 'process', 'item': 0, 'quantity': 0, 'reference': -1, 'due': bad['now'] + 1}
        bad['jobs'] = [job, dict(job, actor=1)]
        self.assertIn('workstation_overbooked', check_world(bad))


if __name__ == '__main__':
    unittest.main()
