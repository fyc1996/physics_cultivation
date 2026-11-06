import unittest
from pathlib import Path
try:
    from prototype.shared_world.tools import access_experiment as experiment
except ImportError:experiment=None

class AccessExperimentTests(unittest.TestCase):
    def setUp(self):self.assertIsNotNone(experiment,'bounded actual v4 experiment missing')
    def test_registered_paths_include_true500_cut_and_fixed_worlds(self):
        rows=experiment.paths();self.assertEqual(len(rows),7)
        cut=next(r for r in rows if r['id']=='500-cut-resumed');self.assertEqual(cut['cut_decisions'],250);self.assertEqual(cut['end_day'],3)
        self.assertEqual({r['end_day'] for r in rows if r['origin'].startswith('16')},{160})
    def test_remaining_budget_and_cut_request(self):
        self.assertEqual(experiment.remaining_budget([dict(generation_seconds=12),dict(generation_seconds=8)]),280)
        experiment.request({}, {},Path('unused'),300,250,None)
        with self.assertRaises(ValueError):experiment.request({}, {},Path('unused'),300,251,None)
    def test_disk_pass_cannot_admit_prefix(self):
        with self.assertRaises(ValueError):experiment.admit({'status':'PASS'},{},{})

if __name__=='__main__':unittest.main()
