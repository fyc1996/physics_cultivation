import unittest
from copy import deepcopy
import numpy as np


class EventRuntimeTests(unittest.TestCase):
    def test_new_deadline_created_by_an_actual_accept_is_recomputed(self):
        from prototype.shared_world.tools.event_runtime_v54 import EventRuntime
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.npc_policy.policy_v54 import ACTION_NAMES
        class AcceptThenWait:
            source='CONTROLLED_ACCEPT_TEST';identity='accept-new-deadline';calls=0
            def score(self,x):
                self.calls+=1
                if self.calls==1:return x[:,344+ACTION_NAMES.index('accept')]
                return x[:,344+ACTION_NAMES.index('wait')]*2+x[:,344+ACTION_NAMES.index('duration')]
        w=SocialWorld.fixture(count=2,seed=91000);now=w.state['now']
        p=w.command('new.p','actor.0','social_propose',to='actor.1',kind='borrow',terms=dict(amount=8,duration=10),ttl=100)
        self.assertTrue(p['accepted'])
        self.assertTrue(w.command('new.work','actor.0','start_with_lots',inputs=[dict(lot='medium.0',quantity=4)])['accepted'])
        r=EventRuntime(w,AcceptThenWait());r.reviews={'actor.0':now+1000,'actor.1':now}
        rows=list(r.iter_run(4,100))
        self.assertEqual(4,len(rows))
        self.assertEqual(now+10,rows[-1]['at'])
        self.assertIn('SocialOverdue',[e['kind'] for e in rows[-1]['stimuli']])
        self.assertEqual(rows[-1]['work_before']['id'],rows[-1]['work_after']['id'])

    def test_real_course_and_continuation_replay_with_driver(self):
        from prototype.npc_policy import course_v54 as c
        from prototype.npc_policy.policy_v54 import Teacher
        from prototype.shared_world.tools.event_runtime_v54 import upgrade,replay
        r,prep=c.initial(91000,'service_completed',count=4);r.scorer=Teacher();r.planner=r.scorer
        r=upgrade(r);trajectory=c.rollout(r,turns=4,seconds=30*86400,preparation=prep,tail_turns=8)
        self.assertEqual(len(trajectory['groups']),replay(trajectory)['decisions'])

    def world(self,count=2):
        from prototype.shared_world.social_v54 import SocialWorld
        w=SocialWorld.fixture(count=count,seed=91000)
        p=w.command('event.p','actor.0','social_propose',to='actor.1',kind='borrow',terms=dict(amount=8,duration=10),ttl=100)
        self.assertTrue(w.command('event.a','actor.1','social_respond',proposal=p['reference'],version=1,decision='accept')['accepted'])
        return w

    def test_due_event_is_reviewed_at_boundary_while_work_continues(self):
        from prototype.shared_world.tools.event_runtime_v54 import EventRuntime
        from prototype.npc_policy.policy_v54 import ACTION_NAMES
        class Wait:
            source='CONTROLLED_WAIT_TEST';identity='boundary-test'
            def score(self,x):return x[:,344+ACTION_NAMES.index('wait')]
        w=self.world();now=w.state['now']
        self.assertTrue(w.command('event.work','actor.0','start_with_lots',inputs=[dict(lot='medium.0',quantity=4)])['accepted'])
        runtime=EventRuntime(w,Wait());runtime.reviews={a:now+1000 for a in runtime.reviews}
        row=next(runtime.iter_run(1,100))
        self.assertEqual(now+10,row['at'])
        self.assertIn('SocialOverdue',[e['kind'] for e in row['stimuli']])
        self.assertEqual(row['work_before']['id'],row['work_after']['id'])

    def test_private_boundary_does_not_wake_an_uninvolved_actor(self):
        from prototype.shared_world.tools.event_runtime_v54 import EventRuntime
        w=self.world(3);now=w.state['now'];r=EventRuntime(w,None);r.reviews={'actor.2':now+1000}
        self.assertEqual([],list(r.iter_run(1,100)))
        self.assertEqual([],r.pending_stimuli['actor.2'])
        self.assertEqual(now+100,w.state['now'])

    def test_short_prefix_and_restore_are_exact(self):
        from prototype.shared_world.mind_runtime_v54 import MindRuntime
        from prototype.shared_world.tools.event_runtime_v54 import EventRuntime
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.npc_policy.policy_v54 import Teacher
        w=SocialWorld.fixture(count=4,seed=91000);s=Teacher()
        a=MindRuntime(w,s);b=EventRuntime(SocialWorld(deepcopy(w.state)),s)
        def rows(r):return [{k:v for k,v in row.items() if k not in ('profile_ms','model_ms')} for row in r.iter_run(16,100)]
        self.assertEqual(rows(a),rows(b))
        saved=b.checkpoint();c=EventRuntime.restore(saved,s);d=EventRuntime.restore(saved,s)
        self.assertEqual(rows(c),rows(d));self.assertEqual(c.checkpoint(),d.checkpoint())
        saved['execution_driver']['sha256']='wrong'
        with self.assertRaises(ValueError):EventRuntime.restore(saved,s)


if __name__=='__main__':unittest.main()
