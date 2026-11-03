import gzip
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from prototype.npc_policy import selection
from prototype.npc_policy.backend import NativePolicyBackend
from prototype.npc_policy.contracts import DecisionRequest
from prototype.npc_policy.dataset import collect_episode, read_rows
from prototype.npc_policy.evaluate import audit_run

ROOT = Path(__file__).resolve().parents[3]
MODEL = ROOT/'prototype/npc_policy/checkpoints/sp1-v2/manifest.json'


class SelectionTests(unittest.TestCase):
    def test_exact_ties_only_and_repeatable_independent_addresses(self):
        for actor in range(100):
            picked, proof = selection.select([3., 3., 2.9999998], actor, 7, 3600,
                                              mode='exact-tie-v1', seed=901)
            self.assertIn(picked, (0, 1))
            self.assertEqual(proof['probability'], .5)
            self.assertEqual(proof['tie_count'], 2)
            self.assertEqual((picked, proof), selection.select([3., 3., 2.9999998], actor, 7, 3600,
                                                              mode='exact-tie-v1', seed=901))
        choices = {selection.select([1., 1.], a, 7, 3600, mode='exact-tie-v1', seed=901)[0]
                   for a in range(100)}
        self.assertEqual(choices, {0, 1})

    def test_argmax_unchanged_and_unique_max_probability_one(self):
        self.assertEqual(selection.select([1., 4., 4.], 1, 1, 0)[0], 1)
        for seed in range(5):
            picked, proof = selection.select([1., 4., 3.], 1, 1, 0, mode='exact-tie-v1', seed=seed)
            self.assertEqual((picked, proof['probability']), (1, 1.))

    def test_invalid_mode_seed_and_scores_fail_closed(self):
        for values in ([], [float('nan')], [float('inf')], [float('-inf')]):
            with self.assertRaises(ValueError): selection.select(values, 1, 1, 0)
        for mode, seed in [('softmax', 1), ('exact-tie-v1', -1), ('argmax-v1', True), ('argmax-v1', 2**63)]:
            with self.assertRaises(ValueError): selection.select([1.], 1, 1, 0, mode=mode, seed=seed)

    def run_episode(self, root, name, **extra):
        cfg = dict(population=8, seed=37, scarcity=2, rounds=4, reevaluate_at=3,
                   checkpoint_interval_hours=2, group='tie-recovery', split='validation',
                   output=str(root/name))
        cfg.update(extra)
        with NativePolicyBackend(MODEL) as policy:
            return collect_episode(cfg, policy)

    def test_real_batch_order_and_world_ref_do_not_change_personal_draw(self):
        path=ROOT/'prototype/npc_policy/runs/n4-shortlist-paired-v1/43001-legacy-v1/decisions.jsonl.gz'
        requests=[DecisionRequest.from_dict(r['request']) for _,r in zip(range(8),read_rows(path))]
        with NativePolicyBackend(MODEL) as policy:
            policy.configure_selection('exact-tie-v1', 901)
            policy.world_ref='first'; first=policy.choose_batch(requests)
            proof=policy.calls[-1]['selections']
            policy.world_ref='another'; second=policy.choose_batch(list(reversed(requests)))
            self.assertEqual([x.choice for x in first], [x.choice for x in reversed(second)])
            self.assertEqual(proof, list(reversed(policy.calls[-1]['selections'])))

    def test_resume_inherits_and_explicit_change_is_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp)
            cut=self.run_episode(root,'cut',rounds=2,selection_mode='exact-tie-v1',policy_seed=901)
            resumed=self.run_episode(root,'resume',rounds=2,resume_from=cut['path'])
            self.assertEqual(resumed['configuration']['selection_mode'],'exact-tie-v1')
            self.assertEqual(resumed['configuration']['policy_seed'],901)
            self.assertEqual(audit_run(resumed['path'])['errors'],[])
            for key,value in [('policy_seed',902),('selection_mode','argmax-v1')]:
                with self.assertRaisesRegex(ValueError,key):
                    self.run_episode(root,'reject-'+key,resume_from=cut['path'],allow_execution_branch=True,**{key:value})
            full=self.run_episode(root,'full',selection_mode='exact-tie-v1',policy_seed=901)
            for name in ('final.debug.json','people.json.gz'):
                def load(folder):
                    p=Path(folder)/name
                    return json.loads(gzip.open(p,'rt',encoding='utf-8').read() if name.endswith('.gz') else p.read_text())
                self.assertEqual(load(full['path']),load(resumed['path']))
            self.assertEqual(list(read_rows(Path(full['path'])/'execution.jsonl.gz')),
                             list(read_rows(Path(resumed['path'])/'execution.jsonl.gz')))

    def test_half_batch_interruption_does_not_advance_policy_stream(self):
        from native import NativeWorld
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp); original=NativeWorld.command; attempts=[]
            def stopped(w, cid, *args, **kw):
                if cid.startswith('run-'):
                    attempts.append(cid)
                    if len(attempts)==2: raise KeyboardInterrupt()
                return original(w,cid,*args,**kw)
            with patch.object(NativeWorld,'command',stopped):
                cut=self.run_episode(root,'cut',selection_mode='exact-tie-v1',policy_seed=901)
            self.assertEqual(cut['status'],'incomplete')
            self.assertEqual(audit_run(cut['path'])['errors'],[])
            restored=self.run_episode(root,'restored',resume_from=cut['path'])
            full=self.run_episode(root,'full',selection_mode='exact-tie-v1',policy_seed=901)
            self.assertEqual(list(read_rows(Path(full['path'])/'execution.jsonl.gz')),
                             list(read_rows(Path(restored['path'])/'execution.jsonl.gz')))

    def test_audit_rejects_tampered_probability_and_call_binding(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp); result=self.run_episode(root,'run',selection_mode='exact-tie-v1',policy_seed=901)
            self.assertEqual(audit_run(result['path'])['errors'],[])
            file=Path(result['path'])/'decisions.jsonl.gz'; original=file.read_bytes()
            rows=list(read_rows(file)); rows[0]['selection']['probability']=.123
            def write():
                with gzip.open(file,'wt',encoding='utf-8') as f:
                    for row in rows:f.write(json.dumps(row)+'\n')
            write();self.assertIn('selection_replay',audit_run(result['path'])['errors'])
            file.write_bytes(original)
            calls=Path(result['path'])/'native_calls.jsonl.gz'; values=list(read_rows(calls))
            values[0]['selections'][0]['policy_seed']=902
            with gzip.open(calls,'wt',encoding='utf-8') as f:
                for row in values:f.write(json.dumps(row)+'\n')
            self.assertIn('selection_call_binding',audit_run(result['path'])['errors'])

    def test_new_argmax_evidence_cannot_silently_drop_selection_records(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            result=self.run_episode(Path(tmp),'run')
            for name,field in [('decisions','selection'),('native_calls','selections')]:
                file=Path(result['path'])/(name+'.jsonl.gz'); rows=list(read_rows(file))
                for row in rows:row.pop(field,None)
                with gzip.open(file,'wt',encoding='utf-8') as f:
                    for row in rows:f.write(json.dumps(row)+'\n')
            self.assertIn('selection_replay',audit_run(result['path'])['errors'])

    def test_deleting_mutable_format_marker_cannot_downgrade_new_argmax(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            result=self.run_episode(Path(tmp),'run')
            folder=Path(result['path'])
            episode=json.loads((folder/'episode.json').read_text(encoding='utf-8'))
            episode['configuration'].pop('score_selection_schema')
            (folder/'episode.json').write_text(json.dumps(episode),encoding='utf-8')
            for name,field in [('decisions','selection'),('native_calls','selections')]:
                file=folder/(name+'.jsonl.gz');rows=list(read_rows(file))
                for row in rows:row.pop(field,None)
                with gzip.open(file,'wt',encoding='utf-8') as f:
                    for row in rows:f.write(json.dumps(row)+'\n')
            self.assertIn('selection_replay',audit_run(folder)['errors'])

    def test_wrapped_backends_cannot_accept_an_unforwarded_policy_seed(self):
        from prototype.npc_policy.aggregate import MixtureBackend
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            backend=MixtureBackend(MODEL,MODEL,7)
            try:
                with self.assertRaisesRegex(ValueError,'policy_seed'):
                    collect_episode(dict(population=8,seed=37,rounds=1,group='bad-seed',split='validation',
                        output=tmp,selection_mode='argmax-v1',policy_seed=901),backend)
            finally:backend.close()

    def test_real_subprocess_restart_reproduces_world_people_and_commands(self):
        import subprocess,sys
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp)
            base=dict(population=8,seed=37,scarcity=2,rounds=4,reevaluate_at=3,
                checkpoint_interval_hours=2,group='process-tie',split='validation',
                selection_mode='exact-tie-v1',policy_seed=901)
            code=("import json,sys; from prototype.npc_policy.backend import NativePolicyBackend; "
                  "from prototype.npc_policy.dataset import collect_episode; cfg=json.load(open(sys.argv[1])); "
                  "b=NativePolicyBackend(sys.argv[2]); collect_episode(cfg,b); b.close()")
            for name,extra in [('full',{}),('cut',{'stop_after_hours':2}),
                               ('resumed',{'rounds':2,'resume_from':str(root/'cut')})]:
                cfg={**base,**extra,'output':str(root/name)}
                if name=='resumed':cfg.pop('selection_mode');cfg.pop('policy_seed')
                file=root/(name+'.json');file.write_text(json.dumps(cfg),encoding='utf-8')
                subprocess.run([sys.executable,'-X','utf8','-c',code,str(file),str(MODEL)],
                               cwd=ROOT,check=True,capture_output=True,text=True,timeout=60)
            self.assertEqual(json.loads((root/'full/final.debug.json').read_text()),
                             json.loads((root/'resumed/final.debug.json').read_text()))
            for name in ('execution','decisions'):
                left=list(read_rows(root/'full'/(name+'.jsonl.gz')))
                right=list(read_rows(root/'resumed'/(name+'.jsonl.gz')))
                self.assertEqual(left,right)
            for folder in ('full','resumed'):
                self.assertEqual(audit_run(root/folder)['errors'],[])


if __name__=='__main__': unittest.main()
