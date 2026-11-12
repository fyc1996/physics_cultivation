import copy
import json
import unittest
import tempfile
from unittest.mock import patch
from pathlib import Path

import numpy as np
from prototype.shared_world.g1_procurement import World
from prototype.shared_world.g1_execution import MEDIUM
try:
    from prototype.npc_policy.g1_contract import options,encode,FEATURES
    from prototype.npc_policy.g1_labels import targets
except ImportError:
    options=encode=targets=None;FEATURES=[]
try:
    from prototype.npc_policy.g1_dataset import build,load_checked
    from prototype.npc_policy.g1_backend import Scorer
except ImportError:
    build=load_checked=Scorer=None
try:
    from prototype.shared_world.tools.validate_g1_policy import medium_balances,consumption_delta,decide
except ImportError:
    medium_balances=consumption_delta=decide=None


class G1ContractTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(options,'G1 registered interface missing')
        self.w=World.fixture(count=16,plants=2)
        self.pref={'preparation':45}
        self.plan={'goal':'prepare_G1_and_respond_to_actual_feedback','status':'unstarted'}

    def view(self,held=0):
        lot=self.w.state['lots']['medium.4']
        delta=lot['quantity']-held;lot['quantity']=held
        self.w.state['lots']['medium.2']['quantity']+=delta
        self.w.validate()
        return self.w.observe('actor.4')

    def offers(self):
        for actor,lot in (('actor.2','medium.2'),('actor.3','medium.3')):
            self.w.command('sell.'+actor,actor,'sell',lot=lot,quantity=2,price=4)

    def test_candidate_generation_never_commits_unselected_plan(self):
        self.offers();v=self.view();before=copy.deepcopy(self.plan);state=self.w.dump()
        candidates=options(v,self.pref,self.plan)
        self.assertEqual(before,self.plan);self.assertEqual(state,self.w.dump())
        self.assertGreaterEqual(len(candidates),3)
        candidates[0]['plan']['probe']=1
        self.assertNotIn('probe',candidates[1]['plan'])

    def test_both_procurement_modes_are_available_without_preference_threshold(self):
        self.offers();v=self.view()
        for prep in (0,100):
            candidates=options(v,{'preparation':prep},self.plan)
            by_kind={c['kind']:c for c in candidates}
            self.assertIn('complete',by_kind);self.assertIn('incremental',by_kind)
            self.assertEqual(by_kind['complete']['plan']['procurement']['mode'],'complete_set')
            self.assertEqual(by_kind['incremental']['plan']['procurement']['mode'],'incremental')
            self.assertEqual(by_kind['complete']['action'][0],'accept_set')

    def test_busy_actor_can_continue_or_really_cancel(self):
        self.w.state['actors']['actor.4']['progress']=9990
        self.w.command('begin','actor.4','cultivate',seconds=86400)
        v=self.w.observe('actor.4')
        candidates=options(v,self.pref,self.plan)
        self.assertTrue(any(c['action']==('cancel',{}) for c in candidates))
        self.assertTrue(any(c['action'] is None for c in candidates))

    def test_features_do_not_change_for_hidden_world_truth(self):
        self.offers();self.view()
        x=World(json.loads(self.w.dump()))
        for lot in x.state['lots'].values():lot['effective']=False;lot['potency']=1
        a,b=self.w.observe('actor.4'),x.observe('actor.4')
        self.assertEqual(a,b)
        ca,cb=options(a,self.pref,self.plan),options(b,self.pref,self.plan)
        np.testing.assert_array_equal(encode(a,self.pref,self.plan,ca),encode(b,self.pref,self.plan,cb))

    def test_unknown_dates_are_distinct_from_known_expired_zero_usable(self):
        v=self.view(held=1);u=copy.deepcopy(v)
        for row in v['inventory']:
            if row['item']==MEDIUM:row['label_made_at']=v['at']-181*86400
        for row in u['inventory']:
            if row['item']==MEDIUM:row['label_made_at']=None
        a=encode(v,self.pref,self.plan,options(v,self.pref,self.plan))
        b=encode(u,self.pref,self.plan,options(u,self.pref,self.plan))
        self.assertEqual(a.shape[1],len(FEATURES))
        self.assertFalse(np.array_equal(a[0],b[0]))

    def test_dynamic_identifier_renaming_does_not_encode_identity(self):
        self.offers();v=self.view();u=copy.deepcopy(v)
        u['actor']=u['self']['id']='renamed-person'
        for lot in u['inventory']:lot['id']='renamed-'+lot['id']
        for offer in u['offers']:
            offer['id']='renamed-'+offer['id'];offer['maker']='person-'+offer['maker']
        np.testing.assert_array_equal(encode(v,self.pref,self.plan,options(v,self.pref,self.plan)),
                                      encode(u,self.pref,self.plan,options(u,self.pref,self.plan)))

    def test_multiple_reasonable_labels_and_normalized_probabilities(self):
        self.offers();v=self.view(held=2)
        c=options(v,self.pref,self.plan);p,acceptable=targets(v,self.pref,self.plan,c)
        self.assertAlmostEqual(float(sum(p)),1.,places=6)
        self.assertGreaterEqual(sum(acceptable),2)
        self.assertTrue(np.isfinite(encode(v,self.pref,self.plan,c)).all())

    def test_wait_does_not_mark_unexecuted_sowing_or_purchase(self):
        self.offers();v=self.view()
        c=next(c for c in options(v,self.pref,self.plan) if c['kind']=='wait_short')
        self.assertIsNone(c['action'])
        self.assertFalse((c['plan'].get('procurement') or {}).get('pending'))

    def test_personally_known_paused_attempt_has_resume_option(self):
        v=self.w.observe('actor.4')
        # A personal-view boundary case: a paused stabilization is known,
        # while actual odds/meridians remain absent.
        v['attempt']={'id':'attempt.known','phase':'paused','work_s':1,'deadline':v['at']+86400,'due':None}
        candidates=options(v,self.pref,self.plan)
        self.assertTrue(any(c['action']==('resume',{}) for c in candidates))
        self.assertFalse(any(c['action']==('cancel',{}) for c in candidates))

    def test_real_provisional_foundation_is_not_terminal_and_can_resume(self):
        w=World.fixture(count=16,seed=4)
        self.assertTrue(w.command('real-start','actor.4','start')['accepted'])
        for _ in range(2):
            v=w.observe('actor.4');w.advance(v['attempt']['due']-v['at'])
        v=w.observe('actor.4');self.assertEqual(v['attempt']['phase'],'stabilizing')
        self.assertEqual(v['self']['stage'],'realm.foundation.early')
        self.assertGreater(len(options(v,self.pref,self.plan)),1)
        self.assertTrue(w.command('real-pause','actor.4','cancel')['accepted'])
        v=w.observe('actor.4');self.assertEqual(v['attempt']['phase'],'paused')
        self.assertTrue(any(c['action']==('resume',{}) for c in options(v,self.pref,self.plan)))


