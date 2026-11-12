"""Task3 contract tests; analytic fixtures, never a collected training course."""
from copy import deepcopy
from contextlib import contextmanager
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings

import numpy as np
import torch


ROOT = Path(__file__).resolve().parents[3]


def view(cash=10, debts=(), at=0, theory=0):
    return dict(actor='actor.0', at=at,
                self=dict(id='actor.0', money=cash, control=10, mana=10),
                inventory=[], continuation=dict(theory_seconds=theory, required_theory_seconds=100),
                practice=dict(progress_seconds=0, required_practice_seconds=100),
                interactions=dict(obligations=list(debts)))


def loan(remaining, key='loan.1', **extra):
    return dict(id=key, debtor='actor.0', creditor='actor.1', kind='loan',
                remaining=remaining, **extra)


def check_continuous_head_scaling(testcase, model, device):
    """One normalized unit must give equal head gradients across raw-unit scales."""
    from prototype.npc_policy.model_v55 import CONTINUOUS_SCALES
    from prototype.npc_policy.learning_v55 import scaled_regression
    with torch.no_grad():
        model.continuous_head.weight.zero_(); model.continuous_head.bias.zero_()
    model.zero_grad(set_to_none=True)
    x = torch.zeros(2, 504, device=device)
    prediction = model.parts(x)[1]['continuous']
    scale = torch.tensor(CONTINUOUS_SCALES, device=device)
    target = torch.stack((scale, torch.full_like(scale, float('nan'))))
    observed = torch.tensor([[True]*8, [False]*8], device=device)
    loss = scaled_regression(prediction, target, observed)
    loss.backward()
    testcase.assertAlmostEqual(float(loss.detach().cpu()), 1., places=6)
    # 8 equally weighted heads, d((z-1)^2)/dz / 8 == -0.25.
    torch.testing.assert_close(model.continuous_head.bias.grad.cpu(), torch.full((8,), -.25),
                               rtol=1e-6, atol=1e-7)
    weight_gradient = model.continuous_head.weight.grad.detach().cpu()
    torch.testing.assert_close(weight_gradient, weight_gradient[:1].expand_as(weight_gradient),
                               rtol=1e-6, atol=1e-7)
    testcase.assertGreater(float(weight_gradient.abs().max()), 0)
    with torch.no_grad():
        model.continuous_head.bias.fill_(.5)
        raw = model.parts(x)[1]['continuous'].cpu()
    torch.testing.assert_close(raw, (.5*scale.cpu()).expand(2, -1), rtol=1e-6, atol=1e-7)
    model.zero_grad(set_to_none=True)


