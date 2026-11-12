"""The N1 native vertical slice; annual format/audit admission is separate."""
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from prototype.npc_policy.dataset import ROOT
from native import NativeWorld


DLL=ROOT/'prototype/shared_world/build_n1/shared_world.dll'


class DiskHistoryTests(unittest.TestCase):
    def test_malformed_manifest_is_always_history_unavailable(self):
        from history_store import HistoryStore,HistoryUnavailable,digest
        valid={'schema':'shared-history-manifest/0.1','world_id':'world-1',
               'generation':1,'parent':None,'segments':[None]}
        for raw in (b'{broken',json.dumps(valid).encode('utf-8')):
            with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
                manifest=Path(tmp)/'manifests'/(digest(raw)+'.json')
                manifest.parent.mkdir();manifest.write_bytes(raw)
                Path(tmp,'head.json').write_text(json.dumps({'manifest':digest(raw)}),encoding='utf-8')
                with self.assertRaises(HistoryUnavailable):HistoryStore(tmp,'world-1')
    def test_missing_head_of_existing_world_is_unavailable_not_new_world(self):
        from history_store import JournaledWorld,HistoryUnavailable
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            journal=JournaledWorld(tmp,'world-1',native_dll=DLL,count=8,seed=37)
            journal.command('process',0,'process');journal.close()
            (Path(tmp)/'head.json').unlink()
            before=sorted(str(p.relative_to(tmp)) for p in Path(tmp).rglob('*'))
            with self.assertRaises(HistoryUnavailable):
                JournaledWorld(tmp,'world-1',native_dll=DLL)
            self.assertFalse((Path(tmp)/'head.json').exists())
            self.assertEqual(sorted(str(p.relative_to(tmp)) for p in Path(tmp).rglob('*')),before)

    def test_non_json_attributes_and_invalid_namespace_are_rejected(self):
        from history_store import HistoryStore,RecordKey
        with self.assertRaises(ValueError):RecordKey('world-1',[],1)
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            store=HistoryStore(tmp,'world-1');key=RecordKey('world-1','event',1)
            for value in ({'number':float('nan')},{1:'not a JSON field'}, {'value':(1,2)}):
                with self.assertRaises(ValueError):
                    with store.transaction() as tx:tx.append(key,value)
            self.assertEqual(store.lookup(key).status,'not_found')

    def test_journal_recovers_trade_and_inflight_cancel_in_new_process(self):
        from history_store import JournaledWorld,RecordKey
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            journal=JournaledWorld(tmp,'world-1',native_dll=DLL,count=8,seed=37)
            self.addCleanup(journal.close)
            offer=journal.command('sell',0,'sell',item=0,quantity=100,price=2)['reference']
            bought=journal.command('buy',1,'accept',target=offer)
            job=journal.command('commission',4,'commission',price=3)['reference']
            journal.command('take-job',0,'accept',target=job)
            journal.world.seal_history()
            code="""import json,sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'prototype/shared_world'))
from history_store import JournaledWorld
j=JournaledWorld(sys.argv[1],'world-1',native_dll=sys.argv[2])
j.command('cancel-job',0,'cancel')
print(json.dumps(j.world.state(),sort_keys=True));j.close()
"""
            result=subprocess.run([sys.executable,'-c',code,tmp,str(DLL)],capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            # Reopen the parent too: a stale writer must not overwrite child commits.
            journal.close()
            reopened=JournaledWorld(tmp,'world-1',native_dll=DLL)
            self.addCleanup(reopened.close)
            self.assertEqual(reopened.world.state(),json.loads(result.stdout))
            before=reopened.world.dump()
            self.assertEqual(reopened.command('buy',1,'accept',target=offer),bought)
            self.assertEqual(reopened.world.dump(),before)
            self.assertEqual(reopened.store.lookup(RecordKey('world-1','command',1)).record['native_id'],'buy')

    def test_journal_rolls_back_world_if_publish_fails(self):
        from history_store import JournaledWorld
        from unittest.mock import patch
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            journal=JournaledWorld(tmp,'world-1',native_dll=DLL,count=8,seed=37)
            self.addCleanup(journal.close)
            before=journal.world.dump()
            head=(Path(tmp)/'head.json').read_bytes()
            original=journal.store._atomic
            def fail_head(target,data):
                if target.name=='head.json':raise OSError('controlled publish failure')
                return original(target,data)
            with patch.object(journal.store,'_atomic',side_effect=fail_head):
                with self.assertRaises(OSError):journal.command('process',0,'process')
            self.assertEqual(journal.world.dump(),before)
            self.assertEqual((Path(tmp)/'head.json').read_bytes(),head)
            self.assertTrue(journal.command('process',0,'process')['accepted'])

    def test_journal_does_not_continue_with_missing_old_published_segment(self):
        from history_store import JournaledWorld,HistoryUnavailable
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            journal=JournaledWorld(tmp,'world-1',native_dll=DLL,count=8,seed=37)
            old_segment=journal.store.manifest['segments'][0]['sha256']
            journal.command('process',0,'process');journal.close()
            (Path(tmp)/'segments'/(old_segment+'.json')).unlink()
            with self.assertRaises(HistoryUnavailable):
                JournaledWorld(tmp,'world-1',native_dll=DLL)

    def test_committed_reference_survives_reopen_and_index_rebuild(self):
        from history_store import HistoryStore,RecordKey
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            key=RecordKey('world-1','event',1)
            store=HistoryStore(tmp,'world-1')
            with store.transaction() as tx:
                tx.append(key,{'kind':'InputsCommitted','quantity':1000})
            locator=store.locate(key)
            reopened=HistoryStore(tmp,'world-1')
            self.assertEqual(reopened.lookup(key).record['quantity'],1000)
            self.assertEqual(reopened.locate(key),locator)
            self.assertEqual(reopened.lookup(RecordKey('world-1','event',2)).status,'not_found')

    def test_uncommitted_or_failed_suffix_is_not_published(self):
        from history_store import HistoryStore,RecordKey
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            store=HistoryStore(tmp,'world-1');key=RecordKey('world-1','event',1)
            with self.assertRaises(ValueError):
                with store.transaction() as tx:
                    tx.append(key,{'kind':'InputsCommitted'})
                    raise ValueError('world transaction failed')
            self.assertEqual(HistoryStore(tmp,'world-1').lookup(key).status,'not_found')

    def test_missing_or_corrupt_record_is_unavailable_not_absent(self):
        from history_store import HistoryStore,RecordKey
        for operation in ('remove','corrupt'):
            with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
                key=RecordKey('world-1','command',1);store=HistoryStore(tmp,'world-1')
                with store.transaction() as tx:tx.append(key,{'native_id':'buy-once','receipt':{'accepted':True}})
                locator=store.locate(key)
                segment=Path(tmp)/'segments'/(locator.segment_digest+'.json')
                if operation=='remove':segment.unlink()
                else:segment.write_text('[]',encoding='utf-8')
                result=HistoryStore(tmp,'world-1').lookup(key)
                self.assertEqual(result.status,'unavailable')
                self.assertIsNone(result.record)

    def test_identity_reuse_bad_types_and_stale_writer_rejected(self):
        from history_store import HistoryStore,RecordKey,HistoryUnavailable
        with self.assertRaises(ValueError):RecordKey('world-1','event',True)
        with self.assertRaises(ValueError):RecordKey('world-1','event',2**63)
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            a=HistoryStore(tmp,'world-1');b=HistoryStore(tmp,'world-1')
            key=RecordKey('world-1','event',1)
            with a.transaction() as tx:tx.append(key,{'quantity':1})
            with self.assertRaises(ValueError):
                with a.transaction() as tx:tx.append(key,{'quantity':2})
            with self.assertRaises(HistoryUnavailable):
                with b.transaction() as tx:tx.append(RecordKey('world-1','event',2),{'quantity':2})
            self.assertEqual(HistoryStore(tmp,'world-1').lookup(key).record,{'quantity':1})


class NativeSealedHistoryTests(unittest.TestCase):
    def test_native_allocation_failures_preserve_cold_references_and_world(self):
        exe=DLL.parent/'history_faults.exe'
        self.assertTrue(exe.exists(),'build N1 with -FaultTests')
        result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=60)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('cold history allocation rollback PASS',result.stdout)

    def world(self):
        w=NativeWorld(8,37,1,dll_path=DLL)
        self.addCleanup(w.close)
        return w

    def test_cold_command_id_is_still_idempotent(self):
        w=self.world()
        offer=w.command('sell',0,'sell',item=0,quantity=100,price=2)['reference']
        receipt=w.command('buy',1,'accept',target=offer)
        before=w.dump()
        counts=w.seal_history()
        self.assertGreater(counts['sealed_receipts'],0)
        self.assertEqual(counts['hot_receipts'],0)
        self.assertEqual(w.command('buy',1,'accept',target=offer),receipt)
        self.assertEqual(w.dump(),before)
        self.assertEqual(w.command('buy',1,'accept',target=999)['reason'],'command_id_reused')
        self.assertEqual(w.dump(),before)

    def test_active_job_resolves_cold_input_reference(self):
        w=self.world()
        self.assertTrue(w.command('process',0,'process')['accepted'])
        before=w.dump()
        counts=w.seal_history()
        self.assertGreater(counts['sealed_events'],0)
        self.assertEqual(counts['hot_events'],0)
        self.assertEqual(w.dump(),before)
        w.advance(3600)
        self.assertEqual(w.state()['actors'][0]['inventory'][3],200)

    def test_cancel_refund_across_segment_boundary(self):
        w=self.world()
        before=w.state()
        offer=w.command('commission',0,'commission',price=3)['reference']
        self.assertTrue(w.command('accept',4,'accept',target=offer)['accepted'])
        w.seal_history()
        self.assertTrue(w.command('cancel',4,'cancel')['accepted'])
        after=w.state()
        self.assertEqual(after['actors'][0]['money'],before['actors'][0]['money'])
        self.assertEqual(after['consumed'][0],1000)
        self.assertEqual(after['actors'][0]['inventory'][3],0)
        self.assertEqual(after['offers'][0]['status'],'failed')

    def test_failed_transaction_does_not_publish_history_suffix(self):
        w=self.world()
        w.command('process',0,'process');w.seal_history()
        before=w.state();counts=w.seal_history()
        rejected=w.command('blocked',4,'process')
        self.assertFalse(rejected['accepted'])
        after=w.state()
        self.assertEqual(after['consumed'],before['consumed'])
        self.assertEqual(after['actors'],before['actors'])
        self.assertEqual(len(after['events']),len(before['events'])+1)
        self.assertEqual(after['events'][-1]['kind'],'Rejected')
        self.assertEqual(w.history_counts()['sealed_events'],counts['sealed_events'])

    def test_new_process_restores_sealed_job_and_keeps_semantics(self):
        w=self.world()
        w.command('process',0,'process');w.seal_history()
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            snapshot=Path(tmp)/'native.save'
            snapshot.write_text(w.dump(),encoding='utf-8')
            code="""import sys,json
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'prototype/shared_world'))
from native import NativeWorld
w=NativeWorld(8,37,1,dll_path=sys.argv[1]);w.restore(Path(sys.argv[2]).read_text(encoding='utf-8'))
w.seal_history();w.advance(3600)
print(json.dumps(w.state(),sort_keys=True));w.close()
"""
            result=subprocess.run([sys.executable,'-c',code,str(DLL),str(snapshot)],
                                  capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            w.advance(3600)
            self.assertEqual(json.loads(result.stdout),w.state())

    def test_sealed_native_matches_reference_across_commands_and_restore(self):
        a=NativeWorld(8,37,1);self.addCleanup(a.close)
        b=self.world();rng=random.Random(53)
        for i in range(300):
            actor=rng.randrange(8);verb=rng.choice(['cultivate','process','cancel','wait','gather','sell','accept','decline'])
            kwargs=dict(target=rng.randrange(20),item=rng.randrange(3),quantity=3600 if verb=='wait' else 100,price=2)
            self.assertEqual(a.command(f'parity-{i}',actor,verb,**kwargs),b.command(f'parity-{i}',actor,verb,**kwargs))
            if i%7==0:a.advance(3600);b.advance(3600)
            if i%13==0:b.seal_history()
            self.assertEqual(a.dump(),b.dump())
        saved=b.dump();b.restore(saved);b.seal_history()
        self.assertEqual(a.dump(),b.dump())


if __name__=='__main__':unittest.main()
