import copy
import unittest

import numpy as np

from prototype.shared_world.open_sandbox import sandbox
from prototype.shared_world.mind_runtime_v52 import MindRuntime as PreviousRuntime


class Mind53Tests(unittest.TestCase):
    def context(self):return PreviousRuntime(sandbox(86000,'ready'),None).context('actor.0')

    def test_control_has_its_own_predicate(self):
        from prototype.npc_policy.goals_v53 import measure
        v=self.context()['observation'];before=measure('learning.practice',v)
        v['self']['control']=100
        self.assertEqual(1,measure('learning.control',v))
        self.assertEqual(before,measure('learning.practice',v))

    def test_development_measurement_uses_projected_personal_view(self):
        from prototype.shared_world.tools.develop_mind_v53 import physical,progress
        from prototype.shared_world.mind_runtime_v53 import MindRuntime
        r=MindRuntime(sandbox(87004,'ready'),None);before=physical(r)
        self.assertEqual(0,progress(before,physical(r),[])['score'])

    def record_goal(self,mind,context,objective,operation='continue'):
        mind.observe(context)
        mind.record(context,dict(goal=objective.split('.')[0],objective=objective,route='wait',key='test',operation=operation,
                               action=dict(verb='wait',terms=dict(seconds=60))),None)

    def test_already_satisfied_goal_is_not_repeated_earned_completion(self):
        from prototype.npc_policy.mind_v53 import Mind
        m=Mind.create('actor.0',1);c=self.context();c['observation']['self']['control']=100
        for _ in range(3):self.record_goal(m,c,'learning.control')
        self.assertEqual(1,len(m.state['goals']))
        self.assertFalse(m.state['goals'][0]['completion_earned'])
        self.assertEqual(0,sum(g.get('completion_earned',False) for g in m.state['goals']))

    def test_labels_reuse_persistent_money_goal_origin(self):
        from prototype.npc_policy.mind_v53 import Mind
        from prototype.npc_policy.outcomes_v53 import targets,NAMES
        m=Mind.create('actor.0',1);c=self.context();c['observation']['self']['money']=40
        self.record_goal(m,c,'resources.money');c=copy.deepcopy(c);c['observation']['self']['money']=49
        m.observe(c);c['mind']=m.dump();after=copy.deepcopy(c);after['observation']['self']['money']=59
        row=dict(actor=c['actor'],context=c,objective='resources.money',action=dict(verb='propose',terms={}),receipt=dict(accepted=True))
        y,_=targets(row,after,after)
        self.assertAlmostEqual(.1,float(y[NAMES.index('progress')]),places=6)
        self.assertAlmostEqual(.1,float(y[NAMES.index('future_progress')]),places=6)

    def test_abandonment_history_uses_selected_goal_id(self):
        from prototype.npc_policy.mind_v53 import Mind
        m=Mind.create('actor.0',1);c=self.context()
        self.record_goal(m,c,'resources.money');money=m.state['goals'][-1]['id']
        self.record_goal(m,c,'resources.materials');self.record_goal(m,c,'resources.money','abandon')
        self.assertEqual(money,m.state['trajectory'][-1]['goal'])
        self.assertEqual('resources.money',m.state['trajectory'][-1]['objective'])

    def test_money_progress_is_current_not_peak_balance(self):
        from prototype.npc_policy.mind_v53 import Mind
        m=Mind.create('actor.0',1);c=self.context();c['observation']['self']['money']=40
        self.record_goal(m,c,'resources.money');c['observation']['self']['money']=49;m.observe(c)
        c['observation']['self']['money']=42;m.observe(c)
        self.assertAlmostEqual(.2,m.state['goals'][0]['progress'])

    def test_actual_advancement_earns_one_completion(self):
        from prototype.npc_policy.mind_v53 import Mind
        m=Mind.create('actor.0',1);c=self.context();c['observation']['self']['control']=0
        self.record_goal(m,c,'learning.control');c['observation']['self']['control']=100;m.observe(c)
        self.record_goal(m,c,'learning.control');self.record_goal(m,c,'learning.control')
        self.assertEqual(1,len(m.state['goals']))
        self.assertEqual(1,sum(g['completion_earned'] for g in m.state['goals']))

    def test_practice_label_uses_actual_practice_not_theory(self):
        from prototype.npc_policy.goals_v53 import measure
        from prototype.npc_policy.outcomes_v53 import immediate,NAMES
        before=self.context();after=copy.deepcopy(before);v=after['observation']
        v['practice']['progress_seconds']+=28800;v['practice']['evidence']['exercise.test']='work.test'
        row=dict(actor=before['actor'],at=before['observation']['at'],context=before,objective='learning.practice',
                 action=dict(verb='practice_foundation',terms={}),receipt=dict(accepted=True))
        y,mask=immediate(row,after)
        self.assertTrue(mask[NAMES.index('practice')]);self.assertGreater(y[NAMES.index('practice')],0)
        self.assertGreater(y[NAMES.index('progress')],0);self.assertEqual(0,y[NAMES.index('theory')])
        self.assertGreater(measure('learning.practice',v),measure('learning.practice',before['observation']))

    def test_money_and_material_goal_have_independent_predicates(self):
        from prototype.npc_policy.goals_v53 import measure
        c=self.context();v=c['observation'];baseline=copy.deepcopy(v);v=copy.deepcopy(v)
        v['self']['money']+=10
        self.assertEqual(1,measure('resources.money',v,baseline))
        self.assertEqual(measure('resources.materials',baseline),measure('resources.materials',v))

    def test_missing_outcomes_and_wait_action_credit(self):
        from prototype.npc_policy.outcomes_v53 import immediate,NAMES
        c=self.context();future=copy.deepcopy(c);future['observation']['self']['money']+=10
        row=dict(actor=c['actor'],at=c['observation']['at'],context=c,objective='resources.money',action=dict(verb='wait',terms=dict(seconds=86400)))
        _,mask=immediate(row,None);self.assertFalse(mask.any())
        y,mask=immediate(row,future)
        self.assertEqual(0,y[NAMES.index('cash')]);self.assertEqual(0,y[NAMES.index('progress')])

    def test_new_mind_records_shared_predicate_and_goal_trace(self):
        from prototype.shared_world.mind_runtime_v53 import MindRuntime
        r=MindRuntime(sandbox(86001,'mixed'),None);row=r.run(1,86400)[0]
        goal=r.minds[row['actor']].state['goals'][-1]
        self.assertEqual('npc-goals/0.5.3',goal['predicate_schema'])
        self.assertTrue(r.minds[row['actor']].state['trajectory'])

    def test_batch_revalidates_and_save_restores_exact_decisions(self):
        from prototype.shared_world.mind_runtime_v53 import MindRuntime
        from prototype.npc_policy.mind_v5 import message
        left=MindRuntime(sandbox(86002,'ready'),None);right=MindRuntime.restore(left.checkpoint(),None)
        right.batch=True;right.prepare_batch(['actor.0','actor.1'])
        for r in (left,right):r.world.command('test.message','actor.2','say',to='actor.1',text=message('ask','stock'))
        for actor in ('actor.0','actor.1'):
            a,b=left._decide(actor),right._decide(actor)
            self.assertEqual(a['context'],b['context']);self.assertEqual(a['action'],b['action'])
            self.assertEqual(a['mind_after'],b['mind_after'])
        self.assertGreater(right.batch_stats['stale'],0)
        saved=right.checkpoint();restored=MindRuntime.restore(saved,None)
        self.assertEqual(saved,restored.checkpoint())
        self.assertEqual([r['action'] for r in right.run(8,86400)],[r['action'] for r in restored.run(8,86400)])

    def test_speculative_projection_does_not_increment_world_knowledge(self):
        from prototype.shared_world.mind_runtime_v53 import MindRuntime
        r=MindRuntime(sandbox(86002,'ready'),None);before=copy.deepcopy(r.world.state)
        r.prepare_batch(['actor.0','actor.1'])
        self.assertEqual(before,r.world.state)

    def test_inheritance_preserves_parent_function(self):
        import torch
        from prototype.npc_policy.model_v53 import inherit,PARENT
        from prototype.npc_policy.model_v52 import Scorer
        from prototype.npc_policy.policy_v53 import WIDTH
        torch.set_num_threads(1);parent=Scorer(PARENT)
        x=torch.zeros((17,WIDTH));x[:,:263]=torch.randn(17,263)
        for hidden in ((256,128),(320,160)):
            model,_=inherit(hidden)
            with torch.no_grad():torch.testing.assert_close(model(x),parent.model(x[:,:263]),atol=2e-6,rtol=1e-5)


if __name__=='__main__':unittest.main()
