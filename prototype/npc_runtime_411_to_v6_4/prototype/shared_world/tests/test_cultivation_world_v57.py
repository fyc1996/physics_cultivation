"""Mechanical checks for the open cultivation content slice."""
import json
import unittest

from prototype.shared_world.brain_runtime_v56 import SocialWorld as PreviousWorld
from prototype.shared_world.cultivation_world_v57 import (
    FURNACE, HERB, RECIPE, SCROLL, SECT, STORE, SocialWorld, VARIANTS, options,
)


A, B, C = 'actor.0', 'actor.1', 'actor.2'


class CultivationTests(unittest.TestCase):
    def setUp(self):
        self.world = SocialWorld.fixture(count=4, seed=57)
        self.serial = 0

    def cmd(self, actor, verb, **terms):
        self.serial += 1
        return self.world.command(f'test.{self.serial}', actor, verb, **terms)

    def ok(self, actor, verb, **terms):
        result = self.cmd(actor, verb, **terms)
        self.assertTrue(result['accepted'], result)
        return result['reference']

    def use(self, actor, verb, target):
        row = next(r for r in options(self.world.observe(actor))
                   if r['action']['verb'] == verb and r['target'] == target)
        return self.ok(actor, verb, **row['action']['terms'])

    def travel(self, actor, place):
        self.ok(actor, 'travel', place=place)
        self.world.advance(300)

    def gather(self, actor, source, batches):
        for _ in range(batches):
            self.use(actor, 'gather', source)
            self.world.advance(300)
        return [r for r in self.world.observe(actor)['inventory'] if r['item'] == HERB and r['quantity']]

    def give(self, sender, recipient, lot, quantity):
        proposal = self.ok(sender, 'social_propose', to=recipient, kind='gift',
                           terms=dict(lot=lot, quantity=quantity), ttl=60)
        self.ok(recipient, 'social_respond', proposal=proposal, version=1, decision='accept')

    def medium(self, actor):
        return sum(r['quantity'] for r in self.world.observe(actor)['inventory'] if r['item'] == 'res.medium_g1')

    def test_variants_restore_through_previous_world_validation(self):
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                world = SocialWorld.fixture(count=3, seed=57, variant=variant)
                view = world.observe(A)
                self.assertEqual(variant, view['cultivation']['location'])
                self.assertFalse(view['society']['jobs'] or view['society']['proposals']
                                 or view['society']['agreements'] or view['interactions']['obligations'])
                self.assertTrue(options(view))
                old = PreviousWorld(json.loads(world.dump()), world.native)
                restored = SocialWorld(old.state, old.native)
                self.assertEqual(world.dump(), restored.dump())

    def test_scroll_work_is_private_and_restorable(self):
        self.use(A, 'cultivation_study', SCROLL)
        view = self.world.observe(A)
        job, = view['cultivation']['jobs']
        self.assertEqual([job], view['society']['jobs'])
        self.assertFalse(self.world.observe(C)['cultivation']['jobs'])
        self.assertFalse(self.world.observe(C)['cultivation']['knowledge'])
        clone = SocialWorld(json.loads(self.world.dump()), self.world.native)
        for world in (self.world, clone):
            world.advance(job['due'] - view['at'])
            self.assertIn(SCROLL, world.observe(A)['cultivation']['knowledge'])
        self.assertEqual(self.world.dump(), clone.dump())

    def test_assay_is_private_and_native_commission_uses_actual_herb_quality(self):
        for source, succeeds in (('dew.dry_slope', False), ('dew.spring_bank', True)):
            with self.subTest(source=source):
                self.world = SocialWorld.fixture(count=4, seed=57)
                self.use(A, 'cultivation_study', SCROLL)
                self.world.advance(600)
                self.travel(B, 'fields')
                herbs = self.gather(B, source, 5)
                self.give(B, A, herbs[0]['id'], 1)
                sample = next(r['id'] for r in self.world.observe(A)['inventory'] if r['item'] == HERB)
                self.use(A, 'cultivation_identify', sample)
                self.world.advance(120)
                assay = self.world.observe(A)['cultivation']['assays'][sample]
                self.assertEqual(succeeds, assay['qualified'])
                self.assertEqual({}, self.world.observe(B)['cultivation']['assays'])
                self.assertFalse(any(e['kind'].startswith('Cultivation')
                                     for e in self.world.observe(C)['events']))
                self.give(A, B, sample, 1)
                self.assertEqual({}, self.world.observe(A)['cultivation']['assays'])
                self.travel(B, 'valley')

                p = self.ok(A, 'social_propose', to=B, kind='service', ttl=60,
                            terms=dict(recipe=RECIPE, heat='controlled', fee=4, duration=86400))
                self.assertEqual([], self.world.observe(A)['interactions']['obligations'])
                self.ok(B, 'social_respond', proposal=p, version=1, decision='accept')
                order = self.world.observe(B)['interactions']['obligations'][0]['id']
                before = self.medium(A)
                consumed = self.world.state['consumed'][HERB]
                self.use(B, 'service_work', order)
                self.assertEqual(consumed+50, self.world.state['consumed'][HERB])
                self.world.advance(14409)
                self.assertEqual(before, self.medium(A))
                self.world.advance(1)
                obligation, = self.world.observe(A)['interactions']['obligations']
                self.assertEqual('completed' if succeeds else 'failed', obligation['status'])
                self.assertEqual(before+int(succeeds), self.medium(A))
                self.assertEqual([], self.world.observe(C)['interactions']['obligations'])
                if succeeds:
                    self.ok(A, 'repay', obligation=order, amount=4)
                    self.assertEqual('settled', self.world.observe(A)['interactions']['obligations'][0]['status'])
                self.assertEqual(self.world.dump(), PreviousWorld(json.loads(self.world.dump()), self.world.native).dump())

    def test_teaching_sect_duty_and_live_furnace_access(self):
        self.travel(A, 'valley')
        proposal = self.ok(A, 'society_propose', to=B, kind='teaching', ttl=3600,
                           terms=dict(teacher=B, recipe=RECIPE, seconds=3600, fee=0))
        self.ok(B, 'society_respond', proposal=proposal, version=1, decision='accept')
        agreement = self.world.observe(A)['society']['agreements'][0]['id']
        self.ok(A, 'society_work', agreement=agreement)
        self.assertFalse(self.world.observe(A)['cultivation']['facility']['controlled_heat'])
        self.ok(B, 'society_work', agreement=agreement)
        self.world.advance(3600)
        self.assertIn(RECIPE, self.world.observe(A)['society']['skills'])
        self.assertTrue(self.world.observe(A)['cultivation']['facility']['controlled_heat'])
        self.assertEqual('furnace_access_required', self.cmd(A, 'make', recipe=RECIPE, heat='controlled')['reason'])
        self.travel(A, 'fields')
        self.gather(A, 'dew.spring_bank', 7)
        sources = self.world.observe(A)['cultivation']['sources']
        self.assertFalse(next(r for r in sources if r['id'] == 'dew.spring_bank')['available'])
        self.assertEqual('source_empty', self.cmd(A, 'gather', source='dew.spring_bank', quantity=10)['reason'])
        self.travel(A, 'valley')
        self.travel(A, 'guild')
        self.use(A, 'organization_join', SECT)
        self.assertFalse(self.world.observe(A)['cultivation']['sect']['authorized'])
        grams = sum(r['quantity'] for r in self.world.observe(A)['inventory'] if r['item'] == HERB)
        self.use(A, 'organization_contribute', SECT)
        self.assertTrue(self.world.observe(A)['cultivation']['sect']['authorized'])
        self.assertEqual(grams-10, sum(r['quantity'] for r in self.world.observe(A)['inventory'] if r['item'] == HERB))
        self.assertFalse(any(r['id'].startswith('society-escrow.') for r in self.world.observe(B)['inventory']))
        self.assertEqual('facility_not_local', self.cmd(A, 'make', recipe=RECIPE, heat='controlled')['reason'])
        for item, quantity in [('res.binder', 50), ('res.ash', 10), ('res.charcoal', 1000)]:
            lot = next(r['id'] for r in self.world.observe(B)['inventory'] if r['item'] == item)
            self.give(B, A, lot, quantity)
        self.travel(A, 'valley')
        before = self.medium(A)
        self.use(A, 'make', FURNACE)
        self.world.advance(14410)
        self.assertEqual(before+1, self.medium(A))
        self.ok(A, 'organization_leave', organization=SECT)
        self.assertFalse(self.world.observe(A)['cultivation']['sect']['authorized'])
        self.assertEqual('furnace_access_required', self.cmd(A, 'make', recipe=RECIPE, heat='controlled')['reason'])
        self.travel(A, 'guild')
        self.use(A, 'organization_join', SECT)
        self.assertFalse(self.world.observe(A)['cultivation']['sect']['authorized'])
        self.world.validate()

    def test_hidden_stock_changes_leave_remote_view_and_rows_equal(self):
        self.travel(B, 'fields')
        saved = json.loads(self.world.dump())
        left = self.world
        self.gather(B, 'dew.spring_bank', 1)
        right = SocialWorld(saved, left.native)
        right.advance(300)
        observed, counterpart = left.observe(A), right.observe(A)
        self.assertEqual(observed, counterpart)
        self.assertEqual(options(observed), options(counterpart))
        self.assertEqual([], observed['cultivation']['sources'])
        self.assertFalse(any('stock' in r or 'potency' in r for r in left.observe(B)['cultivation']['sources']))

    def test_extension_tampering_rejected(self):
        saved = json.loads(self.world.dump())
        saved[STORE]['knowledge'][A] = saved['now']
        with self.assertRaisesRegex(ValueError, 'personal evidence ledger'):
            SocialWorld(saved, self.world.native)
        saved = json.loads(self.world.dump())
        saved['social_v55']['sources']['dew.spring_bank']['stock'] += 10
        with self.assertRaisesRegex(ValueError, 'finite herb stock'):
            SocialWorld(saved, self.world.native)