class Model55Tests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec('prototype.npc_policy.model_v55'),
                             'Task3 requires a v55 inherited model')
        torch.set_num_threads(1)

    def test_selected_parent_and_zero_residual_preserve_all_408_inputs(self):
        from prototype.npc_policy.model_v55 import Model, PARENT, selected_parent
        model = Model()
        parent, metadata = selected_parent()
        self.assertIn('context64-seed616', str(PARENT))
        self.assertEqual(metadata['parent_checkpoint_sha256'],
                         '8370cdd4454b5f5c1db8fe9f425dfb305d46205d04e64b43354b8ead40e7166f')
        x = torch.randn(7, 504)
        x[:, 344] = torch.tensor([0, 1, 0, 1, 0, 1, 1])
        with torch.no_grad():
            torch.testing.assert_close(model(x), parent(x[:, :408]), rtol=0, atol=0)
        for key, value in parent.state_dict().items():
            torch.testing.assert_close(model.parent.state_dict()[key], value, rtol=0, atol=0)
        self.assertTrue(all(not p.requires_grad for p in model.parent.parameters()))

    def test_goal_ranking_and_new_encoders_are_sensitive(self):
        from prototype.npc_policy.model_v55 import Model
        torch.manual_seed(55)
        model = Model()
        goals = torch.stack((torch.zeros(32), torch.ones(32)))
        self.assertNotEqual(*model.score_goals(goals).detach().tolist())
        # Zero residual startup must not permanently disconnect the encoders.
        with torch.no_grad():
            model.route_head.weight.fill_(.1)
        x = torch.zeros(2, 504)
        for start in (408, 440, 472):
            y = x.clone(); y[1, start:start+32] = 1
            self.assertNotEqual(*model(y).detach().tolist())

    def test_state_value_does_not_depend_on_candidate_action_or_object(self):
        from prototype.npc_policy.model_v55 import Model
        model = Model(); x = torch.randn(2, 504)
        x[1, 280:344] = x[0, 280:344]
        info = model.parts(x)[1]
        # Identical encoder rows can differ by one FP32 ULP in the final GEMM.
        torch.testing.assert_close(info['value'][0], info['value'][1], rtol=1e-6, atol=1e-7)
        self.assertEqual(set(info['factors']), {'route', 'object', 'terms'})

    def test_normalized_continuous_head_has_equal_gradients_and_raw_unit_outputs(self):
        from prototype.npc_policy.model_v55 import Model
        check_continuous_head_scaling(self, Model(width=16), torch.device('cpu'))

    def test_sources_bind_behavior_but_exclude_outputs(self):
        from prototype.npc_policy.model_v55 import SOURCE_FILES, bindings, sha
        for name in ('mind', 'policy', 'goals', 'choices', 'learning', 'train', 'course'):
            self.assertIn(f'prototype/npc_policy/{name}_v55.py', SOURCE_FILES)
        for name in ('social', 'mind_runtime'):
            self.assertIn(f'prototype/shared_world/{name}_v55.py', SOURCE_FILES)
        self.assertFalse(any('report' in p or 'checkpoints/' in p for p in SOURCE_FILES))
        producer = 'prototype/npc_policy/course_v55.py'
        self.assertEqual(bindings()[producer], sha(producer))

    def test_actual_policy_encoding_and_source_bound_scorer_choose(self):
        from prototype.shared_world.social_v55 import SocialWorld
        from prototype.shared_world.mind_runtime_v55 import MindRuntime
        from prototype.npc_policy.policy_v55 import Teacher, options, encode, choose
        from prototype.npc_policy.model_v55 import Model, Scorer, bindings
        from prototype.npc_policy.train_v55 import write_checkpoint
        world = SocialWorld.fixture(count=4, seed=55)
        runtime = MindRuntime(world, Teacher())
        context = runtime.context('actor.0'); mind = runtime.minds['actor.0']; mind.observe(context)
        rows, _ = options(context, mind, new_interactions=False)
        x = encode(context, mind, rows)
        self.assertEqual(x.shape, (len(rows), 504))
        self.assertGreater(len(rows), 1)
        sources = bindings()
        self.assertTrue(all(p in sources for p in ('prototype/npc_policy/policy_v55.py',
                                                  'prototype/shared_world/social_v55.py')))
        self.assertFalse(any('/reports/' in p or '/checkpoints/' in p or '/datasets/' in p for p in sources))
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            path = write_checkpoint(Model(width=16), tmp,
                                    dict(dataset_sha256='untrained-integration-fixture', dataset_metadata_sha256='fixture'))
            scorer = Scorer(path)
            with torch.no_grad():
                expected = scorer.model.parent(torch.from_numpy(x[:, :408])).numpy()
            np.testing.assert_array_equal(scorer.score(x), expected)
            selected, trace = choose(context, mind, scorer, new_interactions=False)
            self.assertEqual(selected['goal_id'], trace[0]['selected_goal'])
            self.assertEqual('personal_goal', trace[0]['stage'])
            self.assertEqual(len(scorer.identity), 64)

    def test_untrained_checkpoint_roundtrip_and_identity_rejection(self):
        from prototype.npc_policy import model_v55 as module
        from prototype.npc_policy.train_v55 import write_checkpoint
        # Integration modules are owned by other workers; substitute only their identity.
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp, \
                patch.object(module, 'bindings', return_value={'test-source': 'identity'}), \
                patch.object(module, 'feature_sha', return_value='test-feature'):
            model = module.Model()
            with torch.no_grad():
                model.continuous_head.weight.zero_(); model.continuous_head.bias.fill_(.5)
            metadata = dict(dataset_sha256='test-npz', dataset_metadata_sha256='test-json')
            path = write_checkpoint(model, tmp, metadata)
            scorer = module.Scorer(path)
            x = np.zeros((3, 504), np.float32)
            scores, info = scorer.evaluate(x)
            np.testing.assert_array_equal(scores, scorer.score(x))
            np.testing.assert_array_equal(scorer.score_goals(np.zeros((0, 32))), np.empty(0))
            self.assertEqual(info['outcomes'].shape, (3, 10))
            np.testing.assert_allclose(info['outcomes'][:, 2:],
                                       np.broadcast_to(.5*np.asarray(module.CONTINUOUS_SCALES), (3, 8)),
                                       rtol=1e-6, atol=1e-7)
            self.assertTrue(((info['outcomes'][:, :2] >= 0) & (info['outcomes'][:, :2] <= 1)).all())
            for invalid in (np.zeros((3, 408)), np.full((1, 504), np.nan)):
                with self.assertRaises(ValueError): scorer.score(invalid)
            data = json.loads(Path(path).read_text(encoding='utf-8'))
            data['parent_checkpoint_sha256'] = 'wrong'
            Path(path).write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError): module.Scorer(path)

    def test_embedded_parent_cannot_change_even_with_updated_checkpoint_hash(self):
        from prototype.npc_policy import model_v55 as module
        from prototype.npc_policy.train_v55 import write_checkpoint
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp, \
                patch.object(module, 'bindings', return_value={'test-source': 'identity'}), \
                patch.object(module, 'feature_sha', return_value='test-feature'):
            path = write_checkpoint(module.Model(width=16), tmp,
                                    dict(dataset_sha256='npz', dataset_metadata_sha256='json'))
            meta = json.loads(path.read_text(encoding='utf-8'))
            weights = path.parent / meta['checkpoint']
            payload = torch.load(weights, weights_only=True)
            key = next(k for k in payload['state_dict'] if k.startswith('parent.'))
            payload['state_dict'][key].add_(1)
            torch.save(payload, weights)
            meta['checkpoint_sha256'] = module.sha(weights)
            path.write_text(json.dumps(meta), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'frozen parent'):
                module.Scorer(path)


