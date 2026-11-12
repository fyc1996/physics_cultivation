import copy,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from prototype.shared_world.tools import validate_unified_midterm as matrix

class UnifiedMidtermMatrixTests(unittest.TestCase):
    def test_fixed_registration_rejects_changed_origin_and_budget(self):
        pre=matrix.definition();matrix.check(pre)
        for key in ('origin','id','budget'):
            p=copy.deepcopy(pre)
            if key=='origin':p['rows'][0]['origin']='500-rule'
            elif key=='id':p['rows'][0]['id']='../elsewhere'
            else:p['large_budgets']=[300,300,300]
            with self.subTest(key=key),self.assertRaises(ValueError):matrix.check(p)
    def test_no_reading_cut_cannot_be_attested_as_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);matrix.runner.dump(p/'checkpoint.json',dict(machine={'world':'{}'}))
            self.assertFalse(matrix.reading_attested(p,dict(completion_status='COMPLETE',reading_cut=None)))

    def test_empty_parent_manifest_is_not_registration(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'matrix';matrix.register(p);matrix.runner.dump(p/'parents.json',{})
            with self.assertRaises(ValueError):matrix.check_parents(p)

    def test_lookalike_child_metadata_does_not_certify_invalid_trace(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'matrix';matrix.register(p)
            matrix.runner.dump(p/'protocol.json',dict(registration_sha256=matrix.runner.sha(p/'registration.json'),parents_sha256=matrix.runner.sha(p/'parents.json')))
            config=matrix.runner.configuration(SimpleNamespace(origin='16-rule',days=150,budget=300,resume=None,cut_reading=False,cut_decisions=None))
            def fake(cmd,**kw):
                folder=Path(cmd[cmd.index('--output')+1]);folder.mkdir()
                for file in ('checkpoint.json','initial.json','start.json','protocol.json','execution.json','memory.json','os-memory.json'):matrix.runner.dump(folder/file,{})
                (folder/'trace.jsonl.gz').write_bytes(b'not-gzip')
                matrix.runner.dump(folder/'verification.json',dict(config=config,integrity_status='PASS',completion_status='COMPLETE',world_elapsed_days=150,new_choices={},generation_seconds=0,replay_seconds=0))
            with patch.object(matrix.subprocess,'run',side_effect=fake),self.assertRaises((ValueError,KeyError)):
                matrix.execute(p,dict(id='16-rule',origin='16-rule'))

if __name__=='__main__':unittest.main()
