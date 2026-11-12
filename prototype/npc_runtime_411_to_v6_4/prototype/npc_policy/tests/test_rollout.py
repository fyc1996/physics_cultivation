import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'shared_world'))
from native import NativeWorld
from decisions import RuleBackend
from simulation import Simulation
from knowledge import observe


class RolloutTests(unittest.TestCase):
    def make(self,n=8,**kwargs):
        w=NativeWorld(n,7,1); self.addCleanup(w.close)
        return Simulation(w,RuleBackend(),seed=7,**kwargs)

    def test_budget_survives_policy_reuse_and_restore(self):
        sim=self.make()
        sim.run(1)
        p=sim.people[0]
        p['plan'].update(status='active',cursor=0,cash_spent=10,
            steps=[{'verb':'commission','price':3}],budget={'cash':12,'seconds':172800})
        text=sim.dumps()
        restored=self.make(); restored.loads(text)
        q=restored.people[0]; q['K']=observe(restored.world.state(),0,q['K'])
        count=len(restored.traces)
        restored._execute(q,q['plan'],'test',reuse=True)
        self.assertEqual(q['plan']['cash_spent'],10)
        self.assertEqual(q['plan']['blocked_reason'],'plan_cash_budget')
        self.assertEqual(len(restored.traces),count)

    def test_known_fact_pages_do_not_follow_live_truth(self):
        sim=self.make(); sim.run(3)
        text=sim.dumps(include_diagnostics=False)
        wire=json.loads(text)
        self.assertEqual(wire['schema'],'shared-autonomy-save/0.3')
        self.assertIn('fact_pages',wire)
        previous=copy.deepcopy(sim.people)
        restored=self.make(); restored.loads(text)
        self.assertEqual(restored.people,previous)
        restored.world.advance(3600)
        self.assertEqual(restored.people,previous)
        # Mutating a fact page without its digest must not publish partial state.
        before=restored.dumps()
        key=next(iter(wire['fact_pages']))
        wire['fact_pages'][key]=['tampered']
        with self.assertRaises(ValueError): restored.loads(json.dumps(wire))
        self.assertEqual(restored.dumps(),before)

    def test_save_size_limit_rejects_before_returning_unreadable_save(self):
        sim=self.make(); sim.run(1)
        with self.assertRaises(ValueError): sim.dumps(limit_bytes=64)

    def test_persistent_intention_survives_wait_without_resetting_creation(self):
        sim=self.make(); sim.run(2)
        p=sim.people[0]
        self.assertIsNotNone(p['intent'])
        before=copy.deepcopy(p['intent'])
        sim._link_intention(p,{'goal':'review_later'},p['K']['at']+3600)
        self.assertEqual(p['intent'],before)
        sim._link_intention(p,{'goal':before['kind']},p['K']['at']+7200)
        self.assertEqual(p['intent']['created_at'],before['created_at'])

    def test_observed_event_wakes_person_before_periodic_review(self):
        sim=self.make(event_driven=True)
        sim.run(1)
        p=sim.people[1]
        p['next_review']=sim.world.state()['now']+100*3600
        sim.world.command('observable-failed-attempt',1,'process')
        n=p['decisions']
        sim.run(1)
        self.assertGreater(p['decisions'],n)

    def test_compact_resume_preserves_causal_state(self):
        a=self.make(); a.run(6)
        b=self.make(); b.loads(a.dumps(include_diagnostics=False))
        a.run(5); b.run(5)
        self.assertEqual(a.world.state(),b.world.state())
        self.assertEqual(a.people,b.people)


if __name__=='__main__': unittest.main()