class Learning55Tests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec('prototype.npc_policy.learning_v55'),
                             'Task3 requires a v55 objective')

    def test_net_assets_only_counts_own_actual_debt(self):
        from prototype.npc_policy.learning_v55 import net_assets
        debts = [loan(3), loan(7, key='credit', debtor_override='unused')]
        debts[1]['debtor'] = 'actor.1'
        debts += [dict(id='fee', kind='service', debtor='actor.0', remaining=9,
                       status='working', completed_at=None)]
        self.assertEqual(net_assets(view(20, debts)), 17)
        debts[-1]['completed_at'] = 1
        self.assertEqual(net_assets(view(20, debts)), 8)

    def test_borrow_repay_cycle_has_zero_reward_and_time_cost(self):
        from prototype.npc_policy.learning_v55 import utility
        before, borrowed, repaid = view(10), view(15, [loan(5)]), view(10, [loan(0)])
        rewards = utility(before, borrowed, [], []) + utility(borrowed, repaid, [], [])
        self.assertAlmostEqual(rewards, 0)
        repaid['at'] = 86400
        self.assertLess(utility(before, borrowed, [], []) + utility(borrowed, repaid, [], []), 0)

    def test_new_repayment_goal_cannot_add_a_cycle_bonus(self):
        from prototype.npc_policy.learning_v55 import utility
        before, borrowed, repaid = view(10), view(15, [loan(5)]), view(10, [loan(0)])
        goal = dict(id='new-debt-goal', objective='agreement.resolve', baseline=-5,
                    desired_state=dict(predicate='agreement.resolve', target=0), progress=0)
        closed = dict(goal, progress=1, status='completed')
        self.assertAlmostEqual(utility(before, borrowed, [], [goal]) +
                               utility(borrowed, repaid, [goal], [closed]), 0)

    def test_useful_actual_progress_and_existing_responsibility_rewarded(self):
        from prototype.npc_policy.learning_v55 import utility
        goal = dict(id='learn', objective='learning.theory', progress=0, status='active')
        self.assertGreater(utility(view(theory=0), view(theory=40), [goal], [goal]), 0)
        # Repayment preserves net assets but reduces an already owed responsibility.
        self.assertGreater(utility(view(10, [loan(5)]), view(5, [loan(0)]), [], []), 0)

    def test_goal_status_events_and_new_goal_cannot_invent_progress(self):
        from prototype.npc_policy.learning_v55 import utility
        goal = dict(id='g', objective='learning.theory', progress=0, status='active')
        fake = dict(goal, progress=1, status='completed', completion_evidence=['accepted'])
        a, b = view(), view()
        b['interactions']['events'] = [dict(kind='SocialRepaid')] * 20
        self.assertEqual(utility(a, b, [goal], [fake]), 0)
        self.assertEqual(utility(a, b, [], [fake]), 0)

    def test_cooperation_requires_own_delivered_output_not_completion_count(self):
        from prototype.npc_policy.learning_v55 import utility
        before = view(); before['society'] = dict(agreements=[])
        goal = dict(id='produce', objective='cooperation.produce', baseline=0,
                    desired_state=dict(predicate='cooperation.produce', target=2))
        after = deepcopy(before)
        after['society']['agreements'] = [dict(kind='cooperation', status='completed', outputs=[])] * 20
        self.assertEqual(utility(before, after, [goal], [goal]), 0)
        after['inventory'] = [dict(id='gift', item='res.rice', quantity=42)]
        self.assertEqual(utility(before, after, [goal], [goal]), 0)
        after['society']['agreements'] = [dict(kind='cooperation', status='completed', outputs=[
            dict(owner='actor.0', lot='made', quantity=2)])]
        after['inventory'] = [dict(id='made', item='res.compost', quantity=2)]
        self.assertGreater(utility(before, after, [goal], [goal]), 0)

    def test_cooperative_progress_is_owned_output_lot_holdings_in_quantity_units(self):
        from prototype.npc_policy.learning_v55 import goal_progress
        before = view(); before['society'] = dict(agreements=[])
        goal = dict(id='produce', objective='cooperation.produce', baseline=0,
                    desired_state=dict(predicate='cooperation.produce', target=4))
        after = deepcopy(before)
        agreement = dict(kind='cooperation', status='completed', outputs=[
            dict(owner='actor.0', lot='own-output', quantity=4),
            dict(owner='actor.1', lot='other-output', quantity=20)])
        after['society']['agreements'] = [agreement, deepcopy(agreement)]
        after['inventory'] = [dict(id='own-output', item='res.compost', quantity=3),
                              dict(id='other-output', item='res.compost', quantity=20),
                              dict(id='unrelated', item='res.compost', quantity=100)]
        self.assertEqual(goal_progress(before, after, [goal]), .75)
        after['inventory'][0]['quantity'] = 1
        self.assertEqual(goal_progress(before, after, [goal]), .25)
        after['inventory'] = after['inventory'][1:]
        self.assertEqual(goal_progress(before, after, [goal]), 0)

    def test_actual_organization_membership_and_leaving_cancel(self):
        from prototype.npc_policy.learning_v55 import utility
        before = view(); before['society'] = dict(organizations=[dict(id='guild', member=False)])
        after = deepcopy(before); after['society']['organizations'][0]['member'] = True
        goal = dict(id='belong', objective='organization.belong', baseline=0,
                    desired_state=dict(predicate='organization.belong', target=1))
        self.assertGreater(utility(before, after, [goal], [goal]), 0)
        self.assertAlmostEqual(utility(before, after, [goal], [goal]) + utility(after, before, [goal], [goal]), 0)

    def test_censored_nan_has_zero_gradient_and_binary_vs_regression_are_distinct(self):
        from prototype.npc_policy.learning_v55 import outcome_loss
        logits = torch.zeros(3, 2, requires_grad=True)
        values = torch.zeros(3, 8, requires_grad=True)
        probability = torch.tensor([[1., 0.], [0., 1.], [float('nan'), float('nan')]])
        continuous = torch.zeros(3, 8); continuous[0, 0] = 40; continuous[2] = float('nan')
        pm = torch.tensor([[True, True], [True, True], [False, False]])
        cm = pm[:, :1].expand(3, 8)
        loss, parts = outcome_loss(logits, values, probability, continuous, pm, cm)
        loss.backward()
        self.assertTrue(torch.isfinite(loss))
        self.assertAlmostEqual(float(parts['probability']), np.log(2), places=6)
        self.assertGreater(float(parts['continuous']), 0)
        torch.testing.assert_close(logits.grad[2], torch.zeros(2))
        torch.testing.assert_close(values.grad[2], torch.zeros(8))
        self.assertLess(float(logits.grad[0, 0]), 0)
        self.assertLess(float(values.grad[0, 0]), 0)

    def test_bce_balances_rare_positive_and_negative_mass(self):
        from prototype.npc_policy.learning_v55 import balanced_bce
        logits = torch.zeros(4, 1, requires_grad=True)
        loss = balanced_bce(logits, torch.tensor([[1.], [0.], [0.], [0.]]), torch.ones(4, 1, dtype=torch.bool))
        loss.backward()
        self.assertAlmostEqual(float(-logits.grad[0]), float(logits.grad[1:].sum()), places=6)

    def test_bce_is_stable_at_zero_and_saturated_logits(self):
        from prototype.npc_policy.learning_v55 import balanced_bce
        logits = torch.tensor([[-1000.], [0.], [1000.]], requires_grad=True)
        target = torch.tensor([[1.], [1.], [1.]])
        actual = balanced_bce(logits, target, torch.ones_like(target, dtype=torch.bool))
        expected = torch.nn.functional.binary_cross_entropy_with_logits(logits, target)
        torch.testing.assert_close(actual, expected)
        actual.backward()
        torch.testing.assert_close(logits.grad, torch.tensor([[-1./3], [-1./6], [0.]]))

    def test_fully_censored_objective_stays_differentiable_zero(self):
        from prototype.npc_policy.learning_v55 import outcome_loss
        p = torch.randn(2, 2, requires_grad=True); c = torch.randn(2, 8, requires_grad=True)
        loss, _ = outcome_loss(p, c, torch.full_like(p, float('nan')), torch.full_like(c, float('nan')),
                               torch.zeros_like(p, dtype=torch.bool), torch.zeros_like(c, dtype=torch.bool))
        loss.backward(); self.assertEqual(float(loss), 0)
        self.assertEqual(float(p.grad.abs().sum() + c.grad.abs().sum()), 0)

    def test_mixed_censored_policy_rows_have_no_entropy_or_value_gradient(self):
        from prototype.npc_policy.train_v55 import _policy_value
        logits = torch.zeros(2, 3, requires_grad=True)
        baseline = torch.zeros(2, requires_grad=True)
        chosen = torch.tensor([[1., 0., 0.], [0., 1., 0.]])
        # Unequal logits expose entropy gradient on the censored row.
        with torch.no_grad(): logits[1, 0] = 1
        loss, _ = _policy_value(logits, baseline, torch.ones_like(logits), chosen,
                                torch.tensor([1., float('nan')]), torch.tensor([1., 0.]),
                                torch.full((2,), -np.log(3)))
        loss.backward()
        torch.testing.assert_close(logits.grad[1], torch.zeros(3), rtol=0, atol=0)
        self.assertEqual(float(baseline.grad[1]), 0)


