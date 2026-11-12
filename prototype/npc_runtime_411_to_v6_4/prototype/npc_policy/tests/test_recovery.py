import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from prototype.npc_policy.backend import NativePolicyBackend
from prototype.npc_policy.dataset import collect_episode,read_rows
from prototype.npc_policy.evaluate import audit_run


class RecoveryTests(unittest.TestCase):
    def test_all_computed_batch_choices_are_auditable_after_mid_execution_stop(self):
        from native import NativeWorld
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root/'runs') as tmp:
            original=NativeWorld.command;attempts=[]
            def stopped(w,cid,*args,**kw):
                if cid.startswith('run-'):
                    attempts.append(cid)
                    if len(attempts)==2:raise ValueError('controlled mid-batch execution stop')
                return original(w,cid,*args,**kw)
            with NativePolicyBackend(root/'checkpoints/sp1-v2/manifest.json') as b:
                with patch.object(NativeWorld,'command',stopped):
                    report=collect_episode({'population':8,'seed':37,'rounds':1,'group':'batch-stop',
                        'split':'validation','output':tmp},b)
            self.assertEqual(report['status'],'incomplete')
            rows=list(read_rows(Path(tmp)/'decisions.jsonl.gz'))
            calls=list(read_rows(Path(tmp)/'native_calls.jsonl.gz'))
            self.assertEqual(len(rows),sum(len(c['bindings']) for c in calls))
            self.assertEqual(len(rows),8)
            self.assertEqual(len(list(read_rows(Path(tmp)/'execution.jsonl.gz'))),1)
            self.assertEqual(audit_run(tmp)['errors'],[])
            self.assertEqual(json.loads(Path(tmp,'checkpoint.latest.json').read_text())['round'],0)

    def test_changed_evidence_prefixes_reject_recovery_and_keep_checkpoint(self):
        import gzip
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root/'runs') as tmp:
            cfg={'population':8,'seed':37,'rounds':3,'group':'bound-prefix','split':'validation'}
            def run(extra):
                with NativePolicyBackend(root/'checkpoints/sp1-v1/manifest.json') as b:return collect_episode({**cfg,**extra},b)
            cut=run({'output':str(Path(tmp)/'cut')})
            pointer=Path(cut['path'],'checkpoint.latest.json').read_bytes()
            for i,name in enumerate(('decisions','execution','native_calls')):
                file=Path(cut['path'],name+'.jsonl.gz');original=file.read_bytes()
                values=list(read_rows(file));values[0]['tampered']=True
                with gzip.open(file,'wt',encoding='utf-8') as f:
                    for row in values:f.write(json.dumps(row)+'\n')
                with self.assertRaisesRegex(ValueError,'evidence prefix'):
                    run({'resume_from':cut['path'],'output':str(Path(tmp)/f'reject-{i}')})
                self.assertEqual(Path(cut['path'],'checkpoint.latest.json').read_bytes(),pointer)
                file.write_bytes(original)

    def test_execution_drift_requires_explicit_branch_preserving_root(self):
        import prototype.npc_policy.dataset as dataset
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root/'runs') as tmp:
            cfg={'population':8,'seed':37,'rounds':2,'group':'same-root','split':'validation'}
            def run(extra):
                with NativePolicyBackend(root/'checkpoints/sp1-v1/manifest.json') as b:return collect_episode({**cfg,**extra},b)
            cut=run({'output':str(Path(tmp)/'cut')})
            actual=dataset.source_hashes();changed=dict(actual);changed['prototype/shared_world/simulation.py']='0'*64
            with patch.object(dataset,'source_hashes',return_value=changed):
                with self.assertRaisesRegex(ValueError,'execution identity'):
                    run({'resume_from':cut['path'],'output':str(Path(tmp)/'reject')})
                branch=run({'resume_from':cut['path'],'allow_execution_branch':True,'output':str(Path(tmp)/'branch')})
            self.assertEqual(branch['group'],'same-root')
            self.assertTrue(branch['execution_branch'])
            self.assertEqual(branch['origin_source_sha256'],actual)

    def test_interrupt_inside_command_uses_previous_safe_boundary(self):
        from native import NativeWorld
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root/'runs') as tmp:
            cfg={'population':8,'seed':37,'scarcity':2,'rounds':4,'group':'interrupt-root',
                 'split':'validation','reevaluate_at':3}
            def run(extra):
                with NativePolicyBackend(root/'checkpoints/sp1-v1/manifest.json') as b:
                    return collect_episode({**cfg,**extra},b)
            original=NativeWorld.command;interrupted=[]
            def broken(w,cid,*args,**kw):
                result=original(w,cid,*args,**kw)
                if cid.startswith('run-') and not interrupted:
                    interrupted.append(True);raise KeyboardInterrupt()
                return result
            with patch.object(NativeWorld,'command',broken):
                cut=run({'output':str(Path(tmp)/'cut')})
            pointer=json.loads(Path(cut['path'],'checkpoint.latest.json').read_text())
            self.assertEqual(pointer['counts']['decisions'],0)
            self.assertEqual(pointer['round'],0)
            restored=run({'resume_from':cut['path'],'output':str(Path(tmp)/'restored')})
            full=run({'output':str(Path(tmp)/'full')})
            self.assertEqual(json.loads(Path(restored['path'],'final.debug.json').read_text()),
                             json.loads(Path(full['path'],'final.debug.json').read_text()))
            self.assertEqual(audit_run(restored['path'])['errors'],[])

    def test_budget_exit_is_readable_and_resume_matches_uninterrupted(self):
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root/'runs') as tmp:
            base={'population':8,'seed':37,'scarcity':2,'rounds':6,'group':'recovery-root',
                  'split':'validation','reevaluate_at':3,'checkpoint_interval_hours':2}
            def run(cfg):
                with NativePolicyBackend(root/'checkpoints/sp1-v1/manifest.json') as b:
                    return collect_episode(cfg,b)
            full=run({**base,'output':str(Path(tmp)/'full')})
            cut=run({**base,'stop_after_hours':2,'output':str(Path(tmp)/'cut')})
            self.assertEqual(cut['status'],'incomplete')
            self.assertTrue(cut['checkpoint_readable'])
            resumed=run({**base,'rounds':4,'resume_from':cut['path'],
                         'output':str(Path(tmp)/'resumed')})
            self.assertEqual(resumed['status'],'complete')
            for name in ('final.debug.json','people.json.gz'):
                import gzip
                def load(ref):
                    p=Path(ref)/name
                    return json.loads(gzip.open(p,'rt',encoding='utf-8').read()) if name.endswith('.gz') else json.loads(p.read_text())
                self.assertEqual(load(full['path']),load(resumed['path']))
            self.assertEqual(list(read_rows(Path(full['path'])/'execution.jsonl.gz')),
                             list(read_rows(Path(resumed['path'])/'execution.jsonl.gz')))
            self.assertGreater(resumed['historical_decisions'],0)
            self.assertEqual(audit_run(resumed['path'])['errors'],[])

    def test_zero_wall_budget_preserves_initial_checkpoint(self):
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root/'runs') as tmp:
            with NativePolicyBackend(root/'checkpoints/sp1-v1/manifest.json') as b:
                r=collect_episode({'population':4,'seed':8,'rounds':8,'group':'zero-budget',
                   'split':'validation','wall_limit_seconds':0,'output':str(Path(tmp)/'cut')},b)
            self.assertEqual(r['status'],'incomplete')
            self.assertTrue(r['checkpoint_readable'])
            self.assertEqual(r['checkpoint_world_at'],json.loads(Path(r['path'],'initial.debug.json').read_text())['now'])


if __name__=='__main__':unittest.main()
