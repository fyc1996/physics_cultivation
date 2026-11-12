"""Credit, censoring, ragged policy-gradient and native replay regressions."""
from copy import deepcopy
import importlib
import importlib.util
import tempfile
from pathlib import Path
import unittest

import numpy as np
import torch


def module(test, name):
    full = 'prototype.npc_policy.' + name
    test.assertIsNotNone(importlib.util.find_spec(full), name + ' must be implemented')
    return importlib.import_module(full)


def context(at=0, money=20, obligations=()):
    return dict(actor='actor.0', observation=dict(actor='actor.0', at=at,
        self=dict(money=money, control=10, alive=True), inventory=[],
        continuation=dict(theory_seconds=0), practice=dict(progress_seconds=0),
        interactions=dict(obligations=list(obligations), proposals=[], events=[])))


class CreditTests(unittest.TestCase):
    def test_actual_stable_breakthrough_is_not_also_a_failure(self):
        c=module(self,'course_v54')
        row=dict(actor='actor.0',context=context(),action=dict(verb='resume',terms={}),receipt=dict(accepted=True,reference='attempt.1'))
        events=[dict(kind='FoundationStable',actor='actor.0',at=5,attempt='attempt.1'),
                dict(kind='AttemptEnded',actor='actor.0',at=5,attempt='attempt.1',outcome='stable')]
        y,mask,_=c.outcome_targets(row,context(7*86400),events,horizon_reached=True)
        self.assertEqual(1.,y[5]);self.assertEqual(0.,y[6]);self.assertTrue(mask[6])

    def test_promotion_does_not_value_a_new_body_control_reset_as_lost_growth(self):
        c=module(self,'course_v54');from prototype.npc_policy.mind_v54 import Mind
        state=Mind.create('actor.0',2).dump();state['values'].update(cultivation=100,survival=100)
        y=np.asarray([0.,-1.,0.,0.,-.8,0.,0.,7.],np.float32)
        self.assertLess(c.utility(y,state),0.)
        self.assertGreater(c.utility(y,state,dict(stage_gain=1.)),0.)

    def test_work_submission_does_not_label_completion_and_is_censored(self):
        c = module(self, 'course_v54')
        row = dict(actor='actor.0', context=context(), action=dict(verb='service_work', terms=dict(obligation='o.1')),
                   receipt=dict(accepted=True, reference='o.1'))
        end = context(3600, obligations=[dict(id='o.1', kind='service', work='w.1', status='working')])
        y, mask, credit = c.outcome_targets(row, end, [], horizon_reached=False)
        self.assertEqual(y[5], 0)
        self.assertFalse(mask[5])
        self.assertTrue(credit['censored'])
        self.assertEqual(credit['references'], ['o.1', 'w.1'])

    def test_delayed_service_credit_matches_exact_work_and_obligation(self):
        c = module(self, 'course_v54')
        row = dict(actor='actor.0', context=context(), action=dict(verb='service_work', terms=dict(obligation='o.1')),
                   receipt=dict(accepted=True, reference='o.1'))
        end = context(86400, obligations=[dict(id='o.1', work='w.1', kind='service', status='completed')])
        events = [dict(kind='SocialWorkCompleted', actor='actor.0', other='actor.1', at=80000,
                       obligation='o.2', work='w.2')]
        y, mask, _ = c.outcome_targets(row, end, events, horizon_reached=True)
        self.assertEqual(y[5], 0)
        events.append(dict(kind='SocialWorkCompleted', actor='actor.0', other='actor.1', at=82000,
                           obligation='o.1', work='w.1'))
        y, mask, credit = c.outcome_targets(row, end, events, horizon_reached=True)
        self.assertEqual(y[5], 1)
        self.assertTrue(mask[5])
        self.assertEqual(credit['events'][0]['at'], 82000)

    def test_other_actors_and_predecision_events_never_receive_credit(self):
        c = module(self, 'course_v54')
        row = dict(actor='actor.0', context=context(20), action=dict(verb='make', terms={}),
                   receipt=dict(accepted=True, reference='w.1'))
        events = [dict(kind='SupplyProduced', actor='actor.1', at=25, origin='w.1'),
                  dict(kind='SupplyProduced', actor='actor.0', at=19, origin='w.1')]
        y, _, _ = c.outcome_targets(row, context(30), events, horizon_reached=True)
        self.assertEqual(y[5], 0)

    def test_time_discount_and_terminal_vs_censored_bootstrap(self):
        c = module(self, 'course_v54')
        actual = c.time_returns([1, 2], [86400, 2*86400], gamma=.5, bootstrap=4, terminal=False)
        np.testing.assert_allclose(actual, [2.5, 3.])
        np.testing.assert_allclose(c.time_returns([1, 2], [86400, 2*86400], gamma=.5,
                                                bootstrap=4, terminal=True), [2, 2])
        with self.assertRaises(ValueError):c.time_returns([1], [-1])

    def test_later_observed_utility_is_discounted_but_immediate_cost_is_not(self):
        c = module(self, 'course_v54')
        self.assertTrue(hasattr(c,'timed_reward'), 'SMDP rewards need their actual observation delay')
        self.assertAlmostEqual(c.timed_reward(-1,4,86400,gamma=.5),1.)
        self.assertAlmostEqual(c.timed_reward(-1,4,2*86400,gamma=.5),0.)

    def test_personality_ethics_change_real_tradeoff_utility(self):
        c = module(self, 'course_v54')
        state = dict(traits=dict(caution=50, sociability=50, patience=50, assertiveness=50, suspicion=50, resentment=50),
                     values=dict(wealth=50, cultivation=50, integrity=0, reciprocity=50, autonomy=50,
                                 reputation=50, survival=50, affiliation=50))
        # Repaying costs actual money and fulfills a responsibility.
        y = np.asarray([-.1, 0, 0, 0, 0, 1, 0, 0], np.float32)
        low = c.utility(y, state, dict(privacy=0, commitment=0, harm=0))
        state['values']['integrity'] = 100
        high = c.utility(y, state, dict(privacy=0, commitment=0, harm=0))
        self.assertGreater(high, low)
        self.assertLess(c.utility(y, state, dict(privacy=1, commitment=1, harm=1)), high)

    def test_forbidden_blind_and_overlap_world_seeds(self):
        c = module(self, 'course_v54')
        for train, dev in [([93000], [92000]), ([91000], [91000]), ([91000], [93005])]:
            with self.assertRaises(ValueError):c.check_splits(dict(train=train, dev=dev))