class Trainer55Tests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec('prototype.npc_policy.train_v55'),
                             'Task3 requires a reusable trainer')

    def arrays(self):
        return dict(x=np.zeros((3, 504), np.float32), offsets=np.array([0, 3]),
                    selected=np.array([1]), returns=np.array([1.], np.float32),
                    return_mask=np.array([True]), behavior_logp=np.array([-np.log(3)], np.float32),
                    probability=np.full((3, 2), np.nan, np.float32), probability_mask=np.zeros((3, 2), bool),
                    continuous=np.full((3, 8), np.nan, np.float32), continuous_mask=np.zeros((3, 8), bool),
                    goal_x=np.zeros((2, 32), np.float32), goal_offsets=np.array([0, 2]),
                    goal_selected=np.array([0]), goal_returns=np.array([1.], np.float32),
                    goal_return_mask=np.array([True]), goal_behavior_logp=np.array([-np.log(2)], np.float32))

    def test_default_initialization_still_inherits_actual_v54(self):
        from prototype.npc_policy.model_v55 import inherit
        from prototype.npc_policy.train_v55 import initialize_model
        expected, _ = inherit(width=16, seed=55)
        actual, identity = initialize_model(width=16, seed=55)
        self.assertEqual(identity, {})
        for key, value in expected.state_dict().items():
            torch.testing.assert_close(actual.state_dict()[key], value, rtol=0, atol=0)
        self.assertTrue(all(not p.requires_grad for p in actual.parent.parameters()))

    def test_warm_start_copies_all_new_weights_and_records_identity_without_training(self):
        from prototype.npc_policy import model_v55 as module
        from prototype.npc_policy.train_v55 import initialize_model, write_checkpoint
        stage1 = module.Model(width=16)
        with torch.no_grad():
            for i, parameter in enumerate(p for p in stage1.parameters() if p.requires_grad):
                parameter.fill_((i+1)/100.)
        expected = {key: value.clone() for key, value in stage1.state_dict().items()}
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            manifest = write_checkpoint(stage1, tmp,
                                        dict(dataset_sha256='untrained-stage1-fixture', dataset_metadata_sha256='fixture'))
            model, identity = initialize_model(width=16, seed=999, initial_manifest=manifest)
            for key, value in expected.items():
                torch.testing.assert_close(model.state_dict()[key], value, rtol=0, atol=0)
            parent, parent_identity = module.selected_parent()
            self.assertEqual(model.parent_identity, parent_identity)
            for key, value in parent.state_dict().items():
                torch.testing.assert_close(model.parent.state_dict()[key], value, rtol=0, atol=0)
            self.assertTrue(all(not p.requires_grad for p in model.parent.parameters()))
            self.assertEqual(identity, dict(initial_manifest=str(manifest),
                                           initial_manifest_sha256=module.sha(manifest),
                                           initial_checkpoint=str(manifest.parent / 'model.pt'),
                                           initial_checkpoint_sha256=module.sha(manifest.parent / 'model.pt')))
            followup = write_checkpoint(model, Path(tmp) / 'followup',
                                        dict(dataset_sha256='fresh-fixture', dataset_metadata_sha256='fixture', **identity))
            saved = json.loads(followup.read_text(encoding='utf-8'))
            self.assertTrue(all(saved[key] == value for key, value in identity.items()))
            with torch.no_grad():
                model.goal_encoder[0].weight.add_(1)
            torch.testing.assert_close(stage1.goal_encoder[0].weight, expected['goal_encoder.0.weight'], rtol=0, atol=0)

    def test_warm_start_rejects_different_hidden_width_and_changed_sources(self):
        from prototype.npc_policy import model_v55 as module
        from prototype.npc_policy.train_v55 import initialize_model, write_checkpoint
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            manifest = write_checkpoint(module.Model(width=16), tmp,
                                        dict(dataset_sha256='untrained-fixture', dataset_metadata_sha256='fixture'))
            with self.assertRaisesRegex(ValueError, 'hidden width'):
                initialize_model(width=32, seed=55, initial_manifest=manifest)
            metadata = json.loads(manifest.read_text(encoding='utf-8'))
            metadata['sources']['prototype/npc_policy/course_v55.py'] = 'stale-producer'
            metadata['sources_sha256'] = module.identity_sha(metadata['sources'])
            manifest.write_text(json.dumps(metadata), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'sources'):
                initialize_model(width=16, seed=55, initial_manifest=manifest)

    def test_contract_rejects_counterfactual_labels_invalid_selection_and_nan_return(self):
        from prototype.npc_policy.train_v55 import validate_arrays
        arrays = self.arrays(); validate_arrays(arrays)
        for mutate in (lambda d: d['selected'].fill(3),
                       lambda d: d['probability_mask'].__setitem__((0, 0), True),
                       lambda d: d['returns'].fill(np.nan),
                       lambda d: d['behavior_logp'].fill(1),
                       lambda d: d['offsets'].__setitem__(0, 1)):
            invalid = deepcopy(arrays); mutate(invalid)
            with self.assertRaises(ValueError): validate_arrays(invalid)

    def test_observed_cell_checks_and_censored_returns(self):
        from prototype.npc_policy.train_v55 import validate_arrays
        arrays = self.arrays(); arrays['return_mask'][:] = False; arrays['returns'][:] = np.nan
        arrays['goal_return_mask'][:] = False; arrays['goal_returns'][:] = np.nan
        validate_arrays(arrays)
        arrays['probability_mask'][1, 0] = True; arrays['probability'][1, 0] = 2
        with self.assertRaises(ValueError): validate_arrays(arrays)

    def test_npz_json_provenance_and_source_hashes_are_checked(self):
        from prototype.npc_policy.train_v55 import load_dataset
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp, self.dataset_fixture(Path(tmp)) as (path, metadata, _):
            arrays, meta, identity = load_dataset(path)
            self.assertEqual(arrays['x'].shape, (3, 504))
            self.assertEqual(meta, metadata)
            self.assertEqual(identity['dataset_sha256'], metadata['npz_sha256'])
            trace = path.parent / 'actual-trace.json'
            trace.write_text('changed trajectory', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'trajectory hash'):
                load_dataset(path)
            metadata['sources'] = {}
            meta_path = path.with_suffix('.json')
            meta_path.write_text(json.dumps(metadata), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'source/hash'):
                load_dataset(path)

    @contextmanager
    def dataset_fixture(self, root):
        """Match course.prepare's artifact layout without collecting or freezing a course."""
        from prototype.npc_policy import model_v55 as module
        from prototype.npc_policy.train_v55 import DATA_SCHEMA
        path = root / 'dataset.npz'
        np.savez_compressed(path, **self.arrays())
        trace = root / 'actual-trace.json'
        trace.write_text('{"fixture":"contract-only, not a course"}', encoding='utf-8')
        # Test source binding itself separately against the real import closure.
        # Here snapshot identities so another worker's edits cannot mask a tamper case.
        sources = {name: module.sha(name) for name in module.SOURCE_FILES}
        producer_path = module.resolve('prototype/npc_policy/course_v55.py')
        producer = sources['prototype/npc_policy/course_v55.py']
        freeze = dict(schema='mind-source-freeze/0.5.5', sources=sources,
                      feature_sha256=module.feature_sha(), producer_sha256=producer,
                      splits=dict(train=[96000], dev=[97000]), blind_seeds=list(range(98000, 98006)))
        freeze_path = root / 'source-freeze.json'
        freeze_path.write_text(json.dumps(freeze), encoding='utf-8')
        metadata = dict(schema=DATA_SCHEMA, feature_sha256=module.feature_sha(), sources=sources,
                        npz_sha256=module.sha(path), probability_names=list(module.PROBABILITY_NAMES),
                        continuous_names=list(module.CONTINUOUS_NAMES), continuous_scales=list(module.CONTINUOUS_SCALES),
                        provenance=dict(description='Test fixture only', trajectories={trace.name: module.sha(trace)},
                                        source_freeze_sha256=module.sha(freeze_path), producer_sha256=producer))
        path.with_suffix('.json').write_text(json.dumps(metadata), encoding='utf-8')
        original_sha = module.sha
        def fixture_sha(file):
            return producer if module.resolve(file) == producer_path else original_sha(file)
        with patch.object(module, 'bindings', return_value=sources), \
                patch.object(module, 'sha', side_effect=fixture_sha):
            yield path, metadata, freeze

    def test_dataset_requires_actual_unchanged_source_freeze(self):
        from prototype.npc_policy.train_v55 import load_dataset
        for tamper in ('missing file', 'changed bytes', 'missing hash', 'wrong hash'):
            with self.subTest(tamper=tamper), tempfile.TemporaryDirectory(dir=ROOT) as tmp, \
                    self.dataset_fixture(Path(tmp)) as (path, metadata, _):
                load_dataset(path)
                freeze_path = path.parent / 'source-freeze.json'
                if tamper == 'missing file':
                    freeze_path.unlink()
                elif tamper == 'changed bytes':
                    freeze_path.write_text(freeze_path.read_text(encoding='utf-8') + '\n', encoding='utf-8')
                elif tamper == 'missing hash':
                    del metadata['provenance']['source_freeze_sha256']
                else:
                    metadata['provenance']['source_freeze_sha256'] = 'WRONG-FREEZE'
                path.with_suffix('.json').write_text(json.dumps(metadata), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'source.freeze'):
                    load_dataset(path)

    def test_rehashed_source_freeze_still_requires_schema_sources_feature_and_producer(self):
        from prototype.npc_policy import model_v55 as module
        from prototype.npc_policy.train_v55 import load_dataset
        for field in ('schema', 'sources', 'feature_sha256', 'producer_sha256'):
            for missing in (False, True):
                with self.subTest(field=field, missing=missing), tempfile.TemporaryDirectory(dir=ROOT) as tmp, \
                        self.dataset_fixture(Path(tmp)) as (path, metadata, freeze):
                    if missing:
                        del freeze[field]
                    else:
                        freeze[field] = {} if field == 'sources' else 'wrong'
                    freeze_path = path.parent / 'source-freeze.json'
                    freeze_path.write_text(json.dumps(freeze), encoding='utf-8')
                    metadata['provenance']['source_freeze_sha256'] = module.sha(freeze_path)
                    path.with_suffix('.json').write_text(json.dumps(metadata), encoding='utf-8')
                    with self.assertRaisesRegex(ValueError, 'source.freeze'):
                        load_dataset(path)

    def test_dataset_provenance_requires_current_course_producer(self):
        from prototype.npc_policy.train_v55 import load_dataset
        for producer in (None, 'WRONG-PRODUCER'):
            with self.subTest(producer=producer), tempfile.TemporaryDirectory(dir=ROOT) as tmp, \
                    self.dataset_fixture(Path(tmp)) as (path, metadata, _):
                if producer is None:
                    del metadata['provenance']['producer_sha256']
                else:
                    metadata['provenance']['producer_sha256'] = producer
                path.with_suffix('.json').write_text(json.dumps(metadata), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'producer'):
                    load_dataset(path)

    def test_course_change_invalidates_dataset_even_if_other_bindings_are_refreshed(self):
        from prototype.npc_policy import model_v55 as module
        from prototype.npc_policy.train_v55 import load_dataset
        for refresh_freeze_producer in (False, True):
            with self.subTest(refresh_freeze_producer=refresh_freeze_producer), tempfile.TemporaryDirectory(dir=ROOT) as tmp, \
                    self.dataset_fixture(Path(tmp)) as (path, metadata, freeze):
                load_dataset(path)
                original_sha = module.sha
                producer = module.resolve('prototype/npc_policy/course_v55.py')
                # Simulate an external course edit without touching the other worker's file.
                def changed_sha(file):
                    return 'a'*64 if module.resolve(file) == producer else original_sha(file)
                changed_sources = dict(metadata['sources'], **{producer.relative_to(ROOT).as_posix(): 'a'*64})
                with patch.object(module, 'sha', side_effect=changed_sha), \
                        patch.object(module, 'bindings', return_value=changed_sources):
                    with self.assertRaisesRegex(ValueError, 'source/hash'):
                        load_dataset(path)
                    # Even refreshing the generic bindings cannot hide stale producer identities.
                    metadata['sources'] = freeze['sources'] = module.bindings()
                    if refresh_freeze_producer:
                        freeze['producer_sha256'] = 'a'*64
                    else:
                        metadata['provenance']['producer_sha256'] = 'a'*64
                    freeze_path = path.parent / 'source-freeze.json'
                    freeze_path.write_text(json.dumps(freeze), encoding='utf-8')
                    metadata['provenance']['source_freeze_sha256'] = original_sha(freeze_path)
                    path.with_suffix('.json').write_text(json.dumps(metadata), encoding='utf-8')
                    with self.assertRaisesRegex(ValueError, 'producer'):
                        load_dataset(path)

    def test_real_backward_optimizer_and_residency_without_training_entrypoint(self):
        from prototype.npc_policy.model_v55 import Model
        from prototype.npc_policy.train_v55 import batch_loss, residency
        from prototype.policy_learning.round2.gpu.optimizer import TensorAdamW
        model = Model(width=16)
        arrays = self.arrays(); arrays['x'][1, 408:440] = 1; arrays['goal_x'][1] = 1
        optimizer = TensorAdamW([p for p in model.parameters() if p.requires_grad], lr=.001)
        loss, _ = batch_loss(model, arrays, np.array([0]), torch.device('cpu'))
        before = model.route_head.weight.detach().clone()
        loss.backward(); optimizer.step()
        report = residency(model, optimizer, torch.device('cpu'))
        self.assertEqual(report['parameter_devices'], ['cpu'])
        self.assertEqual(report['gradient_devices'], ['cpu'])
        self.assertEqual(report['optimizer_devices'], ['cpu'])
        self.assertGreater(float((model.route_head.weight-before).abs().max()), 0)
        self.assertTrue(all(p.grad is None for p in model.parent.parameters()))

    @unittest.skipUnless(importlib.util.find_spec('torch_directml'), 'DirectML unavailable')
    def test_directml_objective_backward_and_optimizer_residency(self):
        # torch-directml registers a backend. torch 2.4 cannot register its
        # autograd device queues after earlier CPU backwards in this process.
        code = ('import torch_directml; import unittest; '
                'from prototype.npc_policy.tests.test_model_v55 import Trainer55Tests; '
                'result=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite('
                '[Trainer55Tests("directml_objective_check")])); '
                'raise SystemExit(not result.wasSuccessful())')
        result = subprocess.run([sys.executable, '-B', '-c', code], cwd=ROOT,
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def directml_objective_check(self):
        from prototype.npc_policy.model_v55 import Model
        from prototype.npc_policy.train_v55 import batch_loss, residency, select_device
        from prototype.policy_learning.round2.gpu.optimizer import TensorAdamW
        device, name = select_device('directml')
        self.assertIn('privateuseone', str(device))
        self.assertTrue(name)
        data = self.arrays()
        data['x'][1, 408:] = 1; data['goal_x'][1] = 1
        data['probability'][1] = [1, 0]; data['probability_mask'][1] = True
        data['continuous'][1] = np.array([40, 4, 576000, 1728000, 100, 1, 40, 1])
        data['continuous_mask'][1] = True
        # Two genuinely ragged groups, including a censored return in group 2.
        data['x'] = np.concatenate((data['x'], np.zeros((2, 504), np.float32)))
        data['offsets'] = np.array([0, 3, 5]); data['selected'] = np.array([1, 0])
        for name in ('probability', 'continuous', 'probability_mask', 'continuous_mask'):
            fill = False if name.endswith('_mask') else np.nan
            data[name] = np.concatenate((data[name], np.full((2, data[name].shape[1]), fill, data[name].dtype)))
        data['goal_x'] = np.concatenate((data['goal_x'], np.ones((3, 32), np.float32)))
        data['goal_offsets'] = np.array([0, 2, 5]); data['goal_selected'] = np.array([0, 1])
        for name in ('returns', 'return_mask', 'behavior_logp', 'goal_returns', 'goal_return_mask', 'goal_behavior_logp'):
            fill = False if name.endswith('_mask') else (-np.log(3) if name.endswith('logp') else np.nan)
            data[name] = np.append(data[name], fill).astype(data[name].dtype)
        with warnings.catch_warnings():
            warnings.filterwarnings('error', message='.*[Ff]all.*')
            warnings.filterwarnings('error', message='.*not currently supported.*')
            model = Model(width=16).to(device)
            check_continuous_head_scaling(self, model, device)
            optimizer = TensorAdamW([p for p in model.parameters() if p.requires_grad], lr=.001)
            before = model.route_head.weight.detach().cpu().clone()
            loss, _ = batch_loss(model, data, np.array([0, 1]), device)
            self.assertTrue(np.isfinite(float(loss.detach().cpu())))
            loss.backward()
            for parameter in model.parameters():
                if parameter.grad is not None:
                    self.assertTrue(torch.isfinite(parameter.grad).all().item())
            optimizer.step()
            report = residency(model, optimizer, device)
            self.assertEqual(report['parameter_devices'], [str(device)])
            self.assertEqual(report['gradient_devices'], [str(device)])
            self.assertEqual(report['optimizer_devices'], [str(device)])
            self.assertGreater(float((model.route_head.weight.detach().cpu() - before).abs().max()), 0)
            probe = torch.from_numpy(data['x']).to(device)
            with torch.no_grad(): gpu_scores = model(probe).cpu().numpy()
            model.cpu().eval()
            with torch.no_grad(): cpu_scores = model(probe.cpu()).numpy()
            np.testing.assert_allclose(gpu_scores, cpu_scores, rtol=3e-4, atol=3e-4)


if __name__ == '__main__':
    unittest.main()
