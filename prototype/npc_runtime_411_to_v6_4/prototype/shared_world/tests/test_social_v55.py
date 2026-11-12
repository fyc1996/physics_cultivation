"""Actual consent, occupied bodies, conservation and personal v55 projection."""
import json
import unittest
from copy import deepcopy

try:
    from prototype.shared_world.social_v55 import SocialWorld
except ImportError:
    SocialWorld = None

A, B, C = 'actor.0', 'actor.1', 'actor.2'


class Social55Tests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(SocialWorld, 'v55 authority missing')
        self.w = SocialWorld.fixture(count=8, seed=31)
        self.serial = 0

    def cmd(self, actor, verb, **terms):
        self.serial += 1
        return self.w.command('v55test.'+str(self.serial), actor, verb, **terms)

    def ok(self, actor, verb, **terms):
        receipt = self.cmd(actor, verb, **terms)
        self.assertTrue(receipt['accepted'], receipt)
        return receipt['reference']

    def view(self, actor=A):
        return self.w.observe(actor)['society']

    def teaching(self, fee=0):
        return dict(teacher=B, recipe='proc.binder', seconds=1800, fee=fee)

    def propose(self, kind='teaching', terms=None, ttl=3600):
        return self.ok(A, 'society_propose', to=B, kind=kind,
                       terms=terms or self.teaching(), ttl=ttl)

    def accept(self, proposal, actor=B, version=1):
        self.ok(actor, 'society_respond', proposal=proposal, version=version, decision='accept')
        return self.w.state['social_v55']['proposals'][proposal]['agreement']

    def start(self, agreement):
        self.ok(A, 'society_work', agreement=agreement)
        self.ok(B, 'society_work', agreement=agreement)

    def stock(self, actor, item):
        return sum(l['quantity'] for l in self.w.state['lots'].values()
                   if l['owner'] == actor and l['item'] == item)

    def lot(self, actor, item):
        return next(l['id'] for l in self.w.state['lots'].values()
                    if l['owner'] == actor and l['item'] == item and l['quantity'])

    def coop(self):
        # Existing real stock is transferred through independently accepted v54 gifts.
        for item, quantity in (('res.rice', 2), ('res.clean_water', 1)):
            p = self.ok(B, 'social_propose', to=A, kind='gift', ttl=60,
                        terms=dict(lot=self.lot(B, item), quantity=quantity))
            self.ok(A, 'social_respond', proposal=p, version=1, decision='accept')
        baskets = {role: [dict(lot=self.lot(actor, 'res.rice'), quantity=2),
                          dict(lot=self.lot(actor, 'res.clean_water'), quantity=1)]
                   for role, actor in (('initiator', A), ('recipient', B))}
        return dict(recipe='compost', seconds=600, materials=baskets, initiator_units=2)

    def test_fixture_personal_skills_location_and_no_assigned_work(self):
        self.w.validate()
        self.assertEqual([], self.view()['jobs'])
        self.assertEqual([], self.view()['agreements'])
        self.assertIn('proc.binder', self.view(B)['skills'])
        self.assertEqual('valley', self.view()['location'])
        self.assertTrue(self.view()['opportunities'])

    def test_consent_counter_stale_version_and_no_automatic_work(self):
        p = self.propose()
        self.assertFalse(self.cmd(C, 'society_respond', proposal=p, version=1, decision='accept')['accepted'])
        revised = self.teaching(); revised['seconds'] = 2400
        child = self.ok(B, 'society_respond', proposal=p, version=1, decision='counter', terms=revised)
        self.assertFalse(self.cmd(B, 'society_respond', proposal=p, version=1, decision='accept')['accepted'])
        g = self.accept(child, A, 2)
        self.w.advance(2400)
        self.assertEqual([], self.view()['skills'])
        self.assertEqual('accepted', self.view()['agreements'][0]['status'])
        self.start(g)
        self.w.advance(2399)
        self.assertNotIn('proc.binder', self.view()['skills'])
        self.w.advance(1)
        self.assertIn('proc.binder', self.view()['skills'])

    def test_teaching_occupies_both_bodies_and_grants_executable_native_recipe(self):
        g = self.accept(self.propose())
        self.start(g)
        for actor in (A, B):
            for verb, terms in (('draw_water', {'quantity': 1}), ('travel', {'place': 'fields'}),
                                ('cultivate', {'seconds': 60}), ('start', {})):
                self.assertFalse(self.cmd(actor, verb, **terms)['accepted'])
        self.ok(B, 'inform', to=A, topic='money')
        self.assertTrue(self.view()['jobs'])
        self.w.advance(1800)
        self.assertEqual('completed', self.view()['agreements'][0]['status'])
        # Transfer native recipe inputs and fuel. Useful means the native command executes.
        definition = self.w.rules.recipes['proc.binder']
        inputs = {r['resource_ref']: r['quantity'] for r in definition['inputs']}
        inputs['res.charcoal'] = (definition['fuel_heat_units']+self.w.rules.fuel_per_g-1)//self.w.rules.fuel_per_g
        for item, quantity in inputs.items():
            p = self.ok(B, 'social_propose', to=A, kind='gift', ttl=60,
                        terms=dict(lot=self.lot(B, item), quantity=quantity))
            self.ok(A, 'social_respond', proposal=p, version=1, decision='accept')
        self.ok(A, 'make', recipe='proc.binder', heat='stove')
        self.w.advance(1800)
        self.assertGreater(self.stock(A, 'res.binder'), 0)
        self.w.validate()

    def test_waiting_reserves_body_and_either_participant_can_exit(self):
        g = self.accept(self.propose())
        self.ok(A, 'society_work', agreement=g)
        self.assertFalse(self.cmd(A, 'draw_water', quantity=1)['accepted'])
        self.w.advance(300)
        self.assertEqual(0, self.view()['agreements'][0]['work_s'])
        self.ok(B, 'society_exit', agreement=g)
        self.assertEqual([], self.view()['jobs'])
        self.assertNotIn('proc.binder', self.view()['skills'])
        self.ok(A, 'draw_water', quantity=1)

    def test_coop_consumption_output_split_duration_and_replay(self):
        terms = self.coop()
        before = {item: sum(self.stock(a, item) for a in (A, B))
                  for item in ('res.rice', 'res.clean_water', 'res.compost')}
        g = self.accept(self.propose('cooperation', terms))
        self.start(g)
        self.assertEqual(before['res.rice']-4, sum(self.stock(a, 'res.rice') for a in (A, B)))
        self.w.advance(599)
        self.assertEqual(before['res.compost'], sum(self.stock(a, 'res.compost') for a in (A, B)))
        self.w.advance(1)
        row = self.view()['agreements'][0]
        self.assertEqual({A: 600, B: 600}, row['contributions'])
        self.assertEqual(4, sum(x['quantity'] for x in row['outputs']))
        self.assertEqual(before['res.compost']+4, sum(self.stock(a, 'res.compost') for a in (A, B)))
        snapshot = self.w.dump()
        self.assertFalse(self.cmd(A, 'society_work', agreement=g)['accepted'])
        self.w.validate()
        restored = SocialWorld(json.loads(snapshot), self.w.native)
        restored.advance(1)
        self.assertEqual(4, sum(x['quantity'] for x in restored.observe(A)['society']['agreements'][0]['outputs']))

    def test_cancel_running_coop_loses_committed_material_and_produces_nothing(self):
        terms = self.coop()
        before = self.stock(A, 'res.compost') + self.stock(B, 'res.compost')
        g = self.accept(self.propose('cooperation', terms)); self.start(g)
        consumed = deepcopy(self.w.state['consumed'])
        self.w.advance(200); self.ok(B, 'cancel')
        self.assertEqual('cancelled', self.view()['agreements'][0]['status'])
        self.assertEqual(consumed, self.w.state['consumed'])
        self.assertEqual(before, self.stock(A, 'res.compost') + self.stock(B, 'res.compost'))
        self.assertEqual({A: 200, B: 200}, self.view()['agreements'][0]['contributions'])

    def test_private_terms_jobs_and_ability_never_project_to_outsider(self):
        before = self.view(C)
        g = self.accept(self.propose()); self.start(g)
        after = self.view(C)
        self.assertEqual(before, after)
        self.assertEqual([], self.w.observe(C)['responsive']['messages'])
        v = self.view(); v['agreements'][0]['terms']['fee'] = 999
        self.assertEqual(0, self.view()['agreements'][0]['terms']['fee'])

    def test_restore_midwork_segmented_time_and_no_double_settlement(self):
        g = self.accept(self.propose(terms=self.teaching(fee=2))); self.start(g)
        self.w.advance(601)
        restored = SocialWorld(json.loads(self.w.dump()), self.w.native)
        self.w.advance(1199); restored.advance(400); restored.advance(799)
        self.assertEqual(self.w.dump(), restored.dump())
        self.w.validate()

    def test_travel_resource_source_stock_regeneration_and_locality(self):
        self.assertFalse(self.cmd(A, 'gather', source='rice_fields', quantity=1)['accepted'])
        self.ok(A, 'travel', place='fields')
        self.assertEqual('valley', self.view()['location'])
        self.w.advance(300)
        self.assertEqual('fields', self.view()['location'])
        source = self.view()['sources'][0]
        self.assertEqual(20, source['stock'])
        start = self.stock(A, 'res.rice')
        self.ok(A, 'gather', source='rice_fields', quantity=10)
        self.w.advance(300)
        self.assertEqual(start+10, self.stock(A, 'res.rice'))
        self.ok(A, 'gather', source='rice_fields', quantity=10); self.w.advance(300)
        self.assertFalse(self.cmd(A, 'gather', source='rice_fields', quantity=1)['accepted'])
        self.w.advance(86400-900)
        self.assertEqual(10, self.view()['sources'][0]['stock'])
        self.assertFalse(self.cmd(A, 'make', recipe='proc.binder', heat='stove')['accepted'])
        self.w.validate()

    def test_organization_actual_membership_contribution_custody_and_exit(self):
        self.assertFalse(self.cmd(A, 'organization_join', organization='valley_guild')['accepted'])
        self.ok(A, 'travel', place='guild'); self.w.advance(300)
        self.ok(A, 'organization_join', organization='valley_guild')
        lot = self.lot(A, 'res.medium_g1'); before = self.stock(A, 'res.medium_g1')
        self.ok(A, 'organization_contribute', organization='valley_guild', lot=lot, quantity=1)
        self.assertEqual(before-1, self.stock(A, 'res.medium_g1'))
        org = self.view()['organizations'][0]
        self.assertEqual(1, org['own_contribution'])
        self.ok(A, 'organization_leave', organization='valley_guild')
        self.assertFalse(self.view()['organizations'][0]['member'])
        self.assertEqual([], self.view(C)['organizations'])
        self.w.validate()

    def test_save_rejects_forged_skill_contribution_location_and_output(self):
        g = self.accept(self.propose()); self.start(g); self.w.advance(1800)
        for mutate in (lambda s: s['actors'][C]['supply_recipes'].append('proc.binder'),
                       lambda s: s['social_v55']['locations'].__setitem__(C, 'fields'),
                       lambda s: s['social_v55']['agreements'][g]['contributions'].__setitem__(A, 9999),
                       lambda s: s['social_v55']['agreements'][g].__setitem__('status', 'cancelled')):
            state = json.loads(self.w.dump()); mutate(state)
            with self.assertRaises(ValueError):
                SocialWorld(state, self.w.native)

    def test_decline_withdraw_expiry_and_malformed_terms_are_atomic(self):
        p = self.propose(ttl=1); self.w.advance(1)
        self.assertFalse(self.cmd(B, 'society_respond', proposal=p, version=1, decision='accept')['accepted'])
        p = self.propose(); self.ok(A, 'society_withdraw', proposal=p, version=1)
        p = self.propose(); self.ok(B, 'society_respond', proposal=p, version=1, decision='decline')
        for seconds in (True, -1, 1, 1.5, '1800'):
            t = self.teaching(); t['seconds'] = seconds
            self.assertFalse(self.cmd(A, 'society_propose', to=B, kind='teaching', terms=t, ttl=60)['accepted'])
        self.assertEqual([], self.view()['agreements'])

    def test_choices_use_only_observation_and_offer_independent_responses(self):
        from prototype.npc_policy.choices_v55 import options
        from prototype.npc_policy.mind_v54 import Mind
        p = self.propose()
        view = self.w.observe(B)
        rows = options(dict(observation=view), Mind.create(B, 31))
        responses = [r for r in rows if r['action']['verb']=='society_respond']
        self.assertEqual({'accept', 'decline', 'counter'}, {r['action']['terms']['decision'] for r in responses})
        self.assertTrue(all({'key','goal','objective','route','target','domain','action','facts'} <= set(r) for r in rows))
        before = deepcopy(rows)
        self.w.state['actors'][C]['money'] += 200
        self.assertEqual(before, options(dict(observation=view), Mind.create(B, 31)))
        self.assertEqual(p, responses[0]['action']['terms']['proposal'])

    def test_many_proposals_restore_numeric_identity_and_projection_order(self):
        for fee in range(12):
            self.propose(terms=self.teaching(fee=fee))
        restored = SocialWorld(json.loads(self.w.dump()), self.w.native)
        self.assertEqual([p['id'] for p in self.view()['proposals']],
                         [p['id'] for p in restored.observe(A)['society']['proposals']])

    def test_changed_coop_stock_rolls_back_second_start_and_preserves_first_waiter(self):
        terms = self.coop(); g = self.accept(self.propose('cooperation', terms))
        self.ok(A, 'society_work', agreement=g)
        row = terms['materials']['recipient'][0]
        gift = self.ok(B, 'social_propose', to=C, kind='gift', ttl=60, terms=row)
        self.ok(C, 'social_respond', proposal=gift, version=1, decision='accept')
        # Consume the entire referenced recipient rice stock through an actual gift.
        lot = self.w.state['lots'][row['lot']]
        if lot['quantity']:
            gift = self.ok(B, 'social_propose', to=C, kind='gift', ttl=60,
                           terms=dict(lot=row['lot'], quantity=lot['quantity']))
            self.ok(C, 'social_respond', proposal=gift, version=1, decision='accept')
        before = self.w.dump()
        self.assertFalse(self.cmd(B, 'society_work', agreement=g)['accepted'])
        self.assertEqual('waiting', self.view()['agreements'][0]['status'])
        self.assertEqual([A], self.view()['agreements'][0]['ready'])
        self.assertEqual({}, self.view()['agreements'][0]['inputs'])
        self.assertTrue(before)

    def test_completed_coop_rejects_forged_inputs_and_extra_output_claims(self):
        g = self.accept(self.propose('cooperation', self.coop())); self.start(g); self.w.advance(600)
        for mutate in (lambda a: a['inputs'][A][0].__setitem__('quantity', 999),
                       lambda a: a['outputs'].append(deepcopy(a['outputs'][0]))):
            state = json.loads(self.w.dump()); mutate(state['social_v55']['agreements'][g])
            with self.assertRaises(ValueError):
                SocialWorld(state, self.w.native)

    def test_source_stock_and_overflow_cannot_be_forged_together(self):
        self.w.advance(3*86400)
        state = json.loads(self.w.dump()); source = state['social_v55']['sources']['rice_fields']
        source['stock'] -= 1; source['overflow'] += 1
        with self.assertRaises(ValueError):
            SocialWorld(state, self.w.native)

    def test_organization_custodian_cannot_spend_or_disclose_sealed_stock(self):
        self.ok(A, 'travel', place='guild'); self.w.advance(300)
        self.ok(A, 'organization_join', organization='valley_guild')
        self.ok(A, 'organization_contribute', organization='valley_guild', lot=self.lot(A, 'res.medium_g1'), quantity=1)
        key = next(iter(self.w.state['social_v55']['escrow']))
        custodian = self.w.state['lots'][key]['owner']
        self.assertFalse(any(l['id'] == key for l in self.w.observe(custodian)['inventory']))
        self.assertFalse(self.cmd(custodian, 'sell', lot=key, quantity=1, price=1)['accepted'])
        self.assertFalse(self.cmd(custodian, 'social_propose', to=C, kind='gift',
                                  terms=dict(lot=key, quantity=1), ttl=60)['accepted'])
        native_lot = self.lot(custodian, 'res.medium_g1')
        self.assertFalse(self.cmd(custodian, 'start_with_lots', inputs=[dict(lot=key, quantity=1),
                                   dict(lot=native_lot, quantity=3)])['accepted'])
        self.ok(custodian, 'inform', to=C, topic='inventory')
        evidence = self.w.observe(C)['interactions']['evidence'][-1]
        self.assertFalse(any(r['id'] == key for r in evidence['value']))

    def test_personal_goal_budgets_change_tuition_and_preserve_decline(self):
        from prototype.npc_policy.choices_v55 import options
        from prototype.npc_policy.mind_v54 import Mind
        self.ok(B, 'inform', to=A, topic='skills')
        view = self.w.observe(A); mind = Mind.create(A, 31)
        mind.state['personal_goals'] = [dict(objective='learning.skill', status='active', budget=dict(money=0, seconds=1800))]
        rows = options(dict(observation=view), mind)
        proposals = [r['action']['terms']['terms'] for r in rows
                     if r['action']['verb'] == 'society_propose' and r['action']['terms']['kind'] == 'teaching']
        self.assertTrue(proposals)
        self.assertTrue(all(t['fee'] == 0 and t['seconds'] <= 1800 for t in proposals))
        mind.state['personal_goals'][0]['budget']['money'] = 8
        self.assertNotEqual(rows, options(dict(observation=view), mind))

    def test_candidate_extension_does_not_reenumerate_parent_space(self):
        from prototype.npc_policy.choices_v55 import options
        from prototype.npc_policy.mind_v54 import Mind
        view = self.w.observe(A)
        view['routes'] = {}  # Parent enumerator would need the full legacy context.
        rows = options(dict(observation=view), Mind.create(A, 31))
        self.assertFalse(any(r.get('domain') == 'legacy' for r in rows))
        self.assertIn('wait', {r['action']['verb'] for r in rows})

    def test_travel_records_personally_visited_places(self):
        self.assertEqual(['valley'], self.view()['known_places'])
        self.ok(A, 'travel', place='fields'); self.w.advance(300)
        self.assertEqual(['valley', 'fields'], self.view()['known_places'])
        self.assertEqual(['valley'], self.view(C)['known_places'])

    def test_replayed_work_receipt_and_restore_do_not_charge_twice(self):
        g = self.accept(self.propose(terms=self.teaching(fee=2)))
        self.ok(A, 'society_work', agreement=g)
        first = self.w.command('once.start', B, 'society_work', agreement=g)
        before = {a: p['money'] for a, p in self.w.state['actors'].items()}
        self.assertEqual(first, self.w.command('once.start', B, 'society_work', agreement=g))
        restored = SocialWorld(json.loads(self.w.dump()), self.w.native)
        self.assertEqual(first, restored.command('once.start', B, 'society_work', agreement=g))
        self.assertEqual(before, {a: p['money'] for a, p in restored.state['actors'].items()})
        restored.advance(1800); restored.validate()

    def test_death_interrupts_both_bodies_without_skill_or_output(self):
        g = self.accept(self.propose()); self.start(g)
        p = self.w.state['actors'][B]
        p['birth_at'] = self.w.state['now']-p['life_limit_s']+100
        self.w.advance(100)
        self.assertEqual('death', self.view()['agreements'][0]['status'])
        self.assertEqual([], self.view()['jobs'])
        self.assertNotIn('proc.binder', self.view()['skills'])
        self.w.validate()

    def test_participants_do_not_receive_hidden_material_quality(self):
        g = self.accept(self.propose('cooperation', self.coop())); self.start(g)
        projected = self.view()['agreements'][0]['inputs']
        for rows in projected.values():
            for entry in rows:
                self.assertEqual({'id', 'item', 'owner'}, set(entry['lot']))
                self.assertGreater(entry['quantity'], 0)
        internal = self.w.state['social_v55']['agreements'][g]['inputs']
        self.assertIn('effective', internal[A][0]['lot'])


from prototype.shared_world.tests import test_social_v54 as frozen_regressions


class InheritedSocial54On55Tests(frozen_regressions.Social54Tests):
    """Run the frozen native/social command contracts on the new authority."""
    def setUp(self):
        self.w = SocialWorld.fixture(count=8, seed=31)
        self.serial = 0


if __name__ == '__main__':
    unittest.main()
