import contextlib,io,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
try:
    from prototype.shared_world.tools.validate_unified_policy_v2 import run
except ImportError:run=None


class CorrectionRunTests(unittest.TestCase):
    def test_rule_joint_replay_and_exact_resume_without_player_input(self):
        self.assertIsNotNone(run,'unified joint entry missing')
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            root=Path(d)
            def args(name,days,resume=None):return SimpleNamespace(output=str(root/name),count=4,seed=60504,days=days,policy='rule',model=None,source='bound',delay=300,resume=resume,cut_after=None)
            run(args('full',3));run(args('cut',1));run(args('tail',3,str(root/'cut')))
            load=lambda p:json.loads(p.read_text(encoding='utf-8'))
            self.assertEqual(load(root/'full/checkpoint.json'),load(root/'tail/checkpoint.json'))
            v=load(root/'tail/verification.json');self.assertTrue(v['full_World_K_choices_plans_delivery_replay']);self.assertEqual(v['model_calls'],0)

if __name__=='__main__':unittest.main()
