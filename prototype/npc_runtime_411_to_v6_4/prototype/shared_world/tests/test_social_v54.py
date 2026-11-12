"""Conservation, consent, private evidence and real-duration social contracts."""
import json
import unittest
from copy import deepcopy

try:
    from prototype.shared_world.social_v54 import SocialWorld
except ImportError:
    SocialWorld = None

A, B, C = 'actor.0', 'actor.1', 'actor.2'


class Social54Tests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(SocialWorld, 'bounded social authority is missing')
        self.w = SocialWorld.fixture(count=8, seed=31)
        self.serial = 0

    def cmd(self, actor, verb, **terms):
        self.serial += 1
        return self.w.command(f'test.{self.serial}', actor, verb, **terms)

    def ok(self, actor, verb, **terms):
        r = self.cmd(actor, verb, **terms)
        self.assertTrue(r['accepted'], r)
        return r['reference']

    def proposal(self, kind, terms, author=A, to=B, ttl=3600):
        return self.ok(author, 'social_propose', to=to, kind=kind, terms=terms, ttl=ttl)

    def accept(self, key, actor=B, version=1):
        self.ok(actor, 'social_respond', proposal=key, version=version, decision='accept')
        return self.w.state['social_v54']['proposals'][key]['obligation']

    def money(self):
        return {a: p['money'] for a, p in self.w.state['actors'].items()}

    def lot(self, actor=A, item='res.medium_g1'):
        return next(k for k, l in self.w.state['lots'].items()
                    if l['owner'] == actor and l['item'] == item and l['quantity'])

    def social(self, actor=A):
        return self.w.observe(actor)['interactions']

    def test_fixture_preserves_native_finite_resources_and_no_assigned_tasks(self):
        self.w.validate()
        self.assertIsNotNone(self.w.native)
        self.assertIn('proc.binder', self.w.observe(B)['supply']['recipes'])
        self.assertGreater(len(set(self.money().values())), 1)
        self.assertLess(min(self.money().values()), 12)
        self.assertEqual([], self.social()['proposals'])
        self.assertEqual([], self.social()['obligations'])
        self.assertTrue(any(l['owner'] == B and l['item'] == 'res.clean_water' and l['quantity']
                            for l in self.w.state['lots'].values()))

    def test_gift_requires_recipient_consent_and_replay_conserves(self):
        before = self.money()
        key = self.proposal('gift', dict(amount=3))
        self.assertEqual(before, self.money())
        self.assertFalse(self.cmd(C, 'social_respond', proposal=key, version=1,
                                  decision='accept')['accepted'])
        r = self.w.command('accept.once', B, 'social_respond', proposal=key, version=1, decision='accept')
        self.assertTrue(r['accepted'], r)
        self.assertEqual(r, self.w.command('accept.once', B, 'social_respond', proposal=key, version=1, decision='accept'))
        self.assertEqual(before[A] - 3, self.money()[A])
        self.assertEqual(before[B] + 3, self.money()[B])
        self.assertEqual(sum(before.values()), sum(self.money().values()))
        self.w.validate()

    def test_barter_atomic_failure_then_counter_requires_new_consent(self):
        give, take = self.lot(), self.lot(B)
        terms = dict(give=[dict(lot=give, quantity=1)], take=[dict(lot=take, quantity=1)])
        key = self.proposal('barter', terms)
        counter_terms = deepcopy(terms)
        counter_terms['take'][0]['quantity'] = 2
        counter = self.ok(B, 'social_respond', proposal=key, version=1,
                          decision='counter', terms=counter_terms)
        self.assertFalse(self.cmd(B, 'social_respond', proposal=counter, version=2,
                                  decision='accept')['accepted'])
        self.assertFalse(self.cmd(A, 'social_respond', proposal=counter, version=1,
                                  decision='accept')['accepted'])
        self.accept(counter, A, 2)
        self.assertEqual(3, self.w.state['lots'][give]['quantity'])
        self.assertEqual(2, self.w.state['lots'][take]['quantity'])
        self.w.validate()

    def test_barter_second_leg_failure_rolls_back_first(self):
        give, take = self.lot(), self.lot(B)
        key = self.proposal('barter', dict(give=[dict(lot=give, quantity=1)],
                                          take=[dict(lot=take, quantity=4)]))
        self.accept(self.proposal('gift', dict(lot=take, quantity=1), B, C), C)
        before = deepcopy(self.w.state['lots'])
        self.assertFalse(self.cmd(B, 'social_respond', proposal=key, version=1,
                                  decision='accept')['accepted'])
        self.assertEqual(before, self.w.state['lots'])
        self.assertEqual('open', self.social()['proposals'][0]['status'])

    def test_personal_evidence_cannot_read_other_actor_or_hidden_quality(self):
        q = self.ok(A, 'inquire', to=B, topic='inventory')
        before = self.money()
        self.ok(B, 'inform', to=A, topic='inventory', inquiry=q)
        ev = self.social()['evidence'][-1]
        self.assertEqual(B, ev['subject'])
        self.assertEqual('inventory', ev['topic'])
        self.assertNotIn('effective', json.dumps(ev))
        self.assertEqual([], self.social(C)['evidence'])
        self.assertEqual([], self.social(C)['events'])
        self.assertEqual(before, self.money())
        self.assertFalse(self.cmd(C, 'inform', to=A, topic='inventory', inquiry=q)['accepted'])
        self.assertFalse(self.cmd(B, 'inform', to=A, topic='efficacy')['accepted'])
        snapshot = self.social()
        snapshot['evidence'][0]['value'].clear()
        self.assertTrue(self.social()['evidence'][0]['value'])

    def test_refusal_and_politeness_do_not_create_economic_facts(self):
        q = self.ok(A, 'inquire', to=B, topic='money')
        self.ok(B, 'refuse', to=A, inquiry=q)
        self.assertFalse(self.cmd(C, 'refuse', to=A, inquiry=q)['accepted'])
        before = self.money()
        self.ok(B, 'apology', to=A)
        self.ok(A, 'thanks', to=B)
        self.assertEqual(before, self.money())
        self.assertEqual([], self.social()['evidence'])

    def test_loan_partial_repayment_deadline_no_auto_debit_and_extension(self):
        before = self.money()
        debt = self.accept(self.proposal('loan', dict(amount=7, duration=10)))
        self.assertEqual(before[A] - 7, self.money()[A])
        self.ok(B, 'repay', obligation=debt, amount=2)
        remaining_money = self.money()
        self.w.advance(10)
        row = self.social()['obligations'][0]
        self.assertEqual(('overdue', 5, 2), (row['status'], row['remaining'], row['paid']))
        self.assertEqual(remaining_money, self.money())
        extension = self.proposal('extend', dict(obligation=debt, duration=30), B, A)
        self.assertEqual('overdue', self.social()['obligations'][0]['status'])
        self.accept(extension, A)
        self.assertEqual(self.w.state['now'] + 30, self.social()['obligations'][0]['due'])
        self.assertFalse(self.cmd(A, 'repay', obligation=debt, amount=1)['accepted'])
        self.assertFalse(self.cmd(B, 'repay', obligation=debt, amount=6)['accepted'])
        self.ok(B, 'repay', obligation=debt, amount=5)
        self.assertEqual('settled', self.social()['obligations'][0]['status'])
        self.assertEqual(before, self.money())

    def test_compensation_is_consensual_payment_not_unilateral_forgiveness(self):
        debt = self.accept(self.proposal('loan', dict(amount=5, duration=10)))
        key = self.proposal('settlement', dict(obligation=debt, amount=2), B, A)
        self.assertEqual(5, self.social()['obligations'][0]['remaining'])
        self.accept(key, A)
        self.assertEqual(3, self.social()['obligations'][0]['remaining'])
        self.ok(A, 'remind', obligation=debt)
        self.assertEqual([], self.social(C)['obligations'])

    def test_end_contact_does_not_erase_or_prevent_debt_payment(self):
        debt = self.accept(self.proposal('loan', dict(amount=2, duration=10)))
        self.ok(A, 'end_contact', to=B)
        self.assertFalse(self.cmd(B, 'inquire', to=A, topic='money')['accepted'])
        self.ok(B, 'repay', obligation=debt, amount=2)
        self.assertEqual('settled', self.social()['obligations'][0]['status'])

    def service(self, fee=3, duration=86400):
        return self.accept(self.proposal('service', dict(recipe='proc.binder', heat='stove',
                                                         fee=fee, duration=duration)))

    def test_service_actual_native_work_duration_output_and_explicit_payment(self):
        before = self.money()
        service = self.service()
        self.assertEqual('accepted', self.social()['obligations'][0]['status'])
        self.assertEqual(before, self.money())
        self.assertFalse(self.cmd(A, 'service_work', obligation=service)['accepted'])
        self.ok(B, 'service_work', obligation=service)
        work = self.social(B)['work'][0]
        self.assertEqual(1800, work['due'] - work['started'])
        self.assertEqual([], self.social(C)['work'])
        self.w.advance(1799)
        self.assertFalse(any(l['owner'] == A and l['item'] == 'res.binder' for l in self.w.state['lots'].values()))
        self.w.advance(1)
        row = self.social()['obligations'][0]
        self.assertEqual('completed', row['status'])
        self.assertEqual(3, row['remaining'])
        self.assertEqual(before, self.money())
        self.assertEqual(200, sum(l['quantity'] for l in self.w.state['lots'].values()
                                  if l['owner'] == A and l['item'] == 'res.binder'))
        self.ok(A, 'repay', obligation=service, amount=3)
        self.assertEqual('settled', self.social()['obligations'][0]['status'])
        self.assertEqual(before[B] + 3, self.money()[B])
        self.w.validate()

    def test_service_cancellation_keeps_spent_inputs_and_never_claims_delivery(self):
        service = self.service()
        self.ok(B, 'service_work', obligation=service)
        committed = self.w.state['consumed']['res.rice']
        self.w.advance(30)
        self.ok(B, 'cancel')
        self.assertEqual('failed', self.social()['obligations'][0]['status'])
        self.assertEqual(committed, self.w.state['consumed']['res.rice'])
        self.assertEqual(0, self.social()['obligations'][0]['remaining'])
        self.assertFalse(self.cmd(A, 'repay', obligation=service, amount=1)['accepted'])

    def test_service_deadline_cannot_promise_impossible_duration_or_unknown_craft(self):
        self.assertFalse(self.cmd(A, 'social_propose', to=B, kind='service', ttl=30,
            terms=dict(recipe='invented.sword', heat='stove', fee=1, duration=10000))['accepted'])
        self.assertFalse(self.cmd(A, 'social_propose', to=B, kind='service', ttl=30,
            terms=dict(recipe='proc.binder', heat='stove', fee=1, duration=30))['accepted'])
        self.assertFalse(self.cmd(A, 'combat', to=B)['accepted'])

    def test_help_is_actual_zero_fee_native_work(self):
        debt = self.accept(self.proposal('help', dict(recipe='proc.binder', heat='stove', duration=2000)))
        self.ok(B, 'service_work', obligation=debt)
        self.w.advance(1800)
        row = self.social()['obligations'][0]
        self.assertEqual(('settled', 0), (row['status'], row['remaining']))
        self.assertEqual(200, sum(l['quantity'] for l in self.w.state['lots'].values()
                                  if l['owner'] == A and l['item'] == 'res.binder'))

    def test_permission_grants_native_access_without_completed_teaching(self):
        key = self.proposal('permission', dict(copy='copy.foundation.1', seconds=3600,
                                             price=0, duration=86400), A, C)
        self.accept(key, C)
        result = self.social()['proposals'][0]['result']
        self.assertIn(result, self.w.state['practice']['access'])
        self.assertEqual(0, self.w.state['continuation']['theory'][A])
        self.assertEqual([], self.social(B)['proposals'])

    def test_expiry_decline_and_invalid_types_preserve_money(self):
        before = self.money()
        key = self.proposal('gift', dict(amount=1), ttl=1)
        self.w.advance(1)
        self.assertFalse(self.cmd(B, 'social_respond', proposal=key, version=1, decision='accept')['accepted'])
        key = self.proposal('gift', dict(amount=1))
        self.ok(B, 'social_respond', proposal=key, version=1, decision='decline')
        for value in (True, 0, -1, 1.5, '2'):
            self.assertFalse(self.cmd(A, 'social_propose', to=B, kind='loan', ttl=30,
                                     terms=dict(amount=value, duration=10))['accepted'])
        self.assertEqual(before, self.money())

    def test_save_restore_mid_service_matches_segmented_execution(self):
        service = self.service()
        self.ok(B, 'service_work', obligation=service)
        self.w.advance(601)
        restored = SocialWorld(json.loads(self.w.dump()), self.w.native)
        self.w.advance(1199)
        restored.advance(400)
        restored.advance(799)
        self.assertEqual(json.loads(self.w.dump()), json.loads(restored.dump()))

    def test_save_rejects_forged_debt_and_evidence(self):
        self.accept(self.proposal('loan', dict(amount=5, duration=10)))
        self.ok(B, 'inform', to=A, topic='money')
        state = json.loads(self.w.dump())
        first = next(iter(state['social_v54']['obligations'].values()))
        first['remaining'] = 0
        with self.assertRaises(ValueError):
            SocialWorld(state, self.w.native)
        state = json.loads(self.w.dump())
        state['social_v54']['evidence'][0]['value'] = 9999
        with self.assertRaises(ValueError):
            SocialWorld(state, self.w.native)

    def test_old_direct_trade_commands_remain_supported(self):
        key = self.ok(A, 'propose', to=B, lot=self.lot(), quantity=1, price=1, ttl=60)
        self.ok(B, 'respond', proposal=key, decision='accept')
        self.w.validate()

    def test_personal_permission_is_not_public_and_outsider_cannot_use_it(self):
        self.accept(self.proposal('resource_use', dict(copy='copy.foundation.1', seconds=60,
                                                     price=1, duration=300), A, C), C)
        access = self.social()['proposals'][0]['result']
        self.assertEqual([], self.w.observe(B)['practice']['access'])
        self.assertFalse(self.cmd(B, 'use_access', access=access, seconds=60)['accepted'])
        self.assertFalse(self.cmd(A, 'use_access', access=access, seconds=61)['accepted'])
        self.assertEqual(0, self.w.state['continuation']['theory'][A])

    def test_second_service_cannot_reuse_native_work_or_produce_twice(self):
        first = self.service()
        second = self.accept(self.proposal('service', dict(recipe='proc.binder', heat='stove',
                                                         fee=4, duration=86400)))
        self.ok(B, 'service_work', obligation=first)
        self.assertFalse(self.cmd(B, 'service_work', obligation=second)['accepted'])
        self.assertFalse(self.cmd(B, 'service_work', obligation=first)['accepted'])
        self.w.advance(1800)
        self.assertEqual(200, sum(l['quantity'] for l in self.w.state['lots'].values()
                                  if l['owner'] == A and l['item'] == 'res.binder'))
        self.assertEqual('accepted', self.social()['obligations'][1]['status'])

    def test_overdue_unstarted_service_cannot_fake_work(self):
        service = self.service(duration=1800)
        self.w.advance(1800)
        self.assertFalse(self.cmd(B, 'service_work', obligation=service)['accepted'])
        self.assertEqual('overdue', self.social()['obligations'][0]['status'])
        self.assertEqual([], self.social(B)['work'])

    def test_save_rejects_forged_completed_service_without_work(self):
        self.service()
        state = json.loads(self.w.dump())
        row = next(iter(state['social_v54']['obligations'].values()))
        row.update(status='completed', completed_at=state['now'], remaining=3)
        with self.assertRaises(ValueError):
            SocialWorld(state, self.w.native)

    def test_save_rejects_forged_social_split_quality(self):
        key = self.proposal('gift', dict(lot=self.lot(), quantity=1))
        self.accept(key)
        state = json.loads(self.w.dump())
        split = next(l for l in state['lots'].values() if l['id'].startswith('social-lot.'))
        split['effective'] = not split['effective']
        with self.assertRaises(ValueError):
            SocialWorld(state, self.w.native)

    def test_save_rejects_unexecuted_accepted_gift(self):
        key = self.proposal('gift', dict(amount=3))
        self.accept(key)
        state = json.loads(self.w.dump())
        # Preserve the native money conservation and reconstruction but remove
        # the actual contract settlement link; the social save must reject it.
        payment = next(e for e in state['events'] if e['kind'] == 'Traded')
        payment['social_settlement'] = 'invented.contract'
        with self.assertRaises(ValueError):
            SocialWorld(state, self.w.native)

    def test_borrow_request_needs_actual_lender_consent_and_uses_correct_debtor(self):
        before = self.money()
        key = self.proposal('borrow', dict(amount=6, duration=100))
        self.assertEqual(before, self.money())
        debt = self.accept(key)
        row = self.social()['obligations'][0]
        self.assertEqual((B, A, 6), (row['creditor'], row['debtor'], row['remaining']))
        self.assertEqual(before[A] + 6, self.money()[A])
        self.ok(A, 'repay', obligation=debt, amount=6)
        self.assertEqual(before, self.money())

    def test_claim_stays_attributed_unverified_even_when_false(self):
        before = self.money()
        self.ok(B, 'claim', to=A, topic='money', value=0)
        evidence = self.social()['evidence'][-1]
        self.assertEqual('speaker_claim', evidence['source'])
        self.assertEqual(0, evidence['value'])
        self.assertEqual(B, evidence['subject'])
        self.assertNotIn('truth', evidence)
        self.assertNotIn('private_intent', evidence)
        self.assertEqual([], self.social(C)['evidence'])
        self.assertEqual(before, self.money())
        self.assertFalse(self.cmd(B, 'claim', to=A, topic='money', value=True)['accepted'])
        self.assertFalse(self.cmd(B, 'claim', to=A, topic='skills',
                                  value={'recipes': ['invented.combat'], 'role': 'maker'})['accepted'])
        restored = SocialWorld(json.loads(self.w.dump()), self.w.native)
        self.assertEqual(evidence, restored.observe(A)['interactions']['evidence'][-1])

    def test_withdraw_requires_current_author_and_version_and_exits_without_trade(self):
        before = self.money()
        key = self.proposal('gift', dict(amount=4))
        self.assertFalse(self.cmd(B, 'withdraw_proposal', proposal=key, version=1)['accepted'])
        self.assertFalse(self.cmd(A, 'withdraw_proposal', proposal=key, version=2)['accepted'])
        self.ok(A, 'withdraw_proposal', proposal=key, version=1)
        self.assertEqual('withdrawn', self.social()['proposals'][0]['status'])
        self.assertFalse(self.cmd(B, 'social_respond', proposal=key, version=1, decision='accept')['accepted'])
        self.assertEqual(before, self.money())

    def test_unstarted_worker_can_cancel_service_with_personal_responsibility_evidence(self):
        service = self.service()
        before = self.money()
        self.assertFalse(self.cmd(A, 'cancel_service', obligation=service)['accepted'])
        self.ok(B, 'cancel_service', obligation=service)
        self.assertEqual('cancelled', self.social()['obligations'][0]['status'])
        self.assertTrue(any(e['kind'] == 'SocialServiceCancelled' for e in self.social()['events']))
        self.assertFalse(self.cmd(B, 'service_work', obligation=service)['accepted'])
        self.assertEqual(before, self.money())
        self.assertEqual([], self.social(C)['events'])

    def test_fixture_has_heterogeneous_material_needs_without_creating_stock(self):
        quantities = {a: sum(l['quantity'] for l in self.w.state['lots'].values()
                            if l['owner'] == a and l['item'] == 'res.medium_g1')
                      for a in self.w.state['actors']}
        self.assertEqual(32, sum(quantities.values()))
        self.assertIn(0, quantities.values())
        self.assertGreater(max(quantities.values()), 4)

    def test_accepted_lot_gift_requires_actual_transfer_evidence_on_restore(self):
        self.accept(self.proposal('gift', dict(lot=self.lot(), quantity=1)))
        state = json.loads(self.w.dump())
        e = next(e for e in state['events'] if e['kind'] == 'SocialTransfer')
        e['reference'] = 'invented.contract'
        with self.assertRaises(ValueError):
            SocialWorld(state, self.w.native)

    def test_service_cannot_rewrite_delivered_outputs_in_save(self):
        service = self.service()
        self.ok(B, 'service_work', obligation=service)
        self.w.advance(1800)
        state = json.loads(self.w.dump())
        row = next(iter(state['social_v54']['obligations'].values()))
        row['outputs'][0]['quantity'] = 1
        with self.assertRaises(ValueError):
            SocialWorld(state, self.w.native)

    def test_insufficient_service_inputs_fail_atomically_without_starting(self):
        service = self.accept(self.proposal('service', dict(recipe='proc.medium1', heat='controlled',
                                                            fee=2, duration=86400)))
        before = deepcopy(self.w.state['lots'])
        r = self.cmd(B, 'service_work', obligation=service)
        self.assertFalse(r['accepted'])
        self.assertEqual('missing_inputs', r['reason'])
        self.assertEqual(before, self.w.state['lots'])
        self.assertEqual([], self.social(B)['work'])
        self.assertEqual('accepted', self.social()['obligations'][0]['status'])

    def test_caller_cannot_rewrite_authoritative_proposal_by_mutating_request(self):
        terms = dict(amount=3)
        key = self.proposal('gift', terms)
        terms['amount'] = 9000
        self.accept(key)
        self.assertEqual(3, self.social()['proposals'][0]['terms']['amount'])
        self.w.validate()

    def test_private_permission_never_broadcasts_native_access_notice(self):
        self.accept(self.proposal('permission', dict(copy='copy.foundation.1', seconds=60,
                                                   price=1, duration=300), A, C), C)
        self.assertEqual([], self.w.observe(B)['responsive']['messages'])
        self.assertTrue(any(n['kind'] == 'access_offer' for n in self.w.observe(A)['responsive']['messages']))
        self.w.validate()

    def test_private_reading_actual_duration_end_and_revoke_stay_personal(self):
        # Explicit stable T0 reader for this controlled test only; no learned
        # theory or operational chapter is granted by permission acceptance.
        from prototype.shared_world.g1_execution import TARGET
        p = self.w.state['actors'][A]
        p.update(stage=TARGET, control=0, chapter_learned=False, source_control=80,
                 progress=0, mana_capacity=self.w.rules.stages[TARGET]['mana_capacity'],
                 life_limit_s=self.w.rules.life['realm.foundation'])
        self.w.validate()
        self.accept(self.proposal('permission', dict(copy='copy.foundation.1', seconds=60,
                                                   price=1, duration=300), A, C), C)
        access = self.social()['proposals'][0]['result']
        self.ok(A, 'use_access', access=access, seconds=60)
        self.w.advance(20)
        self.assertEqual(0, self.w.state['continuation']['theory'][A])
        self.assertEqual([], self.w.observe(B)['continuation']['offers'])
        self.assertEqual([], self.w.observe(B)['responsive']['messages'])
        restored = SocialWorld(json.loads(self.w.dump()), self.w.native)
        self.w.advance(40)
        restored.advance(40)
        self.assertEqual(self.w.dump(), restored.dump())
        self.assertEqual(60, self.w.state['continuation']['theory'][A])
        self.assertFalse(self.w.state['actors'][A]['chapter_learned'])
        self.ok(C, 'revoke_access', access=access)
        self.assertEqual([], self.w.observe(B)['responsive']['messages'])
        self.assertTrue(any(n['kind'] == 'access_closed' for n in self.w.observe(A)['responsive']['messages']))
        self.w.validate()

    def test_existing_explicit_public_access_remains_public(self):
        self.ok(C, 'grant_access', copy='copy.foundation.1', price=1, expires=self.w.state['now']+300)
        self.assertTrue(any(n['kind'] == 'access_offer' for n in self.w.observe(B)['responsive']['messages']))


if __name__ == '__main__':
    unittest.main()
