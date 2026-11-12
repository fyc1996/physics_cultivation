import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from prototype.shared_world.mediation_v64 import MediationWorld, cases, options
from prototype.shared_world.social_world_v59 import SocialWorld


DEBTOR, CREDITOR, MEDIATOR, OTHER = (f'actor.{i}' for i in range(4))


class MediationTests(unittest.TestCase):
    def setUp(self):
        self.world = MediationWorld.fixture(count=4, seed=59)
        self.serial = 0
        self.ok(CREDITOR, 'travel', place='guild')
        self.ok(MEDIATOR, 'travel', place='fields')
        self.world.advance(300)
        self.ok(MEDIATOR, 'gather', source='dew.spring_bank', quantity=10)
        self.world.advance(300)
        self.herb = next(row['id'] for row in self.world.observe(MEDIATOR)['inventory']
                         if row['item'] == 'res.dew_herb')
        for place in ('valley', 'guild'):
            self.ok(MEDIATOR, 'travel', place=place)
            self.world.advance(300)
        self.ok(MEDIATOR, 'organization_join', organization='valley_guild')
        self.ok(DEBTOR, 'inquire', to=MEDIATOR, topic='skills')
        loan = self.ok(CREDITOR, 'social_propose', to=DEBTOR, kind='loan', ttl=60,
                       terms=dict(amount=5, duration=10))
        self.ok(DEBTOR, 'social_respond', proposal=loan, version=1, decision='accept')
        self.debt = self.world.observe(DEBTOR)['interactions']['obligations'][0]['id']
        self.world.advance(10)

    def command(self, actor, verb, **terms):
        self.serial += 1
        return self.world.command(f'test.{self.serial}', actor, verb, **terms)

    def ok(self, actor, verb, **terms):
        receipt = self.command(actor, verb, **terms)
        self.assertTrue(receipt['accepted'], receipt)
        return receipt['reference']

    def choose(self, actor, verb, **match):
        legal = [row['action'] for row in options(self.world.observe(actor))]
        action, = [a for a in legal if a['verb'] == verb
                   and all(a['terms'].get(k) == v for k, v in match.items())]
        return self.ok(actor, action['verb'], **action['terms'])

    def file(self, ttl=600):
        offer = self.ok(DEBTOR, 'social_propose', to=CREDITOR, kind='settlement', ttl=ttl,
                        terms=dict(obligation=self.debt, amount=2))
        case = self.choose(DEBTOR, 'social_request_mediation', proposal=offer, mediator=MEDIATOR)
        return case, offer

    def qualify(self):
        self.ok(MEDIATOR, 'organization_contribute', organization='valley_guild',
                lot=self.herb, quantity=10)

    def case(self, actor):
        row, = cases(self.world.observe(actor))
        return row

    def money(self):
        return [self.world.observe(a)['self']['money'] for a in (DEBTOR, CREDITOR)]

    def test_review_and_consent_do_not_pay_and_acceptance_pays_exactly_once(self):
        case, offer = self.file()
        balances = self.money()
        accept = dict(proposal=offer, version=1, decision='accept')
        self.assertEqual('mediation_review_required',
                         self.command(CREDITOR, 'social_respond', **accept)['reason'])
        self.assertEqual([], cases(self.world.observe(MEDIATOR)))
        self.assertEqual([], cases(self.world.observe(OTHER)))
        self.choose(CREDITOR, 'social_consent_mediation', case=case, decision='accept')
        self.assertFalse(self.command(MEDIATOR, 'social_mediate', case=case)['accepted'])
        self.qualify()
        self.choose(MEDIATOR, 'social_mediate', case=case)
        self.assertEqual('awaiting_payment', self.case(CREDITOR)['status'])
        self.assertEqual(balances, self.money())
        self.assertIsNone(self.case(CREDITOR)['resolution'])
        receipt = self.world.command('payment', CREDITOR, 'social_respond', **accept)
        self.assertTrue(receipt['accepted'], receipt)
        self.assertEqual(receipt, self.world.command('payment', CREDITOR, 'social_respond', **accept))
        self.assertFalse(self.command(CREDITOR, 'social_respond', **accept)['accepted'])
        self.assertEqual([balances[0] - 2, balances[1] + 2], self.money())
        result = self.case(MEDIATOR)
        self.assertEqual('resolved', result['status'])
        self.assertEqual(('partial_payment', 3),
                         (result['resolution']['outcome'], result['resolution']['remaining']))
        trades = [e for e in self.world.state['events'] if e.get('social_settlement') == offer]
        self.assertEqual([(DEBTOR, CREDITOR, 2)], [(e['actor'], e['other'], e['money']) for e in trades])
        self.choose(DEBTOR, 'repay', obligation=self.debt, amount=3)
        self.assertEqual(0, self.world.observe(DEBTOR)['interactions']['obligations'][0]['remaining'])
        self.assertEqual(3, self.case(MEDIATOR)['resolution']['remaining'])

    def test_counter_closes_old_terms_and_replacement_remains_voluntary(self):
        case, offer = self.file()
        self.qualify()
        self.choose(CREDITOR, 'social_consent_mediation', case=case, decision='accept')
        self.choose(MEDIATOR, 'social_mediate', case=case)
        balances = self.money()
        new_offer = self.choose(CREDITOR, 'social_respond', proposal=offer, decision='counter')
        self.assertEqual('superseded', self.case(CREDITOR)['status'])
        self.assertFalse(self.command(CREDITOR, 'social_respond', proposal=offer,
                                      version=1, decision='accept')['accepted'])
        self.assertFalse(self.command(DEBTOR, 'social_respond', proposal=new_offer,
                                      version=1, decision='accept')['accepted'])
        self.assertEqual(balances, self.money())
        self.choose(DEBTOR, 'social_respond', proposal=new_offer, decision='accept')
        self.assertEqual([balances[0] - 5, balances[1] + 5], self.money())
        self.assertIsNone(self.case(MEDIATOR)['resolution'])

    def test_refusal_expiry_and_direct_repayment_leave_no_mediated_payment(self):
        case, offer = self.file(ttl=30)
        balances = self.money()
        self.choose(CREDITOR, 'social_consent_mediation', case=case, decision='decline')
        self.assertEqual('mediation_declined', self.case(CREDITOR)['status'])
        self.assertFalse(self.command(CREDITOR, 'social_respond', proposal=offer,
                                      version=1, decision='accept')['accepted'])
        self.assertEqual([], options(self.world.observe(OTHER)))
        self.assertEqual(balances, self.money())
        self.world.advance(30)
        self.assertEqual('expired', self.case(DEBTOR)['status'])
        next_case, _ = self.file(ttl=30)
        self.qualify()
        self.choose(CREDITOR, 'social_consent_mediation', case=next_case, decision='accept')
        self.ok(DEBTOR, 'repay', obligation=self.debt, amount=5)
        self.assertEqual('offer_changed', cases(self.world.observe(DEBTOR))[-1]['status'])
        self.choose(MEDIATOR, 'social_mediate', case=next_case)
        self.assertIsNone(cases(self.world.observe(MEDIATOR))[-1]['resolution'])
        self.world.advance(30)
        self.assertEqual('expired', cases(self.world.observe(MEDIATOR))[-1]['status'])

    def test_failed_payment_keeps_review_and_can_retry_after_funds_return(self):
        case, offer = self.file()
        self.qualify()
        self.choose(CREDITOR, 'social_consent_mediation', case=case, decision='accept')
        self.choose(MEDIATOR, 'social_mediate', case=case)
        funds, _ = self.money()
        gift = self.ok(DEBTOR, 'social_propose', to=CREDITOR, kind='gift', ttl=60,
                       terms=dict(amount=funds))
        self.ok(CREDITOR, 'social_respond', proposal=gift, version=1, decision='accept')
        balances = self.money()
        terms = dict(proposal=offer, version=1, decision='accept')
        rejected = self.world.command('failed-payment', CREDITOR, 'social_respond', **terms)
        self.assertEqual('settlement_requirements_unmet', rejected['reason'])
        self.assertEqual(balances, self.money())
        self.assertEqual(5, self.world.observe(DEBTOR)['interactions']['obligations'][0]['remaining'])
        self.assertEqual('awaiting_payment', self.case(CREDITOR)['status'])
        self.assertIsNone(self.case(MEDIATOR)['payment'])
        self.world.restore(self.world.dump())
        refund = self.ok(CREDITOR, 'social_propose', to=DEBTOR, kind='gift', ttl=60,
                         terms=dict(amount=funds))
        self.ok(DEBTOR, 'social_respond', proposal=refund, version=1, decision='accept')
        self.assertEqual(rejected, self.world.command('failed-payment', CREDITOR, 'social_respond', **terms))
        self.choose(CREDITOR, 'social_respond', **terms)
        self.assertEqual('resolved', self.case(MEDIATOR)['status'])

    def test_withdrawal_after_review_cancels_only_the_offer(self):
        case, offer = self.file()
        self.qualify()
        self.choose(CREDITOR, 'social_consent_mediation', case=case, decision='accept')
        self.choose(MEDIATOR, 'social_mediate', case=case)
        balances = self.money()
        self.choose(DEBTOR, 'withdraw_proposal', proposal=offer)
        self.assertFalse(self.command(CREDITOR, 'social_respond', proposal=offer,
                                      version=1, decision='accept')['accepted'])
        self.assertEqual('withdrawn', self.case(MEDIATOR)['status'])
        self.assertEqual(5, self.world.observe(DEBTOR)['interactions']['obligations'][0]['remaining'])
        self.assertEqual(balances, self.money())

    def test_fresh_process_resume_matches_uninterrupted_checkpoint(self):
        case, offer = self.file()
        self.qualify()
        self.choose(CREDITOR, 'social_consent_mediation', case=case, decision='accept')
        commands = [
            ['resume.review', MEDIATOR, 'social_mediate', dict(case=case)],
            ['resume.pay', CREDITOR, 'social_respond', dict(proposal=offer, version=1, decision='accept')],
        ]
        with tempfile.TemporaryDirectory() as tmp:
            save = Path(tmp) / 'mediation.json'
            save.write_text(self.world.dump(), encoding='utf-8')
            script = """
import json, sys
from pathlib import Path
from prototype.shared_world.mediation_v64 import MediationWorld
world = MediationWorld(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')))
receipts = [world.command(cid, actor, verb, **terms)
            for cid, actor, verb, terms in json.loads(sys.argv[2])]
print(json.dumps([receipts, world.dump()], ensure_ascii=True))
"""
            result = subprocess.run([sys.executable, '-B', '-c', script, str(save), json.dumps(commands)],
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(0, result.returncode, result.stderr)
            resumed_receipts, resumed_dump = json.loads(result.stdout)
        receipts = [self.world.command(cid, actor, verb, **terms)
                    for cid, actor, verb, terms in commands]
        self.assertTrue(all(r['accepted'] for r in receipts), receipts)
        self.assertEqual(receipts, resumed_receipts)
        self.assertEqual(self.world.dump(), resumed_dump)
        modified = json.loads(resumed_dump)
        review = next(e for e in modified['events'] if e['kind'] == 'SocialRuleMediated')
        review['audience'].append(OTHER)
        with self.assertRaises(ValueError):
            self.world.restore(json.dumps(modified))
        self.assertEqual(resumed_dump, self.world.dump())

    def test_older_save_loads_and_unfiled_settlement_uses_native_path(self):
        old = SocialWorld(self.world.state, self.world.native)
        self.world.restore(old.dump())
        balances = self.money()
        offer = self.ok(DEBTOR, 'social_propose', to=CREDITOR, kind='settlement', ttl=60,
                        terms=dict(obligation=self.debt, amount=5))
        self.choose(CREDITOR, 'social_respond', proposal=offer, decision='accept')
        self.assertEqual([balances[0] - 5, balances[1] + 5], self.money())
        self.assertEqual([], cases(self.world.observe(CREDITOR)))


if __name__ == '__main__':
    unittest.main()
