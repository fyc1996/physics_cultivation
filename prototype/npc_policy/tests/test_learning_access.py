import copy,unittest
import numpy as np
from prototype.npc_policy import unified_policy_v3 as previous
from prototype.shared_world.tests import test_foundation_practice as fixtures
try:
    from prototype.npc_policy import learning_access_policy as access
    from prototype.npc_policy import unified_policy_v4 as policy
except ImportError:access=policy=None

class LearningAccessTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(access,'K-only learning access facts missing')
        self.assertIsNotNone(policy,'versioned relational features missing')
        h=fixtures.FoundationPracticeTests();self.w=h.world();p=self.w.state['actors']['actor.3']
        p.update(stage=fixtures.TARGET,control=0,chapter_learned=False,source_control=80,progress=0,
            mana_capacity=self.w.rules.stages[fixtures.TARGET]['mana_capacity'],life_limit_s=self.w.rules.life['realm.foundation'])
        self.w.state['access_fixture_origin']='declared stable preT0 actor3 for finite book competition';self.w.validate()
        self.license=h.grant(self.w);self.pref=dict(preparation=75,standing_access=True);self.plan=previous.initial_plan()
    def view_and_candidates(self,actor='actor.2'):
        v=self.w.observe(actor);c=policy.options(v,self.pref,self.plan);return v,c
    def study(self,c):return next(q for q in c if q['action'] and q['action'][0]=='use_access')
    def public_busy(self):
        r=self.w.command('quote','actor.1','post_reading',copy=fixtures.BOOK,price=2,expires=self.w.state['now']+1)
        self.assertTrue(r['accepted']);self.quote=r['reference']
        self.assertTrue(self.w.command('borrower','actor.3','accept_reading',offer=self.quote,seconds=3600)['accepted'])
        self.w.advance(2)
    def test_visible_same_copy_running_is_known_even_after_quote_expiry(self):
        self.public_busy();v,c=self.view_and_candidates();f=access.facts(v,self.study(c))
        self.assertEqual(f['occupancy'],'KNOWN_BUSY');self.assertEqual(f['copy_id'],fixtures.BOOK)
        self.assertTrue(f['visible_running_quote']);self.assertIsNone(f['busy_until'])
        other=copy.deepcopy(v);other['continuation']['offers'][0]['copy']='other-copy'
        self.assertEqual(access.facts(other,self.study(c))['occupancy'],'UNKNOWN')
    def test_unknown_occupation_and_hidden_private_use_do_not_change_labels(self):
        self.assertTrue(self.w.command('private','actor.3','use_access',access=self.license,seconds=3600)['accepted'])
        v,c=self.view_and_candidates();q=self.study(c);f=access.facts(v,q)
        self.assertEqual(f['occupancy'],'UNKNOWN');self.assertTrue(f['copy_known'])
        old=previous.targets(v,self.pref,self.plan,c);new=policy.targets(v,self.pref,self.plan,c)
        self.assertTrue(np.array_equal(old[0],new[0]));self.assertTrue(np.array_equal(old[1],new[1]))
        r=self.w.command('try','actor.2',q['action'][0],**q['action'][1]);self.assertFalse(r['accepted'])
        self.assertEqual(access.facts(v,q),f,'later refusal cannot become earlier input knowledge')
    def test_known_busy_soft_labels_keep_actions_and_multiple_alternatives(self):
        self.public_busy();v,c=self.view_and_candidates();before=copy.deepcopy(c);q=self.study(c)
        p,ok=policy.targets(v,self.pref,self.plan,c);i=next(i for i,x in enumerate(c) if x['id']==q['id'])
        self.assertFalse(ok[i]);self.assertGreater(p[i],0);self.assertEqual(c,before)
        self.assertGreaterEqual(sum(ok),2)
        chosen=policy.select(v,self.pref,self.plan,c,q['id']);r=self.w.command('attempt','actor.2',chosen['action'][0],**chosen['action'][1])
        self.assertFalse(r['accepted']);self.assertEqual(r['reason'],'copy_unavailable')
    def test_own_ongoing_and_owned_copy_away_are_specific_evidence(self):
        self.public_busy();v,c=self.view_and_candidates('actor.1')
        q={'action':['self_study',dict(copy=fixtures.BOOK,seconds=3600)]};f=access.facts(v,q)
        self.assertTrue(f['owned_copy_away']);self.assertEqual(f['occupancy'],'KNOWN_BUSY')
        learner=self.w.observe('actor.3');q={'action':['use_access',{'access':self.license,'seconds':3600}]};f=access.facts(learner,q)
        self.assertTrue(f['own_reading_busy']);self.assertEqual(f['busy_until'],learner['continuation']['ongoing']['due'])
        learner['at']=f['busy_until'];learner['continuation']['offers']=[]
        self.assertFalse(access.facts(learner,q)['own_reading_busy'])
    def test_busy_feature_represents_evidence_not_only_public_quotes(self):
        v,c=self.view_and_candidates('actor.1');q=next(q for q in c if q['action'] and q['action'][0]=='self_study')
        v['continuation']['copies'][0]['holder']='actor.3';v['continuation']['offers']=[]
        self.assertEqual(access.facts(v,q)['occupancy'],'KNOWN_BUSY')
        x=policy.encode(v,self.pref,self.plan,[q]);self.assertEqual(x[0,145],1)
    def test_release_is_delivered_historical_information_not_current_free(self):
        self.public_busy();v,c=self.view_and_candidates();q=self.study(c);now=v['at']
        v['responsive']['messages']=[dict(id='old',kind='copy_available',copy=fixtures.BOOK,received_at=now-5),dict(id='future',kind='copy_available',copy=fixtures.BOOK,received_at=now+5),dict(id='other',kind='copy_available',copy='other',received_at=now)]
        f=access.facts(v,q);self.assertEqual(f['release_notice'],'old');self.assertEqual(f['occupancy'],'KNOWN_BUSY')
        self.w.advance(3600);after,cs=self.view_and_candidates();f=access.facts(after,self.study(cs))
        self.assertEqual(f['occupancy'],'UNKNOWN');self.assertIsNotNone(f['latest_release_at'])
        self.assertTrue(self.w.command('after-release','actor.2','use_access',access=self.license,seconds=3600)['accepted'])
    def test_unbound_and_nonlearning_are_distinct_and_inputs_are_unchanged(self):
        v,c=self.view_and_candidates();before=copy.deepcopy((v,c,self.plan,self.pref));q=copy.deepcopy(self.study(c));q['action'][1]['access']='unknown'
        f=access.facts(v,q);self.assertTrue(f['applicable']);self.assertFalse(f['copy_known']);self.assertIsNone(f['copy_id']);self.assertEqual(f['occupancy'],'UNKNOWN')
        self.assertEqual(access.facts(v,{'action':None})['occupancy'],'NOT_APPLICABLE')
        policy.encode(v,self.pref,self.plan,c);policy.targets(v,self.pref,self.plan,c);self.assertEqual((v,c,self.plan,self.pref),before)
    def test_versioned_features_preserve_old_prefix_and_ignore_id_spelling(self):
        self.public_busy();v,c=self.view_and_candidates();x=policy.encode(v,self.pref,self.plan,c)
        self.assertEqual(x.shape,(len(c),148));self.assertTrue(np.isfinite(x).all());self.assertTrue(np.array_equal(x[:,:144],previous.encode(v,self.pref,self.plan,c)))
        changed=copy.deepcopy(v)
        for section,key in [('practice','access'),('continuation','offers'),('continuation','copies')]:
            for row in changed[section][key]:
                if row.get('copy')==fixtures.BOOK:row['copy']='renamed-book'
                if row.get('id')==fixtures.BOOK:row['id']='renamed-book'
        cs=policy.options(changed,self.pref,self.plan);y=policy.encode(changed,self.pref,self.plan,cs)
        self.assertTrue(np.array_equal(x[:,144:],y[:,144:]));self.assertNotEqual(policy.FEATURE_SHA,previous.FEATURE_SHA)

if __name__=='__main__':unittest.main()
