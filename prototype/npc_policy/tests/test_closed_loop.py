import copy
import sys
import unittest
from dataclasses import replace
from dataclasses import replace
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'shared_world'))
from native import NativeWorld
from simulation import Simulation
from knowledge import observe
from decisions import RuleBackend
from prototype.npc_policy.candidates import build_candidates
from prototype.npc_policy.encoding import project_request
from prototype.npc_policy.teacher import annotate
from prototype.npc_policy.backend import NativePolicyBackend


class ClosedLoopTests(unittest.TestCase):
    def test_terminal_owned_quotes_close_goals_but_running_obligations_remain(self):
        for verb in ('sell','teach','commission'):
            with self.subTest(verb=verb):
                sim=self.make();w=sim.world;p=sim.people[0]
                args={'item':0,'quantity':500,'price':2} if verb=='sell' else {'price':2}
                receipt=w.command('owned-offer',0,verb,**args)
                goal={'kind':'earn_by_teaching' if verb=='teach' else 'obtain_crafted_ink' if verb=='commission' else 'earn_from_owned_material',
                      'status':'awaiting_result','created_at':w.state()['now'],
                      'commands':[{'command_id':'owned-offer','verb':verb,'reference':receipt['reference']}],'evidence':[]}
                p['goals_history']=[goal];p['K']=observe(w.state(),0)
                sim._update_goal(p);self.assertNotEqual(goal['status'],'abandoned')
                w.advance(49*3600);p['K']=observe(w.state(),0,p['K']);sim._update_goal(p)
                self.assertEqual(goal['status'],'abandoned')
                self.assertEqual(goal['ended_reason'],'known_terminal_without_result')
                self.assertTrue(goal['terminal_evidence'])
        sim=self.make();w=sim.world;p=sim.people[0]
        ref=w.command('lesson-offer',0,'teach',price=2)['reference'];w.advance(47*3600)
        w.command('late-lesson',1,'accept',ref);w.advance(2*3600)
        p['K']=observe(w.state(),0)
        goal={'kind':'obtain_crafted_ink','status':'awaiting_result','commands':[{'command_id':'lesson-offer','verb':'teach','reference':ref}],'evidence':[]}
        p['goals_history']=[goal];sim._update_goal(p)
        self.assertNotEqual(goal['status'],'abandoned')
        # An immediately cancelled cultivation attempt produced no gain and
        # has no remaining settlement. Keep its explicit cancellation proof.
        sim=self.make();w=sim.world;p=sim.people[0]
        receipt=w.command('zero-gain',0,'cultivate');w.command('stop-zero',0,'cancel')
        p['K']=observe(w.state(),0)
        goal={'kind':'advance_cultivation','status':'suspended','commands':[{'command_id':'zero-gain','verb':'cultivate','reference':receipt['reference']}],'evidence':[]}
        p['goals_history']=[goal];sim._update_goal(p)
        self.assertEqual(goal['status'],'abandoned')
        self.assertTrue(goal['terminal_evidence'])

    def test_recent_known_workstation_failure_favors_alternatives_without_forbidding_retry(self):
        sim=self.make();view=observe(sim.world.state(),0)
        prefs={'growth':50,'wealth':90,'learning':30,'autonomy':30,'patience':100}
        request=project_request(view,prefs,'soft-replan')
        make=next(c for c in request.candidates if c.strategy=='make_and_sell')
        plan={'plan_id':'plan-old','goal_id':'goal-old','source_request_id':'old-request',
              'strategy':make.strategy,'steps':[dict(s) for s in make.steps],'cursor':0,'status':'blocked',
              'created_at':request.at-3*3600,'budget':dict(make.budget),'cash_spent':0,
              'blocked_reason':'workstation_full','terms':None}
        blocked=replace(request,plan=plan)
        before=annotate(request);after=annotate(blocked)
        self.assertLess(after.utilities[make.id],before.utilities[make.id])
        self.assertGreater(after.probabilities[make.id],0)
        waits=[c for c in request.candidates if c.strategy=='wait']
        short=min(waits,key=lambda c:c.steps[0]['quantity']);long=max(waits,key=lambda c:c.steps[0]['quantity'])
        self.assertGreater(after.utilities[long.id],after.utilities[short.id])
        plan['created_at']=request.at-24*3600
        expired=annotate(replace(request,plan=plan))
        self.assertEqual(expired.utilities[make.id],before.utilities[make.id])

    def test_replaced_goal_without_any_commitment_becomes_abandoned(self):
        sim=self.make();p=sim.people[0]
        p['K']=observe(sim.world.state(),0)
        old={'kind':'advance_cultivation','status':'blocked','commands':[],'created_at':p['K']['at'],
             'evidence':[],'blocked_reason':'environment_full'}
        p['goals_history']=[old]
        p['goal']={'kind':'review_later','status':'active','commands':[],'created_at':p['K']['at']}
        sim._update_goal(p)
        self.assertEqual(old['status'],'abandoned')
        self.assertEqual(old['ended_reason'],'no_accepted_steps')

    def make(self):
        w=NativeWorld(8,7,1);self.addCleanup(w.close)
        return Simulation(w,RuleBackend())

    def test_replan_after_observed_block_keeps_actual_receipt_and_old_notice(self):
        sim=self.make();w=sim.world
        ref=w.command('teacher',0,'teach',price=2)['reference']
        p=sim.people[3];p['K']=observe(w.state(),3)
        option=next(c for c in build_candidates(p['K']) if c.strategy=='seek_teaching')
        w.command('other-pupil',1,'accept',ref)
        p['goal']={'status':'active'}
        plan={**option.to_dict(),'decision':0,'cursor':0,'status':'active','created_at':p['K']['at'],
              'cash_spent':0,'source':'RULE_BASELINE'}
        sim._execute(p,plan,'test')
        old=copy.deepcopy(p['K']['offers'])
        self.assertEqual(old[0]['status'],'open')
        self.assertEqual(plan['blocked_reason'],'offer_closed')
        self.assertFalse(any(c.terms and c.terms['id']==ref for c in build_candidates(p['K'])))
        self.assertEqual(p['K']['offers'],old)
        refreshed=observe(w.state(),3,p['K'])
        self.assertIn('attempt_feedback',refreshed)

    def test_personally_observed_partner_rejection_changes_teacher_without_hidden_truth(self):
        sim=self.make();v=observe(sim.world.state(),1)
        sim.world.command('teach',0,'teach',price=2)
        v=observe(sim.world.state(),1,v)
        req=project_request(v,{'learning':100,'wealth':20},'r')
        choice=next(c.id for c in req.candidates if c.strategy=='seek_teaching')
        before=annotate(req).probabilities[choice]
        v['attempt_feedback']=[{'at':v['at'],'reference':0,'maker':0,'reason':'teacher_busy','verb':'accept'}]
        after=annotate(project_request(v,req.preferences,'r-2')).probabilities[choice]
        self.assertLess(after,before)

    def test_preference_counterfactual(self):
        sim=self.make();view=observe(sim.world.state(),0)
        options=build_candidates(view)
        backend=NativePolicyBackend(Path(__file__).resolve().parents[1]/'checkpoints/pilot-small/manifest.json')
        self.addCleanup(backend.close)
        a=project_request(view,{'growth':100,'wealth':0,'learning':0,'autonomy':0,'patience':0},'growth',options)
        b=project_request(view,{'growth':0,'wealth':100,'learning':0,'autonomy':0,'patience':0},'wealth',options)
        choices=backend.choose_batch([a,b])
        self.assertNotEqual(a.candidates[choices[0].choice].strategy,b.candidates[choices[1].choice].strategy)

    def test_cancelled_zero_gain_cultivation_not_completed_by_unrelated_work(self):
        sim=self.make();w=sim.world;p=sim.people[0]
        p['K']=observe(w.state(),0);before=copy.deepcopy(p['K']['self'])
        r=w.command('old-cultivate',0,'cultivate')
        old={'kind':'advance_cultivation','status':'suspended','created_at':p['K']['at'],
             'before':before,'commands':[{'command_id':'old-cultivate','verb':'cultivate','reference':r['reference']}],
             'evidence':[]}
        p['goals_history']=[old]
        w.command('cancel-old',0,'cancel');w.command('new-unrelated',0,'cultivate');w.advance(86400)
        p['K']=observe(w.state(),0,p['K']);sim._update_goal(p)
        self.assertGreater(p['K']['self']['progress'],before['progress'])
        self.assertNotEqual(old['status'],'completed')

    def test_preparation_goal_completes_from_own_committed_inputs(self):
        sim=self.make();w=sim.world;p=sim.people[2]
        p['K']=observe(w.state(),2)
        option=next(c for c in build_candidates(p['K']) if c.strategy=='gather_and_make')
        plan={**option.to_dict(),'decision':0,'cursor':0,'status':'active','created_at':p['K']['at'],
              'cash_spent':0,'source':'RULE_BASELINE'}
        p['goal']={'kind':'prepare_crafting_inputs','status':'active','created_at':p['K']['at'],
                   'before':copy.deepcopy(p['K']['self']),'commands':[],'evidence':[]}
        p['plan']=plan
        while plan['cursor']<len(plan['steps']):
            p['K']=observe(w.state(),2,p['K']);sim._execute(p,plan,'test',reuse=True);w.advance(3600)
        p['K']=observe(w.state(),2,p['K']);sim._update_goal(p)
        self.assertEqual(p['goal']['status'],'completed')
        self.assertTrue(p['goal']['evidence'])

    def test_successfully_bought_old_notice_cannot_be_reoffered(self):
        sim=self.make();w=sim.world;p=sim.people[2]
        ref=w.command('sale',1,'sell',item=0,quantity=500,price=2)['reference']
        p['K']=observe(w.state(),2)
        option=next(c for c in build_candidates(p['K']) if c.strategy=='buy_material' and c.terms['id']==ref)
        p['goal']={'status':'active'}
        plan={**option.to_dict(),'decision':0,'cursor':0,'status':'active','created_at':p['K']['at'],
              'cash_spent':0,'source':'RULE_BASELINE'}
        sim._execute(p,plan,'test')
        self.assertEqual(p['K']['offers'][0]['status'],'open')
        self.assertFalse(any(c.terms and c.terms['id']==ref for c in build_candidates(p['K'])))


if __name__=='__main__':unittest.main()
