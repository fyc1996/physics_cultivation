"""Small real-world evaluation infrastructure tests; never train or collect."""
from copy import deepcopy
from contextlib import redirect_stdout
import gzip
import importlib
import io
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np


class Evaluation55Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.e = importlib.import_module('prototype.shared_world.tools.evaluate_mind_v55')
        except SyntaxError as error:
            raise AssertionError('independent evaluator must be importable') from error

    def initial(self, profile='natural'):
        return self.e.course.initial(97000, profile, count=2)

    def test_cli_exposes_separate_commands_without_executing(self):
        for command in ('dev', 'blind', 'calibrate', 'controls', 'learned-controls', 'personality', 'population', 'resume'):
            with self.subTest(command=command), redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as exit:
                self.e.main([command, '--help'])
            self.assertEqual(exit.exception.code, 0)

    def test_class_frequency_and_censoring(self):
        y = np.zeros((3, 10)); y[:, 0] = [1, 0, np.nan]
        p = np.zeros_like(y); p[:, 0] = [.8, .2, np.nan]
        mask = np.ones_like(y, bool); mask[2] = False
        result = self.e.prediction_metrics(p, y, mask)
        self.assertAlmostEqual(result['goal_completed']['class_frequency_brier'], .25)
        self.assertAlmostEqual(result['goal_completed']['model_brier'], .04)
        self.assertEqual(result['goal_completed']['observed'], 2)
        self.assertEqual(result['goal_completed']['censored'], 1)
        self.assertEqual(self.e.prediction_metrics(p[:0], y[:0], mask[:0])['failure']['observed'], 0)
        p[0, 0] = 2
        with self.assertRaises(ValueError): self.e.prediction_metrics(p, y, mask)

    def test_source_contract_excludes_evaluator_and_requires_producer(self):
        audit = self.e.source_audit(strict=False)
        self.assertNotIn('prototype/shared_world/tools/evaluate_mind_v55.py', audit['model_sources'])
        self.assertIn('prototype/npc_policy/course_v55.py', audit['required_model_sources'])
        self.assertEqual(audit['evaluator_sha256'], self.e.course.sha(self.e.__file__))
        if not audit['compatible']:
            with self.assertRaisesRegex(ValueError, 'source binding'): self.e.source_audit()

    def test_actual_small_run_reports_cap_profiles_counts_and_censored_forecasts(self):
        runtime, _ = self.initial(); stream = io.StringIO()
        result, runtime, initial = self.e.run_world(runtime.world, runtime.scorer, decisions=2,
            seconds=86400, wall_seconds=30, trace=stream, forecast_limit=0)
        rows = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual(result['decisions'], 2)
        self.assertEqual(result['stop'], 'decision_cap')
        self.assertFalse(result['full_horizon'])
        self.assertEqual(sum(result['actor_decisions'].values()), 2)
        self.assertEqual(result['first_500']['decisions'], 2)
        self.assertEqual(result['profile_ms']['total']['count'], 2)
        self.assertIn('authority_private_busy', result['queues'])
        self.assertEqual(len(rows), 2)
        self.assertIn('x_sha256', rows[0])
        self.assertIn('goal_x_sha256', rows[0])
        self.assertIn('evaluation_binding', rows[0])
        self.assertIsNone(result['player'])
        self.assertFalse(result['scripted_tasks'])
        runtime.world.validate()
        self.assertEqual(initial['schema'], 'mind-runtime/0.5.5')

    def test_zero_wall_budget_is_rejected(self):
        runtime, _ = self.initial()
        with self.assertRaises(ValueError):
            self.e.run_world(runtime.world, runtime.scorer, decisions=1, seconds=1, wall_seconds=0, trace=io.StringIO())

    def test_actual_wall_cut_never_fills_simulated_time(self):
        runtime, _ = self.initial()
        result, _, _ = self.e.run_world(runtime.world, runtime.scorer, decisions=20,
            seconds=86400, wall_seconds=1e-12, trace=io.StringIO(), forecast_limit=0)
        self.assertEqual(result['elapsed_seconds'], 0)
        self.assertEqual(result['stop'], 'wall_budget')
        self.assertFalse(result['full_horizon'])

    def test_queue_lateness_and_private_busy_are_actual_authority_reads(self):
        runtime,_=self.initial('teaching')
        runtime.world.advance(5)
        queue=self.e.queue_snapshot(runtime)
        self.assertEqual(queue['authority_private_busy'],2)
        self.assertEqual(queue['review_delay_seconds']['max'],5)
        self.assertEqual(queue['review_delay_seconds']['per_actor']['actor.0'],5)
        self.assertIn('pending_notice_delay_seconds',queue)

    def test_controlled_teaching_and_cooperation_are_actual_and_separate(self):
        rows = self.e.controlled_mechanics()
        self.assertEqual({r['profile'] for r in rows}, {'teaching', 'cooperation'})
        for row in rows:
            self.assertTrue(row['controlled'])
            self.assertEqual(row['neural_decisions'], 0)
            self.assertTrue(row['checks']['completed'])
            self.assertTrue(row['checks']['no_double_settlement'])
        self.assertTrue(rows[0]['checks']['usable_skill'])
        self.assertEqual(rows[1]['checks']['output_units'], 4)

    def test_personality_probe_does_not_mutate_runtime_or_claim_randomness(self):
        runtime, _ = self.initial(); saved = runtime.checkpoint()
        result = self.e.persona_probes(runtime, limit=1)
        self.assertEqual(runtime.checkpoint(), saved)
        self.assertTrue(result['executed'])
        self.assertFalse(result['randomness_claim'])
        self.assertGreater(len(result['pairs']), 0)
        self.assertIn('semantic', result['pairs'][0]['low'])

    def test_matched_time_replay_matches_actual_final_world(self):
        runtime, _ = self.initial()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'trace.gz'
            with gzip.open(path, 'wt', encoding='utf-8') as stream:
                result, runtime, initial = self.e.run_world(runtime.world, runtime.scorer,
                    decisions=3, seconds=5, wall_seconds=30, trace=stream, forecast_limit=0)
            actual = self.e.replay_at(initial, path, result['elapsed_seconds'])
            self.assertEqual(actual, self.e.physical(runtime.world))
            same = self.e.matched_metrics(initial, path, result['elapsed_seconds'], runtime.scorer)
            self.assertEqual(same['totals'], result['totals'])

    def test_selection_does_not_declare_capped_model_a_winner(self):
        worlds=[dict(elapsed_seconds=60,full_horizon=True) for _ in range(4)]
        runs=[dict(model='a',width=64,seed=618,worlds=deepcopy(worlds),same_horizon_utility=2.,same_horizon_goal_progress=0.),
              dict(model='b',width=96,seed=619,worlds=deepcopy(worlds),same_horizon_utility=2.,same_horizon_goal_progress=1.)]
        self.assertEqual('b',self.e.select_development(runs,60)['selected'])
        runs[0]['worlds'][0].update(elapsed_seconds=0,full_horizon=False)
        self.assertIsNone(self.e.select_development(runs,60)['selected'])


