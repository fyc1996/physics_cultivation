"""Small CPU contract tests; never launch collection, training or evaluation jobs."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO

import numpy as np

from prototype.npc_policy import course_v55 as c


class Course55Tests(unittest.TestCase):
    def test_all_profiles_initialize_at_train_dev_and_boundary_seeds(self):
        from prototype.shared_world.social_v55 import SocialWorld
        for seed in (96000, 97000, 96007, 97003):
            for profile in c.PROFILES:
                with self.subTest(seed=seed, profile=profile):
                    runtime, prep = c.initial(seed, profile, count=8)
                    runtime.world.validate()
                    self.assertEqual(prep['prepared_world_sha256'], c.digest(runtime.world.state))
                    rebuilt = SocialWorld(deepcopy(prep['initial_world']))
                    for index, step in enumerate(prep['steps']):
                        if 'advance' in step: rebuilt.advance(step['advance'])
                        else:
                            self.assertEqual(step['at'], rebuilt.state['now'])
                            receipt = rebuilt.command(f'course55.prepare.{index}', step['actor'],
                                                      step['action']['verb'], **step['action']['terms'])
                            self.assertTrue(receipt['accepted'], receipt)
                            self.assertEqual(step['receipt'], receipt)
                    rebuilt.validate()
                    self.assertEqual(runtime.world.state['now'], rebuilt.state['now'])
                    self.assertEqual(runtime.world.state['events'], rebuilt.state['events'])
                    self.assertEqual(runtime.world.state['consumed'], rebuilt.state['consumed'])
                    self.assertEqual(runtime.world.state['information']['input_commits'],
                                     rebuilt.state['information']['input_commits'])

    def test_growth_preparation_uses_held_materials_at_all_reserved_seeds(self):
        from prototype.shared_world.mind_runtime_v55 import current_work
        for seed in c.SEEDS['train']+c.SEEDS['dev']:
            with self.subTest(seed=seed):
                runtime, prep = c.initial(seed, 'legacy_growth', count=8)
                command = prep['commands'][0]
                self.assertEqual('start_with_lots', command['action']['verb'])
                self.assertEqual(prep['focus'], command['actor'])
                selected = command['action']['terms']['inputs']
                self.assertEqual(4, sum(r['quantity'] for r in selected))
                for row in selected:
                    original = prep['initial_world']['lots'][row['lot']]
                    self.assertEqual(prep['focus'], original['owner'])
                    self.assertGreaterEqual(original['quantity'], row['quantity'])
                work = current_work(runtime.world.observe(prep['focus']))
                self.assertEqual(30*c.DAY, work['due']-runtime.world.state['now'])
                self.assertEqual(30*c.DAY+1, prep['window_seconds'])
                self.assertEqual(work['due'], prep['focus_work']['due'])
                runtime.world.validate()

    def test_growth_window_and_labels_respect_real_first_phase_boundary(self):
        runtime, prep = c.initial(96000, 'legacy_growth', count=8)
        before = runtime.context(prep['focus'])['observation']
        due = prep['focus_work']['due']
        runtime.world.advance(due-runtime.world.state['now']-1)
        self.assertEqual('settling', runtime.world.observe(prep['focus'])['attempt']['phase'])
        runtime.world.advance(1)
        after = runtime.context(prep['focus'])['observation']
        self.assertEqual('condensing', after['attempt']['phase'])
        self.assertEqual(due+5*c.DAY, after['attempt']['due'])
        goal = dict(id='growth', objective='growth.advance', baseline=.15,
                    desired_state=dict(predicate='growth.advance', target=1))
        self.assertAlmostEqual(.15, c._predicate(goal, before))
        self.assertAlmostEqual(.45, c._predicate(goal, after))
        result = c.labels(before, after, goal, {}, horizon=prep['window_seconds']-1)
        self.assertEqual([0, 0], result['probability'])
        self.assertTrue(result['return_mask'])
        self.assertGreater(result['continuous'][5], 0)
        runtime.world.validate()

    def test_three_branches_include_independent_wait_and_actual_roots(self):
        runtime, _ = c.initial(96000, 'teaching_accepted', count=2)
        plans, missing = c.branch_roots(runtime.checkpoint(), runtime.scorer, 'teaching_accepted', 3)
        self.assertIsNone(missing)
        self.assertEqual(3, len(plans))
        self.assertEqual({}, plans[0])
        self.assertEqual('wait', plans[1]['root_action']['verb'])
        self.assertEqual('society_work', plans[2]['root_action']['verb'])

    def test_wait_horizon_tracks_later_actual_start(self):
        runtime, _ = c.initial(96000, 'teaching_accepted', count=2)
        before = runtime.world.observe('actor.0')
        agreement = before['society']['agreements'][0]['id']
        runtime.world.advance(300)
        receipt = runtime.world.command('test.delayed.start', 'actor.0', 'society_work', agreement=agreement)
        self.assertTrue(receipt['accepted'])
        group = dict(before=before, goal=dict(objective='learning.skill'), work_after=None,
                     execution=dict(action=dict(verb='wait', terms=dict(seconds=60)), receipt=None))
        horizon, due = c.outcome_horizon(group, runtime.world.observe('actor.0'), 1)
        self.assertEqual(2100, horizon)
        self.assertEqual(before['at']+2100, due)

    def test_actual_work_deadline_overrides_short_declared_horizon(self):
        runtime, _ = c.initial(96000, 'teaching_accepted', count=2)
        branch = c.collect_branch(runtime.checkpoint(), runtime.scorer,
                                  root_goal='learning.skill', root_verb='society_work',
                                  decisions=8, seconds=1, horizon=1)
        root = branch['groups'][0]
        self.assertEqual(1800, root['censor']['horizon_seconds'])
        self.assertEqual('actual_work_due', root['censor']['horizon_source'])
        self.assertFalse(root['return_mask'])
        self.assertEqual([False, False], root['probability_mask'])
        self.assertTrue(c.replay(branch)['exact'])

    def test_actual_teaching_and_cooperation_roots_reach_real_outputs(self):
        for kind, objective, duration in (('teaching', 'learning.skill', 1800),
                                           ('cooperation', 'cooperation.produce', 600)):
            with self.subTest(kind=kind):
                runtime, _ = c.initial(96000, kind+'_accepted', count=2)
                branch = c.collect_branch(runtime.checkpoint(), runtime.scorer,
                                          root_goal=objective, root_verb='society_work',
                                          decisions=64, seconds=duration+1, horizon=duration)
                root = branch['groups'][0]
                self.assertEqual([1, 0], root['probability'])
                self.assertEqual([True, True], root['probability_mask'])
                self.assertTrue(root['return_mask'])
                view = branch['endviews']['actor.0']
                if kind == 'teaching': self.assertIn('proc.binder', view['society']['skills'])
                else:
                    outputs = view['society']['agreements'][0]['outputs']
                    self.assertEqual(2, sum(o['quantity'] for o in outputs if o['owner'] == 'actor.0'))
                    self.assertEqual(4, sum(o['quantity'] for o in outputs))
                self.assertTrue(c.replay(branch)['exact'])

    def test_tiny_prepare_cli_loader_and_effective_strata(self):
        from prototype.npc_policy.train_v55 import load_dataset
        real_pack = c.pack
        def check_retained_matrices(groups):
            for group in groups:
                for key in ('x', 'goal_x'):
                    self.assertIsInstance(group[key], np.ndarray)
                    self.assertEqual(np.dtype(np.float32), group[key].dtype)
            return real_pack(groups)
        with tempfile.TemporaryDirectory(dir=c.ROOT) as tmp, redirect_stdout(StringIO()):
            output = Path(tmp)/'course'
            with patch.object(c, 'pack', side_effect=check_retained_matrices):
                result = c.prepare(output, train_seeds=[96000], dev_seeds=[97000], count=2,
                                   profiles=('natural', 'teaching_accepted'), branches=3,
                                   decisions=1, seconds=1)
            self.assertEqual(4, result['splits']['train']['trajectories'])
            data, meta, _ = load_dataset(output/'train.npz')
            self.assertEqual(4, len(data['selected']))
            self.assertEqual(np.dtype(np.float32), data['x'].dtype)
            self.assertEqual(np.dtype(np.float32), data['goal_x'].dtype)
            effective = meta['provenance']['effective_coverage']
            self.assertEqual(1, effective['natural']['groups'])
            self.assertEqual(3, effective['controlled']['groups'])
            self.assertEqual(0, effective['controlled']['returns_observed'])
            self.assertGreaterEqual(effective['controlled']['actions']['society_work'], 1)
            self.assertNotIn('SocietyWorkStarted', meta['provenance']['natural_occurrences'])
            self.assertGreaterEqual(meta['provenance']['controlled_occurrences']['SocietyWorkStarted'], 1)
            c.main(['verify', '--dataset', str(output/'train.npz')])

    def test_replay_rejects_forged_outcome(self):
        runtime, _ = c.initial(96000, 'natural', count=2)
        branch = c.collect_branch(runtime.checkpoint(), runtime.scorer, decisions=1, seconds=1)
        branch['groups'][0]['returns'] += 1
        with self.assertRaisesRegex(AssertionError, 'label'):
            c.replay(branch)

    def test_sampling_cursor_is_replayable_and_person_specific(self):
        behavior = c.BootstrapBehavior(96000)
        x = np.zeros((12, 504), np.float32)
        behavior.begin_decision('actor.0', 0)
        first = behavior.score(x)
        behavior.begin_decision('actor.0', 0)
        np.testing.assert_array_equal(first, behavior.score(x))
        samples = []
        for cursor in range(20):
            behavior.begin_decision('actor.0', cursor)
            samples.append(int(np.argmax(behavior.score(x))))
        self.assertGreater(len(set(samples)), 1)
        root = c.RootBehavior(behavior, 0, 0)
        root.begin_decision('actor.1', 7)
        self.assertEqual(dict(actor='actor.1', cursor=7), behavior.decision_key)

    def test_neural_behavior_samples_actual_logits_without_teacher_bias(self):
        from prototype.npc_policy import model_v55 as model
        from prototype.npc_policy.train_v55 import write_checkpoint
        with tempfile.TemporaryDirectory(dir=c.ROOT) as tmp:
            net = model.Model(width=16)
            path = write_checkpoint(net, tmp, dict(dataset_sha256='unit', dataset_metadata_sha256='unit'))
            behavior = c.NeuralBehavior(path, 96000)
            behavior.begin_decision('actor.0', 4)
            x = np.zeros((4, 504), np.float32); x[:, 472+23] = 1; x[0, 472+27] = 1
            expected = c.softmax(behavior.scorer.score(x))
            picked = int(np.argmax(behavior.score(x)))
            np.testing.assert_allclose(expected, behavior.action_p)
            self.assertAlmostEqual(np.log(expected[picked]), behavior.action_logp)
            gx = np.zeros((3, 32), np.float32)
            expected_goals = c.softmax(behavior.scorer.score_goals(gx))
            behavior.score_goals(gx)
            np.testing.assert_allclose(expected_goals, behavior.goal_p)
            runtime, _ = c.initial(96000, 'natural', count=2, scorer=behavior)
            branch = c.collect_branch(runtime.checkpoint(), behavior, decisions=2, seconds=2)
            self.assertTrue(c.replay(branch)['exact'])
            self.assertEqual(c.sha(path), behavior.provenance['manifest_sha256'])
            from prototype.npc_policy.train_v55 import load_dataset
            with redirect_stdout(StringIO()):
                output = Path(tmp)/'neural-course'
                c.prepare(output, train_seeds=[96000], dev_seeds=[97000], count=2,
                          profiles=('natural', 'cooperation_accepted'), branches=1,
                          decisions=1, seconds=1, behavior_manifest=path)
                data, meta, _ = load_dataset(output/'train.npz')
                self.assertEqual(c.sha(path), meta['provenance']['behavior']['manifest_sha256'])
                self.assertEqual('SAMPLED_NEURAL_INDIVIDUAL_MIND_V55', meta['provenance']['behavior']['source'])
                self.assertEqual(1, meta['provenance']['effective_coverage']['controlled']['actions']['society_work'])
                self.assertLess(data['behavior_logp'][0], 0)
                self.assertEqual(0., data['behavior_logp'][1])
                c.main(['verify', '--dataset', str(output/'train.npz')])

    def test_actual_command_profiles_leave_focus_choice_unexecuted(self):
        for kind, duration in (('teaching', 1800), ('cooperation', 600)):
            for stage in ('offer', 'accepted'):
                with self.subTest(kind=kind, stage=stage):
                    runtime, prep = c.initial(96000, kind+'_'+stage, count=2)
                    cached = deepcopy(runtime.world.state['actors']['actor.0']['K'])
                    view = runtime.world.observe('actor.0')
                    self.assertEqual([], view['society']['jobs'])
                    self.assertTrue(prep['controlled'])
                    self.assertTrue(all(r['receipt']['accepted'] for r in prep['commands']))
                    if stage == 'offer':
                        self.assertEqual('actor.0', view['society']['proposals'][0]['to'])
                        self.assertEqual([], view['society']['agreements'])
                    else:
                        agreement = view['society']['agreements'][0]
                        self.assertEqual(['actor.1'], agreement['ready'])
                        self.assertIsNone(agreement['due'])
                        self.assertEqual(duration, agreement['terms']['seconds'])
                    self.assertEqual(cached['version']+1, view['version'])
                    self.assertEqual({k: v for k, v in cached.items() if k != 'version'},
                                     {k: v for k, v in view.items() if k != 'version'})

    def test_paired_roots_share_goal_candidates_and_force_actual_work(self):
        runtime, _ = c.initial(96000, 'teaching_accepted', count=2)
        saved = runtime.checkpoint()
        wait, work = c.collect_pair(saved, c.BootstrapBehavior(96000),
                                    root_goal='learning.skill', root_verb='society_work',
                                    decisions=1, seconds=1801, horizon=1800)
        a, b = wait['groups'][0], work['groups'][0]
        self.assertEqual(a['goal']['id'], b['goal']['id'])
        self.assertEqual(a['x'], b['x'])
        self.assertEqual('wait', a['execution']['action']['verb'])
        self.assertEqual('society_work', b['execution']['action']['verb'])
        self.assertTrue(b['execution']['receipt']['accepted'])
        self.assertEqual('controlled_intervention', work['branch']['stratum'])
        self.assertEqual(0., b['behavior_logp'])
        self.assertEqual(0., b['goal_behavior_logp'])
        self.assertFalse(b['return_mask'])  # Decision cap did not advance 1800 seconds.
        self.assertEqual(b['before']['at']+1800, b['censor']['work_due'])
        self.assertTrue(c.replay(work)['exact'])
        self.assertEqual(saved, runtime.checkpoint())

    def test_offer_root_accepts_and_continuation_is_independent(self):
        runtime, _ = c.initial(96001, 'cooperation_offer', count=2)
        branch = c.collect_branch(runtime.checkpoint(), c.BootstrapBehavior(96001),
                                  root_goal='cooperation.produce', root_verb='accept',
                                  decisions=3, seconds=601, horizon=600)
        root = branch['groups'][0]
        self.assertEqual('accept', root['execution']['action']['terms']['decision'])
        self.assertTrue(root['execution']['receipt']['accepted'])
        self.assertEqual(0., root['behavior_logp'])
        self.assertTrue(all(g['behavior_logp'] < 0 for g in branch['groups'][1:]))
        self.assertTrue(c.replay(branch)['exact'])
        self.assertFalse(any(e['action']['verb'] == 'society_work'
                             for e in branch['executions'][:1]))

    def test_effective_coverage_counts_observed_labels_only(self):
        group = dict(goal=dict(objective='learning.skill'),
                     execution=dict(action=dict(verb='wait'), receipt=None),
                     probability=[1, 0], probability_mask=[False, True],
                     continuous=[3.]*8, continuous_mask=[False]*8,
                     returns=8., return_mask=False)
        coverage = c.effective_coverage([group])
        self.assertEqual([0, 1], coverage['probability_observed'])
        self.assertEqual([0, 0], coverage['probability_positive'])
        self.assertEqual([0]*8, coverage['continuous_observed'])
        self.assertEqual(0, coverage['returns_observed'])

    def test_seed_partitions_are_finite_disjoint_and_exclude_evaluation(self):
        c.check_splits({'train': [96000], 'dev': [97000]})
        for splits in ({'train': [96000], 'dev': [96000]},
                       {'train': [96000, 96000], 'dev': [97000]},
                       {'train': [98000], 'dev': [97000]}):
            with self.assertRaises(ValueError): c.check_splits(splits)

    def test_pack_preserves_all_offers_and_selected_only_masks(self):
        group = dict(x=np.zeros((3, 504)), selected=1, behavior_logp=-.7,
                     goal_x=np.zeros((2, 32)), goal_selected=0, goal_behavior_logp=-.3,
                     probability=[1, 0], probability_mask=[True, False],
                     continuous=list(range(8)), continuous_mask=[True]*8,
                     returns=2., return_mask=True)
        data = c.pack([group, group])
        np.testing.assert_array_equal(data['offsets'], [0, 3, 6])
        np.testing.assert_array_equal(data['goal_offsets'], [0, 2, 4])
        np.testing.assert_array_equal(data['selected'], [1, 1])
        self.assertFalse(data['probability_mask'][[0, 2, 3, 5]].any())
        self.assertFalse(data['continuous_mask'][[0, 2, 3, 5]].any())
        np.testing.assert_array_equal(data['goal_returns'], data['returns'])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'dataset.npz'; np.savez_compressed(path, **data)
            with np.load(path, allow_pickle=False) as saved:
                self.assertEqual((6, 504), saved['x'].shape)

    def test_unfinished_is_censored_and_money_uses_actual_debt(self):
        before = dict(actor='actor.0', at=0, self=dict(money=10, alive=True, control=0),
                      inventory=[], continuation={}, practice={}, society={},
                      interactions=dict(obligations=[]))
        after = deepcopy(before); after['at'] = 60; after['self']['money'] += 3
        after['interactions']['obligations'] = [dict(id='loan', kind='loan', debtor='actor.0', remaining=3)]
        goal = dict(id='money', objective='resources.money', baseline=10,
                    desired_state=dict(predicate='resources.money', target=20))
        result = c.labels(before, after, goal, {}, horizon=86400)
        self.assertEqual(0, result['continuous'][0])
        self.assertFalse(any(result['probability_mask']))
        self.assertFalse(result['return_mask'])
        self.assertFalse(any(result['continuous_mask']))
        after['at'] = 86400
        result = c.labels(before, after, goal, {}, horizon=86400)
        self.assertTrue(result['return_mask'])
        self.assertEqual([0, 0], result['probability'])

    def test_bootstrap_distribution_and_forced_root_have_exact_logp(self):
        behavior = c.BootstrapBehavior(101000)
        gx = np.zeros((3, 32), np.float32)
        scores = behavior.score_goals(gx)
        selected = int(np.argmax(scores))
        self.assertAlmostEqual(np.exp(behavior.goal_logp), behavior.goal_p[selected])
        forced = c.RootBehavior(behavior, goal_index=2, action_index=1)
        self.assertEqual(2, int(np.argmax(forced.score_goals(gx))))
        self.assertEqual(0., forced.goal_logp)
        x = np.zeros((4, 504), np.float32)
        self.assertEqual(1, int(np.argmax(forced.score(x))))
        self.assertEqual(0., forced.action_logp)
        forced.score_goals(gx)
        self.assertEqual(behavior.goal_logp, forced.goal_logp)

    def test_real_teaching_branch_advances_and_replays_checkpoint(self):
        runtime, preparation = c.initial(101000, 'teaching')
        self.assertTrue(preparation['commands'])
        self.assertTrue(all(r['receipt']['accepted'] for r in preparation['commands']))
        saved = runtime.checkpoint()
        branch = c.collect_branch(saved, c.BootstrapBehavior(101000), decisions=64,
                                  seconds=1801, horizon=1800, root_goal='learning.skill', root_verb='wait')
        self.assertGreaterEqual(branch['elapsed_seconds'], 1800)
        self.assertIn('proc.binder', branch['endviews']['actor.0']['society']['skills'])
        self.assertTrue(any(g['probability'][0] and g['probability_mask'][0] for g in branch['groups']))
        self.assertEqual(saved, runtime.checkpoint())
        self.assertTrue(c.replay(branch)['exact'])
        # Trainer's actual validator, when available, must accept our ragged arrays.
        data = c.pack(branch['groups'])
        self.assertGreater(data['probability_mask'].sum(), 0)

    def test_probability_and_continuous_metrics_include_zero_baseline(self):
        from prototype.shared_world.tools.evaluate_mind_v55 import prediction_metrics
        result = prediction_metrics(np.array([[.8, .2]+[1.]*8]),
                                    np.array([[1., 0.]+[2.]*8]), np.ones((1, 10), bool))
        self.assertAlmostEqual(.04, result['goal_completed']['model_brier'])
        self.assertEqual(1., result['goal_completed']['zero_brier'])
        self.assertEqual(4., result['net_assets']['zero_mse'])


if __name__ == '__main__': unittest.main()
