"""G1 domain contracts. Manual authority tests, never model participation."""
import copy
import json
import unittest

try:
    from prototype.shared_world import g1_execution as g1
except ImportError:
    g1 = None

DAY = 86400


class G1ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(g1, 'G1 authority is not implemented yet')

    def world(self, seed=1, count=16, rooms=2):
        return g1.World.fixture(count=count, seed=seed, rooms=rooms)

    def cmd(self, w, actor, verb, **terms):
        cid = 'cmd-' + str(len(w.state['receipts']))
        return w.command(cid, actor, verb, **terms)

    def start(self, w, actor='actor.0', **terms):
        r = self.cmd(w, actor, 'start', **terms)
        self.assertTrue(r['accepted'], r)
        return w.state['attempts'][r['reference']]

    def at_condensation(self, w, actor='actor.0', **terms):
        attempt = self.start(w, actor, **terms)
        w.advance(35*DAY)
        return attempt['id'], w.state['attempts'][attempt['id']]

    def successful(self, **terms):
        for seed in range(1, 30):
            w = self.world(seed)
            aid, a = self.at_condensation(w, **terms)
            if a['phase'] == 'stabilizing':
                return w, aid
        self.fail('no success in bounded test seeds')

    def test_uses_adopted_g1_not_independent_w2(self):
        w = self.world()
        self.assertEqual(w.rules.gate['settling_days'], 30)
        self.assertEqual(w.rules.gate['stabilizing_work_days'], 90)
        self.assertEqual(w.state['actors']['actor.0']['mana'], 46)
        a = self.start(w)
        self.assertEqual(a['due'], w.state['now']+30*DAY)
        self.assertEqual(w.state['consumed']['res.medium_g1'], 4)
        self.assertGreaterEqual(len(w.rules.bindings), 4)

    def test_room_contention_is_atomic_and_commands_are_idempotent(self):
        w = self.world(rooms=1)
        first = w.command('one', 'actor.0', 'start')
        after = w.dump()
        self.assertEqual(first, w.command('one', 'actor.0', 'start'))
        self.assertEqual(after, w.dump())
        r = self.cmd(w, 'actor.1', 'start')
        self.assertFalse(r['accepted'])
        self.assertEqual(r['reason'], 'environment_full')
        self.assertEqual(w.state['consumed']['res.medium_g1'], 4)
        with self.assertRaisesRegex(ValueError, 'command'):
            w.command('one', 'actor.1', 'start')

    def test_assistance_is_bound_at_condensing_and_hidden_effect_does_not_leak(self):
        w = self.world()
        x = self.world()
        x.state['lots']['focus.0']['effective'] = False
        self.assertEqual(w.observe('actor.0'), x.observe('actor.0'))
        self.start(w, assistance='focus.0')
        self.assertEqual(w.state['consumed']['res.g1_focus_draught'], 0)
        w.advance(30*DAY)
        a = w.state['attempts']['attempt.1']
        self.assertEqual(w.state['consumed']['res.g1_focus_draught'], 1)
        self.assertEqual(a['probability'], 700)
        self.assertEqual(w.state['actors']['actor.0']['mana'], 9)
        self.assertNotIn('probability', json.dumps(w.observe('actor.0')))

    def test_expired_assistance_spends_real_dose_without_benefit(self):
        w = self.world()
        w.state['lots']['focus.0']['expires'] = w.state['now'] + DAY
        self.start(w, assistance='focus.0')
        w.advance(30*DAY)
        self.assertEqual(w.state['attempts']['attempt.1']['probability'], 600)
        self.assertEqual(w.state['consumed']['res.g1_focus_draught'], 1)

    def test_chunking_and_save_before_draw_never_resample(self):
        w = self.world()
        self.start(w)
        x = self.world()
        x.restore(w.dump())
        w.advance(36*DAY)
        for _ in range(36):
            x.advance(DAY)
        self.assertEqual(w.dump(), x.dump())
        self.assertEqual(w.state['draw_cursor'], 1)
        saved = w.dump()
        x.restore(saved)
        x.advance(0)
        self.assertEqual(x.dump(), saved)

    def test_success_is_provisional_then_stable_without_free_mana_or_knowledge(self):
        w, aid = self.successful()
        actor = w.state['actors']['actor.0']
        self.assertEqual(actor['stage'], 'realm.foundation.early')
        cap = actor['life_limit_s']
        self.assertEqual(actor['mana'], 9)
        w.advance(90*DAY)
        self.assertEqual(w.state['attempts'][aid]['outcome'], 'stable')
        self.assertEqual(actor['life_limit_s'], cap)
        self.assertEqual(actor['progress'], 0)
        self.assertEqual(actor['method'], 'method.clear_balance')
        self.assertEqual(w.state['draw_cursor'], 1)
        self.assertFalse(self.cmd(w, 'actor.0', 'start')['accepted'])

    def test_pause_deadline_collapses_and_guard_does_not_protect_stabilization(self):
        w, aid = self.successful(assistance='guard.0')
        self.assertTrue(self.cmd(w, 'actor.0', 'cancel')['accepted'])
        self.assertEqual(w.state['attempts'][aid]['phase'], 'paused')
        deadline = w.state['attempts'][aid]['deadline']
        w.advance(deadline-w.state['now']+1)
        actor = w.state['actors']['actor.0']
        self.assertEqual(actor['stage'], 'realm.qi.layer_13')
        self.assertEqual(actor['meridians'], 70)
        self.assertEqual(actor['wound']['required_s'], 14*DAY)

    def test_resume_keeps_original_deadline_and_charges_one_day(self):
        w, aid = self.successful()
        w.advance(10*DAY)
        deadline = w.state['attempts'][aid]['deadline']
        self.cmd(w, 'actor.0', 'cancel')
        w.advance(DAY)
        self.assertTrue(self.cmd(w, 'actor.0', 'resume')['accepted'])
        w.advance(DAY)
        self.assertEqual(w.state['attempts'][aid]['work_s'], 10*DAY)
        self.assertEqual(w.state['attempts'][aid]['deadline'], deadline)

    def test_recovery_returns_only_recorded_loss_and_does_not_restore_progress(self):
        w = self.world()
        w.state['actors']['actor.0']['meridians'] = 80  # unrelated old deficit
        self.start(w, assistance='guard.0')
        w.advance(30*DAY)
        self.cmd(w, 'actor.0', 'cancel')
        a = w.state['actors']['actor.0']
        self.assertEqual(a['meridians'], 75)
        self.assertFalse(self.cmd(w, 'actor.0', 'start')['accepted'])
        self.assertTrue(self.cmd(w, 'actor.0', 'recover')['accepted'])
        a = w.state['actors']['actor.0']
        w.advance(7*DAY-1)
        self.assertEqual(a['meridians'], 75)
        w.advance(1)
        self.assertEqual(a['meridians'], 80)
        self.assertEqual(a['progress'], 9000)
        self.assertIsNone(a['wound'])

    def test_media_spent_on_settling_cancel_and_no_automatic_mana_refill(self):
        w = self.world()
        self.start(w)
        self.cmd(w, 'actor.0', 'cancel')
        self.assertEqual(w.state['consumed']['res.medium_g1'], 4)
        self.assertEqual(w.state['draw_cursor'], 0)
        self.assertIsNone(w.state['actors']['actor.0']['wound'])
        w.advance(DAY)
        self.assertEqual(w.state['actors']['actor.0']['mana'], 46)

    def test_real_sale_rechecks_stock_and_requires_both_commands(self):
        w = self.world()
        post = self.cmd(w, 'actor.0', 'sell', lot='focus.0', quantity=1, price=7)
        self.assertTrue(post['accepted'])
        self.assertEqual(w.state['actors']['actor.1']['money'], 40)
        self.assertTrue(self.cmd(w, 'actor.1', 'accept', offer=post['reference'])['accepted'])
        self.assertEqual(w.state['actors']['actor.1']['money'], 33)
        self.assertEqual(w.state['actors']['actor.0']['money'], 47)
        self.assertEqual(w.state['lots']['focus.0']['owner'], 'actor.1')
        self.assertFalse(self.cmd(w, 'actor.2', 'accept', offer=post['reference'])['accepted'])
        w.validate()

    def test_death_at_phase_boundary_precedes_provisional_life_grant(self):
        w = self.world()
        actor = w.state['actors']['actor.0']
        actor['birth_at'] = w.state['now']+35*DAY-actor['life_limit_s']
        self.start(w)
        w.advance(35*DAY)
        self.assertFalse(actor['alive'])
        self.assertEqual(w.state['draw_cursor'], 0)
        self.assertEqual(actor['stage'], 'realm.qi.layer_13')

    def test_restore_rejects_bad_ledger_or_random_cursor_without_publication(self):
        w = self.world()
        saved = w.dump()
        data = json.loads(saved)
        data['draw_cursor'] = 7
        with self.assertRaises(ValueError):
            w.restore(json.dumps(data))
        self.assertEqual(w.dump(), saved)
        data = json.loads(saved)
        data['lots']['medium.0']['quantity'] += 4
        with self.assertRaises(ValueError):
            w.restore(json.dumps(data))
        self.assertEqual(w.dump(), saved)

    def test_provisional_save_cannot_erase_draw_and_restart_random_stream(self):
        w, aid = self.successful()
        saved = w.dump()
        data = json.loads(saved)
        data['attempts'][aid].update(draw=None, draw_index=None)
        data['draw_cursor'] = 0
        with self.assertRaises(ValueError):
            w.restore(json.dumps(data))
        self.assertEqual(w.dump(), saved)

    def test_restore_preserves_observation_order_and_simultaneous_draw_order(self):
        w = self.world(rooms=16)
        for actor in w.state['actors']:
            self.start(w, actor)
        x = self.world()
        x.restore(w.dump())
        self.assertEqual(w.observe('actor.0'), x.observe('actor.0'))
        w.advance(35*DAY)
        x.advance(35*DAY)
        self.assertEqual(w.dump(), x.dump())

    def test_restore_rejects_shortened_phase_timers_and_missing_stabilization_work(self):
        w = self.world()
        a = self.start(w)
        data = json.loads(w.dump())
        data['attempts'][a['id']]['due'] = data['now']+1
        with self.assertRaises(ValueError):
            w.restore(json.dumps(data))
        w, aid = self.successful()
        before = w.dump()
        data = json.loads(before)
        data['attempts'][aid]['due'] = data['now']+1
        with self.assertRaises(ValueError):
            w.restore(json.dumps(data))
        self.assertEqual(w.dump(), before)

    def test_restore_rejects_expired_living_actor_including_life_debt(self):
        w = self.world()
        before = w.dump()
        for field in ('birth_at', 'life_debt_s'):
            data = json.loads(before)
            p = data['actors']['actor.0']
            if field == 'birth_at':
                p[field] = data['now']-p['life_limit_s']
            else:
                p[field] = p['life_limit_s']-(data['now']-p['birth_at'])
            with self.subTest(field=field), self.assertRaises(ValueError):
                w.restore(json.dumps(data))
            self.assertEqual(w.dump(), before)

    def test_restore_binds_wound_duration_and_identity_to_actual_backlash(self):
        w = self.world()
        self.start(w)
        w.advance(30*DAY)
        self.cmd(w, 'actor.0', 'cancel')
        before = w.dump()
        for key, value in [('required_s', 1), ('loss', 0), ('id', 'wound.fiction')]:
            data = json.loads(before)
            data['actors']['actor.0']['wound'][key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                w.restore(json.dumps(data))
            self.assertEqual(w.dump(), before)


if __name__ == '__main__':
    unittest.main()
