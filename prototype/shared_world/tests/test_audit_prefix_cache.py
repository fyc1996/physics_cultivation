import contextlib,io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from prototype.shared_world.audit_prefix_cache import AuditCache,configuration
from prototype.shared_world.tools.continue_midterm_fast import generate

class AuditPrefixCacheTests(unittest.TestCase):
    def request(self,cache,path,key=None,cut=None):
        start=cache.load(key);return dict(config=cache.config,start=start,start_digest=cache.digest(start),parent_key=key,output=str(path),budget=300,cut_decisions=cut)
    def test_only_independently_audited_segment_can_be_reused(self):
        cache=AuditCache(configuration('16-rule',151))
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            p=Path(d)/'segment';request=self.request(cache,p,cut=2);generate(request)
            self.assertEqual(json.loads((p/'pending.json').read_text())['integrity_status'],'PENDING')
            with self.assertRaises(ValueError):cache.load('self-signed-pass')
            key=cache.audit(p,None,request);n=cache.audit_count
            self.assertEqual(cache.load(key),cache.load(key));self.assertEqual(cache.audit_count,n)
            cp=json.loads((p/'checkpoint.json').read_text());cp['machine']['counter']+=1;(p/'checkpoint.json').write_text(json.dumps(cp))
            with self.assertRaises(ValueError):cache.load(key)
    def test_bad_final_state_never_enters_cache(self):
        cache=AuditCache(configuration('16-rule',151))
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            p=Path(d)/'segment';request=self.request(cache,p,cut=2);generate(request)
            cp=json.loads((p/'checkpoint.json').read_text());cp['machine']['counter']+=1;(p/'checkpoint.json').write_text(json.dumps(cp))
            with self.assertRaises(ValueError):cache.audit(p,None,request)
            self.assertEqual(cache.audit_count,0)
    def test_midround_boundary_input_recovers_same_checkpoint(self):
        cfg=configuration('16-rule',151);a=AuditCache(cfg);b=AuditCache(cfg)
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            root=Path(d);r=self.request(a,root/'full');generate(r);full=a.audit(root/'full',None,r)
            r=self.request(b,root/'cut',cut=2);generate(r);key=b.audit(root/'cut',None,r)
            r=self.request(b,root/'tail',key);generate(r);tail=b.audit(root/'tail',key,r)
            self.assertEqual(a.load(full),b.load(tail))

    def test_cold_registry_reaudits_once_instead_of_trusting_receipt(self):
        cfg=configuration('16-rule',151);a=AuditCache(cfg)
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            p=Path(d)/'seg';r=self.request(a,p,cut=2);generate(r);key=a.audit(p,None,r)
            cold=AuditCache(cfg)
            with self.assertRaises(ValueError):cold.load(key)
            rebuilt=cold.audit(p,None,r);self.assertEqual(rebuilt,key);self.assertEqual(cold.audit_count,1)

    def test_cached_tail_checks_ancestors_and_snapshot(self):
        cfg=configuration('16-rule',151);a=AuditCache(cfg)
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            root=Path(d);r=self.request(a,root/'first',cut=2);generate(r);first=a.audit(root/'first',None,r)
            r=self.request(a,root/'last',first);generate(r);last=a.audit(root/'last',first,r)
            path=root/'first/pending.json';data=path.read_bytes();path.write_text('{}')
            with self.assertRaises(ValueError):a.load(last)
            path.write_bytes(data);snap=next((root/'last/source_snapshot').rglob('message_throughput.py'));snap.write_text('changed')
            with self.assertRaises(ValueError):a.load(last)

    def test_config_mutation_cannot_reuse_admitted_prefix(self):
        a=AuditCache(configuration('16-rule',151));a.config['end_day']=155
        with self.assertRaises(ValueError):a.load()

    def test_same_bytes_are_verified_and_parsed(self):
        a=AuditCache(configuration('16-rule',151))
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            p=Path(d)/'seg';r=self.request(a,p,cut=2);generate(r);key=a.audit(p,None,r);expected=a.load(key)['counter'];cp=p/'checkpoint.json'
            original=Path.read_bytes;changed=False
            def racing(path):
                nonlocal changed
                raw=original(path)
                if path==cp and not changed:
                    changed=True;v=json.loads(raw);v['machine']['counter']+=123;cp.write_text(json.dumps(v))
                return raw
            with patch.object(Path,'read_bytes',racing):
                try:self.assertEqual(a.load(key)['counter'],expected)
                except ValueError:pass
            with self.assertRaises(ValueError):a.load(key)

    def test_negative_memory_evidence_is_not_admitted(self):
        a=AuditCache(configuration('16-rule',151))
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            p=Path(d)/'seg';r=self.request(a,p,cut=2);generate(r);mem=json.loads((p/'memory.json').read_text())
            for sample in mem['samples']:
                for proc in sample['processes'].values():proc.update(rss_bytes=-1,rss_highwater_bytes=-1,private_bytes=-1)
            for file in ('memory.json','os-memory.json'):(p/file).write_text(json.dumps(mem))
            with self.assertRaises(ValueError):a.audit(p,None,r)

    def test_protocol_version_and_impossible_metadata_are_rejected(self):
        for mode in ('schema','phase','rule_time'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
                a=AuditCache(configuration('16-rule',151));p=Path(d)/'seg';r=self.request(a,p,cut=2);generate(r)
                file='checkpoint.json' if mode=='schema' else 'execution.json' if mode=='phase' else 'pending.json';v=json.loads((p/file).read_text())
                if mode=='schema':v['schema']='unsupported/9'
                elif mode=='phase':v['phase_wall_seconds']={'invented':0}
                else:v['model_inference_seconds']=min(v['generation_seconds']/2,.000001)
                (p/file).write_text(json.dumps(v))
                with self.assertRaises(ValueError):a.audit(p,None,r)

    def test_cut_remaining_is_preserved_after_budget_stop(self):
        from prototype.shared_world.tools.continue_midterm_fast import remaining_cut
        self.assertEqual(remaining_cut(dict(cut_decisions=20),7,False),13)
        self.assertIsNone(remaining_cut(dict(cut_decisions=20),20,True))

if __name__=='__main__':unittest.main()
