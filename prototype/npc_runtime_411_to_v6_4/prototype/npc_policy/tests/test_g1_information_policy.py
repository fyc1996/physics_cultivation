import copy
import unittest
import tempfile
from pathlib import Path
import numpy as np
from prototype.shared_world.g1_information import World
try:
    from prototype.npc_policy.g1_information_policy import options,encode,targets,FEATURES
except ImportError:options=encode=targets=None;FEATURES=[]
try:
    from prototype.npc_policy.g1_information_dataset import build,load_checked
    from prototype.npc_policy.g1_information_backend import Scorer
except ImportError:build=load_checked=Scorer=None


class InformationPolicyTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(options,'informed choices missing')
        self.w=World.fixture(count=16,unknown_labels=['actor.4'])
        self.pref={'preparation':85};self.plan={'goal':'prepare_G1_and_respond_to_actual_feedback','status':'unstarted'}

    def test_unknown_owner_has_read_and_explicit_risk_choices(self):
        view=self.w.observe('actor.4');c=options(view,self.pref,self.plan)
        verbs=[x['action'][0] for x in c if x['action']]
        self.assertIn('read_label',verbs);self.assertIn('start_with_lots',verbs)
        self.assertNotIn('start',verbs);self.assertLessEqual(len(c),5)

    def test_missing_mark_does_not_create_endless_read_loop(self):
        self.w.state['lots']['medium.4']['label_made_at']=None
        self.w.command('read','actor.4','read_label',lot='medium.4');self.w.advance(60)
        c=options(self.w.observe('actor.4'),self.pref,self.plan)
        self.assertFalse(any(x['action'] and x['action'][0]=='read_label' for x in c))
        self.assertTrue(any(x['action'] and x['action'][0]=='start_with_lots' for x in c))

    def test_known_selection_does_not_use_hidden_quality(self):
        self.w.command('read','actor.4','read_label',lot='medium.4');self.w.advance(60)
        v=self.w.observe('actor.4');p=copy.deepcopy(self.plan)
        a=options(v,self.pref,p);xa=encode(v,self.pref,p,a)
        self.w.state['lots']['medium.4']['effective']=False
        vb=self.w.observe('actor.4');b=options(vb,self.pref,p)
        np.testing.assert_array_equal(xa,encode(vb,self.pref,p,b))
        self.assertEqual(self.plan,p)

    def test_real_read_inflight_offers_continue_and_cancel(self):
        self.w.command('read','actor.4','read_label',lot='medium.4')
        c=options(self.w.observe('actor.4'),self.pref,self.plan)
        self.assertTrue(any(x['kind']=='continue' for x in c))
        self.assertTrue(any(x['action']==('cancel',{}) for x in c))

    def test_failed_combination_changes_input_without_identifying_culprit(self):
        self.w.state['lots']['medium.4']['effective']=False
        self.w.command('bad','actor.4','start_with_lots',inputs=[dict(lot='medium.4',quantity=4)])
        self.w.advance(self.w.rules.gate['settling_days']*86400)
        v=self.w.observe('actor.4')
        self.assertEqual(v['information']['failures'][0]['inputs'],[dict(lot='medium.4',quantity=4)])
        self.assertNotIn('effective',str(v['information']['failures']))
        c=options(v,self.pref,self.plan);x=encode(v,self.pref,self.plan,c)
        self.assertGreater(x[0,FEATURES.index('failed_combinations')],0)

    def test_multiple_answers_normalized_and_separate_plan_clones(self):
        v=self.w.observe('actor.4');p=copy.deepcopy(self.plan);c=options(v,self.pref,p)
        prob,ok=targets(v,self.pref,p,c)
        self.assertAlmostEqual(float(prob.sum()),1,places=6);self.assertGreater(ok.sum(),1)
        c[0]['plan']['different']=True
        self.assertNotIn('different',c[1]['plan']);self.assertEqual(p,self.plan)


class InformationDataTests(unittest.TestCase):
    def test_data_contains_actual_unknown_missing_false_mark_and_failure(self):
        self.assertIsNotNone(build,'information course missing')
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as tmp:
            root=Path(tmp)/'course';m=build(root,train_scenes=8,valid_scenes=8,ticks=4)
            for split in ('train','validation'):
                c=m['coverage'][split]
                self.assertGreater(c['candidate_verbs'].get('read_label',0),0)
                self.assertGreater(c['candidate_verbs'].get('start_with_lots',0),0)
                self.assertGreater(c['unknown_dates'],0)
            self.assertFalse(set(m['groups']['train'])&set(m['groups']['validation']))
            self.assertTrue(m['world_K_and_policy_replay'])
            data=load_checked(root,'train');self.assertTrue(np.allclose(data['p'].sum(-1),1))

    def test_legacy_feature_checkpoint_rejected(self):
        self.assertIsNotNone(Scorer,'strict information model loader missing')
        import json
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as tmp:
            path=Path(tmp)/'old.json';path.write_text(json.dumps(dict(schema='g1-checkpoint/0.1')))
            with self.assertRaises(ValueError):Scorer(path)


if __name__=='__main__':unittest.main()
