import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import torch

from prototype.npc_policy import feature_registry as registry,feedback
from prototype.npc_policy.backend import NativePolicyBackend
from prototype.npc_policy.contracts import PolicyManifest,DecisionRequest
from prototype.npc_policy.dataset import collect_episode,read_rows,pack_episodes,sha
from prototype.npc_policy.evaluate import audit_run
from prototype.npc_policy.model import CandidateScorer

ROOT=Path(__file__).resolve().parents[3]
OLD=ROOT/'prototype/npc_policy/checkpoints/sp1-v2/manifest.json'


class FeedbackDeploymentTests(unittest.TestCase):
    def model(self,folder):
        """Untrained numerical test fixture, never exported as a game candidate."""
        folder.mkdir();torch.manual_seed(17);model=CandidateScorer(529,[8]).eval()
        import subprocess
        torch.save(model.state_dict(),folder/'test-only.pt')
        code=("import torch,sys; from prototype.npc_policy.model import CandidateScorer; "
              "m=CandidateScorer(529,[8]).eval(); m.load_state_dict(torch.load(sys.argv[1],weights_only=True)); "
              "torch.onnx.export(m,torch.zeros((2,529)),sys.argv[2],input_names=['features'],output_names=['scores'], "
              "dynamic_axes={'features':{0:'rows'},'scores':{0:'rows'}},opset_version=17,dynamo=False)")
        subprocess.run([str(ROOT/'prototype/policy_learning/.venv/Scripts/python.exe'),'-c',code,
            str(folder/'test-only.pt'),str(folder/'policy.onnx')],cwd=ROOT,check=True,capture_output=True,timeout=60)
        metadata=json.loads(OLD.read_text(encoding='utf-8'))
        metadata['policy_manifest'].update(model_id='unit-test-only-untrained',feature_schema=registry.FEEDBACK_SCHEMA,
            feature_count=529,model_sha256=sha(folder/'policy.onnx'))
        metadata.update(feature_sha256=registry.spec_for(registry.FEEDBACK_SCHEMA)['sha256'],
            feedback_context_schema=feedback.CONTEXT_SCHEMA,model_file='policy.onnx',trained_device='unit_test_no_training')
        (folder/'manifest.json').write_text(json.dumps(metadata),encoding='utf-8')
        return folder/'manifest.json'

    def test_registered_529_features_require_context_and_keep_508_prefix(self):
        base=PolicyManifest('test-rules','test-content')
        manifest=registry.feedback_manifest(base)
        self.assertEqual(manifest.feature_count,529)
        self.assertEqual(registry.spec_for(manifest.feature_schema)['schema'],registry.FEEDBACK_SCHEMA)
        self.assertTrue(registry.spec_for(manifest.feature_schema)['deployed'])
        with self.assertRaises(ValueError):registry.encode([],manifest,None)

    def test_real_backend_and_full_audit_attest_actual_529_consumption(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp);model=self.model(root/'model')
            with NativePolicyBackend(model) as backend:
                result=collect_episode(dict(population=8,seed=37,scarcity=2,rounds=4,reevaluate_at=3,
                    group='feedback-new-model',split='validation',feedback_profile='receipt-v1',
                    generation_profile='independent-t0-v1',output=str(root/'run')),backend)
            rows=list(read_rows(Path(result['path'])/'decisions.jsonl.gz'))
            self.assertTrue(all(row['feedback_consumed_by_model'] for row in rows))
            audit=audit_run(result['path']);self.assertEqual(audit['errors'],[])
            self.assertEqual(audit['new_feedback_model_coverage'],1)
            self.assertEqual(audit['feedback_model_people_new'],8)

    def test_model_can_receive_true_unknown_feedback_without_fake_empty_history(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp);model=self.model(root/'model')
            with NativePolicyBackend(model) as backend:
                result=collect_episode(dict(population=8,seed=37,rounds=2,group='unknown-feedback',split='validation',
                    feedback_profile='legacy-v1',output=str(root/'run')),backend)
            rows=list(read_rows(Path(result['path'])/'decisions.jsonl.gz'))
            self.assertTrue(all(row['feedback_context']['ledger'] is None for row in rows))
            self.assertEqual(audit_run(result['path'])['errors'],[])

    def test_fake_consumption_or_context_binding_is_rejected(self):
        import gzip
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp);model=self.model(root/'model')
            with NativePolicyBackend(model) as backend:
                result=collect_episode(dict(population=8,seed=37,rounds=2,group='tamper-feedback-model',
                    split='validation',feedback_profile='receipt-v1',output=str(root/'run')),backend)
            file=Path(result['path'])/'decisions.jsonl.gz';rows=list(read_rows(file))
            rows[0]['feedback_consumed_by_model']=False
            with gzip.open(file,'wt',encoding='utf-8') as f:
                for row in rows:f.write(json.dumps(row)+'\n')
            self.assertIn('feedback_model_coverage',audit_run(result['path'])['errors'])

    def test_packer_uses_audited_feedback_labels_and_new_layout(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp);episodes=[]
            for split,seed,profile in [('train',37,'receipt-v1'),('validation',38,'legacy-v1')]:
                with NativePolicyBackend(OLD) as backend:
                    episode=collect_episode(dict(population=8,seed=seed,rounds=4,group='pack-'+split,split=split,
                        feedback_profile=profile,record_feedback_context=True,output=str(root/split)),backend)
                self.assertEqual(audit_run(episode['path'])['errors'],[]);episodes.append(episode)
            manifest=registry.feedback_manifest(PolicyManifest('test-rules','test-content'))
            packed=pack_episodes(episodes,root/'dataset',manifest,relabel=True)
            self.assertEqual(packed['feature_spec']['sha256'],registry.spec_for(registry.FEEDBACK_SCHEMA)['sha256'])
            self.assertIn('npc-policy-rubric/0.4-feedback',packed['label_versions'])
            with np.load(root/'dataset/train.npz') as data:self.assertEqual(data['x'].shape[-1],529)

    def test_packer_rejects_reused_seed_across_renamed_world_roots(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            episodes=[dict(group='a',root_history='root-a',split='train',configuration=dict(seed=37),path=tmp),
                      dict(group='b',root_history='root-b',split='validation',configuration=dict(seed=37),path=tmp)]
            with self.assertRaisesRegex(ValueError,'seed'):
                pack_episodes(episodes,Path(tmp)/'dataset',registry.feedback_manifest(PolicyManifest('r','c')),relabel=True)

    def test_exact_repeated_wait_inputs_do_not_multiply_training_weight(self):
        from prototype.npc_policy.teacher import HeuristicBackend
        class WaitBaseline(HeuristicBackend):
            def choose_person(self,person,options):
                result=super().choose_person(person,options)
                result['choice']=next(i for i,c in enumerate(options) if c['strategy']=='wait')
                result['response']={'choice':result['choice']}
                return result
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp);episodes=[]
            for split,seed in [('train',37),('validation',38)]:
                episodes.append(collect_episode(dict(population=8,seed=seed,rounds=6,
                    group='wait-'+split,split=split,feedback_profile='receipt-v1',output=str(root/split)),WaitBaseline()))
            packed=pack_episodes(episodes,root/'dataset',registry.feedback_manifest(PolicyManifest('r','c')),relabel=True)
            self.assertGreater(packed['coverage']['train']['exact_wait_duplicates_removed'],0)

    def test_packer_rejects_caller_relabeling_actual_episode_seed(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp);episodes=[]
            for split in ('train','validation'):
                with NativePolicyBackend(OLD) as backend:
                    episodes.append(collect_episode(dict(population=8,seed=37,rounds=2,
                        group='binding-'+split,split=split,feedback_profile='receipt-v1',output=str(root/split)),backend))
            episodes[1]=copy.deepcopy(episodes[1]);episodes[1]['configuration']['seed']=38
            with self.assertRaisesRegex(ValueError,'metadata|configuration|binding'):
                pack_episodes(episodes,root/'dataset',registry.feedback_manifest(PolicyManifest('r','c')),relabel=True)

    def test_packer_rejects_row_split_that_disagrees_with_original_episode(self):
        import gzip
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp);episodes=[]
            for split,seed in [('train',37),('validation',38)]:
                with NativePolicyBackend(OLD) as backend:
                    episodes.append(collect_episode(dict(population=8,seed=seed,rounds=2,
                        group='row-'+split,split=split,feedback_profile='receipt-v1',output=str(root/split)),backend))
            path=root/'train/decisions.jsonl.gz';rows=list(read_rows(path));rows[0]['split']='validation'
            with gzip.open(path,'wt',encoding='utf-8') as f:
                for row in rows:f.write(json.dumps(row)+'\n')
            with self.assertRaisesRegex(ValueError,'row.*binding|group|split'):
                pack_episodes(episodes,root/'dataset',registry.feedback_manifest(PolicyManifest('r','c')),relabel=True)

    def test_new_529_game_defaults_to_recording_precise_receipts(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp);model=self.model(root/'model')
            with NativePolicyBackend(model) as backend:
                result=collect_episode(dict(population=8,seed=37,rounds=2,group='default529',
                    split='validation',output=str(root/'run')),backend)
            self.assertEqual(result['configuration']['feedback_profile'],'receipt-v1')
            self.assertTrue(all(r['feedback_context']['ledger'] is not None
                for r in read_rows(root/'run/decisions.jsonl.gz')))

    def test_gpu_benchmark_encoding_preserves_registered_layouts(self):
        from prototype.npc_policy.gpu_backend import encode_benchmark_inputs
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp);model=self.model(root/'model')
            with NativePolicyBackend(OLD) as old:
                result=collect_episode(dict(population=8,seed=37,rounds=1,group='bench-input',
                    split='validation',feedback_profile='receipt-v1',output=str(root/'run')),old)
                rows=list(read_rows(root/'run/decisions.jsonl.gz'))
                requests=[DecisionRequest.from_dict(r['request']) for r in rows]
                contexts=[r['feedback_context'] for r in rows]
                old_input=encode_benchmark_inputs(old,requests,contexts)
                self.assertEqual(old_input.features.shape[1],508)
            with NativePolicyBackend(model) as new:
                new_input=encode_benchmark_inputs(new,requests,contexts)
                self.assertEqual(new_input.features.shape[1],529)
                np.testing.assert_array_equal(old_input.features,new_input.features[:,:508])

    def test_independent_forks_do_not_share_receipt_world_ids(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp);ids=[]
            for group in ('fork-a','fork-b'):
                with NativePolicyBackend(OLD) as backend:
                    result=collect_episode(dict(population=8,seed=37,rounds=2,group=group,root_history='shared-lineage',
                        split='validation',feedback_profile='receipt-v1',output=str(root/group)),backend)
                ids.append(result['configuration'].get('feedback_world_id'))
                row=next(read_rows(root/group/'decisions.jsonl.gz'))
                self.assertEqual(row['feedback_context']['world_id'],group)
                self.assertEqual(audit_run(result['path'])['errors'],[])
            self.assertNotEqual(ids[0],ids[1])

    def test_resume_preserves_legacy_namespace_without_rewriting_receipts(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp)
            with NativePolicyBackend(OLD) as backend:
                cut=collect_episode(dict(population=8,seed=37,rounds=2,group='legacy-fork',root_history='legacy-lineage',
                    feedback_world_id='legacy-lineage',split='validation',feedback_profile='receipt-v1',output=str(root/'cut')),backend)
            # Model an older valid archive lacking the two new namespace config fields.
            for name in ('episode.json','checkpoint.latest.json'):
                path=root/'cut'/name;data=json.loads(path.read_text(encoding='utf-8'))
                data['configuration'].pop('feedback_world_id',None);data['configuration'].pop('feedback_world_id_origin',None)
                path.write_text(json.dumps(data),encoding='utf-8')
            with NativePolicyBackend(OLD) as backend:
                resumed=collect_episode(dict(population=8,seed=37,rounds=2,resume_from=cut['path'],output=str(root/'resumed')),backend)
            self.assertEqual(resumed['configuration']['feedback_world_id'],'legacy-lineage')
            self.assertEqual(resumed['configuration']['feedback_world_id_origin'],'legacy_lineage_alias')
            self.assertEqual(audit_run(resumed['path'])['errors'],[])


if __name__=='__main__':unittest.main()
