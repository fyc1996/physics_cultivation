import copy,unittest
try:
    from prototype.shared_world import access_runtime as runtime
except ImportError:runtime=None

class AccessRuntimeTests(unittest.TestCase):
    def setUp(self):self.assertIsNotNone(runtime,'actual v4 atomic runtime missing')
    def test_rule_in_round_resume_is_exact(self):
        start=runtime.initial(4,66004,'rule');a=runtime.Machine(start);b=runtime.Machine(start);end=a.t0+3*86400
        while a.next(end) is not None:pass
        decisions=0
        while decisions<2:decisions+=b.next(end)['op']=='decision'
        self.assertIsNotNone(b.cursor);b=runtime.Machine(b.checkpoint())
        while b.next(end) is not None:pass
        self.assertEqual(a.checkpoint(),b.checkpoint());self.assertTrue(a.stats['sources'].get('RULE_UNIFIED_RUBRIC_V4'))
    def test_neural_scores_use148_and_invalid_results_do_not_fall_back(self):
        start=runtime.initial(4,66004,'neural')
        class Invalid:
            def score(self,x):
                if x.shape[1]!=148:raise AssertionError('wrong network')
                import numpy as np
                return np.full(len(x),np.nan)
        machine=runtime.Machine(start,Invalid());machine.next(machine.t0+86400)
        with self.assertRaises(ValueError):machine.next(machine.t0+86400)
    def test_neural_mode_never_accepts_missing_model(self):
        with self.assertRaises(ValueError):runtime.Machine(runtime.initial(4,66004,'neural'))

if __name__=='__main__':unittest.main()
