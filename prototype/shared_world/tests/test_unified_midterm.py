import contextlib,io,json,shutil,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from prototype.shared_world.tools import midterm_unified as runner

class UnifiedMidtermTests(unittest.TestCase):
    def args(self,path,**kwargs):
        values=dict(output=str(path),origin='16-rule',days=4,budget=300,resume=None,cut_reading=False,cut_decisions=None)
        values.update(kwargs);return SimpleNamespace(**values)
    def test_real_sealed_origin_is_day3_and_preserves_prior_counts(self):
        cp=runner.origin('16-rule')
        self.assertEqual(json.loads(cp['world'])['now'],cp['t0']+3*86400)
        self.assertEqual(cp['stats']['sources']['RULE_UNIFIED_RUBRIC_V3'],59)
    def test_changed_origin_artifact_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);shutil.copyfile(runner.PARENTS/'verification.json',root/'verification.json');p=root/'16-rule/segment-0';p.mkdir(parents=True)
            for file in ('verification.json','checkpoint.json','trace.jsonl.gz','initial.json','start.json','protocol.json','memory.json','os-memory.json','execution.json'):shutil.copyfile(runner.PARENTS/'16-rule/segment-0'/file,p/file)
            cp=json.loads((p/'checkpoint.json').read_text());cp['machine']['counter']+=1;runner.dump(p/'checkpoint.json',cp)
            with patch.object(runner,'PARENTS',root),self.assertRaises(ValueError):runner.origin('16-rule')
    def test_new_tail_counts_and_exact_recovery(self):
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            p=Path(d);a=self.args(p/'full');v=runner.run(a);base=runner.origin(a.origin)
            self.assertEqual(sum(v['new_choices'].values()),sum(v['stats']['sources'].values())-sum(base['stats']['sources'].values()))
            a.output=str(p/'cut');a.cut_decisions=2;runner.run(a)
            a.output=str(p/'tail');a.cut_decisions=None;a.resume=str(p/'cut');runner.run(a)
            self.assertTrue(runner.equal(runner.load(p/'full/checkpoint.json'),runner.load(p/'tail/checkpoint.json')))
    def test_budget_zero_and_no_fake_reading_cut(self):
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            p=Path(d);v=runner.run(self.args(p/'zero',budget=0));self.assertEqual(v['completion_status'],'BUDGET_STOP');self.assertEqual(sum(v['new_choices'].values()),0)
            self.assertEqual(v['new_reviewed_people'],0);self.assertEqual(v['new_model_people'],0)
            v=runner.run(self.args(p/'no-reading',cut_reading=True));self.assertEqual(v['completion_status'],'COMPLETE');self.assertIsNone(v['reading_cut'])
    def test_invalid_endpoint_and_origin_do_not_write_output(self):
        with tempfile.TemporaryDirectory() as d:
            for kwargs in (dict(days=3),dict(days=151),dict(origin='../elsewhere')):
                a=self.args(Path(d)/'bad',**kwargs)
                with self.assertRaises(ValueError):runner.run(a)
                self.assertFalse(Path(a.output).exists())
    def test_rehashed_skipped_controller_state_is_rejected(self):
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            p=Path(d);a=self.args(p/'cut',cut_decisions=2);runner.run(a)
            cp=runner.load(p/'cut/checkpoint.json');cp['machine']['counter']+=1;runner.dump(p/'cut/checkpoint.json',cp)
            v=runner.load(p/'cut/verification.json');v['checkpoint_sha256']=runner.sha(p/'cut/checkpoint.json');runner.dump(p/'cut/verification.json',v)
            a=self.args(p/'tail',resume=str(p/'cut'))
            with self.assertRaises(ValueError):runner.run(a)
    def test_free_self_study_is_not_a_paid_reading_cut(self):
        state={'now':10,'continuation':{'jobs':{'actor':dict(id='reading.1',actor='actor',started=0,due=20,price=0)}}}
        self.assertIsNone(runner.reading_inflight({'world':json.dumps(state)}))
        state['continuation']['jobs']['actor']['price']=2
        self.assertEqual(runner.reading_inflight({'world':json.dumps(state)})['price'],2)

    def test_exact_window_end_is_not_a_resumable_reading_cut(self):
        state={'now':10,'continuation':{'jobs':{'actor':dict(id='reading.1',actor='actor',started=0,due=20,price=2)}}}
        self.assertIsNone(runner.reading_inflight({'world':json.dumps(state)},end=10))

    def test_resume_checks_all_derived_fields_and_memory_stop_evidence(self):
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            p=Path(d);a=self.args(p/'cut',cut_decisions=2);runner.run(a);v0=runner.load(p/'cut/verification.json');protocol0=runner.load(p/'cut/protocol.json')
            config=runner.configuration(a);base=runner.origin(a.origin)
            for field,value in (('world_elapsed_days',149.999),('new_target_neural_choices',123456),('prefix_audit_model_calls',123456),('replay_model_calls',123456),('new_reviewed_people',999)):
                v=__import__('copy').deepcopy(v0);v[field]=value;runner.dump(p/'cut/verification.json',v)
                with self.subTest(field=field),self.assertRaises(ValueError):runner.verified(p/'cut',config,base)
            v=__import__('copy').deepcopy(v0);v['completion_status']='MEMORY_STOP';runner.dump(p/'cut/verification.json',v)
            protocol0['cut_decisions']=None;runner.dump(p/'cut/protocol.json',protocol0)
            with self.assertRaises(ValueError):runner.verified(p/'cut',config,base)

if __name__=='__main__':unittest.main()
