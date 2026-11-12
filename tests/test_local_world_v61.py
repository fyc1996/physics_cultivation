"""Finite local institutions composed with the existing v60 authorities."""
import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from prototype.shared_world.cultivation_world_v57 import HERB, SECT
from prototype.shared_world.interaction_world_v60 import InteractionWorld
from prototype.shared_world.life_world_v60 import LifeWorldMixin
from prototype.shared_world.local_world_v61 import LocalWorldMixin, options


A, B, C, D = (f'actor.{i}' for i in range(4))


class World(LocalWorldMixin, LifeWorldMixin, InteractionWorld):
    pass


class LocalWorldTests(unittest.TestCase):
    def setUp(self):
        self.world = World.fixture(count=4, seed=61, plants=0)
        self.serial = 0

    def command(self, actor, verb, **terms):
        self.serial += 1
        return self.world.command(f'local-test.{self.serial}', actor, verb, **terms)

    def ok(self, actor, verb, **terms):
        result = self.command(actor, verb, **terms)
        self.assertTrue(result['accepted'], result)
        return result['reference']

    def reject(self, actor, verb, **terms):
        before = json.loads(self.world.dump())
        result = self.command(actor, verb, **terms)
        self.assertFalse(result['accepted'], result)
        after = json.loads(self.world.dump())
        del after['receipts'][result['command_id']]
        self.assertEqual(before, after)
        return result

    def travel(self, place, *actors):
        for actor in actors:
            self.ok(actor, 'travel', place=place)
        self.world.advance(300)

    def layer(self, actor):
        return self.world.observe(actor)['local_v61']

    def clone(self, state=None):
        return World(json.loads(self.world.dump()) if state is None else state, self.world.native)

    def establish(self, seconds=3600, before_announce=None):
        # One real herb harvest funds the office and exactly five passes.
        self.travel('valley', A)
        self.travel('fields', A, B)
        for actor in (A, B):
            self.ok(actor, 'gather', source='dew.spring_bank', quantity=10)
        self.world.advance(300)
        self.travel('valley', A, B)
        self.travel('guild', A, B)
        for actor in (A, B):
            self.ok(actor, 'organization_join', organization=SECT)
        self.herbs = {actor: next(r['id'] for r in self.world.observe(actor)['inventory']
                                 if r['item'] == HERB) for actor in (A, B)}
        self.ok(A, 'organization_contribute', organization=SECT, lot=self.herbs[A], quantity=10)
        self.ok(A, 'life_claim_office')
        if before_announce:
            before_announce()
        return self.ok(A, 'local_charter', destination='fields', seconds=seconds)

    def test_no_charter_no_native_gate_and_no_added_saved_store(self):
        old = self.world.dump()
        self.clone()
        self.assertEqual(old, self.world.dump())
        self.travel('fields', B)
        self.assertFalse(self.layer(B)['charters'])

    def test_finite_supply_native_travel_and_exact_deadline(self):
        charter = self.establish()
        before = deepcopy(self.world.state['lots'])
        permit = self.ok(B, 'local_pass', charter=charter)
        self.assertEqual(before, self.world.state['lots'])
        self.assertEqual(8, self.layer(B)['supply']['available_grams'])
        self.travel('valley', B)
        self.reject(C, 'travel', place='fields')
        self.ok(B, 'travel', place='fields')
        due = self.layer(B)['passes'][0]['until']
        self.world.advance(due - self.world.state['now'])
        self.assertEqual('expired', self.layer(B)['passes'][0]['status'])
        self.assertEqual(permit, self.layer(B)['passes'][0]['id'])
        self.assertEqual('fields', self.world.observe(B)['society']['location'])
        self.assertEqual(1, len([e for e in self.world.state['events']
                                if e['kind'] == 'LocalPassExpired']))
        self.travel('valley', B)
        self.reject(B, 'travel', place='fields')
        self.assertEqual(self.world.dump(), self.clone().dump())

    def test_scoped_return_notice_archives_and_observation_copy(self):
        self.travel('fields', D)
        charter = self.establish()
        self.assertFalse(self.layer(D)['charters'])
        self.assertFalse(self.layer(D)['messages'])
        self.reject(D, 'local_read_archive', record=charter)
        self.travel('valley', D)
        returned = self.layer(D)
        notice, = returned['messages']
        self.assertEqual([D], notice['audience'])
        self.assertEqual(charter, notice['result']['records'][0]['id'])
        self.assertFalse(returned['archive'])
        self.travel('guild', D)
        self.ok(D, 'local_read_archive', record=charter)
        self.assertEqual(charter, self.layer(D)['archive'][0]['id'])
        self.assertFalse(self.layer(C)['archive'])
        returned['charters'][0]['until'] = 0
        self.assertGreater(self.layer(D)['charters'][0]['until'], 0)

    def test_contribution_cost_and_sealed_ownership_remain_real(self):
        charter = self.establish()
        before = deepcopy(self.world.state['consumed'])
        self.ok(B, 'local_support', lot=self.herbs[B], quantity=4)
        self.assertEqual(6, self.world.state['lots'][self.herbs[B]]['quantity'])
        self.assertEqual(before, self.world.state['consumed'])
        escrow = self.world.state['social_v55']['escrow']
        funded = [k for k, r in escrow.items() if r['source'] == self.herbs[B]]
        self.assertEqual(1, len(funded))
        sealed = self.world.state['lots'][funded[0]]
        self.assertEqual(4, sealed['quantity'])
        self.assertEqual(escrow[funded[0]]['custodian'], sealed['owner'])
        self.reject(B, 'local_support', lot=funded[0], quantity=1)
        self.assertEqual(14, self.layer(B)['supply']['available_grams'])
        self.ok(B, 'local_pass', charter=charter)
        self.world.validate()

    def test_unqualified_charter_and_malformed_commands_rollback(self):
        self.reject(A, 'local_charter', destination='fields', seconds=3600)
        charter = self.establish()
        for terms in ({'charter': charter, 'seconds': 9}, {'charter': []}):
            self.reject(B, 'local_pass', **terms)
        self.reject(B, 'local_support', lot=self.herbs[A], quantity=1)
        self.reject(B, 'local_support', lot=self.herbs[B], quantity=True)
        self.ok(B, 'local_pass', charter=charter)
        self.reject(B, 'local_pass', charter=charter)

    def test_tamper_replay_events_receipts_and_private_k(self):
        charter = self.establish()
        self.ok(B, 'local_pass', charter=charter)
        self.layer(B)
        saved = json.loads(self.world.dump())
        def wrong_audience(s):
            s['events'][-1]['audience'].append(D)
        def wrong_backing(s):
            s['events'][-1]['result']['backing'][0]['quantity'] += 1
        def wrong_receipt(s):
            s['receipts'][s['events'][-1]['command_id']]['receipt']['accepted'] = False
        def missing_event(s):
            s['events'].pop()
            s['sequence'] -= 1
        def leak(s):
            s['actors'][C]['K'] = deepcopy(s['actors'][B]['K'])
            s['actors'][C]['K']['actor'] = C
        for change in (wrong_audience, wrong_backing, wrong_receipt, missing_event, leak):
            with self.subTest(change=change.__name__):
                state = deepcopy(saved)
                change(state)
                with self.assertRaises(ValueError):
                    self.clone(state)

    def test_options_use_personal_view_and_action_metadata(self):
        charter = self.establish()
        rows = options(self.world.observe(B))
        self.assertTrue(any(r['action'] == dict(verb='local_pass', terms=dict(charter=charter)) for r in rows))
        self.assertTrue(all(set(r) == {'action', 'objective', 'route', 'domain', 'target', 'facts54'} for r in rows))
        self.assertTrue(all(r['domain'] == 'local_v61' for r in rows))
        self.ok(B, 'local_pass', charter=charter)
        self.assertFalse(any(r['action']['verb'] == 'local_pass' for r in options(self.world.observe(B))))

    def test_same_time_knowledge_pass_and_native_route_dependency(self):
        charter = self.establish()
        before = self.layer(B)
        route, = before['route_access']
        self.assertFalse(route['allowed'])
        self.assertEqual(dict(verb='local_pass', terms=dict(charter=charter)), route['dependency'])
        self.ok(B, 'local_pass', charter=charter)
        after = self.layer(B)
        self.assertEqual(before['charters'], after['charters'])
        self.assertEqual(before['events'][-1]['at'], after['events'][-1]['at'])
        self.assertTrue(after['route_access'][0]['allowed'])
        self.assertIsNone(after['route_access'][0]['dependency'])
        # Stale same-time K remains exactly the view before issuance.
        saved = json.loads(self.world.dump())
        saved['actors'][B]['K']['local_v61'] = before
        saved['actors'][B]['K']['events'] = [e for e in saved['actors'][B]['K']['events']
                                            if e['sequence'] <= before['through']]
        self.clone(saved)

    def test_supply_exhaustion_expiry_does_not_refill_and_support_restores_capacity(self):
        charter = self.establish(seconds=12000)
        self.ok(B, 'local_pass', charter=charter)
        self.ok(A, 'local_pass', charter=charter)
        self.ok(C, 'local_pass', charter=charter)
        self.world.advance(1800)
        self.ok(A, 'local_pass', charter=charter)
        self.ok(B, 'local_pass', charter=charter)
        self.assertEqual(0, self.layer(B)['supply']['available_grams'])
        self.world.advance(1800)
        self.reject(C, 'local_pass', charter=charter)
        self.reject(B, 'local_pass', charter=charter)
        self.ok(B, 'local_support', lot=self.herbs[B], quantity=2)
        self.ok(B, 'local_pass', charter=charter)
        self.assertEqual(0, self.layer(B)['supply']['available_grams'])
        self.assertEqual(12, self.layer(B)['supply']['allocated_grams'])

    def test_charter_exact_expiry_reopens_route_and_split_advance_matches(self):
        charter = self.establish(seconds=600)
        self.ok(C, 'local_pass', charter=charter)
        self.world.advance(599)
        self.reject(D, 'travel', place='fields')
        restored = self.clone()
        self.world.advance(1)
        restored.advance(1)
        self.assertEqual(self.world.dump(), restored.dump())
        self.assertFalse(self.layer(D)['route_access'])
        self.ok(D, 'travel', place='fields')
        expired = [e for e in self.world.state['events'] if e['kind'] == 'LocalCharterExpired']
        self.assertEqual(1, len(expired))
        self.assertEqual(charter, expired[0]['result']['reference'])
        self.assertTrue(all(e['at'] == expired[0]['at'] for e in self.world.state['events']
                            if e['kind'] == 'LocalPassExpired'))

    def test_closed_cultivation_receives_real_notice_on_completion_not_during_retreat(self):
        self.ok(C, 'life_retreat', practice='train_control', seconds=4000)
        charter = self.establish(seconds=5000)
        hidden = self.layer(C)
        self.assertFalse(hidden['charters'])
        work = self.world.observe(C)['active_work']
        self.assertEqual('life_retreat', work['verb'])
        self.reject(C, 'local_pass', charter=charter)
        self.ok(C, 'thanks', to=A)
        self.assertEqual(work['id'], self.world.observe(C)['active_work']['id'])
        restored = self.clone()
        remaining = work['due'] - self.world.state['now']
        self.world.advance(remaining)
        restored.advance(remaining - 1)
        restored.advance(1)
        self.assertEqual(self.world.dump(), restored.dump())
        view = self.world.observe(C)
        self.assertIsNone(view.get('active_work'))
        self.assertEqual('completed', view['life_v60']['last_retreat']['outcome'])
        notice, = view['local_v61']['messages']
        self.assertEqual(view['at'], notice['at'])
        self.assertEqual(charter, notice['result']['records'][0]['id'])

    def test_active_native_gather_continues_after_charter_is_announced(self):
        self.travel('fields', D)
        self.establish(before_announce=lambda: self.ok(D, 'gather', source='dew.dry_slope', quantity=10))
        self.assertEqual('gather', self.world.observe(D)['active_work']['verb'])
        self.assertFalse(self.layer(D)['charters'])
        self.world.advance(300)
        self.assertEqual('fields', self.world.observe(D)['society']['location'])
        herb = [r for r in self.world.observe(D)['inventory'] if r['item'] == HERB]
        self.assertEqual(10, sum(r['quantity'] for r in herb))

    def test_child_contribution_rolls_back_on_post_payment_exception(self):
        self.establish()
        before = self.world.dump()
        original = self.world._append_local
        def fail(event):
            original(event)
            raise RuntimeError('injected after local event and native contribution')
        with patch.object(self.world, '_append_local', side_effect=fail):
            with self.assertRaises(RuntimeError):
                self.command(B, 'local_support', lot=self.herbs[B], quantity=4)
        self.assertEqual(before, self.world.dump())
        self.ok(B, 'local_support', lot=self.herbs[B], quantity=4)

    def test_mutated_return_and_expiry_events_cannot_be_omitted(self):
        self.travel('fields', D)
        charter = self.establish(seconds=3600)
        self.travel('valley', D)
        self.assertEqual('LocalNoticeDelivered', self.world.state['events'][-1]['kind'])
        saved = json.loads(self.world.dump())
        saved['events'].pop()
        saved['sequence'] -= 1
        with self.assertRaises(ValueError):
            self.clone(saved)
        self.ok(D, 'local_pass', charter=charter)
        self.world.advance(1800)
        # No cache can hide an in-place mutation of an earlier event.
        event = next(e for e in self.world.state['events'] if e['kind'] == 'LocalPassExpired')
        event['result']['until'] -= 1
        with self.assertRaises(ValueError):
            self.world.validate()

    def test_permission_expiring_in_flight_does_not_cancel_admitted_travel(self):
        charter = self.establish(seconds=5000)
        self.ok(C, 'local_pass', charter=charter)
        until = self.layer(C)['passes'][0]['until']
        self.world.advance(until - self.world.state['now'] - 1)
        self.ok(C, 'travel', place='fields')
        restored = self.clone()
        self.world.advance(300)
        restored.advance(1)
        self.assertEqual('expired', restored.observe(C)['local_v61']['passes'][0]['status'])
        restored.advance(299)
        # observe changes only K: align the observation count for exact comparison.
        self.world.state['actors'][C]['K'] = deepcopy(restored.state['actors'][C]['K'])
        self.assertEqual(self.world.dump(), restored.dump())
        self.assertEqual('fields', self.world.observe(C)['society']['location'])

    def test_retreat_cancel_delivers_backlog_without_waiting_for_advance(self):
        self.ok(C, 'life_retreat', practice='train_control', seconds=4000)
        charter = self.establish()
        self.ok(C, 'cancel')
        self.assertEqual(charter, self.layer(C)['messages'][0]['result']['records'][0]['id'])

    def test_imports_old_v60_save_without_changing_authoritative_state(self):
        class OldWorld(LifeWorldMixin, InteractionWorld):
            pass
        old = OldWorld.fixture(count=4, seed=60, plants=0)
        for actor in (A, B, C, D):
            old.observe(actor)
        saved = old.dump()
        upgraded = World(json.loads(saved), old.native)
        self.assertEqual(saved, upgraded.dump())
        self.assertFalse(upgraded.observe(A)['local_v61']['charters'])


if __name__ == '__main__':
    unittest.main()
