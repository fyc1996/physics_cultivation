import unittest

from prototype.shared_world.tools.measure_open_replanning import diagnostics, metrics


class ReplanningMeasurementTests(unittest.TestCase):
    def test_followup_requires_same_actor_and_counts_an_actual_switch(self):
        blocked = dict(actor='actor.0', action=dict(verb='propose', terms=dict(to='actor.1', lot='focus.0', quantity=2,
                                                                               price=0, ttl=30)),
                       context=dict(decision_facts=dict(owned_stock={'focus.0': 1})),
                       receipt=dict(accepted=False, reason='seller_stock_changed'))
        other = dict(actor='actor.1', action=dict(verb='wait', terms=dict(seconds=30)))
        self.assertEqual(0, metrics([blocked, other])['after_rejection_opportunities'])
        repeated = dict(blocked, action=dict(verb='propose', terms=dict(blocked['action']['terms'], ttl=60)))
        summary = metrics([blocked, other, repeated, dict(other, actor='actor.0')])
        self.assertEqual(2, summary['stock_overasks'])
        self.assertEqual(2, summary['after_rejection_opportunities'])
        self.assertEqual(1, summary['after_rejection_switches'])

    def test_diagnostic_inputs_change_only_when_the_actor_gets_information(self):
        def planner(context):
            verb = 'say' if context['direct_inputs']['recent_messages'] else 'wait'
            terms = dict(to='actor.3', text='Who told you?') if verb == 'say' else dict(seconds=60)
            return dict(goal='check the evidence', action=dict(verb=verb, terms=terms))

        results = diagnostics(planner, False)
        self.assertTrue(results['hidden']['same_input'])
        self.assertTrue(results['hidden']['same_choice'])
        self.assertFalse(results['delivered']['same_input'])
        self.assertFalse(results['delivered']['same_choice'])

