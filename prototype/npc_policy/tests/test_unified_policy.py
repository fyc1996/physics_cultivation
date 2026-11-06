import copy,json,unittest
import numpy as np
from prototype.shared_world.tests import test_foundation_practice as fixtures
from prototype.shared_world.foundation_practice import World
try:
    from prototype.npc_policy import unified_policy as policy
except ImportError:policy=None


class UnifiedPolicyTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(policy,'unified policy missing')
        self.h=fixtures.FoundationPracticeTests();self.pref=dict(preparation=75,standing_access=True)
        self.plan=dict(g1={},continuation={})

    def test_g1_and_learning_have_one_protocol_and_no_plan_side_effects(self):
        w=self.h.world();p=copy.deepcopy(self.plan)
        for actor in ('actor.1','actor.3'):
            v=w.observe(actor);c=policy.options(v,self.pref,self.plan);x=policy.encode(v,self.pref,self.plan,c)
            self.assertEqual(x.shape,(len(c),len(policy.FEATURES)));self.assertTrue(np.isfinite(x).all())
            self.assertEqual(len({q['id'] for q in c}),len(c))
        self.assertEqual(p,self.plan)

    def test_practice_and_control_are_both_available_regardless_of_preference(self):
        w=self.h.ready();v=w.observe('actor.2')
        for preparation in (0,100):
            c=policy.options(v,dict(preparation=preparation),self.plan);verbs={q['action'][0] for q in c if q['action']}
            self.assertIn('practice_foundation',verbs);self.assertIn('train_control',verbs)

    def test_delegation_preference_does_not_physically_remove_grant(self):
        w=self.h.world(False);c=policy.options(w.observe('actor.1'),dict(preparation=0,standing_access=False),self.plan)
        self.assertTrue(any(q['action'] and q['action'][0]=='grant_access' for q in c))

    def test_low_budget_preference_does_not_hide_affordable_public_offer(self):
        w=self.h.world();a=w.command('grant','actor.1','grant_access',copy='copy.foundation.1',price=3,expires=w.state['now']+86400)
        self.assertTrue(a['accepted']);c=policy.options(w.observe('actor.2'),dict(preparation=0),self.plan)
        self.assertTrue(any(q['action'] and q['action'][0]=='use_access' for q in c))

    def test_stable_reference_resolves_after_reordering_and_rejects_tampering(self):
        w=self.h.world();v=w.observe('actor.1');c=policy.options(v,self.pref,self.plan);picked=c[0]
        self.assertEqual(policy.select(v,self.pref,self.plan,list(reversed(c)),picked['id']),picked)
        changed=copy.deepcopy(c);changed[0]['review']+=1
        with self.assertRaises(ValueError):policy.select(v,self.pref,self.plan,changed,picked['id'])
        stale=copy.deepcopy(v);stale['version']+=1
        with self.assertRaises(ValueError):policy.select(stale,self.pref,self.plan,c,picked['id'])

    def test_only_selected_plan_changes_and_actual_failure_is_preserved(self):
        w=self.h.world();a=self.h.grant(w);v=w.observe('actor.2');c=policy.options(v,self.pref,self.plan)
        picked=next(q for q in c if q['action'] and q['action'][0]=='use_access')
        selected=policy.select(v,self.pref,self.plan,c,picked['id']);w.command('withdraw','actor.1','revoke_access',access=a)
        receipt=w.command('actual-failure','actor.2',selected['action'][0],**selected['action'][1]);self.assertFalse(receipt['accepted'])
        p=policy.feedback(selected,receipt);self.assertEqual(p['continuation']['last_receipt'],receipt);self.assertEqual(self.plan,dict(g1={},continuation={}))

    def test_unknown_is_not_known_false_in_preference_encoding(self):
        w=self.h.world();v=w.observe('actor.1');a=policy.options(v,dict(preparation=75),self.plan);b=policy.options(v,dict(preparation=75,standing_access=False),self.plan)
        xa=policy.encode(v,dict(preparation=75),self.plan,a);xb=policy.encode(v,dict(preparation=75,standing_access=False),self.plan,b)
        self.assertTrue((xa[:,policy.FEATURES.index('delegation_known')]==0).all());self.assertTrue((xb[:,policy.FEATURES.index('delegation_known')]==1).all())

    def test_hidden_body_does_not_change_candidates_or_features(self):
        w=self.h.ready();other=World(json.loads(w.dump()),w.native);other.state['actors']['actor.2']['meridians']=39
        va=w.observe('actor.2');vb=other.observe('actor.2');self.assertEqual(va,vb)
        a=policy.options(va,self.pref,self.plan);b=policy.options(vb,self.pref,self.plan)
        self.assertEqual(a,b);np.testing.assert_array_equal(policy.encode(va,self.pref,self.plan,a),policy.encode(vb,self.pref,self.plan,b))

    def test_missing_source_does_not_invent_practice_or_teacher(self):
        w=self.h.world(False);self.h.theory(w);v=w.observe('actor.2');c=policy.options(v,self.pref,self.plan)
        self.assertFalse(any(q['action'] and q['action'][0] in ('practice_foundation','teach') for q in c))

    def test_inflight_has_continue_and_real_cancel(self):
        w=self.h.ready();self.h.practice(w,'actual-practice');c=policy.options(w.observe('actor.2'),self.pref,self.plan)
        self.assertTrue(any(q['action'] is None and q['kind']=='continue' for q in c));self.assertTrue(any(q['action']==('cancel',{}) for q in c))

    def test_all_encoded_features_ignore_raw_entity_identifiers(self):
        self.assertFalse(any(x in ('actor_id','world_seed','meridians','true_quality','future_outcome') for x in policy.FEATURES))

    def test_multiple_acceptable_answers_and_branch_independence(self):
        w=self.h.ready();v=w.observe('actor.2');c=policy.options(v,self.pref,self.plan);p,ok=policy.targets(v,self.pref,self.plan,c)
        self.assertAlmostEqual(float(p.sum()),1,places=6);self.assertGreater(ok.sum(),1)
        c[0]['plan']['edited']=True;self.assertNotIn('edited',c[1]['plan']);self.assertNotIn('edited',self.plan)

    def test_explicit_unknown_delegation_and_actual_failed_practice_are_encoded(self):
        w=self.h.ready();self.h.practice(w,'bad',pulse=3);w.advance(8*3600)
        v=w.observe('actor.2');pref=dict(preparation=75,standing_access=None);c=policy.options(v,pref,self.plan);x=policy.encode(v,pref,self.plan,c)
        self.assertTrue((x[:,policy.FEATURES.index('delegation_known')]==0).all())
        self.assertTrue((x[:,policy.FEATURES.index('practice_outcome_known')]==1).all())
        self.assertTrue((x[:,policy.FEATURES.index('practice_failed')]==1).all())

    def test_full_hours_without_tests_do_not_reward_repeating_completed_test(self):
        w=self.h.ready();v=w.observe('actor.2');v['practice']['progress_seconds']=v['practice']['required_practice_seconds'];v['practice']['evidence']={'gentle':'hypothetical-own-test'}
        c=policy.options(v,self.pref,self.plan);_,good=policy.targets(v,self.pref,self.plan,c)
        repeated=[i for i,q in enumerate(c) if q['action'] and q['action'][0]=='practice_foundation' and q['action'][1]['exercise']=='gentle']
        self.assertTrue(repeated);self.assertFalse(any(good[i] for i in repeated))

    def test_chosen_goal_is_persisted_and_can_change_reasonable_order(self):
        w=self.h.ready();v=w.observe('actor.2');pref=dict(preparation=50)
        for goal,verb in [('control','train_control'),('practice','practice_foundation')]:
            plans=dict(self.plan,active_goal=goal);c=policy.options(v,pref,plans);p,_=policy.targets(v,pref,plans,c);chosen=c[int(np.argmax(p))]
            self.assertEqual(chosen['action'][0],verb);self.assertEqual(chosen['plan']['active_goal'],goal)

    def test_producers_can_voluntarily_break_through_without_role_lock(self):
        w=World.fixture(count=4,seed=59304,rooms=4,owner='actor.3',practice_source=True)
        for actor in ('actor.0','actor.1'):
            c=policy.options(w.observe(actor),self.pref,self.plan)
            if actor=='actor.0':self.assertTrue(any(q['action'] and q['action'][0]=='tend' for q in c))
            selected=next((q for q in c if q['action'] and q['action'][0]=='start_with_lots'),None)
            self.assertIsNotNone(selected,'ready producers must retain a voluntary breakthrough option')
            self.assertTrue(w.command('voluntary-'+actor,actor,selected['action'][0],**selected['action'][1])['accepted'])

    def test_known_plant_assets_retain_production_after_realm_change(self):
        w=self.h.world();p=w.state['actors']['actor.0'];p.update(stage=fixtures.TARGET,control=0,chapter_learned=False,source_control=80,
            progress=0,mana_capacity=w.rules.stages[fixtures.TARGET]['mana_capacity'],life_limit_s=w.rules.life['realm.foundation']);w.validate()
        c=policy.options(w.observe('actor.0'),self.pref,self.plan)
        self.assertTrue(any(q['action'] and q['action'][0]=='tend' for q in c))

    def test_role_label_does_not_remove_actions_for_known_assets(self):
        w=self.h.world();v=w.observe('actor.0');v['supply']['role']='consumer'
        c=policy.options(v,self.pref,self.plan);self.assertTrue(any(q['action'] and q['action'][0]=='tend' for q in c))

if __name__=='__main__':unittest.main()
