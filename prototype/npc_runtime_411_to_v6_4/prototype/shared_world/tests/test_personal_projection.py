import copy,json,unittest
from unittest.mock import patch
from prototype.shared_world.message_throughput import World as Previous
from prototype.shared_world.tests import test_foundation_practice as fixtures
try:
    from prototype.shared_world.personal_projection import World
except ImportError:
    World=Previous

class PersonalProjectionTests(unittest.TestCase):
    def pair(self):
        a=Previous.fixture(count=4,seed=7,rooms=4,owner='actor.1',practice_source=True,notice_delay=300)
        return a,World(json.loads(a.dump()),a.native)
    def test_personal_snapshot_is_committed_once(self):
        _,b=self.pair();original=copy.deepcopy;calls=[]
        def counted(obj,*args,**kwargs):
            if isinstance(obj,dict) and {'actor','self','events','version'}<=obj.keys():calls.append(obj['schema'])
            return original(obj,*args,**kwargs)
        with patch('copy.deepcopy',counted):b.observe('actor.2')
        self.assertEqual(len(calls),1,calls)
    def test_full_views_K_versions_and_restore_equal(self):
        a,b=self.pair()
        for _ in range(3):
            for actor in a.state['actors']:self.assertEqual(a.observe(actor),b.observe(actor))
            self.assertEqual(a.dump(),b.dump())
        b.restore(a.dump());self.assertEqual(a.observe('actor.2'),b.observe('actor.2'))
    def test_return_K_and_truth_are_separate(self):
        _,b=self.pair();v=b.observe('actor.2');stored=copy.deepcopy(b.state['actors']['actor.2']['K'])
        v['self']['money']=-1;v['inventory'][0]['quantity']=-1;v['practice']['sources'].append({'id':'fake'});v['responsive']['messages'].append({})
        self.assertEqual(b.state['actors']['actor.2']['K'],stored)
        b.state['actors']['actor.2']['K']['self']['money']=-2
        self.assertEqual(b.state['actors']['actor.2']['money'],stored['self']['money'])
    def test_unknown_private_sources_and_undelivered_messages(self):
        a,b=self.pair()
        for w in (a,b):w.command('publish','actor.1','publish_practice',source='practice.foundation.1')
        before=a.observe('actor.2');self.assertEqual(before,b.observe('actor.2'));self.assertEqual(before['responsive']['messages'],[])
        self.assertNotIn('meridians',before['self']);self.assertEqual(before['evidence']['efficacy'],'unknown')
        for w in (a,b):w.advance(300)
        self.assertEqual(a.observe('actor.2'),b.observe('actor.2'));self.assertTrue(b.state['actors']['actor.2']['K']['responsive']['messages'])
        c,d=self.pair();self.assertEqual(c.observe('actor.2')['practice']['sources'],[])
        d.state['actors']['actor.3']['money']+=5;d.state['actors']['actor.2']['meridians']=40
        self.assertEqual(c.state['actors']['actor.2']['K'],d.observe('actor.2'))
    def test_theory_practice_private_quotes_and_rejection_equal(self):
        h=fixtures.FoundationPracticeTests();a=h.world();b=World(json.loads(a.dump()),a.native)
        for w in (a,b):h.theory(w);h.publish(w);h.practice(w,'practice');w.advance(86400)
        for actor in a.state['actors']:self.assertEqual(a.observe(actor),b.observe(actor))
        for w in (a,b):w.command('bad','actor.2','revoke_access',access='missing')
        self.assertEqual(a.dump(),b.dump())
    def test_failed_projection_preserves_previous_knowledge(self):
        _,b=self.pair();b.observe('actor.2');before=copy.deepcopy(b.state['actors']['actor.2']['K'])
        with patch.object(b,'_learning_left',side_effect=RuntimeError('projection interrupted')):
            with self.assertRaises(RuntimeError):b.observe('actor.2')
        self.assertEqual(b.state['actors']['actor.2']['K'],before)

if __name__=='__main__':unittest.main()
