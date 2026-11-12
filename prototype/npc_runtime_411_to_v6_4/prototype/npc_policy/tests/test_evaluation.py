import copy
import gzip
import json
from pathlib import Path
import sys
import tempfile
import unittest

from prototype.npc_policy.backend import NativePolicyBackend
from prototype.npc_policy.dataset import collect_episode
from prototype.npc_policy.evaluate import audit_run

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'shared_world'))
from native import NativeWorld
from simulation import Simulation
from prototype.npc_policy.candidates import build_candidates


class EvaluationTests(unittest.TestCase):
    def test_both_audits_reject_invented_call_and_model_attribution(self):
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root/'runs') as tmp:
            with NativePolicyBackend(root/'checkpoints/sp1-v1/manifest.json') as b:
                collect_episode({'population':8,'seed':37,'rounds':3,'group':'call-proof','split':'validation','output':tmp},b)
            from prototype.npc_policy.dataset import read_rows
            rows=list(read_rows(Path(tmp)/'decisions.jsonl.gz'))
            rows[0]['call_id']='invented';rows[0]['model_sha256']='0'*64
            with gzip.open(Path(tmp)/'decisions.jsonl.gz','wt',encoding='utf-8') as f:
                for row in rows:f.write(json.dumps(row)+'\n')
            for mode in ('memory','streaming'):
                self.assertIn('network_call_binding',audit_run(tmp,mode=mode)['errors'])

    def test_streaming_audit_matches_reference_and_still_checks_authorization(self):
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root/'runs') as tmp:
            with NativePolicyBackend(root/'checkpoints/sp1-v1/manifest.json') as policy:
                collect_episode({'population':8,'seed':37,'rounds':6,'group':'streaming-root',
                    'split':'validation','output':tmp},policy)
            a=audit_run(tmp,mode='memory');b=audit_run(tmp,mode='streaming')
            for key in ('errors','network_people','submitted_people','replayed_commands','world_events'):
                self.assertEqual(a[key],b[key])
            self.assertEqual(b['audit_mode'],'streaming')
            traces=list(__import__('prototype.npc_policy.dataset',fromlist=['read_rows']).read_rows(Path(tmp)/'execution.jsonl.gz'))
            for trace in traces:trace['source']='RULE_BASELINE'
            with gzip.open(Path(tmp)/'execution.jsonl.gz','wt',encoding='utf-8') as f:
                for trace in traces:f.write(json.dumps(trace)+'\n')
            self.assertIn('execution_source_binding',audit_run(tmp,mode='streaming')['errors'])

    def test_disk_store_indexes_more_than_old_budget_without_materializing_rows(self):
        from prototype.npc_policy.audit_store import DiskStore
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root/'runs') as tmp, DiskStore(tmp) as store:
            rows=store.sequence('decisions',({'request':{'request_id':str(i)},'value':i} for i in range(25001)))
            self.assertEqual(len(rows),25001)
            self.assertEqual(rows[25000]['value'],25000)
            self.assertEqual(store.requests.get('24999')['value'],24999)
            self.assertEqual(sum(1 for _ in rows),25001)

    def test_long_audit_stops_before_loading_unbounded_trajectories(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'runs') as tmp:
            Path(tmp,'episode.json').write_text(json.dumps({'decisions':20001,'population':500,
                'configuration':{'audit_max_decisions':20000}}),encoding='utf-8')
            result=audit_run(tmp)
            self.assertEqual(result['audit_status'],'incomplete')
            self.assertIn('audit_decision_budget',result['errors'])
            self.assertIsNone(result['network_people'])

    def test_evaluation_detects_forged_source_and_asset_creation(self):
        root=Path(__file__).resolve().parents[1]
        (root/'runs').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root/'runs') as tmp:
            path=Path(tmp)/'episode'
            with NativePolicyBackend(root/'checkpoints/pilot-small/manifest.json') as policy:
                collect_episode({'population':8,'seed':37,'scarcity':1,'rounds':6,
                    'group':'audit-root','split':'validation','output':str(path)},policy)
            good=audit_run(path)
            self.assertEqual(good['errors'],[])
            traces=list(__import__('prototype.npc_policy.dataset',fromlist=['read_rows']).read_rows(path/'execution.jsonl.gz'))
            forged=copy.deepcopy(traces)
            for t in forged:t['source']='RULE_BASELINE'
            with gzip.open(path/'execution.jsonl.gz','wt',encoding='utf-8') as f:
                for t in forged:f.write(json.dumps(t)+'\n')
            self.assertIn('execution_source_binding',audit_run(path,replay=False)['errors'])
            rows=list(__import__('prototype.npc_policy.dataset',fromlist=['read_rows']).read_rows(path/'decisions.jsonl.gz'))
            for t in forged:
                t['decision']=next(i for i in reversed(range(len(rows))) if rows[i]['request']['actor_id']==t['actor'])
            with gzip.open(path/'execution.jsonl.gz','wt',encoding='utf-8') as f:
                for t in forged:f.write(json.dumps(t)+'\n')
            bad_audit=audit_run(path,replay=False)
            self.assertTrue({'execution_before_authorization','execution_step_authorization'} & set(bad_audit['errors']))
            with gzip.open(path/'execution.jsonl.gz','wt',encoding='utf-8') as f:
                for t in traces:f.write(json.dumps(t)+'\n')
            people=json.loads(gzip.open(path/'people.json.gz','rt',encoding='utf-8').read())
            old=copy.deepcopy(people)
            for p in people:
                if p['goal']:p['goal'].update(status='completed',evidence=[{'kind':'invented'}])
            with gzip.open(path/'people.json.gz','wt',encoding='utf-8') as f:json.dump(people,f)
            self.assertIn('goal_completion_evidence',audit_run(path,replay=False)['errors'])
            with gzip.open(path/'people.json.gz','wt',encoding='utf-8') as f:json.dump(old,f)
            final=json.loads((path/'final.debug.json').read_text(encoding='utf-8'))
            bad=copy.deepcopy(final);bad['actors'][0]['inventory'][0]+=1
            (path/'final.debug.json').write_text(json.dumps(bad),encoding='utf-8')
            self.assertIn('inventory_conservation',audit_run(path,replay=False)['errors'])
            (path/'final.debug.json').write_text(json.dumps(final),encoding='utf-8')
            with gzip.open(path/'native_calls.jsonl.gz','wt',encoding='utf-8') as f:f.write('')
            self.assertIn('missing_native_evidence',audit_run(path,replay=False)['errors'])

    def test_checkpoint_resume_causal_equivalence(self):
        root=Path(__file__).resolve().parents[1]
        a=NativeWorld(8,37,1);b=NativeWorld(8,1,1)
        self.addCleanup(a.close);self.addCleanup(b.close)
        pa=NativePolicyBackend(root/'checkpoints/pilot-small/manifest.json')
        pb=NativePolicyBackend(root/'checkpoints/pilot-small/manifest.json')
        self.addCleanup(pa.close);self.addCleanup(pb.close)
        pa.world_ref=pb.world_ref='resume'
        x=Simulation(a,pa,seed=37,event_driven=True,candidate_factory=build_candidates,retain_policy_payloads=False)
        y=Simulation(b,pb,seed=37,event_driven=True,candidate_factory=build_candidates,retain_policy_payloads=False)
        x.run(3);y.loads(x.dumps(include_diagnostics=False));x.run(5);y.run(5)
        self.assertEqual(a.state(),b.state());self.assertEqual(x.people,y.people)


if __name__=='__main__':unittest.main()
