import json
import unittest
from unittest.mock import patch

from prototype.shared_world.cultivation_world_v57 import SocialWorld as V57
from prototype.shared_world.social_world_v59 import SocialWorld, _Ledger, options


A, B, M, X = (f'actor.{i}' for i in range(4))


class SocialRulesTests(unittest.TestCase):
    def setUp(self):
        self.world = SocialWorld.fixture(count=4, seed=59)
        self.serial = 0

    def cmd(self, actor, verb, **terms):
        self.serial += 1
        return self.world.command(str(self.serial), actor, verb, **terms)

    def ok(self, actor, verb, **terms):
        receipt = self.cmd(actor, verb, **terms)
        self.assertTrue(receipt['accepted'], receipt)
        return receipt['reference']

    def rules(self, actor):
        return self.world.observe(actor)['social_rules']

    def acts(self, actor, verb):
        return [row['action']['terms'] for row in options(self.world.observe(actor))
                if row['action']['verb'] == verb]

    def accept(self, actor, proposal):
        self.ok(actor, 'social_respond', proposal=proposal, version=1, decision='accept')

    def loan(self):
        loan = self.ok(B, 'social_propose', to=A, kind='loan', ttl=60,
                       terms=dict(amount=5, duration=10))
        self.accept(A, loan)
        return self.world.observe(A)['interactions']['obligations'][0]['id']

    def test_private_proof_controls_verification_availability_and_result(self):
        claim = self.ok(A, 'claim', to=B, topic='money', value=999)
        before = options(self.world.observe(B))
        proof = self.ok(A, 'inform', to=X, topic='money')
        self.assertEqual(before, options(self.world.observe(B)))
        self.assertFalse(self.cmd(B, 'social_verify', claim=claim, proof=proof)['accepted'])
        self.assertFalse(self.cmd(X, 'social_disclose', to=B, proof=proof)['accepted'])
        disclosure = self.ok(A, 'social_disclose', to=B, proof=proof)
        self.assertNotIn(X, json.dumps(self.rules(B)))
        self.assertFalse(self.cmd(A, 'social_disclose', to=B, proof=proof)['accepted'])
        self.assertEqual([dict(claim=claim, proof=disclosure)], self.acts(B, 'social_verify'))
        self.ok(B, 'social_verify', claim=claim, proof=disclosure)
        result, = self.rules(B)['verifications']
        self.assertEqual('differs_from_snapshot', result['outcome'])
        self.assertEqual(proof, result['source_proof'])
        self.assertEqual([], self.rules(A)['verifications'])
        self.assertEqual([], self.rules(X)['verifications'])
        self.assertEqual([], self.acts(B, 'social_verify'))

    def test_direct_proof_reports_snapshot_match_and_round_trips(self):
        claim = self.ok(A, 'claim', to=B, topic='money', value=self.world.observe(A)['self']['money'])
        self.world.advance(1)
        proof = self.ok(A, 'inform', to=B, topic='money')
        receipt = self.world.command('verify', B, 'social_verify', claim=claim, proof=proof)
        self.assertTrue(receipt['accepted'], receipt)
        self.assertEqual(receipt, self.world.command('verify', B, 'social_verify', claim=claim, proof=proof))
        saved = self.world.dump()
        restored = SocialWorld(json.loads(saved), self.world.native)
        self.assertEqual(saved, restored.dump())
        result, = restored.observe(B)['social_rules']['verifications']
        self.assertEqual('matches_snapshot', result['outcome'])
        self.assertGreater(result['observed_at'], result['claim_at'])
        before_rejected_restore = restored.dump()
        tampered = json.loads(saved)
        tampered['events'][-1]['result']['outcome'] = 'differs_from_snapshot'
        with self.assertRaises(ValueError):
            restored.restore(json.dumps(tampered))
        self.assertEqual(before_rejected_restore, restored.dump())
        tampered = json.loads(saved)
        tampered['events'][-1]['audience'].append(X)
        with self.assertRaises(ValueError):
            restored.restore(json.dumps(tampered))

    def test_skill_comparison_uses_claimable_fields(self):
        proof = self.ok(B, 'inform', to=A, topic='skills')
        snapshot, = self.world.observe(A)['interactions']['evidence']
        value = {k: snapshot['value'][k] for k in ('recipes', 'role')}
        claim = self.ok(B, 'claim', to=A, topic='skills', value=value)
        terms, = self.acts(A, 'social_verify')
        self.assertEqual(dict(claim=claim, proof=proof), terms)
        self.ok(A, 'social_verify', **terms)
        self.assertEqual('matches_snapshot', self.rules(A)['verifications'][0]['outcome'])

    def test_real_overdue_repayment_and_compensation_ground_private_conduct(self):
        debt = self.loan()
        self.world.advance(10)
        before = self.world.observe(A)['self']['money']
        self.ok(A, 'repay', obligation=debt, amount=2)
        offer = self.ok(A, 'social_propose', to=B, kind='compensation', ttl=60,
                        terms=dict(obligation=debt, amount=3))
        self.accept(B, offer)
        conduct = self.rules(A)['conduct']
        self.assertEqual(['overdue', 'repaid', 'compensated'], [row['outcome'] for row in conduct])
        self.assertEqual([5, 3, 0], [row['remaining'] for row in conduct])
        self.assertEqual({debt}, {row['obligation'] for row in conduct})
        self.assertEqual(offer, conduct[-1]['proposal'])
        self.assertEqual(before - 5, self.world.observe(A)['self']['money'])
        self.assertEqual(conduct, self.rules(B)['conduct'])
        self.assertEqual([], self.rules(X)['conduct'])

    def test_failed_work_records_native_failure_without_creating_debt(self):
        offer = self.ok(A, 'social_propose', to=B, kind='service', ttl=60,
                        terms=dict(recipe='proc.binder', heat='stove', fee=3, duration=3600))
        self.accept(B, offer)
        debt = self.world.observe(A)['interactions']['obligations'][0]['id']
        self.ok(B, 'service_work', obligation=debt)
        self.world.advance(30)
        self.ok(B, 'cancel')
        failure, = self.rules(A)['conduct']
        self.assertEqual(('work_failed', 'cancelled', debt, 0),
                         tuple(failure[k] for k in ('outcome', 'failure', 'obligation', 'remaining')))
        self.assertEqual([failure], self.rules(B)['conduct'])
        self.assertEqual([], self.rules(X)['conduct'])
        self.assertEqual([], self.acts(A, 'repay'))

    def prepare_mediation(self, amount=5):
        self.ok(B, 'travel', place='guild')
        self.ok(M, 'travel', place='fields')
        self.world.advance(300)
        self.ok(M, 'gather', source='dew.spring_bank', quantity=10)
        self.world.advance(300)
        herb = next(row['id'] for row in self.world.observe(M)['inventory'] if row['item'] == 'res.dew_herb')
        self.ok(M, 'travel', place='valley')
        self.world.advance(300)
        self.ok(M, 'travel', place='guild')
        self.world.advance(300)
        self.ok(M, 'organization_join', organization='valley_guild')
        self.ok(A, 'inquire', to=M, topic='skills')
        debt = self.loan()
        offer = self.ok(A, 'social_propose', to=B, kind='compensation', ttl=600,
                        terms=dict(obligation=debt, amount=amount))
        case = self.ok(A, 'social_request_mediation', proposal=offer, mediator=M)
        return debt, offer, case, herb

    def test_mediation_requires_consent_and_contribution_in_current_membership(self):
        _, _, case, herb = self.prepare_mediation()
        self.assertEqual([], self.rules(M)['cases'])
        self.assertFalse(self.cmd(M, 'social_mediate', case=case)['accepted'])
        self.assertFalse(self.cmd(A, 'social_consent_mediation', case=case, decision='accept')['accepted'])
        self.ok(B, 'social_consent_mediation', case=case, decision='accept')
        self.assertEqual([], self.acts(M, 'social_mediate'))
        self.assertFalse(self.cmd(M, 'social_mediate', case=case)['accepted'])
        self.ok(M, 'organization_contribute', organization='valley_guild', lot=herb, quantity=10)
        self.assertEqual([dict(case=case)], self.acts(M, 'social_mediate'))
        self.ok(M, 'organization_leave', organization='valley_guild')
        self.ok(M, 'organization_join', organization='valley_guild')
        self.assertEqual([], self.acts(M, 'social_mediate'))
        self.assertFalse(self.cmd(M, 'social_mediate', case=case)['accepted'])
        self.assertIsNone(self.rules(M)['cases'][0]['review'])

    def test_completed_mediation_projects_only_corresponding_compensation(self):
        debt, offer, case, herb = self.prepare_mediation(amount=4)
        self.ok(M, 'organization_contribute', organization='valley_guild', lot=herb, quantity=10)
        self.ok(B, 'social_consent_mediation', case=case, decision='accept')
        self.ok(M, 'social_mediate', case=case)
        self.assertEqual('offer_confirmed', self.rules(A)['cases'][0]['review']['outcome'])
        self.assertEqual(5, self.world.observe(A)['interactions']['obligations'][0]['remaining'])
        self.ok(A, 'repay', obligation=debt, amount=1)
        self.assertIsNone(self.rules(M)['cases'][0]['payment'])
        self.accept(B, offer)
        resolved, = self.rules(M)['cases']
        self.assertEqual('compensated', resolved['payment']['outcome'])
        self.assertEqual('resolved', resolved['status'])
        self.assertEqual(dict(outcome='settled', evidence=resolved['payment']['id'], remaining=0),
                         resolved['resolution'])
        self.assertEqual([], self.rules(M)['conduct'])
        self.assertEqual([], self.rules(X)['cases'])
        saved = self.world.dump()
        self.assertEqual(saved, SocialWorld(json.loads(saved), self.world.native).dump())

    def test_paid_case_can_be_reviewed_after_payment_and_preserves_remainder(self):
        debt, offer, case, herb = self.prepare_mediation(amount=2)
        self.ok(M, 'organization_contribute', organization='valley_guild', lot=herb, quantity=10)
        self.ok(B, 'social_consent_mediation', case=case, decision='accept')
        self.accept(B, offer)
        self.assertEqual('awaiting_review', self.rules(M)['cases'][0]['status'])
        self.ok(M, 'social_mediate', case=case)
        resolved, = self.rules(M)['cases']
        self.assertEqual('payment_recorded', resolved['review']['outcome'])
        self.assertEqual('resolved', resolved['status'])
        self.assertEqual('partial_payment', resolved['resolution']['outcome'])
        self.assertEqual(3, self.world.observe(A)['interactions']['obligations'][0]['remaining'])
        self.assertEqual([dict(obligation=debt, amount=3)], self.acts(A, 'repay'))

    def test_repeated_projection_indexes_only_new_events_and_survives_rollback(self):
        self.rules(A)
        ingested = []
        ingest = _Ledger.ingest

        def count(ledger, event):
            ingested.append(event['sequence'])
            return ingest(ledger, event)

        with patch.object(_Ledger, 'ingest', count):
            self.rules(B)
            self.assertEqual([], ingested)
            self.ok(A, 'claim', to=B, topic='money', value=5)
            self.rules(M)
            self.rules(B)
            self.assertEqual([self.world.state['sequence']], ingested)
        saved = self.world.dump()
        self.assertFalse(self.cmd(B, 'social_verify', claim='unknown', proof='unknown')['accepted'])
        self.assertEqual([], self.rules(B)['verifications'])
        self.world.restore(saved)
        self.assertEqual([], self.rules(B)['verifications'])

    def test_inherited_fixture_and_older_save(self):
        old = V57.fixture(count=4)
        self.world.restore(old.dump())
        self.assertEqual([], self.rules(A)['cases'])
        self.assertIs(SocialWorld.fixture.__func__, V57.fixture.__func__)


if __name__ == '__main__':
    unittest.main()
