import copy
import gzip
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from prototype.shared_world import receipt_feedback as receipts
from prototype.npc_policy import feedback
from prototype.npc_policy.backend import NativePolicyBackend
from prototype.npc_policy.contracts import Candidate, DecisionRequest
from prototype.npc_policy.dataset import collect_episode, read_rows
from prototype.npc_policy.encoding import encode_requests
from prototype.npc_policy.evaluate import audit_run

ROOT=Path(__file__).resolve().parents[3]
MODEL=ROOT/'prototype/npc_policy/checkpoints/sp1-v2/manifest.json'


class FeedbackTests(unittest.TestCase):
    def request(self,version=2,at=3600):
        return DecisionRequest('feedback-test',0,version,at,{},dict(patience=100,learning=80),None,None,(),(
            Candidate(0,'seek_teaching','learn_ink_recipe',[dict(verb='accept',target=7)],dict(cash=12,seconds=172800),
                dict(id=7,maker=1,kind='teach',item=0,quantity=0,price=1,status='open',expires=999999,declined_by_me=False)),
            Candidate(1,'seek_teaching','learn_ink_recipe',[dict(verb='accept',target=8)],dict(cash=12,seconds=172800),
                dict(id=8,maker=2,kind='teach',item=0,quantity=0,price=1,status='open',expires=999999,declined_by_me=False)),
            Candidate(2,'wait','review_later',[dict(verb='wait',quantity=3600)],dict(cash=12,seconds=172800))))

    def context(self,ledger=None,version=2,at=3600,cutoff=1):
        view=dict(actor=0,version=version,at=at)
        if ledger is not None:view['receipt_feedback']=ledger
        return feedback.capture(view,'test-world',cutoff)

    def failed(self,ledger,cid='failed-1',at=3600,version=1,target=7,reason='teacher_busy',actor=0):
        return receipts.receive(ledger,actor,cid,at,version,dict(verb='accept',target=target),
                                dict(accepted=False,reason=reason,reference=target),partner=1)

    def test_failure_after_request_cutoff_is_not_encoded_even_at_same_time(self):
        ledger=receipts.create(0,'test-world',3600)
        original=self.context(ledger,version=1,cutoff=0)
        req=self.request(version=1)
        before=feedback.extension_rows(req,original)
        self.failed(ledger)
        np.testing.assert_array_equal(before,feedback.extension_rows(req,original))
        injected=copy.deepcopy(original);injected['ledger']=copy.deepcopy(ledger)
        with self.assertRaisesRegex(ValueError,'cutoff|version'):feedback.extension_rows(req,injected)
        next_context=self.context(ledger,version=2)
        self.assertGreater(feedback.extension_rows(self.request(),next_context)[0].sum(),before[0].sum())

    def test_unknown_history_and_observed_no_failure_have_distinct_encoding(self):
        req=self.request()
        unknown=feedback.extension_rows(req,self.context())
        known=feedback.extension_rows(req,self.context(receipts.create(0,'test-world',0)))
        self.assertFalse(np.array_equal(unknown,known))
        self.assertEqual(unknown[0,feedback.EXTENSION_NAMES.index('feedback.coverage_known')],0)
        self.assertEqual(known[0,feedback.EXTENSION_NAMES.index('feedback.coverage_known')],1)

    def test_foreign_receipt_and_malformed_ledger_are_rejected(self):
        ledger=receipts.create(0,'test-world',0)
        with self.assertRaises(ValueError):self.failed(ledger,actor=1)
        self.failed(ledger)
        bad=copy.deepcopy(ledger);bad['records'][0]['known_at']=3601
        with self.assertRaises(ValueError):receipts.validate(bad,0,'test-world',3600)
        bad=copy.deepcopy(ledger);bad['records'][0]['source_ref']['world_id']='foreign'
        with self.assertRaises(ValueError):receipts.validate(bad,0,'test-world',3600)

    def test_precise_failure_clock_is_not_plan_creation_and_new_target_is_allowed(self):
        req=self.request();ledger=receipts.create(0,'test-world',0);self.failed(ledger)
        context=self.context(ledger)
        proposal=feedback.propose(req,context)
        self.assertLess(proposal['utilities'][0],proposal['utilities'][1])
        self.assertEqual(len(proposal['probabilities']),len(req.candidates))
        self.assertTrue(all(p>0 for p in proposal['probabilities']))
        later=self.request(at=3600+13*3600)
        later_context=self.context(ledger,at=later.at)
        old=feedback.propose(later,later_context)
        self.assertEqual(old['utilities'][0],old['utilities'][1])
        self.assertEqual(proposal['review'],'automatic_proposal')

    def test_bounded_ledger_retains_truncation_evidence(self):
        ledger=receipts.create(0,'test-world',0)
        for i in range(70):self.failed(ledger,cid=f'cmd-{i}',at=i,version=i+1)
        receipts.validate(ledger,0,'test-world',70)
        self.assertEqual(ledger['cursor'],70)
        self.assertEqual(len(ledger['records']),64)
        self.assertEqual(ledger['pruned_through_at'],5)

    def run_episode(self,root,name,**extra):
        cfg=dict(population=8,seed=37,scarcity=2,rounds=4,reevaluate_at=3,
                 group='feedback-integration',split='validation',output=str(root/name),
                 record_candidate_context=True,feedback_profile='receipt-v1')
        cfg.update(extra)
        with NativePolicyBackend(MODEL) as backend:return collect_episode(cfg,backend)

    def test_real_recording_is_causal_auditable_and_does_not_change_old_network_input(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp); tracked=self.run_episode(root,'tracked')
            legacy=self.run_episode(root,'legacy',feedback_profile='legacy-v1')
            self.assertEqual(json.loads(Path(tracked['path'],'final.debug.json').read_text()),
                             json.loads(Path(legacy['path'],'final.debug.json').read_text()))
            left=list(read_rows(Path(tracked['path'])/'decisions.jsonl.gz'))
            right=list(read_rows(Path(legacy['path'])/'decisions.jsonl.gz'))
            self.assertTrue(all('feedback_context' in row for row in left))
            self.assertTrue(any(row['feedback_context']['ledger']['cursor']>0 for row in left))
            with NativePolicyBackend(MODEL) as backend:
                for a,b in zip(left,right):
                    self.assertEqual(a['request'],b['request']);self.assertEqual(a['chosen'],b['chosen'])
                    req=DecisionRequest.from_dict(a['request'])
                    old=encode_requests([req],backend.manifest)
                    prepared=feedback.encode_prepared([req],[a['feedback_context']],backend.manifest)
                    np.testing.assert_array_equal(prepared.features[:,:508],old.features)
                    self.assertEqual(prepared.features.shape[1],508+len(feedback.EXTENSION_NAMES))
                    with self.assertRaisesRegex(ValueError,'feature width'):backend.score(prepared.features)
                    self.assertFalse(a['feedback_consumed_by_model'])
            self.assertEqual(audit_run(tracked['path'])['errors'],[])

    def test_audit_rejects_receipt_reason_and_cutoff_tampering(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            result=self.run_episode(Path(tmp),'run');file=Path(result['path'])/'decisions.jsonl.gz'
            rows=list(read_rows(file));original=copy.deepcopy(rows)
            target=next(row for row in rows if row.get('feedback_context',{}).get('ledger',{}).get('records'))
            target['feedback_context']['ledger']['records'][-1]['reason']='fabricated'
            def write(values):
                with gzip.open(file,'wt',encoding='utf-8') as f:
                    for row in values:f.write(json.dumps(row)+'\n')
            write(rows);self.assertIn('feedback_source_binding',audit_run(result['path'])['errors'])
            rows=copy.deepcopy(original)
            target=next(row for row in rows if row['feedback_context']['ledger']['records'])
            target['feedback_context']['execution_cutoff']=0
            write(rows);self.assertIn('feedback_source_binding',audit_run(result['path'])['errors'])

    def test_resume_inherits_feedback_profile_and_rejects_change(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp);cut=self.run_episode(root,'cut',rounds=2)
            with NativePolicyBackend(MODEL) as backend:
                resumed=collect_episode(dict(population=8,seed=37,rounds=2,group='feedback-integration',split='validation',
                    resume_from=cut['path'],output=str(root/'resumed'),reevaluate_at=3),backend)
            full=self.run_episode(root,'full')
            self.assertEqual(resumed['configuration']['feedback_profile'],'receipt-v1')
            self.assertEqual(json.loads(Path(full['path'],'final.debug.json').read_text()),
                             json.loads(Path(resumed['path'],'final.debug.json').read_text()))
            self.assertEqual(list(read_rows(Path(full['path'])/'decisions.jsonl.gz')),
                             list(read_rows(Path(resumed['path'])/'decisions.jsonl.gz')))
            self.assertEqual(audit_run(resumed['path'])['errors'],[])
            with self.assertRaisesRegex(ValueError,'feedback_profile'):
                self.run_episode(root,'reject',resume_from=cut['path'],feedback_profile='legacy-v1',allow_execution_branch=True)

    def test_hidden_world_fields_do_not_enter_feedback_or_proposal(self):
        ledger=receipts.create(0,'test-world',0);self.failed(ledger)
        view=dict(actor=0,version=2,at=3600,receipt_feedback=ledger,hidden_world=dict(teacher_busy=True))
        a=feedback.capture(view,'test-world',1)
        view['hidden_world']=dict(teacher_busy=False,other_money=99999)
        b=feedback.capture(view,'test-world',1)
        self.assertEqual(a,b)
        self.assertEqual(feedback.propose(self.request(),a),feedback.propose(self.request(),b))

    def test_missing_context_or_claimed_model_consumption_fails_audit(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            result=self.run_episode(Path(tmp),'run');file=Path(result['path'])/'decisions.jsonl.gz'
            original=list(read_rows(file))
            for field,value,error in [('feedback_context',None,'feedback_context_missing'),
                                      ('feedback_consumed_by_model',True,'feedback_model_coverage')]:
                rows=copy.deepcopy(original)
                if value is None:rows[0].pop(field)
                else:rows[0][field]=value
                with gzip.open(file,'wt',encoding='utf-8') as f:
                    for row in rows:f.write(json.dumps(row)+'\n')
                self.assertIn(error,audit_run(result['path'])['errors'])

    def test_corrupted_personal_receipt_restore_is_atomic(self):
        from native import NativeWorld
        from simulation import Simulation
        world=NativeWorld(8,37,2)
        try:
            with NativePolicyBackend(MODEL) as backend:
                sim=Simulation(world,backend,receipt_feedback=True,feedback_world_id='test-world')
                sim.run(2)
                before=copy.deepcopy(sim.snapshot_data());bad=copy.deepcopy(before)
                bad['people'][0]['receipt_feedback']['cursor']+=1
                with self.assertRaises(ValueError):sim.load_data(bad)
                self.assertEqual(sim.snapshot_data(),before)
        finally:world.close()

    def test_context_identifier_types_are_strict(self):
        context=self.context(receipts.create(0,'test-world',0))
        context['actor_id']=False
        with self.assertRaises(ValueError):feedback.validate_context(context,self.request())

    def test_cutoff_and_empty_history_cannot_jointly_hide_known_failures(self):
        import hashlib
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            result=self.run_episode(Path(tmp),'run');file=Path(result['path'])/'decisions.jsonl.gz'
            rows=list(read_rows(file))
            row=next(r for r in rows if r['feedback_context']['ledger']['records'])
            context=row['feedback_context'];start=context['ledger']['covered_since']
            context['execution_cutoff']=0
            context['ledger']=receipts.create(context['actor_id'],context['world_id'],start)
            request=DecisionRequest.from_dict(row['request'])
            row['feedback_extension_sha256']=hashlib.sha256(feedback.extension_rows(request,context).tobytes()).hexdigest()
            row['feedback_proposal']=feedback.propose(request,context)
            with gzip.open(file,'wt',encoding='utf-8') as stream:
                for r in rows:stream.write(json.dumps(r)+'\n')
            self.assertIn('feedback_source_binding',audit_run(result['path'])['errors'])

    def test_future_receipt_version_or_time_restore_is_rejected_before_publication(self):
        from native import NativeWorld
        from simulation import Simulation
        world=NativeWorld(8,37,2)
        try:
            with NativePolicyBackend(MODEL) as backend:
                sim=Simulation(world,backend,receipt_feedback=True,feedback_world_id='future-save')
                sim.run(2);before=copy.deepcopy(sim.snapshot_data())
                actor=next(p['id'] for p in before['people'] if p['receipt_feedback']['records'])
                for field in ('received_after_k_version','known_at'):
                    bad=copy.deepcopy(before);person=bad['people'][actor]
                    value=person['K']['version']+1 if field=='received_after_k_version' else person['K']['at']+1
                    person['receipt_feedback']['records'][-1][field]=value
                    person['K']['receipt_feedback']=copy.deepcopy(person['receipt_feedback'])
                    with self.assertRaises(ValueError):sim.load_data(bad)
                    self.assertEqual(sim.snapshot_data(),before)
        finally:world.close()

    def test_streaming_receipt_index_keeps_large_rows_out_of_python_history(self):
        import tracemalloc
        from prototype.npc_policy.audit_store import DiskStore
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            with DiskStore(tmp) as store:
                payload='x'*65536
                rows=store.sequence('traces',({'actor':i%2,'ordinal':i,'padding':payload} for i in range(256)))
                tracemalloc.start()
                try:
                    index=store.receipt_index(rows)
                    for i,row in enumerate(rows):index.add(row['actor'],i,None)
                    count=0
                    for actor in (0,1):
                        for ordinal,row,partner in index[actor]:
                            self.assertEqual((row['ordinal'],row['actor'],partner),(ordinal,actor,None));count+=1
                    self.assertEqual(count,256)
                    self.assertLess(tracemalloc.get_traced_memory()[1],8*1024**2)
                finally:tracemalloc.stop()

    def test_mid_batch_interrupt_retains_all_computed_contexts(self):
        from native import NativeWorld
        from unittest.mock import patch
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp);original=NativeWorld.command;attempts=[]
            def stopped(w,cid,*args,**kw):
                if cid.startswith('run-'):
                    attempts.append(cid)
                    if len(attempts)==2:raise KeyboardInterrupt()
                return original(w,cid,*args,**kw)
            with patch.object(NativeWorld,'command',stopped):cut=self.run_episode(root,'cut')
            self.assertEqual(cut['status'],'incomplete')
            rows=list(read_rows(Path(cut['path'])/'decisions.jsonl.gz'))
            self.assertEqual(len(rows),8)
            self.assertTrue(all(r['feedback_context']['execution_cutoff']==0 for r in rows))
            self.assertEqual(audit_run(cut['path'])['errors'],[])
            resumed=self.run_episode(root,'resumed',resume_from=cut['path'])
            full=self.run_episode(root,'full')
            self.assertEqual(list(read_rows(Path(full['path'])/'decisions.jsonl.gz')),
                             list(read_rows(Path(resumed['path'])/'decisions.jsonl.gz')))


if __name__=='__main__':unittest.main()
