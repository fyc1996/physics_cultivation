import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from native import NativeWorld


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.w = NativeWorld(8, 7, 1)
        self.addCleanup(self.w.close)

    def cmd(self, actor, verb, target=-1, item=0, quantity=0, price=0, cid=None):
        return self.w.command(cid or f't-{self.w.state()["sequence"]}', actor, verb,
                              target, item, quantity, price)

    def test_trade_requires_both_consents_and_is_idempotent(self):
        before = self.w.state()
        r = self.cmd(0, 'sell', item=0, quantity=1000, price=2)
        self.assertTrue(r['accepted'])
        self.assertEqual(self.w.state()['actors'][0]['inventory'], before['actors'][0]['inventory'])
        offer = r['reference']
        r = self.cmd(1, 'accept', offer, cid='buy-once')
        self.assertTrue(r['accepted'])
        after = self.w.state()
        self.assertEqual(after['actors'][0]['money'], before['actors'][0]['money'] + 2)
        self.assertEqual(after['actors'][1]['money'], before['actors'][1]['money'] - 2)
        self.assertEqual(after['actors'][1]['inventory'][0], before['actors'][1]['inventory'][0] + 1000)
        self.assertEqual(self.cmd(1, 'accept', offer, cid='buy-once'), r)
        self.assertEqual(self.w.state(), after)
        self.assertFalse(self.cmd(2, 'accept', offer)['accepted'])

    def test_finite_stock_and_workstation(self):
        initial = self.w.state()['stock'][0]
        self.assertTrue(self.cmd(2, 'gather', item=0, quantity=initial)['accepted'])
        self.assertFalse(self.cmd(3, 'gather', item=0, quantity=1)['accepted'])
        self.w.advance(3600)
        self.assertEqual(self.w.state()['stock'][0], 0)
        self.assertTrue(self.cmd(0, 'process')['accepted'])
        self.assertFalse(self.cmd(4, 'process')['accepted'])
        self.w.advance(3600)
        self.assertEqual(self.w.state()['actors'][0]['inventory'][3], 200)

    def test_commission_escrow_consent_and_actual_settlement(self):
        before = self.w.state()
        r = self.cmd(0, 'commission', price=3)
        self.assertTrue(r['accepted'])
        middle = self.w.state()
        self.assertEqual(middle['actors'][0]['money'], before['actors'][0]['money'] - 3)
        self.assertEqual(middle['actors'][0]['inventory'][0], before['actors'][0]['inventory'][0] - 1000)
        self.assertEqual(middle['actors'][0]['inventory'][3], 0)
        self.assertTrue(self.cmd(4, 'accept', r['reference'])['accepted'])
        self.w.advance(3600)
        after = self.w.state()
        self.assertEqual(after['actors'][0]['inventory'][3], 200)
        self.assertEqual(after['actors'][4]['money'], before['actors'][4]['money'] + 3)

    def test_refusal_and_cancel_preserve_real_cost(self):
        r = self.cmd(0, 'commission', price=3)
        before = self.w.state()['actors'][0]
        self.assertTrue(self.cmd(1, 'decline', r['reference'])['accepted'])
        self.assertEqual(self.w.state()['actors'][0], before)
        self.assertTrue(self.cmd(0, 'withdraw', r['reference'])['accepted'])
        self.assertTrue(self.cmd(0, 'process')['accepted'])
        self.assertTrue(self.cmd(0, 'cancel')['accepted'])
        self.assertEqual(self.w.state()['actors'][0]['inventory'][3], 0)
        self.assertEqual(self.w.state()['consumed'][0], 1000)

    def test_growth_and_inflight_snapshot_equivalence(self):
        self.assertTrue(self.cmd(0, 'cultivate')['accepted'])
        self.assertTrue(self.cmd(4, 'process')['accepted'])
        self.w.advance(1800)
        saved = self.w.dump()
        other = NativeWorld(2, 1, 1)
        self.addCleanup(other.close)
        other.restore(saved)
        self.w.advance(84600)
        for _ in range(47):
            other.advance(1800)
        self.assertEqual(self.w.state(), other.state())
        self.assertGreater(self.w.state()['actors'][0]['progress'], 0)

    def test_duplicate_payload_and_bad_snapshot_rejected(self):
        self.cmd(0, 'wait', quantity=3600, cid='same')
        self.assertFalse(self.cmd(1, 'wait', quantity=3600, cid='same')['accepted'])
        before = self.w.state()
        with self.assertRaises(ValueError):
            self.w.restore(self.w.dump()[:-8])
        self.assertEqual(self.w.state(), before)

    def test_unknown_job_kind_in_snapshot_is_rejected(self):
        self.assertTrue(self.cmd(0, 'process')['accepted'])
        before = self.w.state()
        with self.assertRaises(ValueError):
            self.w.restore(self.w.dump().replace('"process"', '"unimplemented"'))
        self.assertEqual(self.w.state(), before)

    def test_busy_plan_can_be_reviewed_and_teacher_can_interrupt(self):
        r = self.cmd(0, 'teach', price=2)
        self.assertTrue(self.cmd(1, 'accept', r['reference'])['accepted'])
        self.assertTrue(self.cmd(1, 'continue')['accepted'])
        self.assertTrue(self.cmd(0, 'cancel')['accepted'])
        self.w.advance(8 * 3600)
        self.assertFalse(self.w.state()['actors'][1]['knows_ink'])

    def test_wait_cannot_be_restored_as_unfunded_processing(self):
        self.assertTrue(self.cmd(0, 'wait', quantity=3600)['accepted'])
        before = self.w.state()
        altered = self.w.dump().replace('"wait" 0 ', '"process" 0 ', 1)
        self.assertNotEqual(altered, self.w.dump())
        with self.assertRaises(ValueError):
            self.w.restore(altered)
        self.assertEqual(self.w.state(), before)

    def test_lifespan_interrupts_processing_before_product(self):
        year = 360 * 86400
        now = self.w.state()['now']
        original = str(now - 16 * year)
        base = self.w.dump()
        for deadline in (3600, 1800):
            # Lifetime wins both a simultaneous completion and an earlier boundary.
            self.w.restore(base.replace(original, str(now - 120 * year + deadline), 1))
            self.assertTrue(self.cmd(0, 'process')['accepted'])
            other = NativeWorld(2, 1, 1)
            self.addCleanup(other.close)
            other.restore(self.w.dump())
            self.w.advance(3600)
            other.advance(1800)
            other.advance(1800)
            state = self.w.state()
            self.assertFalse(state['actors'][0]['alive'])
            self.assertEqual(state['actors'][0]['inventory'][3], 0)
            self.assertFalse(state['workstation_busy'])
            self.assertEqual(state, other.state())

    def test_stage_full_releases_shared_job_at_exact_boundary(self):
        snapshot = self.w.dump().replace('50 50 50 50 50 0 0 1\n',
                                         '50 50 50 50 50 9999 0 1\n', 1)
        self.w.restore(snapshot)
        self.assertTrue(self.cmd(0, 'cultivate')['accepted'])
        other = NativeWorld(2, 1, 1)
        self.addCleanup(other.close)
        other.restore(self.w.dump())
        self.w.advance(43200)
        self.assertEqual(self.w.state()['actors'][0]['progress'], 10000)
        self.assertFalse(self.w.state()['actors'][0]['busy'])
        self.w.advance(43200)
        other.advance(86400)
        self.assertEqual(self.w.state(), other.state())

    def test_growth_actor_ids_must_bind_shared_people_before_restore(self):
        before = self.w.state()
        snapshot = self.w.dump().replace('npc-0', 'npc-unknown')
        with self.assertRaises(ValueError):
            self.w.restore(snapshot)
        self.assertEqual(self.w.state(), before)


if __name__ == '__main__':
    unittest.main()
