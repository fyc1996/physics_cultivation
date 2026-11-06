import gzip,json,shutil,tempfile,unittest
import contextlib,io
from pathlib import Path
from types import SimpleNamespace
from prototype.shared_world.tools import continue_practice as bridge

@unittest.skipUnless((bridge.ORIGINAL/'final-verification.json').exists(),'requires retained audited400-day parent')
class PracticeContinuationTests(unittest.TestCase):
    def test_parent_sources_and_real400_day_state_are_bound(self):
        cp,t0=bridge.verified_parent(bridge.ORIGINAL/'4-neural')
        self.assertEqual(json.loads(cp['world'])['now'],t0+400*86400)
    def test_changed_parent_money_is_rejected_before_execution(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'4-neural';p.mkdir();src=bridge.ORIGINAL/'4-neural'
            for file in ('checkpoint.json','initial.json','verification.json'):shutil.copyfile(src/file,p/file)
            cp=json.loads((p/'checkpoint.json').read_text(encoding='utf-8'));s=json.loads(cp['world']);s['actors']['actor.1']['money']+=1
            cp['world']=json.dumps(s);(p/'checkpoint.json').write_text(json.dumps(cp),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'parent artifact'):bridge.verified_parent(p)
    def test_reverse_or_out_of_scope_window_is_rejected_without_output(self):
        with tempfile.TemporaryDirectory() as d:
            for days in (400,601,True):
                a=SimpleNamespace(engine='indexed',end_days=days,output=str(Path(d)/'result'),parent=str(bridge.ORIGINAL/'4-neural'),resume=None)
                with self.assertRaises(ValueError):bridge.run(a)
                self.assertFalse((Path(d)/'result').exists())

    def test_rehashed_resume_cannot_invent_a_different_parent_world(self):
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            root=Path(d);parent=str(bridge.ORIGINAL/'4-neural')
            a=SimpleNamespace(parent=parent,output=str(root/'cut'),end_days=401,engine='indexed',resume=None);bridge.run(a)
            path=root/'cut/checkpoint.json';cp=json.loads(path.read_text(encoding='utf-8'));state=json.loads(cp['world'])
            state['actors']['actor.0']['birth_at']-=1
            bridge.Reference(state)  # Locally valid state, but not the donor's actual history.
            cp['world']=json.dumps(state,sort_keys=True,separators=(',',':'),ensure_ascii=False);path.write_text(json.dumps(cp),encoding='utf-8')
            ver=root/'cut/verification.json';v=json.loads(ver.read_text(encoding='utf-8'));v['checkpoint_sha256']=bridge.sha(path);ver.write_text(json.dumps(v),encoding='utf-8')
            a.output=str(root/'tail');a.end_days=402;a.resume=str(root/'cut')
            with self.assertRaises(ValueError):bridge.run(a)

    def test_rehashed_resume_cannot_skip_due_autonomous_reviews(self):
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            root=Path(d);parent=str(bridge.ORIGINAL/'4-neural')
            a=SimpleNamespace(parent=parent,output=str(root/'cut'),end_days=401,engine='indexed',resume=None);bridge.run(a)
            base,_=bridge.verified_parent(parent);w=bridge.Reference(json.loads(base['world']));w.advance(86400)
            path=root/'cut/checkpoint.json';cp=bridge.load(path)
            for key in ('preferences','plans','reviews','counter','stats','target_neural_choices'):cp[key]=base[key]
            cp['world']=w.dump();bridge.dump(path,cp)
            trace=root/'cut/trace.jsonl.gz'
            with gzip.open(trace,'wt',encoding='utf-8') as f:f.write(json.dumps(dict(op='advance',seconds=86400))+'\n')
            ver=root/'cut/verification.json';v=bridge.load(ver);v['checkpoint_sha256']=bridge.sha(path);v['trace_sha256']=bridge.sha(trace);bridge.dump(ver,v)
            a.output=str(root/'tail');a.end_days=402;a.resume=str(root/'cut')
            with self.assertRaises(ValueError):bridge.run(a)

if __name__=='__main__':unittest.main()
