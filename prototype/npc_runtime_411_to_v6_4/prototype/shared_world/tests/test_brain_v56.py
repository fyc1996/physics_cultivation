"""Regressions for a contextual goal, persistent plan and parameterized policy."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

A, B = 'actor.0', 'actor.1'


class BrainTests(unittest.TestCase):
    def setUp(self):
        from prototype.shared_world.brain_runtime_v56 import MindRuntime, SocialWorld
        from prototype.npc_policy.brain_v56 import Scorer
        self.scorer = Scorer('prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json')
        self.runtime = MindRuntime(SocialWorld.fixture(count=4, seed=31), self.scorer)

    def test_private_projection_and_exact_continuation(self):
        from prototype.shared_world.tests.test_runtime_v55 import strip_timings
        from prototype.shared_world.brain_runtime_v56 import MindRuntime
        r = self.runtime
        rows = list(r.iter_run(4, 120))
        self.assertEqual(4, len(rows))
        self.assertTrue(all(row['mind_decision']['architecture'] == 'npc-brain/0.5.6' for row in rows))
        self.assertIn('age_seconds', rows[0]['context']['observation']['self'])
        self.assertNotIn('life_debt_s', rows[0]['context']['observation']['self'])
        saved = json.loads(json.dumps(r.checkpoint()))
        replay = MindRuntime.restore(saved, self.scorer)
        self.assertEqual(saved, replay.checkpoint())
        self.assertEqual(strip_timings(list(r.iter_run(5, 180))), strip_timings(list(replay.iter_run(5, 180))))
        self.assertEqual(r.checkpoint(), replay.checkpoint())

    def test_composed_terms_can_exceed_v55_menu_and_need_independent_response(self):
        from prototype.npc_policy.policy_v56 import compose, domains
        r = self.runtime
        r.world.command('evidence', B, 'inform', to=A, topic='skills')
        view = r.world.observe(A)
        spec = next(s for s in domains(view) if s['peer'] == B and s['kind'] == 'teaching')
        action = compose(spec, dict(seconds=7200, fee=16, ttl=172800))
        result = r.world.command('proposal', A, action['verb'], **action['terms'])
        self.assertTrue(result['accepted'], result)
        self.assertEqual(16, r.world.observe(B)['society']['proposals'][0]['terms']['fee'])
        self.assertEqual([], r.world.observe(A)['society']['agreements'])

    def test_same_knowledge_has_same_context_encoding_after_hidden_change(self):
        from prototype.npc_policy.brain_features_v56 import inputs
        r = self.runtime
        raw = r.world.observe(A)
        mind = r.minds[A]
        context = r._context(raw)
        mind.observe(context)
        view = context['observation']
        brain = r.brains[A]
        first = inputs(view, mind, brain)
        r.world.state['actors'][B]['money'] += 7
        second = inputs(r._context(r.world.observe(A))['observation'], mind, brain)
        for key in first:
            self.assertTrue((first[key] == second[key]).all(), key)
        newer = deepcopy(view)
        newer['self']['age_seconds'] += 30*86400
        self.assertFalse((first['self_state'] == inputs(newer, mind, brain)['self_state']).all())

    def test_model_can_receive_gradients_but_inherited_weights_stay_frozen(self):
        import torch
        from prototype.npc_policy.brain_features_v56 import inputs, OPTION_WIDTH
        r = self.runtime
        mind = r.minds[A]
        context = r._context(r.world.observe(A))
        mind.observe(context)
        data = {k: torch.from_numpy(v) for k,v in inputs(context['observation'], mind, r.brains[A]).items()}
        net = self.scorer.model
        latent = net.condition(data)
        logits = net.logits('target', latent, torch.ones((2, OPTION_WIDTH)))
        logits.sum().backward()
        self.assertTrue(any(p.grad is not None for p in net.heads['target'].parameters()))
        self.assertTrue(all(not p.requires_grad and p.grad is None for p in net.inherited.parameters()))

    def test_sequential_policy_and_plan_follow_real_consent_and_work(self):
        import numpy as np
        from prototype.npc_policy import plans_v56 as plans
        from prototype.npc_policy.policy_v56 import _vocabulary_code
        r = self.runtime
        gift = r.world.command('funding', 'actor.3', 'social_propose', to=A,
                               kind='gift', terms=dict(amount=24), ttl=60)
        self.assertTrue(gift['accepted'])
        self.assertTrue(r.world.command('accept-funding', A, 'social_respond', proposal=gift['reference'],
                                        version=1, decision='accept')['accepted'])
        self.assertTrue(r.world.command('disclose', B, 'inform', to=A, topic='skills')['accepted'])
        inference = self.scorer.context

        def choose_goal(view, mind, brain, goals):
            latent, hidden, scores = inference(view, mind, brain, goals)
            scores[:] = [float(g['objective'] == 'learning.skill') for g in goals]
            return latent, hidden, scores

        term_index = iter((0, 2, 3, 1))

        def choose_stages(stage, latent, options):
            if stage == 'route':
                return np.asarray([(x[37:45] == _vocabulary_code('propose/teaching', 8).astype(np.float32)).all()
                                   for x in options], dtype=np.float32)
            if stage == 'terms':
                result = np.zeros(len(options), dtype=np.float32)
                result[next(term_index)] = 1.
                return result
            return np.zeros(len(options), dtype=np.float32)

        with patch.object(self.scorer, 'context', side_effect=choose_goal), patch.object(
                self.scorer, 'stage', side_effect=choose_stages):
            row = r._decide(A)
        self.assertTrue(row['receipt']['accepted'], row)
        self.assertEqual('society_propose', row['action']['verb'])
        self.assertEqual(B, row['action']['terms']['to'])
        self.assertEqual(dict(teacher=B, recipe='proc.binder', seconds=7200, fee=16), row['action']['terms']['terms'])
        self.assertEqual(['control', 'route', 'target', 'terms', 'terms', 'terms', 'terms'],
                         [step['stage'] for step in row['mind_decision']['stages']])
        plan = r.brains[A]['plans'][row['goal_id']]
        self.assertEqual('respond', plan['phase'])
        self.assertEqual({}, r.brains[B]['plans'])
        self.assertEqual([0.]*len(r.brains[B]['hidden']), r.brains[B]['hidden'])
        proposal = plan['reference']
        r.world.advance(20)
        plans.refresh(r.brains[A], r.world.observe(A))
        self.assertEqual('respond', plan['phase'])
        self.assertTrue(r.world.command('consent', B, 'society_respond', proposal=proposal,
                                        version=1, decision='accept')['accepted'])
        plans.refresh(r.brains[A], r.world.observe(A))
        self.assertEqual('ready', plan['phase'])
        for actor in (A, B):
            self.assertTrue(r.world.command('ready-'+actor, actor, 'society_work', agreement=plan['reference'])['accepted'])
        plans.refresh(r.brains[A], r.world.observe(A))
        self.assertEqual('result', plan['phase'])
        r.world.advance(7200)
        plans.refresh(r.brains[A], r.world.observe(A))
        self.assertEqual('done', plan['phase'])
        self.assertIn('proc.binder', r.world.observe(A)['society']['skills'])

    def test_legacy_action_path_returns_the_inherited_scores(self):
        import numpy as np
        from prototype.npc_policy.model_v55 import Scorer as Previous
        from prototype.npc_policy.policy_v56 import _vocabulary_code
        r = self.runtime
        original = Previous('prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json')
        inference = self.scorer.context

        def aim_at_growth(view, mind, brain, goals):
            latent, hidden, scores = inference(view, mind, brain, goals)
            scores[:] = [float(g['objective'] == 'growth.advance') for g in goals]
            return latent, hidden, scores

        def prefer_legacy(stage, latent, options):
            return np.asarray([float(np.allclose(x[37:45], _vocabulary_code('legacy', 8)))
                               if stage == 'route' else 0. for x in options], dtype=np.float32)
        inherited_scores = self.scorer.legacy

        def check_inherited(features):
            values = inherited_scores(features)
            np.testing.assert_array_equal(original.score(features), values)
            return values

        with patch.object(self.scorer, 'context', side_effect=aim_at_growth), patch.object(
                self.scorer, 'stage', side_effect=prefer_legacy), patch.object(
                self.scorer, 'legacy', side_effect=check_inherited) as legacy:
            row = r._decide(A)
        self.assertIn(dict(stage='route', field=None, selected='legacy', options=next(
            len(stage['choices']) for stage in row['mind_decision']['trace'] if stage['stage'] == 'route')),
            row['mind_decision']['stages'])
        self.assertEqual(1, legacy.call_count)

    def test_deferring_a_goal_and_interrupting_actual_work_are_separate_choices(self):
        import numpy as np
        from prototype.npc_policy.policy_v56 import CONTROLS
        r = self.runtime
        self.assertTrue(r.world.command('travel-setup', A, 'travel', place='fields')['accepted'])
        mind = r.minds[A]
        mind.observe(r._context(r.world.observe(A)))
        goal = next(g for g in mind.state['personal_goals'] if g['objective'] == 'exploration.discover')
        goal['decisions'] = 1
        inference = self.scorer.context

        def aim_at_exploration(view, mind, brain, goals):
            latent, hidden, scores = inference(view, mind, brain, goals)
            scores[:] = [float(g['objective'] == 'exploration.discover') for g in goals]
            return latent, hidden, scores

        for operation in ('defer', 'interrupt'):
            def pick(stage, latent, options):
                return np.asarray([x[45+CONTROLS.index(operation)] if stage == 'control' else 0.
                                   for x in options], dtype=np.float32)
            with patch.object(self.scorer, 'context', side_effect=aim_at_exploration), patch.object(
                    self.scorer, 'stage', side_effect=pick):
                row = r._decide(A)
            self.assertEqual(operation, row['mind_decision']['control'])
            if operation == 'defer':
                self.assertEqual(row['work_before'], row['work_after'])
            else:
                self.assertEqual('cancel', row['action']['verb'])
                self.assertTrue(row['receipt']['accepted'])
                self.assertIsNone(row['work_after'])
