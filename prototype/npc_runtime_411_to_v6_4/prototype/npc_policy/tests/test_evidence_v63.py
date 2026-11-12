import unittest
from copy import deepcopy

from prototype.npc_policy import evidence_v63 as policy
from prototype.npc_policy.mind_v62 import Mind
from prototype.shared_world.social_world_v59 import SocialWorld


A, B, C, D = (f'actor.{i}' for i in range(4))


class EvidenceFollowthroughTests(unittest.TestCase):
    def setUp(self):
        self.world = SocialWorld.fixture(count=4, seed=59)
        self.serial = 0

    def command(self, actor, verb, **terms):
        self.serial += 1
        receipt = self.world.command(f'v63-evidence.{self.serial}', actor, verb, **terms)
        self.assertTrue(receipt['accepted'], receipt)
        return receipt['reference']

    def project(self, actor):
        view, mind = self.world.observe(actor), Mind.create(actor, 63)
        return view, mind, policy.candidates(view, mind)

    def loan(self, author=B, peer=A, kind='loan', ttl=60, amount=5):
        return self.command(author, 'social_propose', to=peer, kind=kind, ttl=ttl,
                            terms=dict(amount=amount, duration=3600))

    def compare_money(self, *, elapsed=0, match=False, viewer=A):
        cash = self.world.observe(B)['self']['money']
        claim = self.command(B, 'claim', to=viewer, topic='money', value=cash if match else 999)
        if elapsed:
            self.world.advance(elapsed)
        proof = self.command(B, 'inform', to=viewer, topic='money')
        check = self.command(viewer, 'social_verify', claim=claim, proof=proof)
        return [check, claim, proof]

    def row(self, rows, verb, **terms):
        row, = [row for row in rows if row['action']['verb'] == verb and
                all(row['action']['terms'].get(k) == value for k, value in terms.items())]
        return row

    def execute(self, actor, row):
        return self.command(actor, **dict(row['action']['terms'], verb=row['action']['verb']))

    def test_actual_private_verification_changes_a_specific_native_loan_response(self):
        key = self.loan()
        unrelated = self.loan(author=C)
        claim = self.command(B, 'claim', to=A, topic='money', value=999)
        proof = self.command(B, 'inform', to=A, topic='money')
        view, mind, rows = self.project(A)
        accept = dict(action=dict(verb='social_respond', terms=dict(proposal=key, version=1, decision='accept')))
        self.assertEqual([], rows)
        self.assertIsNone(policy.assess(view, mind, accept))
        check = self.command(A, 'social_verify', claim=claim, proof=proof)
        view, mind, rows = self.project(A)
        self.assertEqual([], self.project(C)[2])
        inquiry = self.row(rows, 'inquire', to=B, topic='money')
        decline = self.row(rows, 'social_respond', proposal=key, version=1, decision='decline')
        before = deepcopy((view, mind.state, inquiry))
        plan = policy.assess(view, mind, inquiry)
        self.assertEqual(before, (view, mind.state, inquiry))
        self.assertEqual(('evidence', view['at'], view['at'], None, view['at'] + 60, 'conditional'),
                         tuple(plan[k] for k in ('family', 'earliest_start', 'first_action_at',
                                                 'expected_finish', 'deadline', 'feasibility')))
        self.assertEqual(inquiry['action'], plan['steps'][0])
        self.assertEqual({key, check, claim, proof}, set(plan['evidence']))
        self.assertEqual(set(plan['evidence']), set(inquiry['evidence_refs']))
        self.assertLess(policy.assess(view, mind, accept)['selection_adjustment'], 0)
        self.assertGreater(policy.assess(view, mind, decline)['selection_adjustment'], 0)
        accept['action']['terms']['proposal'] = unrelated
        self.assertIsNone(policy.assess(view, mind, accept))
        self.execute(A, decline)
        view, mind, rows = self.project(A)
        self.assertEqual([], rows)
        self.assertIsNone(policy.assess(view, mind, decline))
        self.assertEqual('declined', next(p['status'] for p in view['interactions']['proposals'] if p['id'] == key))

    def test_cross_time_conflict_defers_and_real_corroboration_can_fund_the_loan(self):
        key = self.loan()
        refs = self.compare_money(elapsed=1)
        view, mind, rows = self.project(A)
        inquiry = self.row(rows, 'inquire', to=B, topic='money')
        ask_plan = policy.assess(view, mind, inquiry)
        self.assertEqual('snapshot_times_differ', ask_plan['reason'])
        self.assertFalse(any(r['action']['terms'].get('decision') == 'accept' for r in rows))
        ask = self.execute(A, inquiry)
        view, mind, rows = self.project(A)
        self.assertEqual('open', view['interactions']['proposals'][0]['status'])
        self.assertFalse(any(r['action'] == inquiry['action'] for r in rows))
        self.assertEqual('blocked', policy.assess(view, mind, inquiry)['feasibility'])
        # Verifying another claim against the same snapshot cannot restart the inquiry.
        second_claim = self.command(B, 'claim', to=A, topic='money', value=998)
        self.command(A, 'social_verify', claim=second_claim, proof=refs[2])
        self.assertFalse(any(r['action'] == inquiry['action'] for r in self.project(A)[2]))
        view, mind, rows = self.project(B)
        answer = self.row(rows, 'inform', to=A, topic='money', inquiry=ask)
        fresh = self.execute(B, answer)
        view, mind, rows = self.project(A)
        accept = self.row(rows, 'social_respond', proposal=key, decision='accept')
        plan = policy.assess(view, mind, accept)
        self.assertGreater(plan['selection_adjustment'], 0)
        self.assertTrue({key, *refs, ask, fresh} <= set(plan['evidence']))
        before = view['self']['money']
        self.execute(A, accept)
        view = self.world.observe(A)
        self.assertEqual(before + 5, view['self']['money'])
        self.assertEqual('accepted', view['interactions']['proposals'][0]['status'])

    def test_present_corroboration_supports_acceptance_and_insufficient_funds_do_not(self):
        cash = self.world.observe(B)['self']['money']
        good, bad = self.loan(amount=1), self.loan(amount=cash + 1)
        refs = self.compare_money(match=True)
        view, mind, rows = self.project(A)
        accept = self.row(rows, 'social_respond', proposal=good, decision='accept')
        self.assertTrue({good, *refs} <= set(policy.assess(view, mind, accept)['evidence']))
        self.assertFalse(any(r['action']['terms'].get('proposal') == bad and
                             r['action']['terms'].get('decision') == 'accept' for r in rows))
        self.execute(A, accept)

    def test_later_observed_balance_can_remove_support_for_an_earlier_acceptance(self):
        cash = self.world.observe(B)['self']['money']
        key = self.loan(amount=cash)
        self.compare_money(match=True)
        _, _, rows = self.project(A)
        accept = self.row(rows, 'social_respond', proposal=key, decision='accept')
        gift = self.command(B, 'social_propose', to=C, kind='gift', terms=dict(amount=1), ttl=60)
        self.command(C, 'social_respond', proposal=gift, version=1, decision='accept')
        self.assertEqual(accept, self.row(self.project(A)[2], 'social_respond', proposal=key, decision='accept'))
        updated = self.command(B, 'inform', to=A, topic='money')
        view, mind, rows = self.project(A)
        self.assertFalse(any(r['action'] == accept['action'] for r in rows))
        plan = policy.assess(view, mind, accept)
        self.assertLess(plan['selection_adjustment'], 0)
        self.assertIn(updated, plan['evidence'])

    def test_new_verified_snapshot_can_reopen_a_refused_inquiry(self):
        key = self.loan()
        self.compare_money()
        inquiry = self.row(self.project(A)[2], 'inquire', to=B, topic='money')
        ask = self.execute(A, inquiry)
        refusal = self.command(B, 'refuse', to=A, inquiry=ask)
        view, mind, rows = self.project(A)
        self.assertFalse(any(r['action'] == inquiry['action'] for r in rows))
        decline = self.row(rows, 'social_respond', proposal=key, decision='decline')
        self.assertIn(refusal, policy.assess(view, mind, decline)['evidence'])
        self.world.advance(1)
        new_refs = self.compare_money()
        view, mind, rows = self.project(A)
        reopened = self.row(rows, 'inquire', to=B, topic='money')
        self.assertEqual({key, *new_refs}, set(policy.assess(view, mind, reopened)['evidence']))
        self.execute(A, reopened)

    def test_share_only_own_valid_proof_for_a_visible_request_and_open_decision(self):
        key = self.loan()
        self.compare_money()
        _, _, rows = self.project(A)
        ask = self.execute(A, self.row(rows, 'inquire', to=B, topic='money'))
        private = self.command(B, 'inform', to=C, topic='money')
        view, mind, rows = self.project(B)
        disclose = self.row(rows, 'social_disclose', to=A, proof=private)
        self.assertTrue({key, ask, private} <= set(policy.assess(view, mind, disclose)['evidence']))
        self.assertEqual([], self.project(C)[2])
        delivered = self.execute(B, disclose)
        self.assertFalse(any(r['action'] == disclose['action'] for r in self.project(B)[2]))
        view, mind, rows = self.project(A)
        accept = self.row(rows, 'social_respond', proposal=key, decision='accept')
        self.assertIn(delivered, policy.assess(view, mind, accept)['evidence'])
        self.execute(A, accept)

    def test_other_topic_requests_are_tied_to_an_affected_existing_decision(self):
        self.loan()
        proof = self.command(B, 'inform', to=A, topic='skills')
        known = self.world.observe(A)['interactions']['evidence'][-1]['value']
        role = 'consumer' if known['role'] != 'consumer' else 'maker'
        claim = self.command(B, 'claim', to=A, topic='skills', value=dict(role=role, recipes=[]))
        check = self.command(A, 'social_verify', claim=claim, proof=proof)
        self.assertEqual([], self.project(A)[2])
        offer = self.command(A, 'social_propose', to=B, kind='service', ttl=60,
                             terms=dict(recipe='proc.binder', heat='stove', fee=3, duration=3600))
        view, mind, rows = self.project(A)
        row = self.row(rows, 'inquire', to=B, topic='skills')
        self.assertEqual({offer, check, claim, proof}, set(policy.assess(view, mind, row)['evidence']))
        self.execute(A, row)

    def test_expiry_and_ended_contact_remove_the_followthrough(self):
        self.loan(ttl=2)
        key = self.loan(kind='borrow', amount=2)
        self.compare_money()
        self.world.advance(2)
        self.assertTrue(self.project(A)[2])
        self.command(A, 'end_contact', to=B)
        view, mind, rows = self.project(A)
        self.assertEqual([], rows)
        self.assertIsNone(policy.assess(view, mind, dict(action=dict(
            verb='social_respond', terms=dict(proposal=key, version=1, decision='decline')))))


if __name__ == '__main__':
    unittest.main()
