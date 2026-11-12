import unittest

from prototype.shared_world.affairs_v60 import snapshot, update, audience


class AffairsTests(unittest.TestCase):
    def test_mediation_review_and_payment_are_different_stages(self):
        view = dict(actor='debtor', at=50, interactions=dict(proposals=[
            dict(id='offer', author='debtor', to='creditor', status='open', expires=100)]), social_rules=dict(cases=[
                dict(id='case', debtor='debtor', creditor='creditor', mediator='mediator',
                     filed_at=40, proposal='offer', obligation='debt', consent={'decision':'accept'},
                     review={'outcome':'offer_confirmed'}, offer_status='open', payment=None)]))
        case = snapshot(view)['case']
        self.assertEqual((case['state'], case['deadline']), ('awaiting_payment', 100))
        view['social_rules']['cases'][0]['payment'] = dict(id='receipt', amount=3, remaining=2)
        paid = snapshot(view)['case']
        self.assertEqual(paid['state'], 'payment_observed')
        self.assertEqual(paid['basis']['remaining'], 2)

    def test_losing_visibility_does_not_invent_outcome(self):
        case = dict(id='case', kind='mediation', role='debtor', state='awaiting_payment',
                    deadline=100, basis={}, participants=[])
        old = {'case': case}
        recent, changes = update(old, {})
        self.assertEqual(recent, old)
        self.assertEqual(changes, [])

    def test_extra_audience_excludes_actor_and_recipient(self):
        e = dict(actor='a', other='b', audience=['a', 'b', 'c', 'c'])
        self.assertEqual(audience(e), ('c',))
