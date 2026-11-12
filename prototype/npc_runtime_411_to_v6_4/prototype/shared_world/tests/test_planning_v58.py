from copy import deepcopy
import json
import unittest
from unittest.mock import patch

import numpy as np

from prototype.npc_policy.planning_v58 import closes_plan, compatible, counter_cooldown, deadline, explore, focus


class PlanningTests(unittest.TestCase):
    def test_goal_head_is_authoritative(self):
        goal = dict(id='actor.0.purpose.exploration.discover', objective='exploration.discover')
        trace = [dict(stage='personal_goal', options=[goal], selected_goal=goal['id'])]
        actual = focus(trace, dict(goal_id=goal['id'], objective='information.inventory',
                                    action=dict(verb='inquire', terms=dict(to='actor.1', topic='inventory'))))
        self.assertEqual(actual['goal'], goal['id'])
        self.assertEqual(actual['objective'], goal['objective'])
        self.assertEqual(actual['action_label'], 'information.inventory')
        self.assertEqual(actual['condition']['topic'], 'inventory')

    def test_exploration_distinguishes_lead_visit_and_revisit(self):
        view = dict(actor='actor.0', society=dict(location='guild', known_places=['guild']),
                    interactions=dict(evidence=[]))
        later = deepcopy(view)
        later['interactions']['evidence'] = [dict(id='report', to='actor.0', subject='actor.1',
                                                 topic='skills', value={'recipes':['recipe.1']})]*2
        self.assertEqual(len(explore(later)['leads']-explore(view)['leads']), 1)
        self.assertEqual(explore(later)['places'], explore(view)['places'])
        later['society']['location'] = 'valley'
        self.assertEqual(len(explore(later)['places']-explore(view)['places']), 1)
        later['society']['known_places'].append('valley')
        later['society']['location'] = 'guild'
        self.assertEqual(len(explore(later)['places']-explore(view)['places']), 1)

    def test_busy_reply_and_no_duplicate_inquiry(self):
        waiting = dict(phase='evidence', kind='inquire', target='actor.2', topic='skills',
                       at=100, reference='event.1')
        def option(verb, **terms):
            return dict(target=terms.get('to'), action=dict(verb=verb, terms=terms))
        self.assertTrue(compatible(option('social_respond', proposal='social-proposal.2',
                                          decision='decline'), [waiting], busy=True))
        self.assertFalse(compatible(option('travel', place='valley'), [waiting], busy=True))
        self.assertFalse(compatible(option('inquire', to='actor.2', topic='skills'), [waiting], busy=False))
        self.assertTrue(closes_plan(option('end_contact', to='actor.2'), [waiting]))
        self.assertFalse(closes_plan(option('refuse', to='actor.2', inquiry='event.2'), [waiting]))
        self.assertGreater(deadline(waiting, {}), waiting['at'])

    def test_fast_counter_chain_reopens_at_review(self):
        terms = dict(actor='actor.0', at=30, society=dict(proposals=[
            dict(id='p.0', author='actor.0', to='actor.1', parent=None, status='superseded', created=10),
            dict(id='p.1', author='actor.1', to='actor.0', parent='p.0', status='open', created=20),
        ]))
        self.assertEqual(counter_cooldown(terms), {'p.1'})
        terms['at'] = 70
        self.assertEqual(counter_cooldown(terms), set())


