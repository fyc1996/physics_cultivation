import copy
import unittest
from experiment import Environment, make_scenario, candidates, encode, teacher, kv


class ConflictTests(unittest.TestCase):
    def test_hidden_truth_noninterference(self):
        s=make_scenario(11000001, 'uncertain')
        with Environment() as e:
            a=e.reset(s)
            s['hidden_crack']=1-s['hidden_crack']; s['borrower_money']=0; s['return_delay']=60
            b=e.reset(s)
        self.assertEqual(a,b)
        self.assertEqual(encode(a,candidates(a)),encode(b,candidates(b)))

    def test_actual_history_updates_only_observed_evidence(self):
        s=make_scenario(11000002,'history')
        s.update(hidden_crack=0,borrower_money=100,return_delay=40,work_at=-1,fee=2,deposit=8,duration=60)
        with Environment() as e:
            v=e.reset(s)
            before=v['knowledge']['observed_late_count']['value']
            e.step(next(c for c in candidates(v) if c['kind']=='accept'))
            v=e.request(2,8,60)
            self.assertEqual(v['knowledge']['observed_late_count']['value'],before+1)
            self.assertGreater(v['knowledge']['return_estimate']['value'],0)
            self.assertTrue(e.debug()['loans'][0]['complete'])

    def test_goal_is_checked_at_deadline_not_forced_to_complete(self):
        s=make_scenario(11000003,'urgent')
        s.update(hidden_crack=0,borrower_money=100,work_at=10,fee=8,deposit=16,duration=180)
        with Environment() as e:
            v=e.reset(s)
            e.step(next(c for c in candidates(v) if c['kind']=='accept'))
            self.assertFalse(e.outcome()['practice_by_deadline'])

    def test_actual_secondary_claim_preserves_finite_tool_and_responsibility(self):
        s=make_scenario(11000004,'promise')
        s.update(hidden_crack=0,borrower_money=100,work_at=-1,fee=8,deposit=16,duration=180,
                 other_claim_at=40,other_claim_duration=60,practice_deadline=240)
        with Environment() as e:
            v=e.reset(s)
            e.step(next(c for c in candidates(v) if c['kind']=='accept'))
            out=e.finish()
            self.assertFalse(out['claim_on_time'])
            self.assertTrue(out['claim_delivered'])
            d=e.debug()
            self.assertEqual(d['money_total'],d['initial_money_total'])
            self.assertTrue(all(l['complete'] for l in d['loans']))
            self.assertEqual(len(d['loans']),2)

    def test_urgent_self_use_declines_despite_available_income(self):
        s=make_scenario(11000005,'urgent')
        s.update(work_at=5,fee=8,deposit=16,duration=180)
        s['personal'].update(goal_practice=kv(100),goal_income=kv(60),goal_help=kv(0),integrity=kv(100))
        with Environment() as e:
            v=e.reset(s)
        cs=candidates(v)
        self.assertIn('accept',[c['kind'] for c in cs])
        u,p=teacher(v,cs)
        self.assertEqual(cs[max(range(len(u)),key=u.__getitem__)]['kind'],'decline')
        self.assertAlmostEqual(sum(p),1.)

    def test_entity_and_candidate_order_invariance(self):
        with Environment() as e:
            v=e.reset(make_scenario(11000006,'uncertain'))
        cs=candidates(v)
        a=encode(v,cs)
        v['actor_ref']='different-person';v['target_ref']='different-requester'
        self.assertEqual(a[::-1],encode(v,cs[::-1]))

    def test_completed_other_arrangement_is_not_left_as_pending(self):
        s=make_scenario(11000007,'promise')
        s.update(hidden_crack=0,borrower_money=100,work_at=-1,other_claim_at=40,practice_deadline=120)
        with Environment() as e:
            v=e.reset(s);e.step(next(c for c in candidates(v) if c['kind']=='decline'))
            self.assertTrue(e.finish()['claim_delivered'])
            v=e.request(2,8,60)
            self.assertEqual(v['knowledge']['known_other_claim_in']['state'],'not_applicable')
            self.assertEqual(v['knowledge']['commitment_in']['state'],'not_applicable')


if __name__=='__main__': unittest.main()
