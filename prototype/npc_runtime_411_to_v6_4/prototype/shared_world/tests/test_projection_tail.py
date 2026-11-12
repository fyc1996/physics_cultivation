import copy,json,tempfile,unittest
from pathlib import Path
try:
    from prototype.shared_world.tools import projection_tail as tail
except ImportError:
    tail=None

class ProjectionTailTests(unittest.TestCase):
    def test_remaining_budget_charges_prior_real_generation(self):
        self.assertIsNotNone(tail,'new bounded continuation is required')
        self.assertAlmostEqual(tail.remaining_budget([dict(generation_seconds=27.5)]),272.5)
        self.assertEqual(tail.remaining_budget([dict(generation_seconds=301)]),0)
    def test_controller_cannot_admit_a_self_signed_disk_result(self):
        self.assertIsNotNone(tail,'controller-only admissions are required')
        with self.assertRaises(ValueError):tail.admit({'status':'PASS'},{}, {})
    def test_pending_tail_audited_then_each_kind_of_tamper_rejected(self):
        self.assertIsNotNone(tail,'independent audit is required')
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as directory:
            folder=Path(directory)/'segment';cfg=tail.configuration('16-rule');start,guards=tail.origin('16-rule')
            req=tail.request(cfg,start,folder,0,None,None);receipt,_=tail.process('worker',req,Path(directory)/'worker.log')
            req['worker_receipt']=receipt;matched=tail.audit(req)
            cp,newguards=tail.admit(matched,req,guards)
            self.assertEqual(cp,start);self.assertGreater(len(newguards),len(guards));self.assertEqual(matched['new_choices'],{})
            variants=[('pending.json',lambda x:x.update(completion_status='COMPLETE')),
                      ('pending.json',lambda x:x.update(model_inference_seconds=-1)),
                      ('checkpoint.json',lambda x:x['machine']['stats'].update(commands=100000)),
                      ('checkpoint.json',lambda x:x.update(schema='bad')),
                      ('memory.json',lambda x:x['samples'][0]['processes'].update({'fake':dict(rss_bytes=-1,private_bytes=-1,rss_highwater_bytes=-1)}))]
            for name,change in variants:
                path=folder/name;before=path.read_bytes();obj=json.loads(before);change(obj);path.write_text(json.dumps(obj),encoding='utf-8')
                with self.subTest(name=name),self.assertRaises(ValueError):tail.audit(req)
                path.write_bytes(before)
            path=folder/'trace.jsonl.gz';before=path.read_bytes();path.write_bytes(b'not gzip')
            with self.assertRaises((ValueError,OSError,EOFError)):tail.audit(req)
            path.write_bytes(before)
            changed=copy.deepcopy(req);changed['worker_receipt']['process_id']+=1
            with self.assertRaises(ValueError):tail.audit(changed)
            changed=copy.deepcopy(req);changed['worker_receipt']['host_OS_seconds']=-1
            with self.assertRaises(ValueError):tail.audit(changed)
            cpfile=folder/'checkpoint.json';before=cpfile.read_bytes();changed=json.loads(before);changed['machine']['counter']+=100;cpfile.write_text(json.dumps(changed),encoding='utf-8')
            with self.assertRaises(ValueError):tail.admit(matched,req,guards)
            cpfile.write_bytes(before)
            path=next(folder.glob('source_snapshot/**/*.py'));before=path.read_bytes();path.write_bytes(before+b'\n# changed')
            with self.assertRaises(ValueError):tail.admit(matched,req,guards)
            path.write_bytes(before)
    def test_standard_registration_has_fixed_window_and_two_process_limit(self):
        self.assertIsNotNone(tail,'sealed continuation registration is required')
        pre=tail.definition();self.assertEqual(pre['max_workers'],2);self.assertEqual(pre['generation_budget_seconds'],300)
        self.assertEqual({r['end_day'] for r in pre['rows'] if r['origin'].startswith('500')},{150})
        for budget in (-1,True,float('inf')):
            with self.assertRaises(ValueError):tail.check_budget(budget)
    def test_registration_and_run_protocol_are_byte_bound(self):
        self.assertIsNotNone(tail,'fixed registration is required')
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as directory:
            folder=Path(directory)/'experiment';tail.register(folder);pin=tail.sha(folder/'registration.json')
            tail.dump(folder/'protocol.json',dict(registration_sha256=pin));tail.check_registration(folder,pin)
            path=folder/'registration.json';raw=path.read_bytes();path.write_bytes(raw+b'\n')
            with self.assertRaises(ValueError):tail.check_registration(folder,pin)
            path.write_bytes(raw);tail.dump(folder/'protocol.json',dict(registration_sha256='forged'))
            with self.assertRaises(ValueError):tail.check_registration(folder,pin)
    def test_redeclared_disk_time_and_two_fake_memory_receipts_rejected(self):
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as directory:
            folder=Path(directory)/'segment';cfg=tail.configuration('16-rule');start,_=tail.origin('16-rule')
            req=tail.request(cfg,start,folder,0,None,None);tail.generate(req)
            pending=tail.load(folder/'pending.json');pending['generation_seconds']=300;tail.dump(folder/'pending.json',pending)
            mem=tail.load(folder/'memory.json')
            for sample in mem['samples']:sample['processes']={'fake':dict(rss_bytes=1,private_bytes=1,rss_highwater_bytes=1)}
            tail.dump(folder/'memory.json',mem);tail.dump(folder/'os-memory.json',mem)
            with self.assertRaises(ValueError):tail.audit(req)
    def test_all_frozen_ancestors_and_late_changes_are_checked(self):
        _,guards=tail.origin('16-rule')
        for name in ['unified-midterm-v1/registration.json','unified-preflight-v1/verification.json','unified-preflight-v1/registration.json','unified-preflight-v1/16-rule/segment-0/checkpoint.json']:
            self.assertTrue((Path('prototype/npc_policy/runs')/name).resolve() in {Path(p).resolve() for p in guards},name)
        self.assertIsNotNone(getattr(tail,'verify_lineages',None),'final union must recheck completed paths')
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as directory:
            p=Path(directory)/'old-ancestor';p.write_text('original',encoding='utf-8');rows=[dict(lineage_guards={str(p):tail.sha(p)})]
            tail.verify_lineages(rows);p.write_text('changed after path completed',encoding='utf-8')
            with self.assertRaises(ValueError):tail.verify_lineages(rows)

if __name__=='__main__':unittest.main()