class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from prototype.npc_policy.brain_v57 import Scorer
        cls.scorer = Scorer('prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json')

    def test_reply_while_studying_keeps_original_work_and_snapshot_replays(self):
        from prototype.npc_policy import plans_v56
        from prototype.npc_policy.policy_v56 import _vocabulary_code
        from prototype.shared_world.cultivation_runtime_v58 import MindRuntime
        from prototype.shared_world.cultivation_world_v57 import SCROLL
        from prototype.shared_world.tests.test_runtime_v55 import strip_timings
        from prototype.shared_world.tools.evaluate_cultivation_v57 import fixture

        actor, peer = 'actor.0', 'actor.1'
        runtime = MindRuntime(fixture(8, 98111, 'market'), self.scorer)
        world = runtime.world
        own = world.command('work', actor, 'cultivation_study', scroll=SCROLL)
        self.assertTrue(own['accepted'], own)
        incoming = world.command('question', peer, 'inquire', to=actor, topic='skills')
        self.assertTrue(incoming['accepted'], incoming)
        context = runtime.context(actor)
        runtime.minds[actor].observe(context)
        goal_id = actor+'.purpose.learning.skill'
        plan = dict(kind='cultivation_study', target=SCROLL, reference=own['reference'],
                    at=context['observation']['at'], topic=None, basis=None)
        plans_v56.phase(plan, 'result')
        runtime.brains[actor]['plans'][goal_id] = plan
        saved = json.loads(json.dumps(runtime.checkpoint()))
        other = MindRuntime.restore(saved, self.scorer)
        self.assertEqual(saved, other.checkpoint())
        self.assertEqual(strip_timings(list(other.iter_run(4, 900))),
                         strip_timings(list(MindRuntime.restore(saved, self.scorer).iter_run(4, 900))))

        infer = self.scorer.context

        def select_learning(view, mind, brain, available):
            latent, hidden, scores = infer(view, mind, brain, available)
            scores[:] = [float(g['id'] == goal_id) for g in available]
            return latent, hidden, scores

        def select_reply(stage, latent, options):
            if stage == 'route':
                code = _vocabulary_code('refuse', 8).astype(np.float32)
                return np.asarray([(row[37:45] == code).all() for row in options], dtype=np.float32)
            return np.zeros(len(options), dtype=np.float32)

        with patch.object(self.scorer, 'context', side_effect=select_learning), patch.object(
                self.scorer, 'stage', side_effect=select_reply):
            filtered = MindRuntime.restore(saved, self.scorer)
            filtered.parallel = False
            self.assertEqual(filtered._decide(actor)['action']['verb'], 'wait')
            row = runtime._decide(actor)
        self.assertEqual(row['goal_id'], goal_id)
        self.assertEqual(row['action']['verb'], 'refuse')
        self.assertTrue(row['receipt']['accepted'], row['receipt'])
        self.assertEqual(row['action']['terms']['inquiry'], incoming['reference'])
        self.assertEqual(row['work_before'], row['work_after'])
        self.assertEqual(row['personal_plan']['after'][0]['reference'], own['reference'])
        world.advance(600)
        view = runtime.context(actor)['observation']
        self.assertIn(SCROLL, view['cultivation']['knowledge'])
        from prototype.npc_policy.planning_v58 import refresh
        from prototype.shared_world.cultivation_runtime_v57 import refresh_plans
        refresh(runtime.brains[actor], runtime.parked[actor], view, refresh_plans)
        self.assertEqual(plan['phase'], 'done')

    def test_new_plan_retains_old_reference_and_timeout_is_personal(self):
        from prototype.npc_policy import plans_v56, planning_v58
        from prototype.shared_world.cultivation_runtime_v57 import refresh_plans
        actor = 'actor.0'
        brain = plans_v56.create()
        parked = {}
        goal = actor+'.purpose.exploration.discover'
        view = dict(actor=actor, at=10)

        def query(target, topic, reference):
            selected = dict(goal_id=goal, target=target, control='continue',
                            action=dict(verb='inquire', terms=dict(to=target, topic=topic)))
            planning_v58.record(brain, parked, view, selected, dict(accepted=True, reference=reference))

        query('actor.1', 'skills', 'event.1')
        view['at'] = 70
        query('actor.2', 'inventory', 'event.2')
        self.assertEqual([p['reference'] for p in planning_v58.branches(brain, parked, goal)],
                         ['event.1', 'event.2'])
        view['at'] = deadline(brain['plans'][goal], view)
        first = brain['plans'][goal]
        planning_v58.refresh(brain, parked, view, refresh_plans)
        self.assertEqual(first['blocked_by'], 'review_due_without_new_evidence')
        self.assertEqual(brain['plans'][goal]['reference'], 'event.2')

    def test_old_snapshot_can_seed_new_controller(self):
        from prototype.shared_world.cultivation_runtime_v57 import MindRuntime as Old
        from prototype.shared_world.cultivation_runtime_v58 import MindRuntime
        from prototype.shared_world.tools.evaluate_cultivation_v57 import fixture
        old = Old(fixture(8, 98111, 'market'), self.scorer)
        list(old.iter_run(12, 600))
        new = MindRuntime.from_v57(old.checkpoint(), self.scorer)
        self.assertEqual(old.world.dump(), new.world.dump())
        self.assertEqual(old.brains, new.brains)
        self.assertEqual(old.reviews, new.reviews)
