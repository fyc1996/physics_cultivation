import copy,json,unittest
from prototype.shared_world.practice_throughput import World as Baseline
from prototype.shared_world.tests import test_foundation_practice as fixtures
from prototype.shared_world.message_throughput import World as Fast

class MessageThroughputTests(unittest.TestCase):
    def pair(self):
        a=Baseline.fixture(count=4,seed=7,rooms=4,owner='actor.1',practice_source=True,notice_delay=300)
        return a,Fast(json.loads(a.dump()),a.native)
    def test_copy_containers_and_pending_rows_but_share_delivered_rows(self):
        a,b=self.pair();b.command('pub','actor.1','publish_practice',source='practice.foundation.1')
        snap=b._transaction_backup();box=b.state['responsive']['inboxes']['actor.2']
        self.assertIsNot(snap['responsive']['inboxes']['actor.2'],box)
        self.assertIsNot(snap['responsive']['inboxes']['actor.2'][0],box[0])
        b.advance(300);snap=b._transaction_backup();self.assertIs(snap['responsive']['inboxes']['actor.2'][0],box[0])
        snap['responsive']['inboxes']['actor.2'].append({});self.assertEqual(len(box),1)
    def test_commands_deliveries_rejection_observation_and_restore_equal(self):
        a,b=self.pair()
        for cid,actor,verb,terms in [('pub','actor.1','publish_practice',dict(source='practice.foundation.1')),('bad','actor.2','revoke_access',dict(access='missing'))]:
            self.assertEqual(a.command(cid,actor,verb,**terms),b.command(cid,actor,verb,**terms));self.assertEqual(a.dump(),b.dump())
        a.advance(301);b.advance(301)
        for actor in a.state['actors']:self.assertEqual(a.observe(actor),b.observe(actor))
        self.assertEqual(a.dump(),b.dump());b.restore(a.dump());self.assertEqual(a.dump(),b.dump())
    def test_full_practice_and_private_self_study_still_validate(self):
        h=fixtures.FoundationPracticeTests();a=h.world();b=Fast(json.loads(a.dump()),a.native)
        for w in (a,b):h.theory(w);h.publish(w);h.practice(w,'practice');w.advance(86400)
        self.assertEqual(a.dump(),b.dump())
    def test_historical_mail_tampering_is_not_hidden(self):
        a,b=self.pair();a.command('pub','actor.1','publish_practice',source='practice.foundation.1');a.advance(300)
        for mode in ('time','missing','duplicate','extra','recipient','tuple'):
            s=json.loads(a.dump());box=s['responsive']['inboxes']['actor.2']
            if mode=='time':box[0]['received_at']+=1
            elif mode=='missing':box.clear()
            elif mode=='duplicate':box.append(copy.deepcopy(box[0]))
            elif mode=='extra':box[0]['hidden']='wrong'
            elif mode=='recipient':s['responsive']['inboxes']['unknown']=[]
            else:s['responsive']['inboxes']['actor.2']=tuple(box)
            for cls in (Baseline,Fast):
                with self.subTest(mode=mode,cls=cls),self.assertRaises(ValueError):cls(copy.deepcopy(s),a.native)

if __name__=='__main__':unittest.main()
