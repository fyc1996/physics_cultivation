import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from prototype.npc_policy.dataset import ROOT
from native import NativeWorld
from knowledge import observe


class BehaviorTests(unittest.TestCase):
    def test_repeat_failures_are_cross_tabulated_by_actual_execution_source(self):
        from prototype.npc_policy.behavior import repeated_failures
        traces=[{'actor':0,'at':t,'source':source,'step':{'verb':'accept','target':i},
                 'receipt':{'accepted':False,'reason':'offer_closed'}} for t,i,source in
                [(100,1,'NETWORK_NEW'),(200,2,'NETWORK_POLICY_REUSE'),(300,3,'NETWORK_NEW')]]
        result=repeated_failures(traces)
        self.assertEqual(result['by_execution_source']['NETWORK_POLICY_REUSE'],1)
        self.assertEqual(result['by_execution_source']['NETWORK_NEW'],1)
        self.assertEqual(sum(result['by_execution_source'].values()),result['same_reason_within_12h'])
    def test_absent_target_does_not_establish_same_object_retry(self):
        from prototype.npc_policy.behavior import repeated_failures
        traces=[{'actor':0,'at':t,'step':{'verb':'process'},
                 'receipt':{'accepted':False,'reason':'workstation_full'}} for t in (100,200)]
        result=repeated_failures(traces)
        self.assertEqual(result['no_explicit_target'],1)
        self.assertEqual(result.get('same_explicit_target',0),0)

    def test_analysis_is_readonly_and_rejects_inconsistent_prior_counts(self):
        from prototype.npc_policy.behavior import analyze_run
        from prototype.npc_policy.dataset import collect_episode
        from prototype.npc_policy.backend import NativePolicyBackend
        from prototype.npc_policy.evaluate import audit_run
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            with NativePolicyBackend(ROOT/'prototype/npc_policy/checkpoints/sp1-v2/manifest.json') as policy:
                collect_episode({'population':8,'seed':37,'rounds':2,'group':'n4-test',
                                 'split':'validation','output':tmp},policy)
            audit=audit_run(tmp)
            Path(tmp,'audit.json').write_text(json.dumps(audit),encoding='utf-8')
            before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(tmp).iterdir() if p.is_file()}
            result=analyze_run(tmp)
            self.assertEqual(result['counts']['model_people_new'],8)
            after={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(tmp).iterdir() if p.is_file()}
            self.assertEqual(before,after)
            audit['successful_people']+=1
            Path(tmp,'audit.json').write_text(json.dumps(audit),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'count binding'):analyze_run(tmp)
            audit['successful_people']-=1
            for field in ('errors','audit_status'):
                with self.subTest(missing=field):
                    malformed={k:v for k,v in audit.items() if k!=field}
                    Path(tmp,'audit.json').write_text(json.dumps(malformed),encoding='utf-8')
                    with self.assertRaisesRegex(ValueError,'complete clean audit'):analyze_run(tmp)

    def example(self,target=4):
        request={'actor_id':0,'at':100,'k_version':1,'notices_observed_at':100,
                 'plan':None,'view':{},'memories':[]}
        trace={'actor':0,'at':100,'K_version':1,'step':{'verb':'accept','target':target},
               'receipt':{'accepted':False,'reason':'offer_closed','reference':-1}}
        return request,trace

    def test_failure_after_request_cutoff_is_not_used_as_prior_knowledge(self):
        from prototype.npc_policy.behavior import classify_failure
        request,trace=self.example()
        # A rejection in the same batch is not present in this request's K.
        first=classify_failure(request,trace)
        later=copy.deepcopy(trace);later['at']=101
        self.assertFalse(first['known_invalid_target_retry'])
        self.assertFalse(classify_failure(request,later)['known_invalid_target_retry'])
        self.assertEqual(request['plan'],None)

    def test_known_failed_offer_does_not_prohibit_new_opportunity(self):
        from prototype.npc_policy.behavior import classify_failure
        request,trace=self.example(target=5)
        request['plan']={'plan_id':'plan-0','status':'blocked','blocked_reason':'offer_closed',
                         'steps':[{'verb':'accept','target':4}],'cursor':0}
        self.assertFalse(classify_failure(request,trace)['known_invalid_target_retry'])
        trace['step']['target']=4
        self.assertTrue(classify_failure(request,trace)['known_invalid_target_retry'])

    def test_reused_execution_with_newer_K_cannot_be_judged_from_old_request(self):
        from prototype.npc_policy.behavior import classify_failure
        request,trace=self.example()
        trace['K_version']=2
        self.assertEqual(classify_failure(request,trace)['category'],'execution_knowledge_unavailable')

    def test_legal_competition_failure_is_not_an_error_label(self):
        from prototype.npc_policy.behavior import classify_failure
        request,trace=self.example()
        candidate={'terms':{'id':4,'status':'open','expires':200}}
        result=classify_failure(request,trace,candidate)
        self.assertEqual(result['category'],'open_quote_at_authorization')
        self.assertIsNone(result['choice_quality'])
        self.assertFalse(result['known_invalid_target_retry'])

    def test_unknown_capacity_is_not_encoded_as_free_capacity(self):
        from prototype.npc_policy.behavior import classify_failure
        request,trace=self.example()
        trace['step']={'verb':'process'};trace['receipt']['reason']='workstation_full'
        request['view']={'workstation.busy':{'state':'unknown','value':None}}
        self.assertEqual(classify_failure(request,trace)['category'],'capacity_information_unavailable')

    def test_known_offer_cap_is_measured_without_world_truth(self):
        from prototype.npc_policy.behavior import candidate_offer_recall
        w=NativeWorld(8,37,1);self.addCleanup(w.close)
        view=observe(w.state(),0)
        view['self'].update(inventory=[0,0,0,0],busy=False,money=12)
        view['offers']=[{'id':100+i,'maker':i+1,'kind':'sell','item':0,'quantity':100,
                         'price':i+1,'status':'open','expires':view['at']+3600,
                         'declined_by_me':False} for i in range(4)]
        result=candidate_offer_recall(view)
        self.assertEqual((result['eligible'],result['exposed'],result['omitted']),(4,3,1))
        self.assertEqual(result['missing'][0],{'strategy':'buy_material','target':103})
        self.assertIsNone(result['historical_decision_recall'])

    def test_waiting_and_posting_are_not_counted_as_world_results(self):
        from prototype.npc_policy.behavior import world_result_people
        events=[{'kind':'Posted','actor':0,'other':-1,'quantity':100},
                {'kind':'Completed','actor':1,'other':1,'quantity':0,'item':0},
                {'kind':'CultivationProgress','actor':2,'other':-1,'quantity':1}]
        self.assertEqual(world_result_people(events),{2})

    def test_unfinished_lesson_payment_is_not_a_completed_result(self):
        from prototype.npc_policy.behavior import world_result_people
        paid={'kind':'LessonAccepted','actor':0,'other':1,'quantity':0,'money':3}
        self.assertEqual(world_result_people([paid]),set())
        learned={'kind':'Learned','actor':0,'other':1,'quantity':0,'money':0}
        self.assertEqual(world_result_people([paid,learned]),{0,1})


if __name__=='__main__':unittest.main()
