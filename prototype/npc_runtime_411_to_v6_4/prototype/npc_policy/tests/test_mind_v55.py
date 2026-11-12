"""Personal goal/experience regressions, independent of teacher success rates."""
from copy import deepcopy
import unittest
import numpy as np


class Mind55Tests(unittest.TestCase):
    def initial(self):
        from prototype.npc_policy.course_v54 import initial
        from prototype.npc_policy.mind_v55 import Mind
        runtime,_=initial(91000,'natural',count=4)
        context=runtime.context('actor.0');mind=Mind.create('actor.0',55)
        mind.observe(context)
        return context,mind

    def test_goals_exist_before_actions_and_load_exactly(self):
        from prototype.npc_policy.mind_v55 import Mind
        context,mind=self.initial()
        self.assertTrue(mind.state['personal_goals'])
        self.assertEqual(0,mind.state['decisions'])
        for goal in mind.state['personal_goals']:
            for key in ('desired_state','basis','budget','dependencies','blocked_reason','retry_trigger','completion_evidence'):
                self.assertIn(key,goal)
        self.assertEqual(mind.dump(),Mind.load(mind.dump()).dump())

    def test_every_personality_dimension_reaches_goal_controller(self):
        from prototype.npc_policy.goals_v55 import features
        from prototype.npc_policy.mind_v5 import TRAITS,VALUES
        context,mind=self.initial();g=mind.state['personal_goals'][0]
        before=features(g,context['observation'],mind.state)
        for group,names in (('traits',TRAITS),('values',VALUES)):
            for name in names:
                altered=deepcopy(mind.state);altered[group][name]=(altered[group][name]+50)%101
                self.assertFalse(np.array_equal(before,features(g,context['observation'],altered)),(group,name))

    def test_goal_choice_is_independent_of_best_action_score(self):
        from prototype.npc_policy.policy_v55 import choose
        context,mind=self.initial()
        class PickGoal:
            source='TEST'
            def score_goals(self,g):
                result=np.zeros(len(g));result[-1]=100;return result
            def score(self,x):return np.arange(len(x),dtype=np.float32)
        selected,trace=choose(context,mind,PickGoal(),new_interactions=False)
        self.assertEqual(trace[0]['selected_goal'],selected['goal_id'])
        self.assertEqual('personal_goal',trace[0]['stage'])

    def test_resource_routes_keep_other_peoples_consent_as_dependency(self):
        context,mind=self.initial()
        g=next(g for g in mind.state['personal_goals'] if g['objective']=='resources.materials')
        routes={p['route']:p for p in g['plans']}
        self.assertIn('skill:proc.medium1',routes['produce']['dependencies'])
        self.assertIn('provider_consent',routes['commission']['dependencies'])
        self.assertEqual([],mind.state['social_agenda'])

    def test_skill_inquiry_is_a_learning_route_before_teacher_is_known(self):
        from prototype.npc_policy.goals_v55 import for_row
        context,mind=self.initial();context['observation']['society']=dict(skills=[],location='valley')
        mind.observe(context)
        row=dict(objective='information.skills',domain='information',action=dict(verb='inquire',terms=dict(to='actor.1',topic='skills')))
        self.assertEqual('learning.skill',for_row(row,mind.state['personal_goals'])['objective'])

    def test_chosen_goal_does_not_forbid_other_interaction_primitives(self):
        from prototype.npc_policy.policy_v55 import options
        context,mind=self.initial();g=next(g for g in mind.state['personal_goals'] if g['objective']=='resources.materials')
        rows,_=options(context,mind,selected_goal=g)
        self.assertTrue(any(r['action']['verb']=='inquire' and r['action']['terms']['topic']=='skills' for r in rows))
        self.assertTrue(any(r['action']['verb']=='social_propose' and r['action']['terms']['kind']=='borrow' for r in rows))
        self.assertTrue(all(r['goal_id']==g['id'] for r in rows))

    def test_real_same_time_teaching_opportunity_changes_goal_input(self):
        from prototype.shared_world.social_v55 import SocialWorld
        from prototype.shared_world.mind_runtime_v55 import MindRuntime
        from prototype.npc_policy.policy_v55 import Teacher,goal_features
        w=SocialWorld.fixture(count=4,seed=55);r=MindRuntime(w,Teacher());m=r.minds['actor.0']
        c=r.context('actor.0');m.observe(c);before=goal_features(c,m)
        result=w.command('goal.opportunity','actor.1','society_propose',to='actor.0',kind='teaching',
            terms=dict(teacher='actor.1',recipe='proc.binder',seconds=1800,fee=0),ttl=3600)
        self.assertTrue(result['accepted'],result)
        after=r.context('actor.0');m.observe(after)
        self.assertEqual(c['observation']['at'],after['observation']['at'])
        self.assertFalse(np.array_equal(before,goal_features(after,m)))

    def test_cooperation_counter_share_is_relative_to_actual_roles(self):
        from prototype.shared_world.tests.test_social_v55 import Social55Tests
        from prototype.shared_world.mind_runtime_v55 import MindRuntime
        from prototype.npc_policy.policy_v55 import Teacher,options,encode,object_features
        h=Social55Tests();h.setUp();p=h.propose('cooperation',h.coop())
        runtime=MindRuntime(h.w,Teacher())
        c=runtime.context('actor.1');m=runtime.minds['actor.1'];m.observe(c);rows,_=options(c,m)
        counters=[r for r in rows if r['action']['verb']=='society_respond' and r['action']['terms'].get('decision')=='counter']
        by_units={r['action']['terms']['terms']['initiator_units']:r for r in counters}
        self.assertIn(1,by_units);self.assertIn(3,by_units)
        self.assertFalse(np.array_equal(*encode(c,m,[by_units[1],by_units[3]])))
        self.assertAlmostEqual(.75,object_features(c,m,by_units[1])[6])
        self.assertAlmostEqual(.25,object_features(c,m,by_units[3])[6])
        h.ok('actor.1','society_respond',proposal=p,version=1,decision='counter',
             terms=by_units[1]['action']['terms']['terms'])
        c=runtime.context('actor.0');m=runtime.minds['actor.0'];m.observe(c);rows,_=options(c,m)
        counters=[r for r in rows if r['action']['verb']=='society_respond' and r['action']['terms'].get('decision')=='counter']
        by_units={r['action']['terms']['terms']['initiator_units']:r for r in counters}
        self.assertAlmostEqual(.5,object_features(c,m,by_units[2])[6])
        self.assertAlmostEqual(.75,object_features(c,m,by_units[3])[6])

    def test_actual_private_loan_between_other_people_cannot_change_personal_choice(self):
        from prototype.shared_world.social_v55 import SocialWorld
        from prototype.shared_world.mind_runtime_v55 import MindRuntime
        from prototype.npc_policy.policy_v55 import Teacher,options,encode
        world=SocialWorld.fixture(count=4,seed=55)
        runtime=MindRuntime(world,Teacher());context=runtime.context('actor.0');mind=runtime.minds['actor.0']
        mind.observe(context);rows,_=options(context,mind,new_interactions=False)
        before=encode(context,mind,rows)
        p=world.command('private.loan','actor.1','social_propose',to='actor.2',kind='borrow',terms=dict(amount=1,duration=86400),ttl=3600)
        self.assertTrue(p['accepted'],p)
        accepted=world.command('private.accept','actor.2','social_respond',proposal=p['reference'],version=1,decision='accept')
        self.assertTrue(accepted['accepted'],accepted)
        after=runtime.context('actor.0');mind.observe(after)
        np.testing.assert_array_equal(before,encode(after,mind,rows))

    def test_failure_episode_is_retrieved_by_object_and_goal(self):
        from prototype.npc_policy.policy_v55 import options,encode
        context,mind=self.initial();rows,_=options(context,mind,new_interactions=False)
        selected=next(r for r in rows if r['action']['verb']!='wait')
        before=encode(context,mind,[selected])
        mind.record(context,selected,dict(accepted=False,reason='test_unavailable',reference=None))
        episodes=mind.recall(selected['goal_id'],selected.get('target'))
        self.assertTrue(episodes);self.assertEqual('test_unavailable',episodes[-1]['reason'])
        self.assertFalse(np.array_equal(before,encode(context,mind,[selected])))

    def test_receipt_does_not_complete_upper_goal(self):
        context,mind=self.initial()
        goal=next(g for g in mind.state['personal_goals'] if g['status']!='completed')
        selected=dict(key='test',goal='resources',goal_id=goal['id'],objective=goal['objective'],route='test',
            domain='property',target='actor.1',action=dict(verb='inquire',terms=dict(to='actor.1',topic='money')))
        mind.record(context,selected,dict(accepted=True,reference='test.receipt'))
        self.assertNotEqual('completed',goal['status'])

    def test_skill_completion_requires_actual_personal_skill_change(self):
        from prototype.npc_policy.goals_v55 import refresh
        context,mind=self.initial();v=context['observation']
        v['society']=dict(skills=['proc.binder'],memberships=[],places=['home'],agreements=[])
        refresh(mind.state,v)
        goal=next(g for g in mind.state['personal_goals'] if g['objective']=='learning.skill')
        self.assertEqual(0.,goal['progress'])
        v['society']['skills'].append('proc.medium1');refresh(mind.state,v)
        self.assertEqual('completed',goal['status']);self.assertTrue(goal['completion_evidence'])

    def test_actual_teaching_updates_relevant_relationship_once(self):
        from prototype.shared_world.social_v55 import SocialWorld
        from prototype.shared_world.mind_runtime_v55 import MindRuntime
        from prototype.npc_policy.policy_v55 import Teacher
        w=SocialWorld.fixture(count=4,seed=55);r=MindRuntime(w,Teacher());m=r.minds['actor.0'];m.observe(r.context('actor.0'))
        p=w.command('teach.offer','actor.1','society_propose',to='actor.0',kind='teaching',
            terms=dict(teacher='actor.1',recipe='proc.binder',seconds=1800,fee=0),ttl=3600)
        self.assertTrue(p['accepted'],p)
        a=w.command('teach.agree','actor.0','society_respond',proposal=p['reference'],version=1,decision='accept')
        self.assertTrue(a['accepted'],a)
        agreement=w.state['social_v55']['proposals'][p['reference']]['agreement']
        for actor in ('actor.0','actor.1'):
            receipt=w.command('teach.start.'+actor,actor,'society_work',agreement=agreement);self.assertTrue(receipt['accepted'],receipt)
        w.advance(1800);m.observe(r.context('actor.0'))
        relation=m.state['relation_facets']['actor.1']
        self.assertGreater(relation['competence'],0);self.assertGreater(relation['reliability'],0)
        before=deepcopy(relation);m.observe(r.context('actor.0'));self.assertEqual(before,m.state['relation_facets']['actor.1'])

    def test_abandon_does_not_erase_world_obligation_or_personal_responsibility(self):
        context,mind=self.initial();g=mind.state['personal_goals'][0]
        mind.state['responsibilities']=[dict(id='debt.1',remaining=10)]
        selected=dict(key='abandon',goal='resources',goal_id=g['id'],objective=g['objective'],
            route='abandon',operation='abandon',domain='self',action=dict(verb='wait',terms=dict(seconds=3600)))
        mind.record(context,selected,None)
        self.assertEqual('abandoned',g['status']);self.assertEqual(10,mind.state['responsibilities'][0]['remaining'])

if __name__=='__main__':unittest.main()
