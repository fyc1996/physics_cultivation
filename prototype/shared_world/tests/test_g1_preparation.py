import copy
import json
import unittest

try:
    from prototype.shared_world.native_growth import NativeGrowth
    from prototype.shared_world.g1_preparation import World
except ImportError:
    NativeGrowth = World = None

DAY = 86400


class NativeGrowthTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(NativeGrowth, 'native stateless growth adapter missing')
        self.n = NativeGrowth()

    def test_exact_existing_growth_budget_and_fractional_chunking(self):
        full = self.n.growth('realm.qi.layer_13', 'method.clear_balance', [50]*5, (9000, 0, 1), 180*DAY)
        self.assertEqual(full[:3], (10000, 0, 1))
        state = (9000, 0, 1)
        for _ in range(37):
            state = self.n.growth('realm.qi.layer_13', 'method.clear_balance', [50]*5, state, 12345)[:3]
        whole = self.n.growth('realm.qi.layer_13', 'method.clear_balance', [50]*5, (9000, 0, 1), 37*12345)
        self.assertEqual(state, whole[:3])

    def test_control_bands_and_rest_are_not_free_growth(self):
        self.assertEqual(self.n.training(39, 0, 8*3600), (40, 0))
        self.assertEqual(self.n.training(40, 0, 24*3600), (41, 0))
        self.assertEqual(self.n.training(80, 0, 72*3600), (81, 0))
        self.assertEqual(self.n.breath(9, 46, 60, 0, 3600), (9, 20700000))

    def test_native_rejects_invalid_or_overflowing_inputs(self):
        for call in (lambda: self.n.training(40, 24*3600, 1),
                     lambda: self.n.breath(47, 46, 60, 0, 1),
                     lambda: self.n.breath(0, 46, 60, 0, 2**63-1)):
            with self.assertRaises(ValueError):
                call()


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(World, 'unified preparation world missing')
        self.w = World.fixture(count=16, seed=17, rooms=2)

    def cmd(self, actor, verb, **terms):
        return self.w.command('p.'+str(len(self.w.state['receipts'])), actor, verb, **terms)

    def test_growth_and_g1_use_same_actor_and_time(self):
        p = self.w.state['actors']['actor.0']
        p['progress'] = 9000
        self.assertTrue(self.cmd('actor.0', 'cultivate', seconds=180*DAY)['accepted'])
        self.assertFalse(self.cmd('actor.0', 'start')['accepted'])
        self.w.advance(180*DAY)
        self.assertEqual(self.w.state['actors']['actor.0']['progress'], 10000)
        self.assertEqual(self.w.state['actors']['actor.0']['mana'], 46)

    def test_breath_prep_remainder_cancel_and_no_passive_refill(self):
        p = self.w.state['actors']['actor.0']
        p['mana'] = 9
        self.assertTrue(self.cmd('actor.0', 'breathe', seconds=3660)['accepted'])
        self.w.advance(60)
        self.assertEqual(self.w.state['actors']['actor.0']['mana'], 9)
        self.w.advance(3600)
        self.assertEqual(self.w.state['actors']['actor.0']['mana_remainder'], 20700000)
        self.w.advance(DAY)
        self.assertEqual(self.w.state['actors']['actor.0']['mana'], 9)
        self.assertTrue(self.cmd('actor.0', 'breathe', seconds=3660)['accepted'])
        self.w.advance(3660)
        self.assertEqual(self.w.state['actors']['actor.0']['mana'], 10)
        self.assertEqual(self.w.state['actors']['actor.0']['progress'], 10000)

    def test_training_requires_real_assessment_and_scarce_tools(self):
        self.w.state['actors']['actor.0']['control'] = 40
        r = self.cmd('actor.0', 'train_control', seconds=24*3600)
        self.assertTrue(r['accepted'])
        self.assertFalse(self.cmd('actor.1', 'train_control', seconds=3600)['accepted'])
        self.w.advance(12*3600)
        self.cmd('actor.0', 'cancel')
        self.assertEqual(self.w.state['actors']['actor.0']['control'], 40)
        self.assertEqual(self.w.state['actors']['actor.0']['control_work_s'], 12*3600)
        self.assertTrue(self.cmd('actor.0', 'train_control', seconds=12*3600)['accepted'])
        self.w.advance(12*3600)
        self.assertEqual(self.w.state['actors']['actor.0']['control'], 41)

    def test_save_resume_and_time_chunks_are_exact(self):
        self.w.state['actors']['actor.0']['progress'] = 9990
        self.w.state['actors']['actor.1']['mana'] = 9
        self.cmd('actor.0', 'cultivate', seconds=10*DAY)
        self.cmd('actor.1', 'breathe', seconds=10*DAY)
        x = World.fixture(count=16, seed=1)
        x.restore(self.w.dump())
        self.w.advance(10*DAY)
        for _ in range(240):
            x.advance(3600)
        self.assertEqual(self.w.dump(), x.dump())

    def test_preparation_save_rejects_work_or_execution_binding_tampering(self):
        self.w.state['actors']['actor.0']['mana'] = 9
        self.cmd('actor.0', 'breathe', seconds=10*DAY)
        self.w.advance(DAY)
        before = self.w.dump()
        for key in ('work', 'binding'):
            data = json.loads(before)
            if key == 'work':
                data['preparation']['jobs']['actor.0']['work_s'] += 1
            else:
                data['preparation']['native_binding'] = 'fake'
            with self.assertRaises(ValueError):
                self.w.restore(json.dumps(data))
            self.assertEqual(self.w.dump(), before)

    def test_waiting_k_does_not_leak_hidden_efficacy(self):
        other = World.fixture(count=16, seed=17)
        other.state['lots']['focus.0']['effective'] = False
        self.assertEqual(self.w.observe('actor.0'), other.observe('actor.0'))

    def test_recovery_reaccumulation_and_mana_are_real_but_do_not_refresh_materials(self):
        self.assertTrue(self.cmd('actor.0', 'start')['accepted'])
        self.w.advance(30*DAY)
        self.assertTrue(self.cmd('actor.0', 'cancel')['accepted'])
        self.assertTrue(self.cmd('actor.0', 'recover')['accepted'])
        self.w.advance(14*DAY)
        self.assertEqual(self.w.state['actors']['actor.0']['progress'], 9000)
        self.assertTrue(self.cmd('actor.0', 'cultivate', seconds=180*DAY)['accepted'])
        self.w.advance(180*DAY)
        self.assertTrue(self.cmd('actor.0', 'breathe', seconds=100*3600)['accepted'])
        self.w.advance(100*3600)
        p = self.w.state['actors']['actor.0']
        self.assertEqual((p['progress'], p['mana']), (10000, 46))
        self.assertIsNone(p['wound'])
        self.assertFalse(self.cmd('actor.0', 'start')['accepted'])
        self.assertEqual(self.w.state['consumed']['res.medium_g1'], 4)

    def test_promotion_does_not_copy_qi_control_and_breath_uses_new_capacity(self):
        for seed in range(1, 20):
            self.w = World.fixture(count=16, seed=seed)
            self.cmd('actor.0', 'start')
            self.w.advance(35*DAY)
            if self.w.state['actors']['actor.0']['stage'] == 'realm.foundation.early':
                break
        p = self.w.state['actors']['actor.0']
        self.assertEqual((p['control'], p['chapter_learned']), (0, False))
        self.cmd('actor.0', 'cancel')
        self.assertFalse(self.cmd('actor.0', 'train_control', seconds=DAY)['accepted'])
        self.assertTrue(self.cmd('actor.0', 'breathe', seconds=3660)['accepted'])
        self.w.advance(3660)
        self.assertEqual(self.w.state['actors']['actor.0']['mana'], 10)

    def test_death_releases_ordinary_work_and_never_refills_on_wait(self):
        p = self.w.state['actors']['actor.0']
        p['birth_at'] = self.w.state['now']+DAY-p['life_limit_s']
        p['progress'] = 9000
        self.cmd('actor.0', 'cultivate', seconds=10*DAY)
        self.w.advance(10*DAY)
        self.assertFalse(self.w.state['actors']['actor.0']['alive'])
        self.assertNotIn('actor.0', self.w.state['preparation']['jobs'])
        self.assertLess(self.w.state['actors']['actor.0']['progress'], 10000)

    def test_provisional_collapse_ends_breath_before_old_capacity_can_be_reused(self):
        self.w = World.fixture(count=16, seed=4)
        self.cmd('actor.0', 'start')
        self.w.advance(35*DAY)
        self.assertEqual(self.w.state['actors']['actor.0']['stage'], 'realm.foundation.early')
        self.cmd('actor.0', 'cancel')
        self.cmd('actor.0', 'breathe', seconds=360*DAY)
        self.w.advance(360*DAY)
        p = self.w.state['actors']['actor.0']
        self.assertEqual((p['stage'], p['mana_capacity']), ('realm.qi.layer_13', 46))
        self.assertLessEqual(p['mana'], 46)
        self.assertNotIn('actor.0', self.w.state['preparation']['jobs'])

    def test_restore_rejects_accelerated_source_stage_or_changed_timing(self):
        self.w.state['actors']['actor.0']['progress'] = 9000
        self.cmd('actor.0', 'cultivate', seconds=10*DAY)
        before = self.w.dump()
        for field in ('stage', 'due', 'requested_s'):
            data = json.loads(before)
            job = data['preparation']['jobs']['actor.0']
            if field == 'stage':
                job['initial'][field] = 'realm.qi.layer_01'
            else:
                job[field] += 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.w.restore(json.dumps(data))
            self.assertEqual(self.w.dump(), before)

    def test_large_known_history_does_not_make_each_command_copy_all_knowledge(self):
        import tracemalloc
        for p in self.w.state['actors'].values():
            view = self.w.observe(p['id'])
            p['K']['large_previous_notice_history'] = [dict(id=i, price=i, status='previous',
                item='res.medium_g1', maker='actor.1') for i in range(2000)]
        before = self.w.dump()
        tracemalloc.start()
        self.cmd('actor.0', 'breathe', seconds=DAY)  # full mana -> rejected transaction
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        self.assertLess(peak, 2*1024*1024)
        after = json.loads(self.w.dump())
        previous = json.loads(before)
        after.pop('receipts'); previous.pop('receipts')
        self.assertEqual(after, previous)

    def test_failed_publication_restores_jobs_history_events_and_known_snapshots(self):
        from unittest.mock import patch
        self.w.state['actors']['actor.0']['progress'] = 9000
        self.cmd('actor.0', 'cultivate', seconds=DAY)
        self.w.advance(3600)
        self.w.observe('actor.0')
        before = self.w.dump()
        with patch.object(self.w, 'validate', side_effect=RuntimeError('publication fault')):
            with self.assertRaisesRegex(RuntimeError, 'publication fault'):
                self.cmd('actor.0', 'cancel')
        self.assertEqual(self.w.dump(), before)
        self.w.validate()
        self.assertTrue(self.cmd('actor.0', 'cancel')['accepted'])


if __name__ == '__main__':
    unittest.main()
