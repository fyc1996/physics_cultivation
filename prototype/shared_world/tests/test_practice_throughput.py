import copy,json,unittest
from prototype.shared_world.foundation_practice import World as Reference
from prototype.shared_world.tests import test_foundation_practice as fixtures
try:
    from prototype.shared_world.practice_throughput import World as Fast
except ImportError:Fast=None

class PracticeThroughputTests(unittest.TestCase):
    def pair(self):
        self.assertIsNotNone(Fast,'equivalent World missing')
        h=fixtures.FoundationPracticeTests();a=h.world();return h,a,Fast(json.loads(a.dump()),a.native)

    def test_actual_learning_commands_rejections_observations_and_restore_remain_exact(self):
        h,a,b=self.pair()
        for w in (a,b):h.theory(w);h.publish(w)
        self.assertEqual(a.dump(),b.dump())
        command=('practice_foundation',dict(source='practice.foundation.1',exercise='gentle',seconds=8*3600,pulse=1,route=['gather','cycle','release'],vent=True))
        for cid,verb,terms in [('practice',*command),('bad','grant_access',dict(copy='missing',price=2,expires=a.state['now']+86400))]:
            self.assertEqual(a.command(cid,'actor.2',verb,**terms),b.command(cid,'actor.2',verb,**terms))
            self.assertEqual(a.dump(),b.dump())
        a.advance(4*3600);b.advance(4*3600)
        self.assertEqual(a.command('cancel','actor.2','cancel'),b.command('cancel','actor.2','cancel'))
        for actor in a.state['actors']:self.assertEqual(a.observe(actor),b.observe(actor))
        self.assertEqual(a.dump(),b.dump());b.restore(a.dump());self.assertEqual(a.dump(),b.dump())

    def test_validation_detects_modified_past_event_and_false_learning_totals(self):
        h,a,b=self.pair()
        for w in (a,b):h.theory(w);h.publish(w);h.practice(w,'practice');w.advance(86400)
        for mode in ('event','hours'):
            for cls in (Reference,Fast):
                w=cls(json.loads(a.dump()),a.native)
                if mode=='event':next(e for e in w.state['events'] if e['kind']=='PracticeStarted')['mana']+=1
                else:w.state['practice']['progress']['actor.2']+=3600
                with self.assertRaises(ValueError):w.validate()

    def test_pending_messages_and_active_work_remain_independent_in_rollback_backup(self):
        self.assertIsNotNone(Fast,'equivalent World missing')
        w=Fast.fixture(count=4,seed=7,rooms=4,owner='actor.1',practice_source=True,notice_delay=300)
        self.assertTrue(w.command('publish','actor.1','publish_practice',source='practice.foundation.1')['accepted'])
        backup=w._transaction_backup();m=backup['responsive']['inboxes']['actor.2'][0]
        m['received_at']=123;self.assertIsNone(w.state['responsive']['inboxes']['actor.2'][0]['received_at'])
        h,a,b=self.pair();h.theory(b);h.publish(b);h.practice(b,'practice')
        backup=b._transaction_backup();backup['practice']['jobs']['actor.2']['initial_mana']+=1
        self.assertNotEqual(backup['practice']['jobs'],b.state['practice']['jobs'])

    def test_finished_history_and_delivered_notices_are_shared_without_state_changes(self):
        h,a,b=self.pair();h.theory(b);h.publish(b);h.practice(b,'practice');b.advance(86400)
        before=b.dump();backup=b._transaction_backup()
        key=next(iter(b.state['practice']['history']));self.assertIs(backup['practice']['history'][key],b.state['practice']['history'][key])
        key=next(iter(b.state['continuation']['history']));self.assertIs(backup['continuation']['history'][key],b.state['continuation']['history'][key])
        self.assertEqual(before,b.dump())

    def test_current_realm_control_history_keeps_full_source_validation(self):
        h,a,b=self.pair()
        for w in (a,b):h.theory(w);h.publish(w)
        self.assertEqual(a.command('control','actor.2','train_control',seconds=8*3600),b.command('control','actor.2','train_control',seconds=8*3600))
        a.advance(86400);b.advance(86400)
        self.assertEqual(a.dump(),b.dump());self.assertEqual(b.state['actors']['actor.2']['control'],1)

    def test_unrelated_optional_event_payload_is_not_reinterpreted_by_indexes(self):
        h,a,b=self.pair();a._event('AuditMarker',None,work=['display-only'])
        a.validate();b=Fast(json.loads(a.dump()),a.native)
        self.assertEqual(a.dump(),b.dump())

    def test_missing_work_on_relevant_history_is_rejected_like_reference(self):
        h,a,b=self.pair();h.theory(a);h.publish(a);h.practice(a,'practice');a.advance(86400)
        a._event('PracticeStarted','actor.2')
        for cls in (Reference,Fast):
            with self.subTest(cls=cls),self.assertRaises(KeyError):cls(json.loads(a.dump()),a.native)

if __name__=='__main__':unittest.main()