class G1DataTests(unittest.TestCase):
    def test_grouped_legal_corpus_and_multiple_answers(self):
        self.assertIsNotNone(build,'G1 grouped data builder missing')
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as tmp:
            root=Path(tmp)/'corpus';manifest=build(root,train_scenes=2,valid_scenes=1,ticks=2)
            self.assertFalse(set(manifest['groups']['train'])&set(manifest['groups']['validation']))
            self.assertGreater(manifest['coverage']['train']['multiple_acceptable'],0)
            data=load_checked(root,'train')
            self.assertTrue(np.allclose(data['p'].sum(-1),1))
            self.assertTrue((data['p'][~data['mask']]==0).all())
            self.assertTrue(manifest['full_world_K_replay'])

    def test_changed_tensor_is_rejected(self):
        self.assertIsNotNone(build,'G1 grouped data builder missing')
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as tmp:
            root=Path(tmp)/'corpus';build(root,train_scenes=1,valid_scenes=1,ticks=1)
            with (root/'train.npz').open('ab') as f:f.write(b'changed')
            with self.assertRaises(ValueError):load_checked(root,'train')

    def test_legacy_model_manifest_is_not_silently_loaded(self):
        self.assertIsNotNone(Scorer,'G1 manifest loader missing')
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as tmp:
            path=Path(tmp)/'manifest.json';path.write_text(json.dumps({'schema':'old-sp1'}))
            with self.assertRaises(ValueError):Scorer(path)

    def test_curriculum_contains_production_pause_recovery_and_unknowns(self):
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as tmp:
            m=build(Path(tmp)/'corpus',train_scenes=8,valid_scenes=8,ticks=1)
            for split in ('train','validation'):
                c=m['coverage'][split]
                for verb in ('make','draw_water','resume','pause_recovery'):
                    self.assertGreater(c.get('candidate_verbs',{}).get(verb,0),0,verb)
                self.assertGreater(c.get('unknown_inventory_dates',0),0)
                self.assertGreater(c.get('unknown_offer_dates',0),0)

    def test_model_implementation_is_enforced_in_source_binding(self):
        from prototype.npc_policy.g1_dataset import bindings
        bound=bindings();name='prototype/npc_policy/model.py'
        self.assertIn(name,bound)
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as tmp:
            path=Path(tmp)/'model.json'
            from prototype.npc_policy.g1_contract import SCHEMA,FEATURE_SHA
            path.write_text(json.dumps(dict(schema='g1-checkpoint/0.1',feature_schema=SCHEMA,
                feature_sha256=FEATURE_SHA,sources=bound)))
            with patch('prototype.npc_policy.g1_dataset.bindings',return_value={**bound,name:'changed'}):
                with self.assertRaisesRegex(ValueError,'source bindings'):Scorer(path)


class G1ExecutionEvidenceTests(unittest.TestCase):
    def test_exact_consumption_excludes_unused_overpurchase(self):
        self.assertIsNotNone(consumption_delta,'actual consumed-batch evidence missing')
        w=World.fixture(count=16)
        sale=w.command('quote','actor.2','sell',lot='medium.2',quantity=4,price=8)['reference']
        w.command('purchase','actor.4','accept_set',offers=[sale])
        before=medium_balances(w.state,'actor.4')
        self.assertTrue(w.command('attempt','actor.4','start')['accepted'])
        delta=consumption_delta(before,w.state,'actor.4')
        self.assertEqual(delta,[{'lot':'medium.2','quantity':4}])
        self.assertEqual(sum(medium_balances(w.state,'actor.4').values()),4)

    def test_only_selected_candidate_commits_and_actual_scorer_runs(self):
        self.assertIsNotNone(decide,'registered model selection missing')
        w=World.fixture(count=16);v=w.observe('actor.4')
        plan={'goal':'prepare_G1_and_respond_to_actual_feedback','status':'unstarted'}
        class PickWait:
            calls=0
            def score(self,x):
                self.calls+=1
                # This is a test scorer; production must load real weights.
                return x[:,FEATURES.index('kind_wait_short')]*10
        backend=PickWait();original=copy.deepcopy(plan)
        selected,record=decide(v,{'preparation':45},plan,backend)
        self.assertEqual(backend.calls,1);self.assertEqual(plan,original)
        self.assertEqual(selected['kind'],'wait_short');self.assertIsNone(selected['action'])
        self.assertEqual(record['source'],'G1_NEURAL_POLICY')


if __name__=='__main__':unittest.main()
