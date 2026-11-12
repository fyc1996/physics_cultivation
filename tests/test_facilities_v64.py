"""Real authoritative-world coverage; no fake inventory or scheduler."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import unittest

from prototype.shared_world.commission_v64 import SocialWorld as CommissionWorld
from prototype.shared_world.facilities_v64 import FacilityWorldMixin, options, FURNACE


class World(FacilityWorldMixin, CommissionWorld):
    pass


class FacilityTests(unittest.TestCase):
    def setUp(self):
        self.world = World.fixture(count=4, seed=197107, variant='workshops',
                                   practice_source=True, redistribute=True)
        self.serial = 0

    def cmd(self, actor, verb, **terms):
        self.serial += 1
        return self.world.command(f'facility-test.{self.serial}', actor, verb, **terms)

    def reserve(self, actor='actor.0', seconds=60, verb='facility_reserve'):
        return self.cmd(actor, verb, facility=FURNACE, seconds=seconds)

    def fund_medium_inputs(self):
        for item, quantity, potency in (('res.dew_herb', 120, 90), ('res.ash', 20, None)):
            self.world._fund('actor.1', item, quantity, potency)

    def test_finite_local_capacity_and_bounded_own_time(self):
        for seconds in (0, -1, True, 86401, 1.5):
            self.assertFalse(self.reserve(seconds=seconds)['accepted'])
        self.assertFalse(self.cmd('actor.0', 'facility_reserve', facility='invented', seconds=60)['accepted'])
        first = self.reserve()
        self.assertTrue(first['accepted'], first)
        self.assertFalse(self.reserve('actor.1')['accepted'])
        self.assertFalse(self.reserve()['accepted'])
        queued = self.reserve('actor.1', verb='facility_enqueue')
        self.assertTrue(queued['accepted'], queued)
        own, = self.world.observe('actor.1')['facility_reservations']
        self.assertEqual((own['start'], own['end']), (self.world.state['now']+60, self.world.state['now']+120))
        self.assertFalse(self.cmd('actor.2', 'facility_reserve', facility=FURNACE, seconds=60, to='actor.1')['accepted'])

    def test_start_end_receipts_expiry_and_no_fake_production(self):
        lots = deepcopy(self.world.state['lots'])
        key = self.reserve()['reference']
        self.assertTrue(self.cmd('actor.0', 'facility_use', reservation=key)['accepted'])
        self.assertTrue(self.world._busy('actor.0'))
        self.assertFalse(self.cmd('actor.0', 'travel', place='guild')['accepted'])
        self.world.advance(60)
        self.assertFalse(self.world._busy('actor.0'))
        row, = self.world.observe('actor.0')['facility_reservations']
        self.assertEqual(row['status'], 'ended')
        self.assertEqual(row['effect'], 'reservation_only')
        self.assertEqual(lots, self.world.state['lots'])
        self.reserve()
        self.world.advance(60)
        self.assertEqual(self.world.observe('actor.0')['facility_reservations'][-1]['status'], 'expired')

    def test_private_delivered_notifications_are_not_grants(self):
        self.assertTrue(self.cmd('actor.1', 'facility_watch', facility=FURNACE)['accepted'])
        key = self.reserve()['reference']
        before = self.world.observe('actor.1')
        self.assertEqual(before['facility_reservations'], [])
        self.assertEqual(before['facility_notifications'], [])
        self.assertFalse(self.cmd('actor.1', 'facility_release', reservation=key)['accepted'])
        self.assertTrue(self.cmd('actor.0', 'facility_release', reservation=key)['accepted'])
        notice, = self.world.observe('actor.1')['facility_notifications']
        self.assertEqual(notice['facility'], FURNACE)
        self.assertEqual(self.world.observe('actor.2')['facility_notifications'], [])
        self.reserve('actor.2')
        self.assertFalse(self.reserve('actor.1')['accepted'])

    def test_native_busy_locality_and_actor_choice(self):
        self.assertTrue(self.cmd('actor.0', 'travel', place='guild')['accepted'])
        self.assertFalse(self.reserve()['accepted'])
        self.world.advance(300)
        self.assertFalse(self.reserve()['accepted'])
        view = self.world.observe('actor.0')
        rows = list(options(view))
        self.assertTrue(rows)
        self.assertEqual(view['facility_reservations'], [])
        for row in rows:
            self.assertEqual(set(row), {'key', 'action', 'target', 'objective', 'domain', 'route', 'evidence_refs'})
            self.assertNotEqual(row['action']['terms'].get('facility'), FURNACE)

    def test_concurrency_replay_restore_and_idempotency(self):
        def run(actor):
            return self.world.command('race.'+actor, actor, 'facility_reserve', facility=FURNACE, seconds=60)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(run, ('actor.0', 'actor.1')))
        self.assertEqual(sum(r['accepted'] for r in results), 1)
        text = self.world.dump()
        restored = World(deepcopy(self.world.state), self.world.native)
        self.assertEqual(restored.dump(), text)
        self.world.restore(text)
        for actor, result in zip(('actor.0', 'actor.1'), results):
            self.assertEqual(run(actor), result)
        with self.assertRaises(ValueError):
            self.world.command('race.actor.0', 'actor.0', 'facility_reserve', facility=FURNACE, seconds=61)
        self.world.advance(60)
        restored.advance(60)
        self.assertEqual(self.world.dump(), restored.dump())

    def test_future_slot_requires_new_choice_and_actual_arrival(self):
        first = self.reserve()['reference']
        second = self.reserve('actor.1', verb='facility_enqueue')['reference']
        self.assertFalse(self.cmd('actor.1', 'facility_use', reservation=second)['accepted'])
        self.cmd('actor.0', 'facility_release', reservation=first)
        # Release does not move another actor's booked interval or start them.
        self.assertFalse(self.cmd('actor.1', 'facility_use', reservation=second)['accepted'])
        self.world.advance(60)
        self.assertFalse(self.world._busy('actor.1'))
        self.assertTrue(self.cmd('actor.1', 'facility_use', reservation=second)['accepted'])
        self.assertTrue(self.cmd('actor.1', 'facility_release', reservation=second)['accepted'])
        self.assertFalse(self.world._busy('actor.1'))

    def test_native_study_respects_rival_slot_and_completes_real_learning(self):
        self.cmd('actor.0', 'travel', place='guild')
        self.cmd('actor.1', 'travel', place='guild')
        self.world.advance(300)
        from prototype.shared_world.cultivation_world_v57 import SCROLL
        self.cmd('actor.1', 'facility_watch', facility=SCROLL)
        key = self.cmd('actor.0', 'facility_reserve', facility=SCROLL, seconds=900)['reference']
        native = self.cmd('actor.1', 'cultivation_study', scroll=SCROLL)
        self.assertFalse(native['accepted'], native)
        self.assertEqual(native['reason'], 'facility_reserved')
        self.assertFalse(self.cmd('actor.2', 'facility_use', reservation=key)['accepted'])
        self.assertTrue(self.cmd('actor.0', 'facility_use', reservation=key)['accepted'])
        native = self.cmd('actor.0', 'cultivation_study', scroll=SCROLL)
        self.assertTrue(native['accepted'], native)
        self.assertFalse(self.cmd('actor.0', 'facility_release', reservation=key)['accepted'])
        self.world.advance(600)
        self.assertIn('actor.0', self.world.state['cultivation_v57']['knowledge'])
        self.assertFalse(self.world._busy('actor.0'))
        row, = self.world.observe('actor.0')['facility_reservations']
        self.assertEqual((row['status'], row['effect']), ('ended', 'native_work'))
        self.assertEqual(len(self.world.observe('actor.1')['facility_notifications']), 1)
        self.assertTrue(self.cmd('actor.1', 'cultivation_study', scroll=SCROLL)['accepted'])

    def test_short_slot_rolls_back_native_start_and_material_consumption(self):
        self.fund_medium_inputs()
        key = self.reserve('actor.1')['reference']
        lots = deepcopy(self.world.state['lots'])
        result = self.cmd('actor.1', 'make', recipe='proc.medium1', heat='controlled')
        self.assertFalse(result['accepted'], result)
        self.assertEqual(result['reason'], 'facility_slot_too_short')
        self.assertEqual(lots, self.world.state['lots'])
        self.assertNotIn('actor.1', self.world.state['supply']['jobs'])
        self.assertTrue(self.cmd('actor.1', 'facility_release', reservation=key)['accepted'])

    def test_native_make_actual_completion_and_cancellation_release(self):
        self.fund_medium_inputs()
        self.cmd('actor.0', 'facility_watch', facility=FURNACE)
        key = self.reserve('actor.1', seconds=20000)['reference']
        # Rival fails on reservation admission even for an otherwise invalid recipe
        # only after native checks; actual holder keeps all native prerequisites.
        self.assertTrue(self.cmd('actor.1', 'facility_use', reservation=key)['accepted'])
        native = self.cmd('actor.1', 'make', recipe='proc.medium1', heat='controlled')
        self.assertTrue(native['accepted'], native)
        restored = World(deepcopy(self.world.state), self.world.native)
        before = sum(l['quantity'] for l in self.world.state['lots'].values()
                     if l['owner'] == 'actor.1' and l['item'] == 'res.medium_g1')
        due = self.world.state['supply']['jobs']['actor.1']['due']
        self.world.advance(due-self.world.state['now'])
        restored.advance(due-restored.state['now'])
        self.assertEqual(self.world.dump(), restored.dump())
        after = sum(l['quantity'] for l in self.world.state['lots'].values()
                    if l['owner'] == 'actor.1' and l['item'] == 'res.medium_g1')
        self.assertEqual(after, before+1)
        self.assertEqual(len(self.world.observe('actor.0')['facility_notifications']), 1)
        self.assertFalse(self.world._busy('actor.1'))
        self.reserve('actor.1', seconds=20000)
        native = self.cmd('actor.1', 'make', recipe='proc.medium1', heat='controlled')
        self.assertTrue(native['accepted'], native)
        self.assertTrue(self.cmd('actor.1', 'cancel')['accepted'])
        self.assertEqual(self.world.observe('actor.1')['facility_reservations'][-1]['status'], 'ended')

    def test_unwatch_and_no_private_calendar_leak(self):
        self.cmd('actor.1', 'facility_watch', facility=FURNACE)
        self.cmd('actor.1', 'facility_unwatch', facility=FURNACE)
        key = self.reserve()['reference']
        self.cmd('actor.0', 'facility_release', reservation=key)
        view = self.world.observe('actor.1')
        self.assertEqual(view['facility_notifications'], [])
        self.assertFalse(any(e['kind'] == 'FacilityReservationChanged' for e in view['events']))

    def test_tampered_calendar_and_notification_rejected(self):
        self.cmd('actor.1', 'facility_watch', facility=FURNACE)
        key = self.reserve()['reference']
        self.cmd('actor.0', 'facility_release', reservation=key)
        for kind, field, value in [('FacilityReservationChanged', 'audience', ['actor.2']),
                                    ('FacilityReleaseDelivered', 'source_ref', 'facility-event.0')]:
            state = deepcopy(self.world.state)
            event = next(e for e in state['events'] if e['kind'] == kind)
            event[field] = value
            with self.assertRaises(ValueError):
                World(state, self.world.native).validate()


if __name__ == '__main__':
    unittest.main()
