import contextlib,io,json,tempfile,unittest,shutil
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace
from prototype.shared_world.tools import preflight_unified as runner

class UnifiedPreflightTests(unittest.TestCase):
    def args(self,out,**kw):
        return SimpleNamespace(output=str(out),count=4,seed=63504,mode='rule',days=2,budget=300,resume=None,cut_decisions=None,**kw)
    def test_budget_stop_preserves_real_midround_recovery(self):
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            p=Path(d);a=self.args(p/'full');runner.run(a)
            a.output=str(p/'cut');a.cut_decisions=2;r=runner.run(a);self.assertEqual(r['completion_status'],'CUT')
            a.output=str(p/'tail');a.cut_decisions=None;a.resume=str(p/'cut');runner.run(a)
            self.assertEqual(runner.load(p/'full/checkpoint.json'),runner.load(p/'tail/checkpoint.json'))
            a=self.args(p/'zero');a.budget=0;r=runner.run(a);self.assertEqual(r['completion_status'],'BUDGET_STOP');self.assertEqual(sum(r['new_choices'].values()),0)
    def test_rehashed_skipped_decision_cursor_is_not_verified_history(self):
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            p=Path(d);a=self.args(p/'cut');a.cut_decisions=2;runner.run(a)
            cp=runner.load(p/'cut/checkpoint.json');cp['machine']['cursor']['index']+=1;runner.dump(p/'cut/checkpoint.json',cp)
            v=runner.load(p/'cut/verification.json');v['checkpoint_sha256']=runner.sha(p/'cut/checkpoint.json');runner.dump(p/'cut/verification.json',v)
            a.output=str(p/'tail');a.resume=str(p/'cut');a.cut_decisions=None
            with self.assertRaises(ValueError):runner.run(a)
            self.assertFalse((p/'tail').exists())
    def test_bad_configuration_never_creates_output(self):
        with tempfile.TemporaryDirectory() as d:
            a=self.args(Path(d)/'bad');a.days=0
            with self.assertRaises(ValueError):runner.run(a)
            self.assertFalse(Path(a.output).exists())

    def test_frozen411_cannot_be_replaced_by_self_consistent419(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'64x32-seed411.manifest.json';shutil.copyfile(runner.MODEL.parent/'64x32-seed419.manifest.json',p)
            a=self.args(Path(d)/'result');a.mode='neural'
            with patch.object(runner,'MODEL',p),self.assertRaises(ValueError):runner.configuration(a)

    def test_resume_rejects_report_and_strict_integer_forgery(self):
        for mode in ('negative_time','false_complete','false_calls','bool_counter','snapshot'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
                p=Path(d);a=self.args(p/'cut');a.budget=0;runner.run(a)
                v=runner.load(p/'cut/verification.json')
                if mode=='negative_time':v['generation_seconds']=-1000
                elif mode=='false_complete':v['completion_status']='COMPLETE'
                elif mode=='false_calls':v['new_model_calls']=100
                elif mode=='bool_counter':
                    cp=runner.load(p/'cut/checkpoint.json');cp['machine']['counter']=False;runner.dump(p/'cut/checkpoint.json',cp);v['checkpoint_sha256']=runner.sha(p/'cut/checkpoint.json')
                else:
                    path=next((p/'cut/source_snapshot').rglob('unified_window.py'));path.write_text('changed',encoding='utf-8')
                runner.dump(p/'cut/verification.json',v);a.output=str(p/'tail');a.resume=str(p/'cut');a.budget=300
                with self.assertRaises(ValueError):runner.run(a)

    def test_fourth_OS_segment_is_refused_even_with_zero_budget(self):
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            p=Path(d);a=self.args(p/'segment-0');a.budget=0
            for i in range(3):
                a.output=str(p/f'segment-{i}');runner.run(a);a.resume=a.output
            a.output=str(p/'segment-3')
            with self.assertRaises(ValueError):runner.run(a)

    def test_matrix_registration_cannot_change_rows_budgets_or_paths(self):
        from prototype.shared_world.tools import validate_unified_preflight as matrix
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            p=Path(d)/'experiment';matrix.register(p);original=runner.load(p/'registration.json')
            for key in ('seed','path','gate','segments'):
                pre=__import__('copy').deepcopy(original)
                if key=='seed':pre['rows'][0]['seed']=123
                elif key=='path':pre['rows'][0]['id']='../external'
                elif key=='gate':pre['gates']['cold_decision_sum_s']=10**9
                else:pre['max_segments']=999
                with self.subTest(key=key),self.assertRaises(ValueError):matrix.check(pre)

    def test_cut_remaining_survives_an_earlier_budget_stop(self):
        from prototype.shared_world.tools import validate_unified_preflight as matrix
        self.assertEqual(matrix.pending_cut({'cut_decisions':250},200,False),50)
        self.assertIsNone(matrix.pending_cut({'cut_decisions':250},250,True))

    def test_missing_RSS_is_unknown_and_highwater_is_included(self):
        from prototype.shared_world.tools import validate_unified_preflight as matrix
        self.assertIsNone(matrix.memory_peak({'samples':[{'processes':{}}]}))
        sample={'processes':{'123':{'rss_bytes':10,'rss_highwater_bytes':30}},'unmeasured_pids':[]}
        self.assertEqual(matrix.memory_peak({'samples':[sample]}),30)
        sample['unmeasured_pids']=[456];self.assertIsNone(matrix.memory_peak({'samples':[sample]}))

    def test_phase_wall_clock_includes_slow_trace_writing(self):
        import time
        old=runner.gzip.open
        class Slow:
            def __init__(self,f):self.f=f
            def __enter__(self):return self
            def __exit__(self,*args):return self.f.__exit__(*args)
            def write(self,line):time.sleep(.005);return self.f.write(line)
        def opened(path,mode,*args,**kw):
            f=old(path,mode,*args,**kw);return Slow(f) if mode=='wt' else f
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()),patch.object(runner.gzip,'open',side_effect=opened):
            a=self.args(Path(d)/'result');a.days=1;r=runner.run(a)
            self.assertGreater(r['phase_wall_seconds']['cold'],r['phase_seconds']['cold']+.004)

if __name__=='__main__':unittest.main()
