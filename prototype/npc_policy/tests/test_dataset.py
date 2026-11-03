import copy
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from prototype.npc_policy.contracts import Candidate, DecisionRequest, KnowledgeValue
from prototype.npc_policy.teacher import annotate, HeuristicBackend
from prototype.npc_policy.dataset import split_worlds, classify_outcome, collect_episode, audit_dataset, sample_phases


def req(prefs=None):
    return DecisionRequest('r',0,1,0,{
        'self.money':KnowledgeValue('known',20,source='direct',observed_at=0)},
        prefs or {'growth':80,'wealth':30,'learning':50,'autonomy':20,'patience':10},None,None,(),
        (Candidate(0,'cultivate','advance_cultivation',[{'verb':'cultivate'}],{'cash':12,'seconds':172800}),
         Candidate(1,'offer_teaching','earn_by_teaching',[{'verb':'teach','price':2}],{'cash':12,'seconds':172800}),
         Candidate(2,'wait','review_later',[{'verb':'wait','quantity':3600}],{'cash':12,'seconds':172800})))


class DatasetTests(unittest.TestCase):
    def test_opponent_policy_assignment_is_independent_of_initial_profile(self):
        from prototype.npc_policy.aggregate import MixtureBackend
        root=Path(__file__).resolve().parents[1]
        mix=MixtureBackend(root/'checkpoints/sp1-v1/manifest.json',root/'checkpoints/pilot-small/manifest.json',701)
        self.addCleanup(mix.close)
        first=[mix.role_for(actor) for actor in range(64)]
        self.assertEqual(first,[mix.role_for(actor) for actor in range(64)])
        for profile in range(4):self.assertGreater(len(set(first[profile::4])),1)

    def test_phase_sampling_keeps_all_phases_and_bounds_repeated_waiting(self):
        rows=[{'phase':phase,'decision_index':i} for phase in ('cold_start','steady','reevaluation') for i in range(20)]
        chosen=sample_phases(rows,seed=7,per_phase=3)
        self.assertEqual(len(chosen),9)
        self.assertEqual({r['phase'] for r in chosen},{'cold_start','steady','reevaluation'})
        self.assertEqual(chosen,sample_phases(rows,seed=7,per_phase=3))

    def test_world_history_split_disjoint(self):
        groups=[{'world_id':'w1','root_history':'root-a'}, {'world_id':'fork-1','root_history':'root-a'},
                {'world_id':'w2','root_history':'root-b'}, {'world_id':'w3','root_history':'root-c'}]
        assigned=split_worlds(groups,7)
        self.assertEqual(assigned['w1'],assigned['fork-1'])
        with self.assertRaises(ValueError):
            audit_dataset([{'group':'root-a','split':'train'}, {'group':'root-a','split':'validation'}])

    def test_censored_plan_is_not_failure(self):
        self.assertEqual(classify_outcome([],{'status':'active'},horizon=True),'unsettled')
        self.assertEqual(classify_outcome([{'accepted':False,'reason':'offer_closed'}],None),'attempt_rejected')
        self.assertEqual(classify_outcome([{'accepted':True}],{'status':'awaiting_result'},horizon=True),'unsettled')

    def test_teacher_multiple_choices_and_preferences(self):
        a=annotate(req({'growth':100,'wealth':0,'learning':0,'autonomy':0,'patience':0}))
        b=annotate(req({'growth':0,'wealth':100,'learning':0,'autonomy':0,'patience':0}))
        self.assertGreater(a.probabilities[0],a.probabilities[1])
        self.assertGreater(b.probabilities[1],b.probabilities[0])
        self.assertAlmostEqual(sum(a.probabilities),1.)
        self.assertEqual(a.source,'heuristic_k_only_unreviewed')
        # Similar worthwhile choices may both be reasonable, without uniform mass.
        c=annotate(req({'growth':70,'wealth':70,'learning':70,'autonomy':0,'patience':10}))
        self.assertGreaterEqual(len(c.acceptable),2)

    def test_labels_do_not_use_future_results_or_ids(self):
        a=req()
        b=replace(a,request_id='different',actor_id=100)
        self.assertEqual(annotate(a).probabilities,annotate(b).probabilities)
        self.assertNotIn('World',annotate.__annotations__)

    def test_real_shared_episode_has_consent_rejections_and_scoped_feedback(self):
        root=Path(__file__).resolve().parents[1]/'runs'
        root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            reference=collect_episode({'population':24,'seed':101,'scarcity':4,'rounds':24,
                'group':'pilot-test-root','split':'train','output':str(Path(tmp)/'episode')},
                HeuristicBackend(seed=17,explore=True))
            self.assertGreater(reference['decisions'],24)
            self.assertEqual(reference['correctness_errors'],[])
            self.assertTrue(Path(reference['path'],'decisions.jsonl.gz').exists())
            self.assertGreater(reference['sources'].get('RULE_BASELINE',0),0)
            self.assertEqual(reference['network_coverage'],0)
            self.assertGreater(reference['attempt_rejections'],0)
            self.assertTrue(reference['checkpoint_readable'])


if __name__=='__main__': unittest.main()
