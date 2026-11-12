import copy
import unittest

import numpy as np

from prototype.npc_policy.mind_v5 import message
from prototype.shared_world.open_sandbox import sandbox


class Mind51Tests(unittest.TestCase):
    def runtime(self, seed=78000, profile='scarce'):
        from prototype.shared_world.mind_runtime_v51 import MindRuntime
        return MindRuntime(sandbox(seed, profile), None)

    def test_goal_keeps_identity_investment_and_can_suspend_and_resume(self):
        runtime = self.runtime()
        context = runtime.context('actor.0')
        mind = runtime.minds['actor.0']
        selected = dict(goal='resources', route='ask', action=dict(verb='say', terms=dict(
            to='actor.1', text=message('ask', 'stock'))), evidence_refs=[])
        mind.observe(context)
        mind.record(context, selected, dict(accepted=True, command_id='test.1'))
        saved = copy.deepcopy(mind.state['goals'][0])
        mind.record(context, dict(selected, route='wait', action=dict(verb='wait', terms=dict(seconds=60))), None)
        self.assertEqual(saved['id'], mind.state['goals'][0]['id'])
        self.assertGreater(mind.state['goals'][0]['decisions'], saved['decisions'])
        mind.record(context, dict(selected, goal='learning'), dict(accepted=True, command_id='test.2'))
        self.assertEqual('suspended', next(g for g in mind.state['goals'] if g['kind']=='resources')['status'])
        mind.record(context, selected, dict(accepted=True, command_id='test.3'))
        goal = next(g for g in mind.state['goals'] if g['kind']=='resources')
        self.assertEqual(saved['id'], goal['id'])
        self.assertEqual('active', goal['status'])
        self.assertTrue(mind.state['goal_events'])

    def test_evidence_distinguishes_unknown_zero_positive_conflict_and_stale(self):
        runtime = self.runtime()
        mind = runtime.minds['actor.0']
        now=runtime.world.state['now']
        self.assertEqual('unknown', mind.evidence_for('actor.1', 'stock', now)['state'])
        for value, expected in ((0,'negative'),(4,'conflict')):
            runtime.world.command('speech.'+str(value),'actor.1','say',to='actor.0',text=message('inform','stock',value=value))
            mind.observe(runtime.context('actor.0'))
            self.assertEqual(expected,mind.evidence_for('actor.1','stock',now)['state'])
        self.assertEqual('stale',mind.evidence_for('actor.1','stock',now+86401)['state'])
        other = self.runtime(78001).minds['actor.0']
        other.state['evidence'] = [dict(reference=1,speaker='actor.1',topic='stock',value=4,at=0,known_at=0,status='claimed')]
        self.assertEqual('positive',other.evidence_for('actor.1','stock',0)['state'])
        self.assertEqual('claimed',other.state['evidence'][0]['status'])

    def test_new_relevant_evidence_allows_reconsideration_but_unrelated_does_not(self):
        runtime=self.runtime();mind=runtime.minds['actor.0'];context=runtime.context('actor.0');now=context['observation']['at']
        action=dict(verb='say',terms=dict(to='actor.1',text=message('ask','stock')))
        mind.record(context,dict(goal='resources',route='ask',action=action),dict(accepted=True,command_id='attempt'))
        self.assertTrue(mind.repeated(action,now))
        runtime.world.command('unrelated','actor.2','say',to='actor.0',text=message('inform','stock',value=5))
        mind.observe(runtime.context('actor.0'))
        self.assertTrue(mind.repeated(action,now))
        runtime.world.command('relevant','actor.1','say',to='actor.0',text=message('inform','stock',value=5))
        mind.observe(runtime.context('actor.0'))
        self.assertFalse(mind.repeated(action,now))

    def test_goal_records_observed_cost_and_defers_without_losing_investment(self):
        runtime=self.runtime();mind=runtime.minds['actor.0'];context=runtime.context('actor.0')
        selected=dict(goal='resources',route='wait',action=dict(verb='wait',terms=dict(seconds=60)))
        mind.record(context,selected,None)
        later=copy.deepcopy(context);later['observation']['self']['money']-=7
        mind.observe(later)
        self.assertEqual(7,mind.goal('resources')['money_spent'])
        mind.record(later,dict(selected,operation='defer'),None)
        self.assertEqual('suspended',mind.goal('resources')['status'])
        self.assertEqual(7,mind.goal('resources')['money_spent'])

    def test_direct_clarification_supersedes_conflict_without_becoming_verified(self):
        runtime=self.runtime();world=runtime.world;mind=runtime.minds['actor.0']
        for value in (4,0):world.command('claim.'+str(value),'actor.1','say',to='actor.0',text=message('inform','stock',value=value))
        mind.observe(runtime.context('actor.0'));now=world.state['now']
        self.assertEqual('conflict',mind.evidence_for('actor.1','stock',now)['state'])
        context=runtime.context('actor.0');action=dict(verb='say',terms=dict(to='actor.1',text=message('ask','stock')))
        receipt=world.command('clarify','actor.0','say',**action['terms'])
        mind.record(context,dict(goal='resources',route='ask',action=action),receipt)
        reference=int(receipt['reference'].split('.')[-1])
        world.command('reply','actor.1','say',to='actor.0',text=message('inform','stock',value=0,reply_to=reference))
        mind.observe(runtime.context('actor.0'))
        self.assertEqual('negative',mind.evidence_for('actor.1','stock',now)['state'])
        self.assertFalse(mind.evidence_for('actor.1','stock',now)['verified'])

    def test_all_available_routes_reach_final_comparison(self):
        from prototype.npc_policy.policy_v51 import DecisionSpace, choose
        runtime = self.runtime()
        actor = next(a for a in runtime.minds if runtime.context(a)['observation']['routes']['blockers']==['material_shortage'])
        context, mind = runtime.context(actor), runtime.minds[actor]
        space = DecisionSpace(context,mind)
        self.assertIn('buy',space._routes('resources'))
        _,trace = choose(context,mind,runtime.scorer)
        final = trace[-1]['options']
        self.assertTrue(any(o['route']=='buy' for o in final))
        self.assertLessEqual(len(final),96)

    def test_hidden_stock_does_not_change_input_or_new_features(self):
        from prototype.npc_policy.policy_v51 import DecisionSpace,encode
        runtime = self.runtime()
        before = runtime.context('actor.0')
        mind = runtime.minds['actor.0']
        options = DecisionSpace(before,mind).options(())
        values = encode(before,mind,options)
        lot = next(v for v in runtime.world.state['lots'].values() if v['owner']!='actor.0')
        lot['quantity'] += 99
        after = runtime.context('actor.0')
        self.assertEqual(before,after)
        np.testing.assert_array_equal(values,encode(after,mind,options))

    def test_counterproposal_has_independent_accept_refuse_and_revision_choices(self):
        from prototype.npc_policy.policy_v51 import DecisionSpace
        runtime=self.runtime()
        buyer=next(a for a in runtime.minds if not runtime.context(a)['observation']['routes']['medium_lots'])
        seller=next(a for a in runtime.minds if runtime.context(a)['observation']['routes']['medium_lots'])
        lot=next(iter(runtime.context(seller)['observation']['routes']['medium_lots']))
        receipt=runtime.world.command('request',buyer,'buy_request',to=seller,item='res.medium_g1',quantity=4,price=4,ttl=86400)
        counter=runtime.world.command('counter',seller,'buy_respond',request=receipt['reference'],decision='counter',lot=lot,price=8)
        space=DecisionSpace(runtime.context(buyer),runtime.minds[buyer])
        self.assertIn('negotiate',space._routes('resources'))
        terms=space.options(('resources','negotiate',counter['reference']))
        self.assertEqual({'accept','decline','counter'},{o['action']['terms']['decision'] for o in terms})

    def test_checkpoint_continuation_is_exact(self):
        from prototype.shared_world.mind_runtime_v51 import MindRuntime
        runtime=self.runtime()
        runtime.run(6,86400)
        restored=MindRuntime.restore(runtime.checkpoint(),None)
        left,right=runtime.run(6,86400),restored.run(6,86400)
        for row in left+right:
            row.pop('model_ms',None);row.pop('profile_ms',None)
        self.assertEqual(left,right)
        self.assertEqual(runtime.checkpoint(),restored.checkpoint())

    def test_waiting_for_the_same_running_job_is_not_a_failed_retry(self):
        from prototype.npc_policy.policy_v51 import DecisionSpace
        runtime=self.runtime(78020,'ready')
        lot=runtime.world.observe('actor.0')['inventory'][0]['id']
        runtime.world.command('job','actor.0','read_label',lot=lot)
        context=runtime.context('actor.0');mind=runtime.minds['actor.0']
        wait=DecisionSpace(context,mind).options(('growth','wait','self'))[0]
        mind.record(context,wait,None)
        again=DecisionSpace(context,mind).options(('growth','wait','self'))[0]
        self.assertEqual(0,again['effects']['repeat'])


if __name__=='__main__':
    unittest.main()
