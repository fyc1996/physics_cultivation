import json
import unittest

import torch

from prototype.npc_policy.checkpoint_v62 import load
from prototype.shared_world.cultivation_runtime_v62 import MindRuntime, SocialWorld, current_work
from prototype.shared_world.tests.test_runtime_v55 import strip_timings
from prototype.shared_world.tools.collect_experience_v59 import Commands


MANIFEST = 'prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json'


class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        cls.scorer = load(MANIFEST)

    def runtime(self):
        return MindRuntime(SocialWorld.fixture(count=8, seed=68231, variant='herb_valley',
                                               rooms=2, practice_source=True,
                                               notice_delay=300, redistribute=True), self.scorer)

    def test_real_long_attempt_changes_the_journey_commitment_choices(self):
        runtime = self.runtime()
        world = runtime.world
        a, b = 'actor.7', 'actor.5'
        setup = Commands(world, 'v62.busy-journey')
        setup.move(a, 'valley')
        setup.move(b, 'valley')
        setup.submit(a, 'inquire', to=b, topic='skills')
        setup.submit(b, 'start_with_lots', inputs=[dict(lot='medium.5', quantity=4)], assistance='guard.4')
        attempt = current_work(world.observe(b))
        proposal = setup.submit(a, 'journey_propose', to=b, quantity=3, ttl=800)
        choice = runtime._decide(b)
        self.assertGreater(attempt['due'] - choice['at'], 20*86400)
        plans = choice['mind_decision']['plans_compared']
        blind_accept = [plan for plan in plans if plan['action'] ==
                        dict(verb='journey_respond', terms=dict(proposal=proposal, version=1, decision='accept'))]
        self.assertEqual(len(blind_accept), 1)
        self.assertEqual(blind_accept[0]['feasibility'], 'blocked')
        self.assertFalse(blind_accept[0]['selected'])
        if choice['action']['verb'] != 'cancel':
            self.assertEqual(attempt, choice['work_after'])
        self.assertLessEqual(len(plans), 12)
        self.assertLessEqual(len({p['goal_id'] for p in plans}), 3)

    def test_only_delivered_private_evidence_enters_plan_comparison(self):
        left, right = self.runtime(), self.runtime()
        commands = Commands(right.world, 'private.v62')
        commands.submit('actor.5', 'claim', to='actor.3', topic='money', value=19)
        a = left._decide('actor.0')
        b = right._decide('actor.0')
        self.assertEqual(a['action'], b['action'])
        self.assertEqual(a['mind_decision']['plans_compared'], b['mind_decision']['plans_compared'])

    def test_snapshot_replays_choices_and_agenda(self):
        runtime = self.runtime()
        self.assertEqual(12, len(list(runtime.iter_run(12, 1200))))
        saved = json.loads(json.dumps(runtime.checkpoint()))
        restored = MindRuntime.restore(saved, self.scorer)
        self.assertEqual(saved, restored.checkpoint())
        self.assertTrue(any(restored.agendas.values()))
        self.assertEqual(strip_timings(list(runtime.iter_run(8, 1200))),
                         strip_timings(list(restored.iter_run(8, 1200))))


if __name__ == '__main__':
    unittest.main()
