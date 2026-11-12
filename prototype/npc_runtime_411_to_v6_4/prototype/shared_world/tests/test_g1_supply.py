import json
import unittest
try:
    from prototype.shared_world.g1_supply import World
except ImportError:
    World = None

DAY = 86400


class SupplyTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(World, 'real supply execution missing')
        self.w = World.fixture(count=16, seed=17, plants=2)

    def cmd(self, actor, verb, **terms):
        return self.w.command('s.'+str(len(self.w.state['receipts'])), actor, verb, **terms)

    def make_inputs(self):
        self.w._fund('actor.1', 'res.dew_herb', 200, potency=100)
        self.w._fund('actor.1', 'res.binder', 200)

    def amount(self, item, actor='actor.1'):
        return sum(l['quantity'] for l in self.w.state['lots'].values() if l['item']==item and l['owner']==actor)

    def test_adopted_ecology_and_no_growth_without_real_care(self):
        p = self.w.state['supply']['plants']['plant.1']
        self.assertEqual(p['growth_s'], 300*DAY)
        self.w.advance(10*DAY)
        self.assertFalse(p['alive'])
        self.assertEqual(p['growth_s'], 300*DAY)

    def test_care_has_real_water_compost_and_body_cost(self):
        self.assertTrue(self.cmd('actor.0', 'tend', days=30)['accepted'])
        self.assertFalse(self.cmd('actor.0', 'cultivate', seconds=DAY)['accepted'])
        self.w.advance(30*DAY)
        self.assertEqual(self.w.state['supply']['plants']['plant.1']['growth_s'], 330*DAY)
        self.assertEqual(self.w.state['consumed']['res.clean_water'], 120)
        self.assertEqual(self.w.state['consumed']['res.compost'], 40)
        self.w.validate()

    def test_water_is_not_spent_twice_and_split_time_is_identical(self):
        self.cmd('actor.0', 'tend', days=30)
        x = World.fixture(count=16, plants=2)
        x.restore(self.w.dump())
        self.w.advance(30*DAY)
        for _ in range(720):
            x.advance(3600)
        self.assertEqual(self.w.dump(), x.dump())

    def test_harvest_and_seed_collection_cannot_double_claim(self):
        self.w = World.fixture(count=16, plants=1, initial_age_days=449)
        self.cmd('actor.0', 'tend', days=1)
        self.w.advance(DAY)
        self.assertTrue(self.cmd('actor.0', 'harvest', plant='plant.1', product='seed')['accepted'])
        self.w.advance(1800)
        self.assertEqual(self.amount('res.herb_seed', 'actor.0'), 45)
        self.assertFalse(self.cmd('actor.0', 'harvest', plant='plant.1', product='herb')['accepted'])
        self.assertEqual(self.amount('res.dew_herb', 'actor.0'), 0)
        self.assertTrue(self.cmd('actor.0', 'sow')['accepted'])
        self.w.advance(3600)
        self.assertEqual(self.w.state['supply']['plants']['plant.2']['growth_s'], 0)

    def test_medium_requires_actual_inputs_fire_time_and_mana(self):
        self.make_inputs()
        before = self.w.state['actors']['actor.1']['mana']
        self.assertTrue(self.cmd('actor.1', 'make', recipe='proc.medium1', heat='controlled')['accepted'])
        self.w.advance(4*3600+10)
        self.assertEqual(self.amount('res.medium_g1'), 5)  #4 original +1 real product
        self.assertEqual(self.w.state['actors']['actor.1']['mana'], before-9)
        self.assertEqual(self.w.state['consumed']['res.charcoal'], 667)
        self.assertEqual(self.w.state['supply']['furnace_condition'], 99)

    def test_low_stability_is_wasted_attempt_instead_of_free_success(self):
        self.make_inputs()
        self.cmd('actor.1', 'make', recipe='proc.medium1', heat='stove')
        self.w.advance(4*3600)
        self.assertEqual(self.amount('res.medium_g1'), 4)
        self.assertEqual(self.w.state['consumed']['res.dew_herb'], 50)

    def test_mana_exhaustion_cancels_heat_with_only_actual_burn_ash(self):
        self.make_inputs()
        self.w.state['actors']['actor.1']['mana'] = 2
        initial_ash = self.amount('res.ash')
        self.cmd('actor.1', 'make', recipe='proc.medium1', heat='controlled')
        self.w.advance(DAY)
        self.assertEqual(self.w.state['actors']['actor.1']['mana'], 0)
        self.assertEqual(self.amount('res.medium_g1'), 4)
        self.assertEqual(self.amount('res.ash'), initial_ash-10+4)

    def test_cancel_committed_batch_never_refunds_or_duplicates_ash(self):
        self.make_inputs()
        self.cmd('actor.1', 'make', recipe='proc.medium1', heat='controlled')
        self.w.advance(7210)
        r = self.w.command('cancel-one', 'actor.1', 'cancel')
        self.assertTrue(r['accepted'])
        before = self.w.dump()
        self.assertEqual(r, self.w.command('cancel-one', 'actor.1', 'cancel'))
        self.assertEqual(self.w.dump(), before)
        self.assertEqual(self.amount('res.medium_g1'), 4)

    def test_freshness_and_potency_are_private_and_bad_inputs_do_not_clean(self):
        self.make_inputs()
        x = World.fixture(count=16, plants=2)
        x.restore(self.w.dump())
        herb = next(l for l in x.state['lots'].values() if l['item']=='res.dew_herb')
        herb['potency'] = 1
        self.assertEqual(self.w.observe('actor.1'), x.observe('actor.1'))
        self.assertTrue(x.command('bad-batch', 'actor.1', 'make', recipe='proc.medium1', heat='controlled')['accepted'])
        x.advance(14410)
        self.assertEqual(sum(l['quantity'] for l in x.state['lots'].values() if l['owner']=='actor.1' and l['item']=='res.medium_g1'), 4)

    def test_binder_is_produced_from_real_rice_and_water(self):
        self.cmd('actor.1', 'draw_water', quantity=1)
        self.w.advance(300)
        self.cmd('actor.1', 'make', recipe='proc.binder', heat='stove')
        self.w.advance(1800)
        self.assertEqual(self.amount('res.binder'), 200)
        self.assertEqual(self.w.state['consumed']['res.rice'], 100)
        self.assertEqual(self.w.state['consumed']['res.clean_water'], 1)

    def test_supply_save_corruption_is_rejected_before_publication(self):
        self.cmd('actor.0', 'tend', days=30)
        self.w.advance(DAY)
        saved = self.w.dump()
        for field in ('water', 'growth', 'produced'):
            data = json.loads(saved)
            if field=='water': data['supply']['water']['stored_n'] += 86400
            elif field=='growth': data['supply']['plants']['plant.1']['growth_s'] += DAY
            else: data['supply']['produced']['res.medium_g1'] += 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.w.restore(json.dumps(data))
            self.assertEqual(self.w.dump(), saved)

    def test_many_plants_restore_keeps_personal_order_and_care_events_exact(self):
        w = World.fixture(count=32, plants=16)
        x = World.fixture(count=32)
        x.restore(w.dump())
        self.assertEqual(w.observe('actor.0'), x.observe('actor.0'))
        for world in (w, x):
            self.assertTrue(world.command('care', 'actor.0', 'tend', days=30)['accepted'])
            world.advance(30*DAY)
        self.assertEqual(w.dump(), x.dump())

    def test_off_midnight_care_stops_at_nutrient_expiry_without_compost(self):
        self.w = World.fixture(count=16, plants=1)
        self.w.advance(3600)
        self.cmd('actor.0', 'tend', days=30)
        self.w.advance(30*DAY)
        # Transfer the remaining real fertilizer rather than removing assets.
        lot = next(l for l in self.w.state['lots'].values() if l['item']=='res.compost' and l['quantity'])
        posted = self.cmd('actor.0', 'sell', lot=lot['id'], quantity=lot['quantity'], price=0)
        self.cmd('actor.1', 'accept', offer=posted['reference'])
        self.cmd('actor.0', 'tend', days=1)
        before = self.w.state['supply']['plants']['plant.1']['growth_s']
        self.w.advance(12*3600)
        self.assertEqual(self.w.state['supply']['plants']['plant.1']['growth_s'], before)

    def test_restore_binds_heat_and_quality_to_actual_work_and_source_lots(self):
        self.make_inputs()
        herb = next(l for l in self.w.state['lots'].values() if l['item']=='res.dew_herb')
        herb['potency'] = 1
        self.cmd('actor.1', 'make', recipe='proc.medium1', heat='controlled')
        self.w.advance(7210)
        saved = self.w.dump()
        for mode in ('quality', 'heat'):
            data = json.loads(saved)
            job = data['supply']['jobs']['actor.1']
            if mode == 'quality':
                next(e for e in job['inputs'] if e['lot']['item']=='res.dew_herb')['lot']['potency'] = 100
            else:
                job['heat_s'] = 14400
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.w.restore(json.dumps(data))
            self.assertEqual(self.w.dump(), saved)

    def test_sowing_reserves_shared_capacity_before_two_jobs_finish(self):
        self.w = World.fixture(count=16, plants=399)
        self.w._fund('actor.1', 'res.herb_seed', 1)
        self.w._fund('actor.1', 'res.compost', 20)
        self.assertTrue(self.cmd('actor.0', 'sow')['accepted'])
        self.assertFalse(self.cmd('actor.1', 'sow')['accepted'])
        self.w.advance(3600)
        self.assertEqual(sum(p['alive'] for p in self.w.state['supply']['plants'].values()), 400)

    def test_deficit_warning_is_personally_observable_at_three_days(self):
        self.w.advance(3*DAY)
        plant = self.w.observe('actor.0')['supply']['plants'][0]
        self.assertTrue(plant.get('deficit_warning'))

    def test_batch_must_keep_furnace_above_operating_floor_after_heat_wear(self):
        self.w._fund('actor.1', 'res.dew_herb', 4000, potency=100)
        self.w._fund('actor.1', 'res.binder', 4000)
        for _ in range(60):
            if self.w.state['actors']['actor.1']['mana'] < 1:
                self.cmd('actor.1', 'breathe', seconds=100*3600)
                self.w.advance(100*3600)
            self.assertTrue(self.cmd('actor.1', 'make', recipe='proc.medium1', heat='controlled')['accepted'])
            self.w.advance(10)
            if 'actor.1' in self.w.state['supply']['jobs']:
                self.cmd('actor.1', 'cancel')
        self.assertEqual(self.w.state['supply']['furnace_condition'], 40)
        self.assertFalse(self.cmd('actor.1', 'make', recipe='proc.medium1', heat='controlled')['accepted'])


if __name__ == '__main__': unittest.main()
