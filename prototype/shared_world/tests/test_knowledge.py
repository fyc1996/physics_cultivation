import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from native import NativeWorld
from knowledge import observe, policy_input
from decisions import candidates


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.w = NativeWorld(8, 7, 1)
        self.addCleanup(self.w.close)

    def test_hidden_assets_do_not_change_input_or_candidates(self):
        w = self.w.state()
        a = observe(w, 1)
        w['actors'][0]['money'] = 999999
        w['actors'][0]['inventory'] = [0, 0, 0, 888]
        w['actors'][0]['knows_ink'] = False
        b = observe(w, 1)
        self.assertEqual(a, b)
        self.assertEqual(candidates(a, {'growth': 70, 'wealth': 30, 'learning': 50}),
                         candidates(b, {'growth': 70, 'wealth': 30, 'learning': 50}))

    def test_old_offer_does_not_change_without_observation(self):
        r = self.w.command('sale', 0, 'sell', item=0, quantity=1000, price=2)
        old = observe(self.w.state(), 1)
        frozen = copy.deepcopy(old)
        candidates(old, {'growth': 70})
        self.assertEqual(old, frozen)
        self.w.command('purchase', 2, 'accept', r['reference'])
        self.assertEqual(old, frozen)
        self.assertEqual(old['offers'][0]['status'], 'open')
        new = observe(self.w.state(), 1, old)
        self.assertEqual(new['offers'][0]['status'], 'done')

    def test_private_failure_not_sent_to_bystander(self):
        self.w.command('failure', 0, 'process', item=3, quantity=0)
        # Actor 0 starts processing, actor 1 is rejected for unknown recipe.
        self.w.command('private', 1, 'process')
        state = self.w.state()
        self.assertTrue(any(e['kind'] == 'Rejected' for e in observe(state, 1)['feedback']))
        self.assertFalse(any(e['kind'] == 'Rejected' for e in observe(state, 2)['feedback']))

    def test_policy_input_omits_debug_and_other_private_states(self):
        view = observe(self.w.state(), 1)
        options = candidates(view, {'growth': 70, 'wealth': 30, 'learning': 50})
        encoded = policy_input(view, options, {'growth': 70, 'wealth': 30, 'learning': 50}, None)
        self.assertNotIn('actors', encoded)
        self.assertNotIn('initial', encoded)
        self.assertNotIn('content_binding', encoded)
        self.assertEqual(encoded['self']['entity_id'], 'npc-1')

    def test_person_knows_own_ongoing_work_and_scoped_contract_experience(self):
        ref = self.w.command('lesson', 0, 'teach', price=2)['reference']
        self.w.command('pupil', 1, 'accept', ref)
        pupil = observe(self.w.state(), 1)
        stranger = observe(self.w.state(), 2)
        self.assertEqual(pupil['ongoing'][0]['kind'], 'learn')
        self.assertIn('tuition', pupil['ongoing'][0]['cancel_effect'])
        self.assertEqual(stranger['ongoing'], [])
        self.assertEqual(stranger['agreements'], [])
        self.w.command('teacher-stops', 0, 'cancel')
        pupil = observe(self.w.state(), 1, pupil)
        self.assertEqual(pupil['experiences']['0']['CancelledByPartner'], 1)
        stranger = observe(self.w.state(), 2, stranger)
        self.assertNotIn('0', stranger['experiences'])


if __name__ == '__main__':
    unittest.main()