class LossTests(unittest.TestCase):
    def test_directml_ragged_policy_gradient_backward_matches_cpu(self):
        t = module(self, 'train_v54')
        import torch_directml
        results = []
        for device in ('cpu', torch_directml.device(0)):
            logits = torch.zeros((2, 3), device=device, requires_grad=True)
            values = torch.ones((2, 3), device=device, requires_grad=True)
            valid = torch.tensor([[True,True,False],[True,True,True]],device=device)
            loss, _ = t.on_policy_loss(logits,values,valid,torch.tensor([0,2],device=device),torch.tensor([2.,0.],device=device))
            loss.backward()
            results.append((loss.detach().cpu().numpy(),logits.grad.cpu().numpy(),values.grad.cpu().numpy()))
        for a,b in zip(*results):np.testing.assert_allclose(a,b,rtol=1e-5,atol=1e-6)

    def test_positive_advantage_increases_selected_probability_with_ragged_padding(self):
        t = module(self, 'train_v54')
        logits = torch.tensor([[0., 0., 1000.], [0., 0., 0.]], requires_grad=True)
        values = torch.zeros_like(logits, requires_grad=True)
        valid = torch.tensor([[True, True, False], [True, True, True]])
        loss, report = t.on_policy_loss(logits, values, valid, torch.tensor([0, 2]), torch.tensor([2., -1.]),
                                        entropy_weight=0, value_weight=0)
        loss.backward()
        self.assertLess(logits.grad[0, 0].item(), 0)
        self.assertGreater(logits.grad[1, 2].item(), 0)
        self.assertEqual(logits.grad[0, 2].item(), 0)
        self.assertTrue(torch.isfinite(loss))
        self.assertTrue(torch.equal(values.grad, torch.zeros_like(values)))

    def test_value_baseline_uses_all_valid_actions_and_masks_padding(self):
        t = module(self, 'train_v54')
        logits = torch.zeros((1, 3), requires_grad=True)
        values = torch.tensor([[1., 3., 1000.]], requires_grad=True)
        loss, stats = t.on_policy_loss(logits, values, torch.tensor([[True, True, False]]),
            torch.tensor([0]), torch.tensor([4.]), value_weight=1, entropy_weight=0)
        loss.backward()
        self.assertAlmostEqual(stats['value_loss'], 4.)
        np.testing.assert_allclose(values.grad.numpy(), [[-2, -2, 0]])

    def test_outcome_mask_prevents_unknown_targets_training(self):
        t = module(self, 'train_v54')
        pred = torch.tensor([[1., 999.]], requires_grad=True)
        loss = t.masked_mse(pred, torch.zeros_like(pred), torch.tensor([[1., 0.]]))
        loss.backward()
        self.assertEqual(loss.item(), 1)
        np.testing.assert_allclose(pred.grad.numpy(), [[2, 0]])


