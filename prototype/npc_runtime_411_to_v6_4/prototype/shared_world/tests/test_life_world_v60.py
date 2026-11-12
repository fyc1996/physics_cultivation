import json
import unittest

from prototype.shared_world.cultivation_runtime_v59 import current_work
from prototype.shared_world.cultivation_world_v57 import HERB, SCROLL, SECT
from prototype.shared_world.interaction_world_v60 import InteractionWorld
from prototype.shared_world.life_world_v60 import LifeWorldMixin, SOCIAL_VERBS, options


A, B, C, D = (f'actor.{i}' for i in range(4))


class SocialWorld(LifeWorldMixin, InteractionWorld):
    pass


class LifeWorldTests(unittest.TestCase):
    def setUp(self):
        self.world = SocialWorld.fixture(count=4, seed=60, plants=0)
        self.serial = 0

    def command(self, actor, verb, **terms):
        self.serial += 1
        return self.world.command(f'test.{self.serial}', actor, verb, **terms)

    def ok(self, actor, verb, **terms):
        receipt = self.command(actor, verb, **terms)
        self.assertTrue(receipt['accepted'], receipt)
        return receipt['reference']

    def reject(self, actor, verb, **terms):
        before = json.loads(self.world.dump())
        receipt = self.command(actor, verb, **terms)
        self.assertFalse(receipt['accepted'], receipt)
        after = json.loads(self.world.dump())
        del after['receipts'][f'test.{self.serial}']
        self.assertEqual(before, after)

    def life(self, actor):
        return self.world.observe(actor)['life_v60']

    def clone(self):
        return type(self.world)(json.loads(self.world.dump()), self.world.native)

    def guild(self, *actors):
        self.travel('guild', *actors)

    def travel(self, place, *actors):
        for actor in actors:
            self.ok(actor, 'travel', place=place)
        self.world.advance(300)

    def join(self, *actors):
        for actor in actors:
            self.ok(actor, 'organization_join', organization=SECT)

    def contribute_duty(self, *actors):
        self.travel('valley', *actors)
        self.travel('fields', *actors)
        for actor in actors:
            self.ok(actor, 'gather', source='dew.spring_bank', quantity=10)
        self.world.advance(300)
        self.travel('valley', *actors)
        self.guild(*actors)
        for actor in actors:
            lot, = [row['id'] for row in self.world.observe(actor)['inventory'] if row['item'] == HERB]
            self.ok(actor, 'organization_contribute', organization=SECT, lot=lot, quantity=10)

    def test_office_handover_gates_native_scroll_and_preserves_archive_source(self):
        self.guild(B, C, D)
        self.join(A, B)
        self.reject(C, 'life_claim_office')
        self.reject(A, 'life_claim_office')
        self.contribute_duty(A, B)
        first = self.ok(A, 'life_claim_office')
        self.reject(C, 'cultivation_study', scroll=SCROLL)
        permit = self.ok(A, 'life_grant_access', to=C, seconds=120)
        self.assertEqual(permit, self.life(C)['access']['permit'])
        self.assertIsNone(self.life(D)['access']['permit'])
        self.world.advance(120)
        self.reject(C, 'cultivation_study', scroll=SCROLL)

        self.ok(A, 'life_grant_access', to=C, seconds=3600)
        nomination = self.ok(A, 'life_offer_handover', to=B, seconds=3600)
        self.reject(D, 'life_accept_handover', handover=nomination)
        self.ok(A, 'travel', place='valley')
        self.world.advance(300)
        self.ok(A, 'life_retreat', practice='train_control', seconds=86400)
        second = self.ok(B, 'life_accept_handover', handover=nomination)
        self.reject(C, 'cultivation_study', scroll=SCROLL)
        self.reject(D, 'life_read_archive', record=second)
        self.ok(B, 'life_read_archive', record=second)
        archive, = self.life(B)['archive']
        self.assertEqual((first, nomination, second), (archive['previous'], archive['handover'], archive['id']))
        source, = archive['contributions']
        self.assertEqual('organization_contribute', self.world.state['events'][source - 1]['verb'])
        self.ok(B, 'life_grant_access', to=C, seconds=60)
        self.ok(C, 'cultivation_study', scroll=SCROLL)
        self.world.advance(600)
        self.assertIn(SCROLL, self.world.observe(C)['cultivation']['knowledge'])
        self.ok(B, 'travel', place='valley')
        self.world.advance(300)
        self.assertEqual([archive], self.life(B)['archive'])
        self.assertFalse(self.life(D)['archive'])
        self.assertEqual(self.world.dump(), self.clone().dump())

    def test_closed_native_cultivation_continues_through_private_debt_pressure(self):
        self.ok(A, 'travel', place='valley')
        self.world.advance(300)
        loan = self.ok(B, 'social_propose', to=A, kind='loan', ttl=60,
                       terms=dict(amount=2, duration=3600))
        self.ok(A, 'social_respond', proposal=loan, version=1, decision='accept')
        start = self.world.observe(A)['self']['control']
        self.ok(A, 'life_retreat', practice='train_control', seconds=3 * 86400)
        started = self.world.observe(A)
        self.assertEqual(started['at'] + 3 * 86400, current_work(started)['due'])
        self.assertEqual('life_retreat', started['active_work']['verb'])
        self.reject(A, 'travel', place='guild')
        self.ok(A, 'thanks', to=B)
        self.world.advance(3600)
        self.assertTrue(self.life(A)['retreat'])
        self.assertEqual('overdue', self.life(A)['pressure'][0]['status'])
        self.assertFalse(self.life(C)['pressure'])
        self.assertIsNone(self.life(C)['retreat'])
        restored = self.clone()
        self.world.advance(3 * 86400 - 3600)
        restored.advance(86400 - 3600)
        restored.advance(2 * 86400)
        self.assertEqual(self.world.dump(), restored.dump())
        view = self.world.observe(A)
        self.assertGreater(view['self']['control'], start)
        self.assertIsNone(view['life_v60']['retreat'])
        self.assertEqual('completed', view['life_v60']['last_retreat']['outcome'])

    def test_estate_transfers_real_lots_at_death_and_remains_private(self):
        self.world.state['actors'][B]['birth_at'] = (
            self.world.state['now'] + 60 - self.world.state['actors'][B]['life_limit_s'])
        testament = self.ok(B, 'life_set_heir', to=C, lots=['focus.1', 'guard.1'])
        self.assertFalse(self.life(C)['estates'])
        restored = self.clone()
        self.world.advance(59)
        self.assertEqual(B, self.world.state['lots']['focus.1']['owner'])
        self.world.advance(1)
        restored.advance(60)
        self.assertEqual(self.world.dump(), restored.dump())
        lots = {row['id'] for row in self.world.observe(C)['inventory']}
        self.assertTrue({'focus.1', 'guard.1'} <= lots)
        received, = self.life(C)['estates']
        self.assertEqual((testament, 'transferred'), (received['will'], received['outcome']))
        self.assertFalse(self.life(D)['estates'])

        saved = self.world.dump()
        edited = json.loads(saved)
        edited['lots']['focus.1']['owner'] = D
        with self.assertRaises(ValueError):
            self.world.restore(json.dumps(edited))
        self.assertEqual(saved, self.world.dump())

    def test_estate_does_not_partial_transfer_after_stock_changes(self):
        person = self.world.state['actors'][B]
        person['birth_at'] = self.world.state['now'] + 60 - person['life_limit_s']
        self.reject(B, 'life_set_heir', to=C, lots=['focus.1', 'guard.2'])
        self.ok(B, 'life_set_heir', to=C, lots=['focus.1', 'guard.1'])
        gift = self.ok(B, 'social_propose', to=D, kind='gift', ttl=60,
                       terms=dict(lot='guard.1', quantity=1))
        self.ok(D, 'social_respond', proposal=gift, version=1, decision='accept')
        self.world.advance(60)
        self.assertEqual(B, self.world.state['lots']['focus.1']['owner'])
        self.assertEqual(D, self.world.state['lots']['guard.1']['owner'])
        self.assertEqual('assets_unavailable', self.life(C)['estates'][0]['outcome'])

    def test_contest_resolves_actual_turns_then_releases_bodies(self):
        self.guild(B)
        invite = self.ok(A, 'life_invite_contest', to=B)
        self.reject(C, 'life_accept_contest', contest=invite)
        self.ok(B, 'life_accept_contest', contest=invite)
        started = self.world.observe(A)
        self.assertEqual(started['at'] + 60, current_work(started)['due'])
        self.assertEqual('life_contest', started['active_work']['verb'])
        self.reject(B, 'travel', place='valley')
        self.ok(A, 'life_play_contest', contest=invite, move='balance')
        self.assertIsNone(self.life(B)['contests'][0]['move'])
        self.assertFalse(self.life(C)['contests'])
        self.reject(A, 'life_play_contest', contest=invite, move='reach')
        self.ok(B, 'life_play_contest', contest=invite, move='reach')
        self.world.advance(59)
        self.assertEqual([], self.life(A)['contests'][0]['rounds'])
        self.world.advance(1)
        self.assertEqual(A, self.life(A)['contests'][0]['rounds'][0]['winner'])
        event = self.world.state['events'][-1]
        self.assertEqual([A, B], event['audience'])
        self.assertEqual(started['at'] + 120, current_work(self.world.observe(A))['due'])
        restored = self.clone()
        self.world.advance(120)
        restored.advance(60)
        restored.advance(60)
        self.assertEqual(self.world.dump(), restored.dump())
        result, = self.life(B)['contests']
        self.assertEqual(('completed', A, 3), (result['status'], result['winner'], len(result['rounds'])))
        self.ok(B, 'travel', place='valley')

    def test_retreat_from_contest_is_immediate_and_options_use_personal_view(self):
        self.guild(B)
        view = self.world.observe(A)
        rows = options(view)
        self.assertTrue(rows)
        row = next(row for row in rows if row['action']['verb'] == 'life_invite_contest')
        self.assertEqual({'action', 'objective', 'route', 'domain', 'target', 'facts54'}, set(row))
        invite = self.ok(A, **row['action']['terms'], verb=row['action']['verb'])
        self.assertIn('life_invite_contest', SOCIAL_VERBS)
        self.assertNotIn('life_accept_contest', SOCIAL_VERBS)
        self.assertNotIn('life_retreat', SOCIAL_VERBS)
        self.ok(B, 'life_accept_contest', contest=invite)
        self.ok(B, 'life_retreat_contest', contest=invite)
        result, = self.life(A)['contests']
        self.assertEqual(('retreated', A, view['at']), (result['status'], result['winner'], result['ended']))
        self.ok(A, 'travel', place='valley')