class ActualScorerEvaluation55Tests(unittest.TestCase):
    """Untrained source-bound artifacts, no train() or optimizer invocation."""
    @classmethod
    def setUpClass(cls):
        import torch
        torch.set_num_threads(1)
        from prototype.shared_world.tools import evaluate_mind_v55 as evaluator
        from prototype.npc_policy import model_v55 as model
        from prototype.npc_policy.train_v55 import write_checkpoint
        cls.e=evaluator; cls.m=model; cls.tmp=tempfile.TemporaryDirectory()
        torch.manual_seed(618)
        cls.manifest=write_checkpoint(model.Model(width=16),Path(cls.tmp.name)/'untrained-test-only',
            dict(dataset_sha256='TEST_ONLY_NOT_TRAINED',dataset_metadata_sha256='TEST_ONLY_NOT_TRAINED',
                 seed=618,updates=0,accepted=False))
        cls.scorer=model.Scorer(cls.manifest,device='cpu')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def initial(self,seed=97000):
        return self.e.course.initial(seed,count=2,scorer=self.scorer)[0]

    def test_real_scorer_run_has_actual_predictions_and_parent_ranks(self):
        runtime=self.initial()
        result,runtime,_=self.e.run_world(runtime.world,self.scorer,decisions=3,seconds=2,
            wall_seconds=30,trace=io.StringIO(),forecast_limit=2,horizon=86400)
        self.assertEqual(result['forecast_samples'],2)
        self.assertEqual(result['rank_retention']['samples'],2)
        self.assertEqual(result['rank_retention']['same_top'],2)
        for name in self.m.CONTINUOUS_NAMES:
            self.assertEqual(result['forecasts'][name]['observed'],0)
        self.assertEqual(result['profile_ms']['total']['count'],result['decisions'])
        self.assertIn('included within',result['profile_overlap'])
        runtime.world.validate()

    def test_real_scorer_busy_private_message_review_keeps_evidence_separate(self):
        runtime,_=self.e.course.initial(99010,'teaching',count=2,scorer=self.scorer)
        receipt=runtime._submit(runtime.world.observe('actor.1'),dict(verb='inform',terms=dict(to='actor.0',topic='money')))
        self.assertTrue(receipt['accepted'])
        stream=io.StringIO()
        result,_,_=self.e.run_world(runtime.world,self.scorer,runtime=runtime,decisions=1,seconds=5,
            wall_seconds=30,trace=stream,forecast_limit=0)
        row=json.loads(stream.getvalue().splitlines()[0])
        self.assertEqual(row['actor'],'actor.0')
        self.assertEqual(result['work_review_counts']['busy_incoming_private_reviews'],1)
        self.assertGreater(row['stimulus_counts']['incoming_private'],0)
        self.assertEqual(row['stimulus_counts']['own_actor_events'],0)
        self.assertTrue(row['work_before'])
        self.assertIn('work_after',row)
        self.assertEqual(result['work_review_counts']['same_work_continued'],int(row['work_before']==row['work_after']))

    def test_real_fresh_process_exact_continuation_and_tampered_save(self):
        runtime=self.initial()
        list(runtime.iter_run(2,1)); saved=runtime.checkpoint()
        with tempfile.TemporaryDirectory() as tmp:
            report=self.e.fresh_process_resume(runtime,self.manifest,Path(tmp)/'resume',decisions=2,seconds=3,timeout=30)
        self.assertTrue(report['exact'])
        self.assertNotEqual(report['parent_pid'],report['child_pid'])
        self.assertEqual(len(set(report['child_pids'])),2)
        self.assertNotIn(report['parent_pid'],report['child_pids'])
        self.assertEqual(saved,runtime.checkpoint())
        broken=deepcopy(saved); broken['source']='tampered'
        with self.assertRaises(ValueError): type(runtime).restore(broken,self.scorer)

    def test_public_small_blind_run_saves_bound_trace_and_checkpoints(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            root=Path(tmp)/'blind'
            report=self.e.evaluate(self.manifest,root,seeds=(98000,),population=2,decisions=2,seconds=2,
                                   wall_seconds=30,forecast_limit=0)
            self.assertFalse(report['complete_seed_set'])
            self.assertFalse(report['acceptance_claim'])
            for item in report['results'][0]['artifacts'].values():
                self.assertEqual(self.e.course.sha(root/item['path']),item['sha256'])
            saved=self.e.course.read_gzip(root/'98000-final.json.gz')
            self.assertEqual(saved['model'],self.scorer.identity)
            self.assertEqual(saved['source'],self.scorer.source)

    def test_development_rejects_non_grid_test_artifact_before_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError,'capacities'):
                self.e.develop([self.manifest],Path(tmp)/'never-created',decisions=1,seconds=1)
            self.assertFalse((Path(tmp)/'never-created').exists())

    def test_learned_controls_preserve_prepared_scheduler_and_never_force_response(self):
        with tempfile.TemporaryDirectory() as tmp:
            report=self.e.learned_controls(self.manifest,Path(tmp)/'learned',seeds=(99010,),
                profiles=('teaching_offer','cooperation_accepted'),population=2,decisions=1,wall_seconds=30)
            self.assertFalse(report['natural_success_claim'])
            for row in report['results']:
                self.assertEqual(row['neural_decisions'],row['decisions'])
                self.assertEqual(row['model'],self.scorer.identity)
                self.assertTrue(row['controlled'])
                self.assertGreaterEqual(row['requested_seconds'],row['preparation']['window_seconds'])
                initial=self.e.course.read_gzip(Path(tmp)/'learned'/row['artifacts']['initial']['path'])
                reviews=initial['runtime']['scheduler']['reviews']; now=initial['runtime']['world']['now']
                self.assertEqual(now,reviews[row['preparation']['focus']])
                self.assertTrue(any(t>now for t in reviews.values()))
                self.assertFalse(row['forced_post_t0_responses'])

    def test_actual_dev_npz_calibration_and_rehashed_label_tamper(self):
        from prototype.npc_policy.train_v55 import load_dataset
        c=self.e.course
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); groups=[]; trajectories={}
            for seed in c.SEEDS['dev']:
                runtime,preparation=c.initial(seed,count=2)
                trajectory=c.rollout(runtime,decisions=6,seconds=1,horizon=1,wall_seconds=10)
                trajectory['preparation']=preparation
                trajectory['array_extent']=[len(groups),len(groups)+len(trajectory['groups'])]
                groups.extend(deepcopy(trajectory['groups']))
                name=f'dev-{seed}.json.gz'; c.write_gzip(root/name,trajectory); trajectories[name]=c.sha(root/name)
            data=c.pack(groups); path=root/'dev.npz'; np.savez_compressed(path,**data)
            sources=self.m.bindings(); producer=c.sha(c.__file__)
            freeze=dict(schema='mind-source-freeze/0.5.5',sources=sources,feature_sha256=self.m.feature_sha(),producer_sha256=producer)
            c.write_json(root/'source-freeze.json',freeze)
            meta=dict(schema='mind-dataset/0.5.5',sources=sources,feature_sha256=self.m.feature_sha(),npz_sha256=c.sha(path),
                probability_names=list(self.m.PROBABILITY_NAMES),continuous_names=list(self.m.CONTINUOUS_NAMES),
                continuous_scales=list(self.m.CONTINUOUS_SCALES),provenance=dict(description='Tiny actual-world unit fixture, not a collected training course',
                    worlds=list(c.SEEDS['dev']),trajectories=trajectories,producer_sha256=producer,
                    source_freeze_sha256=c.sha(root/'source-freeze.json')))
            c.write_json(path.with_suffix('.json'),meta); load_dataset(path)
            report=self.e.calibrate(self.manifest,path,root/'calibration',batch_size=2)
            self.assertEqual(report['selected_rows'],len(groups))
            self.assertEqual(report['groups']['natural']['rows'],len(groups))
            self.assertGreater(report['metrics']['elapsed_days']['observed'],0)
            self.assertIn('class_frequency_brier',report['metrics']['failure'])
            self.assertFalse(report['policy_accuracy_claim'])
            original=float(data['x'][0,0]); data['x'][0,0]=original+1
            np.savez_compressed(path,**data); meta['npz_sha256']=c.sha(path); c.write_json(path.with_suffix('.json'),meta)
            with self.assertRaisesRegex(ValueError,'feature/trajectory'):
                self.e.calibrate(self.manifest,path,root/'bad-features')
            data['x'][0,0]=original
            chosen=int(data['offsets'][0]+data['selected'][0])
            data['continuous'][chosen,0]+=10
            np.savez_compressed(path,**data); meta['npz_sha256']=c.sha(path); c.write_json(path.with_suffix('.json'),meta)
            with self.assertRaisesRegex(ValueError,'label/trajectory'):
                self.e.calibrate(self.manifest,path,root/'bad-calibration')


if __name__ == '__main__': unittest.main()