class NativeCurriculumTests(unittest.TestCase):
    def test_rehearsal_real_context_has_candidate_variation_and_correcting_gradient(self):
        c = module(self, 'course_v54');t = module(self, 'train_v54')
        runtime, _ = c.initial(91000, count=4)
        trajectory = c.rollout(runtime, turns=4)
        data = c.pack(trajectory['groups'])
        self.assertTrue(hasattr(t, 'context_rehearsal'), 'retention requires real v54 candidate features')
        x, valid = t.context_rehearsal(data, np.asarray([0,1]))
        self.assertGreater(np.ptp(x[0,valid[0],345:],axis=0).max(),0)
        from prototype.npc_policy.model_v54 import Model
        model = Model(64)
        with torch.no_grad():model.policy.weight.fill_(.1)
        p, _ = t._old_targets(model.parent, x, valid)
        loss = t.preference_loss(model(torch.from_numpy(x)),torch.from_numpy(p),torch.from_numpy(valid))
        loss.backward()
        self.assertGreater(model.policy.weight.grad.abs().max().item(),1e-7)

    def test_all_controlled_preparations_and_natural_world_replay(self):
        c = module(self, 'course_v54')
        for profile in c.PROFILES:
            with self.subTest(profile=profile):
                runtime, prep = c.initial(91000, profile, count=8 if profile=='growth_ready' else 4)
                trajectory = c.rollout(runtime, turns=4, preparation=prep)
                self.assertEqual(c.replay(trajectory)['decisions'], 4)
                self.assertEqual(prep['controlled'], profile != 'natural')
                self.assertTrue(all(r['receipt']['accepted'] for r in prep['commands']))

    def test_long_followup_executes_other_decisions_and_replays_every_command(self):
        c=module(self,'course_v54')
        runtime,prep=c.initial(91000,'service_completed',count=4)
        trajectory=c.rollout(runtime,turns=4,tail_turns=8,preparation=prep)
        self.assertEqual(4,len(trajectory['groups']));self.assertGreater(len(trajectory['tail']),0)
        self.assertEqual(4,c.replay(trajectory)['decisions'])
        changed=deepcopy(trajectory);changed['tail'][0]['encoded_sha256']='0'*64
        with self.assertRaises(ValueError):c.replay(changed)

    def test_native_service_start_and_delayed_completion_credit(self):
        c = module(self, 'course_v54')
        runtime, _ = c.initial(91000, 'service_accepted', count=4)
        actor = 'actor.1';before = runtime.context(actor)
        obligation = before['observation']['interactions']['obligations'][0]['id']
        receipt = runtime.world.command('test54.work', actor, 'service_work', obligation=obligation)
        self.assertTrue(receipt['accepted'])
        row = dict(actor=actor, context=before, action=dict(verb='service_work', terms=dict(obligation=obligation)), receipt=receipt)
        y, _, _ = c.outcome_targets(row, runtime.context(actor), runtime.world.state['events'])
        self.assertEqual(y[5], 0)
        runtime.world.advance(1800)
        y, mask, credit = c.outcome_targets(row, runtime.context(actor), runtime.world.state['events'])
        self.assertEqual(y[5], 1)
        self.assertTrue(mask[5])
        self.assertTrue(any(e['kind']=='SocialWorkCompleted' for e in credit['events']))
        o = runtime.world.state['social_v54']['obligations'][obligation]
        self.assertEqual(o['remaining'], 2)
        self.assertEqual(o['status'], 'completed')

    def test_horizon_crossing_uses_first_actual_personal_observation(self):
        c = module(self, 'course_v54')
        runtime, prep = c.initial(91000, 'natural', count=4)
        trajectory = c.rollout(runtime, turns=32, seconds=86400, horizon=1, preparation=prep)
        reached = [g for g in trajectory['groups'] if g['credit']['horizon_reached']]
        self.assertTrue(reached)
        for group in reached:
            self.assertGreaterEqual(group['future']['observation']['at'], group['context']['observation']['at']+1)
            self.assertFalse(group['credit']['censored'])

    def test_dataset_verifies_execution_and_rejects_modified_archive(self):
        c = module(self, 'course_v54')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/'course'
            meta = c.build(root, turns=4, count=4, profiles=('natural','service_working'),
                           splits=dict(train=[91000],dev=[92000]))
            data, _ = c.load(root, 'train', replay_all=True)
            self.assertEqual(len(data['selected']), 8)
            path = root/meta['splits']['train']['trajectories'][0]['file']
            path.write_bytes(path.read_bytes()+b'tamper')
            with self.assertRaises(ValueError):c.load(root)


if __name__ == '__main__':unittest.main()
