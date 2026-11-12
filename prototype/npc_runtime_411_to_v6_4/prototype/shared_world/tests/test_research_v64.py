import json
import unittest

from prototype.shared_world.cultivation_runtime_v64_research import SocialWorld
from prototype.shared_world.research_v64 import EVENT, options
from prototype.shared_world.tools.collect_experience_v59 import Commands
from prototype.shared_world.tools.collect_research_v64 import A, B, C, fixture


class ResearchTests(unittest.TestCase):
    def test_native_consent_work_and_private_evidence_across_restore(self):
        for threshold, expected in ((4, 'supported'), (5, 'refuted')):
            with self.subTest(threshold=threshold):
                world, key = fixture()
                commands = Commands(world, 'research.test')
                self.assertTrue(options(world.observe(A)))
                self.assertFalse(options(world.observe(C)))
                commands.submit(A, 'research_propose', agreement=key, minimum=threshold)
                self.assertFalse(commands.attempt(A, 'research_reply', agreement=key, decision='accept')['accepted'])
                self.assertFalse(commands.attempt(C, 'research_reply', agreement=key, decision='accept')['accepted'])
                commands.submit(B, 'research_reply', agreement=key, decision='accept')
                for actor in (A, B):
                    commands.submit(actor, 'society_work', agreement=key)
                world.advance(250)
                self.assertFalse(commands.attempt(A, 'research_review', agreement=key)['accepted'])
                world.validate()
                saved = world.dump()
                clone = SocialWorld(json.loads(saved), world.native)
                for trial in (world, clone):
                    trial.advance(350)
                    self.assertTrue(trial.command('review', A, 'research_review', agreement=key)['accepted'])
                    evidence, = trial.observe(A)['research_v64']['trials']
                    self.assertEqual((expected, 4, 600), (evidence['review']['outcome'],
                                     evidence['review']['observed'], evidence['review']['work_seconds']))
                    self.assertIsNone(trial.observe(B)['research_v64']['trials'][0]['review'])
                    self.assertFalse(any(row['kind'] == EVENT for row in trial.observe(C)['events']))
                    trial.validate()
                self.assertEqual(world.dump(), clone.dump())

    def test_decline_preserves_work_and_interruption_is_inconclusive(self):
        for answer, interrupted in (('decline', False), ('accept', True)):
            world, key = fixture()
            commands = Commands(world, 'research.end')
            commands.submit(A, 'research_propose', agreement=key, minimum=4)
            commands.submit(B, 'research_reply', agreement=key, decision=answer)
            for actor in (A, B):
                commands.submit(actor, 'society_work', agreement=key)
            if interrupted:
                world.advance(200)
                commands.submit(B, 'cancel')
                commands.submit(A, 'research_review', agreement=key)
                record = world.observe(A)['research_v64']['trials'][0]['review']
                self.assertEqual(('inconclusive', 0, 200), (record['outcome'], record['observed'], record['work_seconds']))
            else:
                world.advance(600)
                self.assertEqual('completed', world.state['social_v55']['agreements'][key]['status'])
                self.assertFalse(commands.attempt(A, 'research_review', agreement=key)['accepted'])
            world.validate()

    def test_late_response_is_rejected_and_forged_audience_breaks_restore(self):
        world, key = fixture()
        commands = Commands(world, 'research.expiry')
        commands.submit(A, 'research_propose', agreement=key, minimum=4)
        world.advance(600)
        self.assertEqual('lapsed', world.observe(B)['research_v64']['trials'][0]['status'])
        self.assertFalse(options(world.observe(B)))
        self.assertFalse(commands.attempt(B, 'research_reply', agreement=key, decision='accept')['accepted'])
        save = json.loads(world.dump())
        event, = [row for row in save['events'] if row['kind'] == EVENT]
        event['audience'].append(C)
        with self.assertRaises(ValueError):
            forged = SocialWorld(save, world.native)
            forged.validate()
