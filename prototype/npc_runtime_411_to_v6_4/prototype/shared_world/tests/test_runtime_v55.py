"""v55 runtime contract tests. Teacher use is explicit; no server or training."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch


def initial(count=4, player=None):
    from prototype.shared_world.social_v55 import SocialWorld
    from prototype.shared_world.mind_runtime_v55 import MindRuntime
    from prototype.npc_policy.policy_v55 import Teacher
    scorer = Teacher()
    scorer.identity = 'explicit-runtime55-test-teacher'
    return MindRuntime(SocialWorld.fixture(count=count, seed=55008, practice_source=True),
                       scorer, player=player)


def strip_timings(value):
    if isinstance(value, dict):
        return {k: strip_timings(v) for k, v in value.items() if k not in ('profile_ms', 'model_ms')}
    if isinstance(value, list):
        return [strip_timings(v) for v in value]
    return value


class Runtime55Tests(unittest.TestCase):
    def test_society_is_complete_personal_projection_in_both_inputs(self):
        runtime = initial()
        view = runtime.world.observe('actor.0')
        view['society']['test_visible_evidence'] = [{'source': 'personal-only', 'nested': [1, 2]}]
        context = runtime._context(view)
        for section in ('observation', 'personal_view'):
            self.assertEqual(view['society'], context[section]['society'])
        context['observation']['society']['test_visible_evidence'][0]['nested'].append(3)
        self.assertEqual([1, 2], view['society']['test_visible_evidence'][0]['nested'])

    def test_runtime_uses_mind55_goals_scores_and_segmented_timings(self):
        runtime = initial()
        row = next(runtime.iter_run(1, 600))
        self.assertIn('personal_goals', row['context']['mind'])
        self.assertIn(row['goal_id'], [g['id'] for g in row['context']['mind']['personal_goals']])
        self.assertEqual('personal_goal', row['mind_decision']['trace'][0]['stage'])
        for name in ('observe', 'context', 'choice', 'command_submit', 'after_observe', 'record', 'finish', 'total'):
            self.assertGreaterEqual(row['profile_ms'][name], 0)
        runtime.world.validate()

    def test_exact_json_roundtrip_and_same_continuation(self):
        from prototype.shared_world.mind_runtime_v55 import MindRuntime
        from prototype.shared_world.social_v55 import SocialWorld
        runtime = initial(player='actor.3')
        list(runtime.iter_run(5, 3600))
        saved = json.loads(json.dumps(runtime.checkpoint(), ensure_ascii=False))
        restored = MindRuntime.restore(saved, runtime.scorer)
        self.assertIsInstance(restored.world, SocialWorld)
        self.assertEqual(saved, restored.checkpoint())
        left = list(runtime.iter_run(5, 3600))
        right = list(restored.iter_run(5, 3600))
        self.assertEqual(strip_timings(left), strip_timings(right))
        self.assertEqual(runtime.checkpoint(), restored.checkpoint())
        runtime.world.validate(); restored.world.validate()

    def test_wrong_schema_model_source_scheduler_or_mind_rejected(self):
        from prototype.shared_world.mind_runtime_v55 import MindRuntime
        runtime = initial(); saved = runtime.checkpoint()
        mutations = [lambda s: s.update(schema='mind-runtime/0.5.4'),
                     lambda s: s.update(model='wrong-model'),
                     lambda s: s.update(source='wrong-source'),
                     lambda s: s['execution_driver'].update(sha256='wrong'),
                     lambda s: s['runtime'].update(schema='wrong-world'),
                     lambda s: s['runtime']['scheduler']['reviews'].update(ghost=0),
                     lambda s: s['runtime']['scheduler']['reviews'].update({'actor.0': True}),
                     lambda s: s['minds']['actor.0'].update(actor='actor.1')]
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                broken = deepcopy(saved); mutate(broken)
                with self.assertRaises(ValueError):
                    MindRuntime.restore(broken, runtime.scorer)
        self.assertEqual(saved, runtime.checkpoint())

    def test_boundary_recomputed_after_each_decision(self):
        runtime = initial(); now = runtime.world.state['now']; deadline = [now + 10]
        calls = []; decided = []
        original_advance = runtime.world.advance
        def advance(seconds):
            calls.append(seconds)
            return original_advance(seconds)
        def decide(actor):
            decided.append(actor)
            runtime.reviews = {actor: now + 100}
            deadline[0] = now + 2
            return dict(actor=actor, at=now, status='test')
        with patch.object(runtime, '_decide', side_effect=decide), \
             patch.object(runtime.world, '_extra_boundaries', side_effect=lambda: [t for t in deadline if t > runtime.world.state['now']]), \
             patch.object(runtime.world, 'advance', side_effect=advance):
            list(runtime.iter_run(2, 3))
        self.assertEqual(1, len(decided))
        self.assertEqual([2, 1], calls)

    def test_private_message_wakes_only_participants_without_cancelling_work(self):
        runtime = initial(); now = runtime.world.state['now']
        runtime.reviews = dict.fromkeys(runtime.reviews, now + 1000)
        before = deepcopy(runtime.world.state)
        runtime._wake_events([dict(kind='SocialInquiry', actor='actor.0', other='actor.1', at=now)])
        self.assertEqual(now, runtime.reviews['actor.0'])
        self.assertEqual(now, runtime.reviews['actor.1'])
        self.assertEqual(now + 1000, runtime.reviews['actor.2'])
        self.assertEqual(before, runtime.world.state)

    def test_bounded_run_rejects_invalid_budgets_and_no_time_overshoot(self):
        runtime = initial(); now = runtime.world.state['now']
        for turns, seconds in [(0, 1), (True, 1), (1001, 1), (1, 0), (1, True)]:
            with self.assertRaises(ValueError): list(runtime.iter_run(turns, seconds))
        rows = list(runtime.iter_run(3, 1))
        self.assertLessEqual(len(rows), 3)
        self.assertLessEqual(runtime.world.state['now'], now + 1)

    def test_boundary_budget_reports_truncation_without_fabricating_elapsed_time(self):
        runtime = initial(); now = runtime.world.state['now']
        runtime.boundary_budget = 2
        runtime.reviews = dict.fromkeys(runtime.reviews, now + 100)
        with patch.object(runtime.world, '_extra_boundaries', side_effect=lambda: [runtime.world.state['now'] + 1]):
            self.assertEqual([], list(runtime.iter_run(1, 10)))
        self.assertEqual(now + 2, runtime.world.state['now'])
        self.assertTrue(runtime.last_run['boundary_budget_exhausted'])

    def test_teaching_and_travel_work_survive_message_review_and_restore(self):
        from prototype.shared_world.mind_runtime_v55 import MindRuntime, current_work
        from prototype.npc_policy.policy_v55 import options
        runtime = initial(); world = runtime.world
        def command(actor, verb, **terms):
            runtime.counter += 1
            result = world.command('runtime55-setup.' + str(runtime.counter), actor, verb, **terms)
            self.assertTrue(result['accepted'], result)
            return result
        proposal = command('actor.0', 'society_propose', to='actor.1', kind='teaching',
                           terms=dict(teacher='actor.1', recipe='proc.binder', seconds=1800, fee=0), ttl=3600)
        command('actor.1', 'society_respond', proposal=proposal['reference'], version=1, decision='accept')
        agreement = world.observe('actor.0')['society']['agreements'][0]['id']
        command('actor.0', 'society_work', agreement=agreement)
        command('actor.1', 'society_work', agreement=agreement)
        self.assertTrue(world._busy('actor.0'))
        before = current_work(world.observe('actor.0'))
        self.assertIsNotNone(before)
        command('actor.1', 'inform', to='actor.0', topic='money')
        def wait(context, mind, scorer, **kwargs):
            candidates, _ = options(context, mind)
            selected = deepcopy(next(r for r in candidates if r['action']['verb'] == 'wait'))
            return selected, []
        with patch('prototype.shared_world.mind_runtime_v55.choose', side_effect=wait):
            row = runtime._decide('actor.0')
        self.assertEqual(before, row['work_before'])
        self.assertEqual(before, row['work_after'])
        restored = MindRuntime.restore(runtime.checkpoint(), runtime.scorer)
        world.advance(1800); restored.world.advance(1800)
        self.assertEqual(world.state, restored.world.state)
        self.assertIn('proc.binder', world.observe('actor.0')['society']['skills'])
        # A new verb uses the authority directly; the old frozen _action parser
        # cannot validate travel and must not be on this path.
        view = world.observe('actor.0')
        receipt = runtime._submit(view, dict(verb='travel', terms=dict(place='fields')))
        self.assertTrue(receipt['accepted'], receipt)
        view = world.observe('actor.0')
        self.assertTrue(world._busy('actor.0'))
        self.assertEqual(current_work(view), runtime._context(view)['observation']['active_work'])
        restored = MindRuntime.restore(runtime.checkpoint(), runtime.scorer)
        world.advance(300); restored.world.advance(300)
        self.assertEqual(world.state, restored.world.state)
        world.validate(); restored.world.validate()


if __name__ == '__main__': unittest.main()
